#!/usr/bin/env python3
"""
Benchmark harness v2 — with complete logging.

Every question saves: prompt_tokens, completion_tokens, reasoning_tokens,
visible_tokens, finish_reason, elapsed, tok/s, gpu_temp, correct/wrong,
expected answer, extracted answer, raw response text.

Output:
  - Per-question JSONL log (one line per question, machine-readable)
  - Summary JSON (aggregate scores)
  - Real-time console output (human-readable)

Usage:
  python3 bench2.py math --examples 100
  python3 bench2.py math --examples 100 --only 4,13,15,26   # rerun specific questions
  python3 bench2.py gpqa --examples 100 --model google/gemma-4-26b-a4b
  python3 bench2.py livecodebench --examples 50 --lcb-version release_v6
  python3 bench2.py gpqa --examples 50 --out-dir DIR --resume   # go on after an interruption

Benchmarks: mmlu, math, humaneval, gpqa, drop, livecodebench
"""
import time, json, sys, os, subprocess, re, random, argparse, tempfile
import io, math, pickle, shutil, threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from itertools import accumulate
from urllib.request import urlopen, Request
from pathlib import Path

# ---- Config ----
# Supports LMSTUDIO_URL env var to point at a remote LM Studio instance
# Default: local LM Studio on port 1234
BASE_URL = os.environ.get("LMSTUDIO_URL", "http://127.0.0.1:1234/v1")
TEMPERATURE = 0
MAX_TOKENS = 32768
# 30 min per question default; override via BENCH_TIMEOUT env var (seconds).
# Slow dense thinking models (e.g. qwen3.6-27b at ~20 t/s) can need ~55 min
# to spend the full 65 536 max_tokens budget. Without a longer timeout,
# urlopen aborts mid-flight and the next request queues behind the still-
# running LM Studio inference, cascading into back-to-back timeouts and
# wedging the run.
TIMEOUT = int(os.environ.get("BENCH_TIMEOUT", "1800"))
# None keeps the payload as before (each server applies its own default, which on
# mlx-serve 26.10.1 produced answers with no thinking). Set by --reasoning-effort.
REASONING_EFFORT = None
# Extra sampling keys sent as-is (top_p, top_k, min_p, presence_penalty, repetition_penalty).
# Empty keeps the payload as before. Set by the sampling flags; --temperature sets TEMPERATURE.
SAMPLING = {}
# A file for the text of each answer while the model writes it, and for its check. with_server.py --live-text sets it.
# Without it, the runner asks for whole answers, as before.
LIVE_TEXT = os.environ.get("LIVE_TEXT")


def sampling_from_args(**kw):
    return {k: v for k, v in kw.items() if v is not None}


def split_reasoning(message):
    """Return (content, reasoning) from a chat message.

    Servers put the thinking in `reasoning_content`, in `reasoning`, or inline as
    <think>...</think> at the start of `content`. Graders must only see the content."""
    content = message.get("content") or ""
    reasoning = message.get("reasoning_content") or message.get("reasoning") or ""
    if "</think>" in content:
        head, _, tail = content.partition("</think>")
        reasoning += head.replace("<think>", "", 1)
        content = tail.lstrip()
    return content, reasoning
SEED = 42

# ---- Directories ----
SCRIPT_DIR = Path(__file__).parent
OUTPUT_DIR = SCRIPT_DIR.parent / "benchmarks" / "runs"

# ---- API ----

def live_text():
    """The module that writes the rows of LIVE_TEXT."""
    folder = str(SCRIPT_DIR.resolve().parents[1] / 'bench/probe')
    if folder not in sys.path:
        sys.path.append(folder)
    import live_text
    return live_text

def ask_live(body, question):
    """The same request as a stream, whose text goes to LIVE_TEXT."""
    return live_text().ask(f"{BASE_URL}/chat/completions", body, question, Path(LIVE_TEXT), TIMEOUT)

def api_call(messages, max_tokens=MAX_TOKENS, model="local", question=None):
    body = {
        "model": model,
        "messages": messages,
        "temperature": TEMPERATURE,
        "max_tokens": max_tokens,
    }
    body.update(SAMPLING)
    if REASONING_EFFORT:
        body["reasoning_effort"] = REASONING_EFFORT
    payload = json.dumps(body).encode()
    req = Request(f"{BASE_URL}/chat/completions", data=payload,
                  headers={"Content-Type": "application/json"})
    start = time.time()
    try:
        if LIVE_TEXT and question is not None:
            data = ask_live(body, question)
        else:
            with urlopen(req, timeout=TIMEOUT) as resp:
                data = json.loads(resp.read())
        elapsed = time.time() - start
        choice = data["choices"][0]
        usage = data.get("usage", {})
        comp = usage.get("completion_tokens", 0)
        think = usage.get("completion_tokens_details", {}).get("reasoning_tokens", 0)
        prompt_tok = usage.get("prompt_tokens", 0)
        tok_s = comp / elapsed if elapsed > 0 else 0
        content, reasoning = split_reasoning(choice["message"])
        return {
            "content": content,
            "reasoning_chars": len(reasoning),
            "finish_reason": choice.get("finish_reason", "?"),
            "elapsed": elapsed,
            "prompt_tokens": prompt_tok,
            "comp_tokens": comp,
            "think_tokens": think,
            "visible_tokens": comp - think,
            "tok_s": tok_s,
            "error": None,
            "model_id": data.get("model", model),
        }
    except Exception as e:
        return {
            "content": "", "finish_reason": "error", "elapsed": time.time() - start,
            "reasoning_chars": 0,
            "prompt_tokens": 0, "comp_tokens": 0, "think_tokens": 0,
            "visible_tokens": 0, "tok_s": 0, "error": str(e), "model_id": model,
        }

def get_system_state():
    """Capture full system state: GPU temp, CPU temp, RAM, swap."""
    state = {'gpu_temp_c': None, 'cpu_temp_c': None, 'process_ram_mb': 0, 'swap_used_mb': 0}

    # GPU + CPU temp from macmon
    try:
        proc = subprocess.Popen(["macmon", "pipe"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        line = proc.stdout.readline().decode().strip()
        proc.kill(); proc.wait()
        if line:
            d = json.loads(line)
            gpu = round(d.get('temp', {}).get('gpu_temp_avg', 0))
            cpu = round(d.get('temp', {}).get('cpu_temp_avg', 0))
            # Filter out bad readings (sensor glitches return negative or impossibly high values)
            state['gpu_temp_c'] = gpu if 5 <= gpu <= 120 else None
            state['cpu_temp_c'] = cpu if 5 <= cpu <= 120 else None
    except: pass

    # Swap
    try:
        r = subprocess.run(["sysctl", "vm.swapusage"], capture_output=True, text=True)
        m = re.search(r'used\s*=\s*([0-9.]+)M', r.stdout)
        if m: state['swap_used_mb'] = round(float(m.group(1)))
    except: pass

    # LM Studio process RAM
    try:
        r = subprocess.run(["ps", "aux"], capture_output=True, text=True)
        for line in r.stdout.split('\n'):
            if 'llmworker' in line.lower() or ('node' in line and '.lmstudio' in line):
                parts = line.split()
                if len(parts) >= 6:
                    try:
                        mem_kb = int(parts[5])
                        if mem_kb > state['process_ram_mb'] * 1024:
                            state['process_ram_mb'] = round(mem_kb / 1024)
                    except: pass
    except: pass

    return state

def get_model_config():
    """Get loaded model config from LM Studio API."""
    try:
        import requests as req
        base = BASE_URL.replace("/v1", "") if BASE_URL.endswith("/v1") else BASE_URL
        r = req.get(f"{base}/api/v1/models", timeout=5)
        for m in r.json().get('models', []):
            if m.get('loaded_instances'):
                inst = m['loaded_instances'][0]
                return {
                    'model_id': m['key'],
                    'architecture': m.get('architecture', '?'),
                    'quantization': m.get('quantization', {}).get('name', '?'),
                    'bits_per_weight': m.get('quantization', {}).get('bits_per_weight', '?'),
                    'size_bytes': m.get('size_bytes', 0),
                    'size_gb': round(m.get('size_bytes', 0) / 1024**3, 1),
                    'params': m.get('params_string', '?'),
                    'context_length': inst.get('config', {}).get('context_length', '?'),
                    'flash_attention': inst.get('config', {}).get('flash_attention', '?'),
                    'eval_batch_size': inst.get('config', {}).get('eval_batch_size', '?'),
                    'num_experts': inst.get('config', {}).get('num_experts', '?'),
                }
        return None
    except:
        return None

def get_hardware_info():
    """Get static hardware info."""
    info = {}
    try:
        r = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True)
        info['total_ram_gb'] = round(int(r.stdout.strip()) / 1024**3)
    except: pass
    try:
        r = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True)
        info['cpu'] = r.stdout.strip()
    except: pass
    try:
        r = subprocess.run(["sw_vers", "-productVersion"], capture_output=True, text=True)
        info['macos_version'] = r.stdout.strip()
    except: pass
    try:
        r = subprocess.run(["uname", "-m"], capture_output=True, text=True)
        info['arch'] = r.stdout.strip()
    except: pass
    return info

# ---- Answer extraction ----

def extract_boxed(text):
    """Extract content from \\boxed{}, handling nested braces."""
    idx = text.find('\\boxed{')
    if idx == -1: return None
    start = idx + 7; depth = 1; pos = start
    while pos < len(text) and depth > 0:
        if text[pos] == '{': depth += 1
        elif text[pos] == '}': depth -= 1
        pos += 1
    return text[start:pos-1] if depth == 0 else None

def normalize_math(s):
    """Normalize a LaTeX math expression for comparison.
    Handles: whitespace, \\frac shorthand, \\left/\\right, \\text{}, \\mathrm{}."""
    s = re.sub(r'\s+', '', s)
    # Normalize \frac without braces: \frac12 → \frac{1}{2}, \fracab → \frac{a}{b}
    # But \frac{1}{2} stays as is
    def expand_frac(m):
        after = m.group(1)
        # Already has braces
        if after.startswith('{'):
            return '\\frac' + after
        # Two single chars: \frac12 → \frac{1}{2}
        if len(after) >= 2:
            return f'\\frac{{{after[0]}}}{{{after[1]}}}' + after[2:]
        return '\\frac' + after
    s = re.sub(r'\\frac([^{\\].*?)(?=\\|$|\+|-|\)|\]|,|\s|=)', expand_frac, s)
    # Also handle the simple case: \fracXY where X,Y are single non-brace chars
    s = re.sub(r'\\frac([^{])([^{])', r'\\frac{\1}{\2}', s)
    # Remove \left and \right (they're just sizing hints)
    s = s.replace('\\left', '').replace('\\right', '')
    # Remove \text{} and \mathrm{} wrappers
    s = re.sub(r'\\(?:text|mathrm)\{([^}]*)\}', r'\1', s)
    # Remove trailing period
    s = s.rstrip('.')
    return s

def extract_answer_letter(text):
    if not text: return "?"
    text = text.strip()
    for region in [text[-100:], text[:20], text[-30:]]:
        for pat in [r'[Aa]nswer[:\s]+([A-D])', r'\(([A-D])\)', r'\b([A-D])\b']:
            m = re.search(pat, region)
            if m: return m.group(1).upper()
    return "?"

# ---- Dataset loaders ----

def load_math_questions(n):
    from datasets import load_dataset, concatenate_datasets
    subjects = ['algebra','counting_and_probability','geometry','intermediate_algebra',
                'number_theory','prealgebra','precalculus']
    ds = concatenate_datasets([load_dataset("EleutherAI/hendrycks_math", s, split="test") for s in subjects])
    random.seed(SEED)
    indices = random.sample(range(len(ds)), min(n, len(ds)))
    questions = []
    for i, idx in enumerate(indices):
        row = ds[idx]
        expected = extract_boxed(row['solution'])
        if expected is None:
            m = re.search(r'\\boxed\{([^}]+)\}', row['solution'])
            expected = m.group(1) if m else row['solution'][-30:]
        questions.append({
            'question_num': i + 1,
            'dataset_idx': idx,
            'level': row.get('level', '?'),
            'type': row.get('type', '?'),
            'problem': row['problem'],
            'expected': expected,
            'messages': [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": f"Solve this math problem. Put your final answer in \\boxed{{}}.\n\n{row['problem']}"},
            ],
        })
    return questions

def load_gpqa_questions(n):
    from datasets import load_dataset
    ds = load_dataset("fingertap/GPQA-Diamond", split="test")
    random.seed(SEED)
    indices = random.sample(range(len(ds)), min(n, len(ds)))
    questions = []
    for i, idx in enumerate(indices):
        row = ds[idx]
        questions.append({
            'question_num': i + 1,
            'dataset_idx': idx,
            'expected': row['answer'].strip(),
            'messages': [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": f"{row['question']}\nAnswer with just the letter."},
            ],
        })
    return questions

def load_mmlu_questions(n):
    from datasets import load_dataset
    ds = load_dataset("cais/mmlu", "all", split="test")
    random.seed(SEED)
    indices = random.sample(range(len(ds)), min(n, len(ds)))
    questions = []
    for i, idx in enumerate(indices):
        row = ds[idx]
        prompt = f"{row['question']}\n"
        for j, c in enumerate(row['choices']):
            prompt += f"({chr(65+j)}) {c}\n"
        prompt += "Answer with just the letter."
        questions.append({
            'question_num': i + 1,
            'dataset_idx': idx,
            'subject': row.get('subject', '?'),
            'expected': "ABCD"[row['answer']],
            'messages': [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": prompt},
            ],
        })
    return questions

def load_drop_questions(n):
    from datasets import load_dataset
    ds = load_dataset("ucinlp/drop", split="validation")
    random.seed(SEED)
    indices = random.sample(range(len(ds)), min(n, len(ds)))
    questions = []
    for i, idx in enumerate(indices):
        row = ds[idx]
        questions.append({
            'question_num': i + 1,
            'dataset_idx': idx,
            'expected_answers': row['answers_spans']['spans'],
            'messages': [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": f"Read the passage and answer the question. Give ONLY the answer, nothing else.\n\nPassage: {row['passage']}\n\nQuestion: {row['question']}"},
            ],
        })
    return questions

def load_humaneval_questions(n):
    from datasets import load_dataset
    ds = load_dataset("openai/openai_humaneval", split="test")
    random.seed(SEED)
    indices = random.sample(range(len(ds)), min(n, len(ds)))
    questions = []
    for i, idx in enumerate(indices):
        row = ds[idx]
        questions.append({
            'question_num': i + 1,
            'dataset_idx': idx,
            'entry_point': row['entry_point'],
            'prompt': row['prompt'],
            'test_code': row['test'],
            'messages': [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": f"Complete the following Python function. Output ONLY the complete function, no explanation.\n\n{row['prompt']}"},
            ],
        })
    return questions

# LiveCodeBench prompts (mirrors lcb_runner/prompts/code_generation.py shape)
LCB_SYS_FUNCTIONAL = (
    "You are an expert Python programmer. You will be given a question "
    "(problem specification) and will generate a correct Python program "
    "that matches the specification and passes all tests."
)
LCB_INSTR_FUNCTIONAL = (
    "### Question:\n{question}\n\n### Format:\nYou will use the following starter code "
    "to write the solution and enclose your code within delimiters.\n```python\n{starter}\n```\n\n"
    "### Answer: (use the provided format with backticks)"
)
LCB_INSTR_STDIN = (
    "### Question:\n{question}\n\n### Format: read the inputs from stdin solve the problem "
    "and write the answer to stdout (do not directly test on the sample inputs). "
    "Enclose your code within delimiters as follows.\n"
    "```python\n# YOUR CODE HERE\n```\n\n"
    "### Answer: (use the provided format with backticks)"
)

class _NoGlobalsUnpickler(pickle.Unpickler):
    """Unpickler for the private tests of LiveCodeBench. The payload is a pickled string,
    which names no class. A pickle that names one can run code on load, so it is refused."""

    def find_class(self, module, name):
        raise pickle.UnpicklingError(f"the pickle names {module}.{name}; only a string is allowed")


def _load_pickled_string(data):
    return _NoGlobalsUnpickler(io.BytesIO(data)).load()


def _decode_lcb_private_tests(raw):
    """Private tests in LiveCodeBench are stored either as raw JSON or as
    base64-encoded zlib-compressed JSON/pickle. Try both."""
    import base64, zlib
    if not raw:
        return []
    try:
        return json.loads(raw)
    except Exception:
        pass
    try:
        decoded = base64.b64decode(raw.encode("utf-8") if isinstance(raw, str) else raw)
        decompressed = zlib.decompress(decoded)
        try:
            return json.loads(decompressed)
        except Exception:
            return json.loads(_load_pickled_string(decompressed))
    except Exception as e:
        print(f"  WARN: could not decode private tests: {e}", file=sys.stderr)
        return []

# Commit of livecodebench/code_generation_lite that the loaders download. A pinned commit
# keeps the tests the same between runs and stops a changed dataset from reaching the grader.
LCB_REVISION = "0fe84c3912ea0c4d4a78037083943e8f0c4dd505"

LCB_VERSION_FILES = {
    "release_v1": ["test.jsonl"],
    "release_v2": ["test.jsonl", "test2.jsonl"],
    "release_v3": ["test.jsonl", "test2.jsonl", "test3.jsonl"],
    "release_v4": ["test.jsonl", "test2.jsonl", "test3.jsonl", "test4.jsonl"],
    "release_v5": ["test.jsonl", "test2.jsonl", "test3.jsonl", "test4.jsonl", "test5.jsonl"],
    "release_v6": ["test.jsonl", "test2.jsonl", "test3.jsonl", "test4.jsonl", "test5.jsonl", "test6.jsonl"],
}

LCB_LISTS = Path(__file__).resolve().parents[1] / "benchmarks"

def lcb_list(name):
    """A named list of problems, benchmarks/<name>.json. The names start with lcb-."""
    chosen = json.loads((LCB_LISTS / f"{name}.json").read_text(encoding="utf-8"))
    if chosen["revision"] != LCB_REVISION:
        raise ValueError(f"{name} is for the dataset commit {chosen['revision']}, not {LCB_REVISION}")
    return chosen

def load_livecodebench_questions(n, version="release_v6", difficulty=None, ids=None):
    """Load LiveCodeBench code-generation problems. `version` is one of
    release_v1..release_v6 (rolling time windows). v6 covers problems through
    ~April 2025 — the contamination-resistant choice for current models.
    `difficulty` (easy, medium or hard) samples from the problems of that level only.
    `ids` gives these problems in this order, with no sample; n and difficulty are not used.

    Loads JSONL shards directly from the HF Hub (the dataset uses a script-based
    loader that the modern `datasets` library no longer accepts)."""
    from huggingface_hub import hf_hub_download
    files = LCB_VERSION_FILES[version]
    rows = []
    for fname in files:
        path = hf_hub_download(
            repo_id="livecodebench/code_generation_lite",
            filename=fname,
            repo_type="dataset",
            revision=LCB_REVISION,
        )
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    pool = [i for i, row in enumerate(rows) if difficulty in (None, row.get('difficulty'))]
    if ids is None:
        random.seed(SEED)
        indices = random.sample(pool, min(n, len(pool)))
    else:
        place = {row.get('question_id'): i for i, row in enumerate(rows)}
        indices = [place[problem] for problem in ids]
    questions = []
    for i, idx in enumerate(indices):
        row = rows[idx]
        public_tests = json.loads(row.get('public_test_cases') or '[]')
        private_tests = _decode_lcb_private_tests(row.get('private_test_cases'))
        all_tests = public_tests + private_tests
        # Determine test type from first test (LCB problems are homogeneous)
        testtype = all_tests[0].get('testtype', 'stdin') if all_tests else 'stdin'
        # For functional tests, function name lives in metadata
        metadata = {}
        try:
            metadata = json.loads(row.get('metadata') or '{}')
        except Exception:
            pass
        fn_name = metadata.get('func_name')
        starter = row.get('starter_code') or ''

        if testtype == 'functional' or starter:
            instr = LCB_INSTR_FUNCTIONAL.format(
                question=row['question_content'], starter=starter
            )
        else:
            instr = LCB_INSTR_STDIN.format(question=row['question_content'])

        questions.append({
            'question_num': i + 1,
            'dataset_idx': idx,
            'question_id': row.get('question_id', f'lcb_{idx}'),
            'title': row.get('question_title'),
            'platform': row.get('platform', '?'),
            'difficulty': row.get('difficulty', '?'),
            'contest_date': row.get('contest_date', '?'),
            'testtype': testtype,
            'starter_code': starter,
            'fn_name': fn_name,
            'test_cases': all_tests,
            'lcb_version': version,
            'messages': [
                {"role": "system", "content": LCB_SYS_FUNCTIONAL},
                {"role": "user", "content": instr},
            ],
        })
    return questions

LOADERS = {
    'math': load_math_questions,
    'gpqa': load_gpqa_questions,
    'mmlu': load_mmlu_questions,
    'drop': load_drop_questions,
    'humaneval': load_humaneval_questions,
    'livecodebench': load_livecodebench_questions,
}

# ---- The reason of a grade ----

TEXT_MAX = 300  # letters of each text of a reason: a test input can have 16.8 MB


def clip(value):
    """The value as a text of at most TEXT_MAX letters, which a file can always have: half of a letter gets a "?"."""
    text = str(value)
    text = text if len(text) <= TEXT_MAX else text[:TEXT_MAX - 1] + '…'
    return text.encode('utf-8', 'replace').decode('utf-8')


def no_paths(text):
    """The text with the name of each file and not its folders."""
    return re.sub(r"""(?<![\w./:])/(?:[^\s"':,/]+/)+([^\s"':,/]*)""", r'\1', text)


def not_shown(error):
    """A test must not end because of the page."""
    print(f"bench2: the check is not shown: {error!r}", file=sys.stderr)


class Check:
    """What the grader did with one answer: the number of tests, the tests that ran and why the answer is wrong.
    `live` is a live_text.Grading, which shows the tests while they run, or None."""

    def __init__(self, live=None):
        self.live, self.of, self.done, self.reason = live, None, None, None

    def show(self, step, value):
        if not self.live:
            return
        try:
            getattr(self.live, step)(value)
        except Exception as error:
            self.live = None
            not_shown(error)

    def begin(self, of):
        """The grader starts. `of` is the number of tests, or None when the grade does not come from tests with a number."""
        self.of = of
        self.show('begin', of)

    def ran(self, done):
        self.done = done
        self.show('ran', done)

    def failed(self, kind, **fields):
        """Keep the reason. A field with None is not known, so it stays out."""
        self.reason = {'kind': kind, **{name: value if isinstance(value, int) else clip(value)
                                        for name, value in fields.items() if value is not None}}

    def other(self, kind, expected, got):
        """The result is not the expected one, or the answer has no result."""
        if got.strip():
            self.failed(kind, expected=expected, got=got)
        else:
            self.failed('missing', what='result')

    def detail(self):
        return {'done': self.done, 'of': self.of, 'reason': self.reason}


def _error_text(proc, reason):
    """Why a program stopped: its last line of stderr, the error of the grader or the exit code. None when nothing tells it."""
    line = proc.stderr.rstrip().rpartition('\n')[2].strip() if proc else ''
    if not line and reason.startswith('exec_error: '):
        line = reason.removeprefix('exec_error: ')
    if not line and proc:
        line = f'exit code {proc.returncode}'
    return no_paths(line) or None

# ---- Code extraction & LiveCodeBench test runner ----

def extract_python_code(text):
    """Extract Python code from a model response. Returns the largest
    code block, or the raw text if no fences found."""
    if not text:
        return ''
    # Prefer ```python ... ``` blocks
    blocks = re.findall(r'```(?:python|py)?\s*\n?(.*?)```', text, re.DOTALL)
    if blocks:
        return max(blocks, key=len).strip()
    return text.strip()

LCB_TIMEOUT_S = 12  # per-test timeout

# ---- Isolation of the graded programs ----
# The graders run code that a model wrote. run_isolated keeps that code away from the
# network, the home directory and the environment of the grader.

SANDBOX_EXEC = "/usr/bin/sandbox-exec"  # macOS only
SANDBOX_ENABLED = True  # --no-sandbox clears it


class SandboxUnavailable(RuntimeError):
    """The sandbox is on but this machine has no sandbox-exec."""


def _sbpl(path):
    return '"' + path.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _links_on(path):
    """Every symbolic link that the kernel reads to resolve `path`."""
    links, path = [], os.path.abspath(path)
    for _ in range(40):  # same order as the kernel limit on nested links
        current, parts = "/", path.strip("/").split("/")
        for i, part in enumerate(parts):
            current = os.path.join(current, part)
            if os.path.islink(current):
                links.append(current)
                target = os.path.join(os.path.dirname(current), os.readlink(current))
                path = os.path.normpath(os.path.join(target, *parts[i + 1:]))
                break
        else:
            break
    return links


def _python_paths():
    """Directories and links of the running interpreter and its packages. uv keeps them
    below the home directory, so the profile needs a rule that opens them again."""
    roots = [sys.prefix, sys.base_prefix, sys.exec_prefix, sys.base_exec_prefix]
    roots += [p for p in sys.path if os.path.basename(p) in ("site-packages", "dist-packages")]
    dirs = sorted({os.path.realpath(p) for p in roots if os.path.isdir(p)})
    links = sorted({link for p in [sys.executable, *roots] for link in _links_on(p)})
    return dirs, links


def _ancestors(path):
    """Every directory above `path`, without the root."""
    found, path = [], os.path.dirname(path)
    while path != "/":
        found.append(path)
        path = os.path.dirname(path)
    return found


def _sandbox_profile(program, workdir):
    """Profile for sandbox-exec. It denies by default. A later rule wins over an earlier one.
    Known limit: no rule blocks the sysctl KERN_PROCARGS2, so the program can read the
    arguments and the start environment of the processes of the same user."""
    dirs, links = _python_paths()
    interpreter = os.path.realpath(sys.executable)
    code = [f"(subpath {_sbpl(p)})" for p in dirs]
    files = [f"(subpath {_sbpl(workdir)})"] + [f"(literal {_sbpl(p)})" for p in [*links, program]]
    # The interpreter reads the attributes of each directory above a path that it opens.
    above = sorted({a for p in [*dirs, *links, program, workdir, interpreter] for a in _ancestors(p)})
    return "\n".join([
        "(version 1)",
        "(deny default)",
        '(import "system.sb")',  # system libraries, devices and the calls that a process needs to start
        "(deny network*)",
        "(deny mach-lookup)",  # no service of the system, such as the one that starts applications
        f"(allow process-exec (literal {_sbpl(interpreter)}))",  # sandbox-exec starts the interpreter
        f"(allow file-read* file-map-executable {' '.join(code)})",
        f"(allow file-read* {' '.join(files)})",
        f"(allow file-read-metadata {' '.join(f'(literal {_sbpl(a)})' for a in above)})",
        f"(allow file-write* (subpath {_sbpl(workdir)}))",
    ])


def run_isolated(path, stdin=None, timeout=LCB_TIMEOUT_S):
    """Run the Python program at `path` with no network, no access to the home directory,
    a minimal environment and a new working directory, the only place it can write."""
    workdir = os.path.realpath(tempfile.mkdtemp(prefix="bench2_run_"))
    try:
        command = [sys.executable, "-I", path]
        if SANDBOX_ENABLED:
            if not os.access(SANDBOX_EXEC, os.X_OK):
                raise SandboxUnavailable(
                    f"{SANDBOX_EXEC} not found: the graded programs would run with no isolation. "
                    "Run on macOS, or pass --no-sandbox to accept that.")
            command = [SANDBOX_EXEC, "-p", _sandbox_profile(os.path.realpath(path), workdir), *command]
        env = {"PATH": "/usr/bin:/bin", "HOME": workdir, "TMPDIR": workdir}
        env.update({k: os.environ[k] for k in ("LANG", "LC_ALL", "LC_CTYPE") if k in os.environ})
        return subprocess.run(command, input=stdin, capture_output=True, text=True,
                              timeout=timeout, cwd=workdir, env=env)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

# Tests in code_generation_lite that contradict the problem statement, as indices from 0 into
# public + private tests. The grader skips them. Each one has a proof: the input breaks a
# constraint, or the expected output is wrong. The number of answers that fail is no proof.
# Checks: bench/benchmark-standard-2026-12/scripts/check_constraints.py and suspect_tests.py, and
# bench/nemochonk-stress-2026-12/scripts/check_extra.py for lcb-hard-extra-25.
# Public reports:
#   LCB-183    https://github.com/LiveCodeBench/LiveCodeBench/issues/183
#   LCB-172    https://github.com/LiveCodeBench/LiveCodeBench/issues/172
#   HF-16      https://huggingface.co/datasets/livecodebench/code_generation_lite/discussions/16
#   audit-2026 https://simoneresearch.com/evidence/livecodebench-audit-2026.json
LCB_INVALID_TESTS = {
    "abc397_d": {41},  # N=27 expects "3 0", but x and y must be positive (LCB-172)
    "3442": {2},       # rewardValues goes down to -999, but the minimum is 1
    # 6 and 14 have the coordinate 0, but the minimum is 1 (no public report, the constraint is the
    # evidence); 19 is [0, 0], which is no list of points (audit-2026)
    "3344": {6, 14, 19},
    "abc392_f": {16, 25},  # P_1 is 3 and 5, but P_i is at most i (LCB-183, HF-16)
    "arc190_a": {14},  # expects the cost 2, but the interval 1 10 covers all 10 cells at the cost 1 (HF-16)
    "arc192_b": {20},  # expects Snuke, but a search of the whole game gives Fennec (LCB-172, HF-16)
    # The next ones have no public report. The constraint is the evidence.
    "3025": {13, 14},  # target is 59613712604 and 34339248596, but it is less than 2^31
    "3364": {4, 14, 20},  # nums has 0 in test 4, and 100000 and 131071 in the others, but 1 <= nums[i] < 10^5
    "3376": {9, 10, 17, 18},  # the words have more than 10^6 letters in total, but the maximum is 5 * 10^5
    "3402": {12},      # cost2 is 1239722, but the maximum is 10^6
    "3531": {7, 24},   # health goes up to 20188 and 14962, but the maximum is 10^4
    "3482": {18, 20},  # the words have 2524468 and 149757 letters in total, but the maximum is 5 * 10^4
    # M goes up to 1000000271, but the maximum is 10^9
    "abc378_g": {2, 3, 5, 6, 12, 17, 21, 22, 23, 24, 27, 28, 30, 32, 37, 40, 41},
    "abc396_e": {3, 8, 11, 12, 15, 18, 20, 21, 28, 31, 36, 40},  # Z_i goes up to almost 2^30, but the maximum is 10^9
}

# One problem of the dataset cannot be graded here: abc355_e is interactive (ERRATA.md of
# LiveCodeBench). Its tests have the hidden array and no judge, so a right program fails. Leave
# it out of a score.

# Problems whose statement accepts more than one right output. A rule gets the input, the
# expected text and the output of the answer. It checks the format of the statement too: the
# same lines, and nothing before or after them. A rule that needs the best value (the minimum
# sum or cost, or that no answer exists) takes it from the expected text.
# Public reports: arc185_c in ERRATA.md of LiveCodeBench, arc191_c and arc190_a in HF-16, and
# abc315_e, abc324_f, abc396_e and arc181_c in audit-2026. arc188_c has no public report: its statement
# says "one valid output".

def _lcb_ints(text):
    """The integers of each line. ValueError when a word is not a plain integer."""
    rows = [line.split() for line in text.strip().split('\n')]
    if not all(re.fullmatch(r'-?[0-9]+', word) for row in rows for word in row):
        raise ValueError('not an integer')
    return [[int(word) for word in row] for row in rows]


def _lcb_books(given, want, got):
    """abc315_e: the same books, and each one after the books that it needs."""
    needs = [row[1:] for row in _lcb_ints(given)[1:]]
    order, = _lcb_ints(got)
    place = {book: i for i, book in enumerate(order)}
    return (len(place) == len(order) and sorted(order) == sorted(_lcb_ints(want)[0])
            and all(place.get(need, len(order)) < i for i, book in enumerate(order) for need in needs[book - 1]))


def _lcb_ratio(given, want, got):
    """abc324_f: one number with a relative or absolute error of 1e-9."""
    if not re.fullmatch(r'-?[0-9]+(\.[0-9]*)?([eE][-+]?[0-9]+)?', got.strip()):
        return False
    right = float(want)
    return abs(right - float(got)) <= 1e-9 * max(1.0, abs(right))


def _lcb_xor(given, want, got):
    """abc396_e: every XOR holds, and the sum is the minimum."""
    (n, _), *rows = _lcb_ints(given)
    (a,), (best,) = _lcb_ints(got), _lcb_ints(want)
    if best == [-1]:
        return a == best
    return len(a) == n and min(a) >= 0 and sum(a) == sum(best) and all(a[x - 1] ^ a[y - 1] == z for x, y, z in rows)


def _lcb_grid(given, want, got):
    """arc181_c: the rows in the order P and the columns in the order Q, strictly increasing."""
    (n,), p, q = _lcb_ints(given)
    rows = [line.rstrip() for line in got.strip().split('\n')]
    if len(rows) != n or not all(re.fullmatch('[01]{%d}' % n, row) for row in rows):
        return False
    columns = [''.join(column) for column in zip(*rows)]
    return (all(rows[a - 1] < rows[b - 1] for a, b in zip(p, p[1:]))
            and all(columns[a - 1] < columns[b - 1] for a, b in zip(q, q[1:])))


def _lcb_triple(given, want, got):
    """arc185_c: i < j < k, and the three numbers have the sum X."""
    (n, x), a = _lcb_ints(given)
    out, = _lcb_ints(got)
    if _lcb_ints(want) == [[-1]]:
        return out == [-1]
    return len(out) == 3 and 1 <= out[0] < out[1] < out[2] <= n and sum(a[i - 1] for i in out) == x


def _lcb_cover(given, want, got):
    """arc190_a: the operations cover all the cells at the minimum cost."""
    (n, m), *intervals = _lcb_ints(given)
    out, best = _lcb_ints(got), _lcb_ints(want)
    if best == [[-1]]:
        return out == best
    cost, ops = out
    if cost != best[0] or len(ops) != m or not set(ops) <= {0, 1, 2} or sum(op > 0 for op in ops) != best[0][0]:
        return False
    change = [0] * (n + 2)  # the difference between the number of operations on a cell and on the cell before it
    for op, (left, right) in zip(ops, intervals):
        for a, b in {0: [], 1: [(left, right)], 2: [(1, left - 1), (right + 1, n)]}[op]:
            if a <= b:
                change[a] += 1
                change[b + 1] -= 1
    return min(accumulate(change[1:n + 1])) > 0


def _lcb_order(given, want, got):
    """arc191_c: N is the smallest n for which A^n - 1 is a multiple of M."""
    numbers, rows = [n for row in _lcb_ints(given) for n in row][1:], _lcb_ints(got)
    if len(rows) != len(numbers):
        return False
    limit = math.isqrt(max(numbers))
    sieve = bytearray([1]) * (limit + 1)
    for d in range(2, math.isqrt(limit) + 1):
        if sieve[d]:
            sieve[d * d::d] = bytes(len(range(d * d, limit + 1, d)))
    primes = [d for d in range(2, limit + 1) if sieve[d]]
    for n, (a, m) in zip(numbers, rows):
        if not (1 <= a <= 10 ** 18 and 1 <= m <= 10 ** 18) or (pow(a, n, m) - 1) % m:
            return False
        left, factors = n, []
        for d in primes:
            if d * d > left:
                break
            if left % d == 0:
                factors.append(d)
                while left % d == 0:
                    left //= d
        # The order divides N. It is N when no N / (prime factor) has the property.
        if any((pow(a, n // d, m) - 1) % m == 0 for d in factors + [left] * (left > 1)):
            return False
    return True


def _lcb_confused(given, want, got):
    """arc188_c: with this set of confused villagers, some choice of the honest ones agrees with every testimony."""
    (n, _), *claims = _lcb_ints(given)
    answer = got.strip()
    if want.strip() == '-1':
        return answer == '-1'
    if not re.fullmatch('[01]{%d}' % n, answer):
        return False
    # A speaks the truth when "A is honest" and "A is confused" differ, and then the testimony is right about B. So
    # "A is honest" xor "B is honest" is the testimony (1: B is a liar) xor "A is confused".
    root, side = list(range(n + 1)), [0] * (n + 1)

    def find(x):
        path = []
        while root[x] != x:
            path.append(x)
            x = root[x]
        total = 0
        for node in reversed(path):
            total ^= side[node]
            root[node], side[node] = x, total
        return x

    for a, b, lie in claims:
        differ, u, v = lie ^ int(answer[a - 1]), find(a), find(b)
        if u != v:
            root[u], side[u] = v, side[a] ^ side[b] ^ differ
        elif side[a] ^ side[b] != differ:
            return False
    return True


LCB_RULES = {"abc315_e": _lcb_books, "abc324_f": _lcb_ratio, "abc396_e": _lcb_xor, "arc181_c": _lcb_grid,
             "arc185_c": _lcb_triple, "arc188_c": _lcb_confused, "arc190_a": _lcb_cover, "arc191_c": _lcb_order}


def lcb_rule_accepts(rule, given, want, got):
    """Is the output right by the statement? An output with another format is wrong."""
    try:
        return bool(rule(given, want, got))
    except (ValueError, IndexError):
        return False

# Import prelude of the official LiveCodeBench runner
# (lcb_runner/evaluation/testing_util.py, import_string). Solutions may rely on
# these names without importing them, e.g. `List[int]` from typing.
LCB_PRELUDE = (
    "from string import *\nfrom re import *\nfrom datetime import *\nfrom collections import *\n"
    "from heapq import *\nfrom bisect import *\nfrom copy import *\nfrom math import *\nfrom random import *\n"
    "from statistics import *\nfrom itertools import *\nfrom functools import *\nfrom operator import *\n"
    "from io import *\nfrom sys import *\nfrom json import *\nfrom builtins import *\nfrom typing import *\n"
    "import string\nimport re\nimport datetime\nimport collections\nimport heapq\nimport bisect\nimport copy\n"
    "import math\nimport random\nimport statistics\nimport itertools\nimport functools\nimport operator\n"
    "import io\nimport sys\nimport json\nsys.setrecursionlimit(50000)\n"
)

_last_run = threading.local()  # .proc is the last program that ended in this thread, for the reason of a wrong answer


def _run_lcb_program(program, stdin=None):
    """Run `program` with the LiveCodeBench prelude from a temporary file.
    A file avoids the OS argument limit that `python -c` hits on large inputs."""
    fd, path = tempfile.mkstemp(suffix='.py', prefix='lcb_')
    try:
        with os.fdopen(fd, 'w') as fh:
            fh.write(f"{LCB_PRELUDE}\n{program}")
        _last_run.proc = run_isolated(path, stdin=stdin, timeout=LCB_TIMEOUT_S)
        return _last_run.proc
    finally:
        os.unlink(path)

def _run_lcb_functional_test(code, test_case, fn_name, starter_code):
    """Run a single functional test. `test_case.input` holds one JSON-encoded
    argument per line; `test_case.output` is the JSON-encoded expected return."""
    raw_input = test_case.get('input', '')
    expected = (test_case.get('output') or '').strip()

    # Each non-empty line of input is one positional arg, JSON-parsed
    arg_lines = [ln for ln in raw_input.split('\n') if ln.strip() != '']
    # Use raw JSON literals; let the runner parse them in-process for fidelity
    args_repr = '[' + ', '.join(arg_lines) + ']' if arg_lines else '[]'

    if 'class Solution' in starter_code or 'class Solution' in code:
        invoke = f"Solution().{fn_name}(*_args)"
    else:
        invoke = f"{fn_name}(*_args)"

    runner = (
        f"{code}\n\n"
        f"import json as _json, sys as _sys\n"
        f"_args = {args_repr}\n"
        f"_result = {invoke}\n"
        f"_sys.stdout.write(_json.dumps(_result))\n"
    )
    try:
        proc = _run_lcb_program(runner)
        if proc.returncode != 0:
            return False, f'rc={proc.returncode}: {proc.stderr[:120]}'
        got = proc.stdout.strip()
        # Try structured equality first
        try:
            if json.loads(got) == json.loads(expected):
                return True, 'ok'
        except Exception:
            pass
        return (got == expected), 'ok' if got == expected else f'mismatch'
    except subprocess.TimeoutExpired:
        return False, 'timeout'
    except SandboxUnavailable:
        raise
    except Exception as e:
        return False, f'exec_error: {e}'

def _run_lcb_stdin_test(code, test_case, rule=None):
    """Run a single stdin/stdout test. The output is right when it is the expected text, or
    when the rule of the problem (LCB_RULES) accepts it."""
    test_input = test_case.get('input', '')
    expected = (test_case.get('output') or '').strip()
    try:
        proc = _run_lcb_program(code, stdin=test_input)
        if proc.returncode != 0:
            return False, f'rc={proc.returncode}: {proc.stderr[:120]}'
        got_lines = [ln.rstrip() for ln in proc.stdout.strip().split('\n')]
        exp_lines = [ln.rstrip() for ln in expected.split('\n')]
        ok = got_lines == exp_lines or bool(rule and lcb_rule_accepts(rule, test_input, expected, proc.stdout))
        return ok, 'ok' if ok else 'mismatch'
    except subprocess.TimeoutExpired:
        return False, 'timeout'
    except SandboxUnavailable:
        raise
    except Exception as e:
        return False, f'exec_error: {e}'

def _lcb_reason(check, test_case, reason, many):
    """Tell `check` why the last test failed. `reason` is the text of its runner."""
    proc = _last_run.proc
    fields = {'test': check.done, 'input': test_case.get('input', ''), 'expected': (test_case.get('output') or '').strip()}
    if reason == 'timeout':
        check.failed('timeout', **fields)
    elif reason == 'mismatch':
        check.failed('output', **fields, got=proc.stdout.strip() if proc else None, many=many or None)
    else:
        check.failed('error', **fields, error=_error_text(proc, reason))

def grade_livecodebench(question, response_text, check=None):
    """Score a LiveCodeBench problem. Pass@1: all test cases must pass."""
    check = check or Check()
    code = extract_python_code(response_text)
    if not code:
        check.begin(None)
        check.failed('missing', what='code')
        return False, None, 'no_code'

    tests = question.get('test_cases') or []
    if not tests:
        check.begin(None)
        return False, question['question_id'], 'no_tests'

    testtype = question.get('testtype', 'stdin')
    fn_name = question.get('fn_name')
    starter = question.get('starter_code', '')

    invalid = LCB_INVALID_TESTS.get(question['question_id'], ())
    rule = LCB_RULES.get(question['question_id'])
    check.begin(sum(idx not in invalid for idx in range(len(tests))))
    done = 0
    try:
        for idx, tc in enumerate(tests):
            if idx in invalid:
                continue
            _last_run.proc = None
            tc_type = tc.get('testtype', testtype)
            if tc_type == 'functional':
                if not fn_name:
                    return False, question['question_id'], 'no_fn_name'
                ok, reason = _run_lcb_functional_test(code, tc, fn_name, starter)
            else:
                # Two closed campaigns replace this function with one that takes no rule.
                ok, reason = _run_lcb_stdin_test(code, tc, rule) if rule else _run_lcb_stdin_test(code, tc)
            done += 1
            check.ran(done)
            if not ok:
                _lcb_reason(check, tc, reason, many=bool(rule))
                return False, question['question_id'], f'fail_test{idx}:{reason}'
    finally:
        _last_run.proc = None       # its output can have many megabytes
    return True, question['question_id'], 'pass'

def humaneval_program(question, code):
    """Test program for a HumanEval answer. The prompt goes first, as in the official
    harness: an answer may use its imports and its helper functions (e.g. `poly` in
    HumanEval/32). `pass` closes the unfinished target function, which `code` redefines."""
    return (f"{question['prompt']}\n    pass\n\n{code}\n{question['test_code']}"
            f"\ncheck({question['entry_point']})")

# ---- Grading ----

def grade(benchmark, question, response_text, finish_reason, check=None):
    """Grade a single response. Returns (correct: bool, extracted: str, reason: str).
    `check` is a Check, which gets the number of tests and the details of a wrong answer."""
    check = check or Check()
    if benchmark != 'livecodebench' or finish_reason == 'length':
        check.begin(None)       # grade_livecodebench tells the number of its tests
    if finish_reason == 'length':
        check.failed('cut')
        return False, None, f'truncated'

    if benchmark == 'math':
        got = extract_boxed(response_text)
        if got is None:
            m = re.search(r'\\boxed\{([^}]+)\}', response_text)
            got = m.group(1) if m else None
        if got is None:
            check.failed('missing', what='result')
            return False, None, 'no_boxed'
        got_n = normalize_math(str(got))
        exp_n = normalize_math(str(question['expected']))
        if got_n != exp_n:
            check.other('value', str(question['expected']), str(got))
        return got_n == exp_n, got, 'correct' if got_n == exp_n else 'wrong'

    elif benchmark in ('mmlu', 'gpqa'):
        got = extract_answer_letter(response_text)
        exp = question['expected']
        if got != exp:
            check.other('choice', exp, '' if got == '?' else got)
        return got == exp, got, 'correct' if got == exp else f'wrong(exp={exp},got={got})'

    elif benchmark == 'drop':
        resp_lower = response_text.lower().strip()
        answers = question['expected_answers']
        correct = any(a.lower() in resp_lower for a in answers)
        if not correct:
            check.other('value', ' or '.join(dict.fromkeys(answers)), response_text.strip())
        return correct, response_text[:80], 'correct' if correct else 'wrong'

    elif benchmark == 'humaneval':
        code = response_text
        if "```python" in code:
            code = code.split("```python")[1].split("```")[0]
        elif "```" in code:
            code = code.split("```")[1].split("```")[0]
        import tempfile
        try:
            full_code = humaneval_program(question, code)
            with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
                f.write(full_code)
                f.flush()
                result = run_isolated(f.name, timeout=10)
                ok = result.returncode == 0
                os.unlink(f.name)
                if not ok and not code.strip():
                    check.failed('missing', what='code')
                elif not ok:
                    check.failed('error', error=_error_text(result, ''))
                return ok, question['entry_point'], 'pass' if ok else 'fail'
        except SandboxUnavailable:
            raise
        except subprocess.TimeoutExpired as e:
            check.failed('timeout')
            return False, question['entry_point'], f'exec_error: {e}'
        except Exception as e:
            check.failed('error', error=_error_text(None, f'exec_error: {e}'))
            return False, question['entry_point'], f'exec_error: {e}'

    elif benchmark == 'livecodebench':
        return grade_livecodebench(question, response_text, check)

    return None, None, 'ungraded'


def open_grading(question):
    """The live_text.Grading of this question. None without LIVE_TEXT, or when it cannot start."""
    if not LIVE_TEXT:
        return None
    try:
        return live_text().Grading(Path(LIVE_TEXT), question['question_num'])
    except Exception as error:
        not_shown(error)
        return None


def after_answer(benchmark, question, r):
    """Grade the answer `r` of api_call, and read the state of the system at the same time.
    Returns (state, correct, extracted, reason, detail). `detail` is None when the request failed or the answer has no
    text at the token limit: such an answer has no check on the live page."""
    came = r['error'] is None and (r['finish_reason'] != 'length' or bool(r['content'].strip()))
    with ThreadPoolExecutor(1) as pool:
        state = pool.submit(get_system_state)
        live = open_grading(question) if came else None
        check = Check(live)
        try:
            correct, extracted, reason = grade(benchmark, question, r['content'], r['finish_reason'], check=check)
            detail = check.detail() if came else None
            if live:
                try:
                    live.verdict(correct, detail)
                except Exception as error:
                    if check.live:      # without it, the warning of this answer is already there
                        not_shown(error)
        finally:
            if live and live.file:      # the grader or the verdict did not come to its end
                live.file.close()
        return state.result(), correct, extracted, reason, detail

# ---- Resume ----

class OtherSettings(Exception):
    pass


def check_same_run(rows, questions, max_tokens):
    """The answers of one file must have one set of settings and one set of questions."""
    asked = {q['question_num']: q for q in questions}
    now = {'max_tokens_sent': max_tokens, 'temperature': TEMPERATURE, 'reasoning_effort': REASONING_EFFORT,
           'sampling': SAMPLING, 'question_of': len(questions)}
    for row in rows:
        q = asked.get(row['question_num'], {})
        want = {**now, 'dataset_idx': q.get('dataset_idx'), 'lcb_version': q.get('lcb_version')}
        for key, value in want.items():
            if row.get(key) != value:
                raise OtherSettings(f"question {row['question_num']} has other settings: {key} is {row.get(key)!r} there "
                                    f"and {value!r} now")


def lost(row):
    """The answer did not come, for example because the server ended. A timeout is a result of the model."""
    return bool(row.get('error')) and 'timed out' not in row['error']


def earlier_run(log_file, questions, max_tokens):
    """The answers of an interrupted run. The other lines move to <log>.retried, and their questions are asked again."""
    rows, again = [], []
    # Split at the line feed only: an answer can have U+2028, where splitlines() cuts too.
    for line in filter(str.strip, log_file.read_text().split('\n')):
        try:
            row = json.loads(line)
        except ValueError:      # the process ended while it wrote this line
            row = None
        if isinstance(row, dict) and 'question_num' in row:
            rows.append((row, line))
        else:
            again.append(line)
    check_same_run([row for row, _ in rows], questions, max_tokens)
    again += [line for row, line in rows if lost(row)]
    rows = [(row, line) for row, line in rows if not lost(row)]
    if again:
        with open(f"{log_file}.retried", 'a') as f:
            f.writelines(line + '\n' for line in again)
        part = Path(f"{log_file}.part")
        part.write_text(''.join(line + '\n' for _, line in rows))
        part.replace(log_file)
    return [row for row, _ in rows]


def write_questions(path, questions):
    """The texts of the questions, for the live page of the campaigns. The answers are in the .jsonl file beside it."""
    def words(q, *keys):
        return ', '.join(str(q[key]) for key in keys if q.get(key)) or None
    rows = [{'question': q['question_num'], 'name': q.get('title') or q.get('entry_point'),
             'detail': words(q, 'platform', 'difficulty', 'subject', 'type', 'level'),
             'text': q['messages'][-1]['content']} for q in questions]
    part = path.with_name(path.name + '.part')
    part.write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    part.replace(path)


def announce(log_file, total, done, resume):
    """Tell the run index of the campaign where the answers are and how many there are. Outside a campaign it does nothing.
    With --resume, a pause of the queue can interrupt this run between two questions (`resumes` of State.part)."""
    try:
        if not os.environ.get('BENCH_STATE'):
            return
        sys.path.append(str(SCRIPT_DIR.resolve().parents[1] / 'bench'))
        import state as run_index
        index, step = run_index.from_env()
        path = run_index.inside(index.campaign, log_file)
        index.step(step, parts_total=total, files={'answers': path} if path else {})
        index.part(step, 'answers', done=done, total=total, resumes=resume)
    except Exception as error:      # a test must not end because of its index
        print(f"bench2: the run index is not written: {error!r}", file=sys.stderr)


# ---- Main runner ----

def run_benchmark(benchmark, questions, model_id, only_questions=None, max_tokens=MAX_TOKENS, resume=False):
    """Run benchmark questions and log everything."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    safe_model = model_id.replace('/', '_')
    run_name = f"{benchmark}_{safe_model}_{timestamp}"
    log_file = OUTPUT_DIR / f"{run_name}.jsonl"
    summary_file = OUTPUT_DIR / f"{run_name}_summary.json"

    # Capture run-level metadata
    model_config = get_model_config()
    hardware = get_hardware_info()
    initial_state = get_system_state()

    # Filter to specific questions if --only specified
    if only_questions:
        only_set = set(only_questions)
        questions = [q for q in questions if q['question_num'] in only_set]
        print(f"Running {len(questions)} specific questions: {sorted(only_set)}")

    n = len(questions)
    earlier, resumed_at = [], None
    logs = sorted(OUTPUT_DIR.glob(f"{benchmark}_{safe_model}_[0-9]*.jsonl")) if resume else []
    if logs:
        log_file, run_name = logs[-1], logs[-1].stem
        summary_file = OUTPUT_DIR / f"{run_name}_summary.json"
        earlier = earlier_run(log_file, questions, max_tokens)
        if summary_file.exists() and len(earlier) == n:
            print(f"{run_name} is finished: {summary_file}. To repeat it, use another --out-dir or no --resume")
            summary = json.loads(summary_file.read_text())
            return summary['score'], summary
        resumed_at = datetime.now().isoformat()
        print(f"Resume: {len(earlier)} of {n} questions have an answer in {log_file}")
    answered = {row['question_num'] for row in earlier}
    correct_count = sum(row['correct'] is True for row in earlier)
    total_count = len(earlier)

    print(f"\n{'='*110}")
    print(f"BENCHMARK: {benchmark.upper()} | Model: {model_id} | Questions: {n}")
    print(f"Params: temp={TEMPERATURE}, max_tokens={max_tokens}, seed={SEED}")
    if model_config:
        print(f"Config: ctx={model_config.get('context_length','?')}, quant={model_config.get('quantization','?')}, "
              f"size={model_config.get('size_gb','?')}GB, arch={model_config.get('architecture','?')}, "
              f"experts={model_config.get('num_experts','?')}")
    print(f"System: RAM={hardware.get('total_ram_gb','?')}GB, CPU={hardware.get('cpu','?')}")
    print(f"State:  GPU={initial_state['gpu_temp_c']}°C, swap={initial_state['swap_used_mb']}MB, "
          f"process_ram={initial_state['process_ram_mb']}MB")
    print(f"Log: {log_file}")
    print(f"{'='*110}")
    sys.stdout.flush()

    write_questions(OUTPUT_DIR / f"{run_name}_questions.json", questions)
    start_time = time.time()

    with open(log_file, 'a' if earlier else 'w') as logf:
        announce(log_file, n, total_count, resume)
        for qi, q in enumerate(questions):
            qnum = q['question_num']
            if qnum in answered:
                continue

            # Get system state before question
            state = get_system_state()

            # Send to API
            wall_start = time.time()
            r = api_call(q['messages'], max_tokens=max_tokens, model=model_id, question=qnum)
            wall_end = time.time()
            total_count += 1

            # Grade, and get system state after question
            state_after, is_correct, extracted, reason, grade_detail = after_answer(benchmark, q, r)
            if is_correct:
                correct_count += 1

            # Build log entry — everything we could ever need
            entry = {
                # Run identity
                'run_name': run_name,
                'benchmark': benchmark,
                'model': model_id,
                'question_num': qnum,
                'question_of': n,
                'dataset_idx': q.get('dataset_idx'),
                'timestamp': datetime.now().isoformat(),
                'wall_start': wall_start,
                'wall_end': wall_end,
                # Question metadata
                'level': q.get('level'),
                'type': q.get('type'),
                'subject': q.get('subject'),
                'entry_point': q.get('entry_point'),
                # LiveCodeBench-specific
                'lcb_question_id': q.get('question_id'),
                'lcb_platform': q.get('platform'),
                'lcb_difficulty': q.get('difficulty'),
                'lcb_list': q.get('lcb_list'),
                'lcb_testtype': q.get('testtype'),
                'lcb_version': q.get('lcb_version'),
                # API request params
                'max_tokens_sent': max_tokens,
                'temperature': TEMPERATURE,
                'context_length': model_config.get('context_length') if model_config else None,
                # API response — token accounting
                'prompt_tokens': r['prompt_tokens'],
                'completion_tokens': r['comp_tokens'],
                'reasoning_tokens': r['think_tokens'],
                'reasoning_effort': REASONING_EFFORT,
                'reasoning_chars': r['reasoning_chars'],
                'sampling': SAMPLING,
                'visible_tokens': r['visible_tokens'],
                'total_tokens': r['prompt_tokens'] + r['comp_tokens'],
                'finish_reason': r['finish_reason'],
                'live_text': bool(LIVE_TEXT),   # the answer came as a stream, and its text went to a file
                # Timing
                'elapsed_s': round(r['elapsed'], 2),
                'tok_s': round(r['tok_s'], 1),
                # Grading
                'correct': is_correct,
                'extracted_answer': str(extracted) if extracted else None,
                'expected_answer': str(q.get('expected', q.get('expected_answers', ''))),
                'grade_reason': reason,
                'grade_detail': grade_detail,   # the tests that ran, their number and why the answer is wrong
                # System state (before question)
                'gpu_temp_c': state['gpu_temp_c'],
                'cpu_temp_c': state['cpu_temp_c'],
                'process_ram_mb': state['process_ram_mb'],
                'swap_used_mb': state['swap_used_mb'],
                # System state (after question)
                'gpu_temp_after_c': state_after['gpu_temp_c'],
                'swap_after_mb': state_after['swap_used_mb'],
                # Model config
                'model_arch': model_config.get('architecture') if model_config else None,
                'model_quant': model_config.get('quantization') if model_config else None,
                'model_size_gb': model_config.get('size_gb') if model_config else None,
                'model_params': model_config.get('params') if model_config else None,
                # Raw response (full — for audit and re-grading)
                'raw_response': r['content'] if r['content'] else '',
                'error': r['error'],
                'resumed_at': resumed_at,   # the start of the process that asked, when it is not the first one of this run
            }

            # Write to log file
            logf.write(json.dumps(entry, ensure_ascii=False) + '\n')
            logf.flush()
            announce(log_file, n, total_count, resume)

            # Console output
            status = "OK" if is_correct else ("FAIL" if is_correct is False else "???")
            temp_str = f"{state_after['gpu_temp_c']}°C" if state_after['gpu_temp_c'] else "?"
            ram_str = f"ram={state['process_ram_mb']}M sw={state['swap_used_mb']}M"
            detail = ''
            if benchmark == 'math':
                detail = f" | {q.get('level','?')}"
            elif benchmark in ('mmlu', 'gpqa'):
                detail = f" | exp={q.get('expected','?')} got={extracted}"
            elif benchmark == 'drop':
                detail = f" | exp={str(q.get('expected_answers',['?']))[:30]}"
            elif benchmark == 'humaneval':
                detail = f" | {q.get('entry_point','?')}"
            elif benchmark == 'livecodebench':
                detail = f" | {q.get('platform','?')}/{q.get('difficulty','?')} {q.get('question_id','?')}"

            trunc_flag = " TRUNC!" if r['finish_reason'] == 'length' else ""
            score_so_far = correct_count / total_count * 100

            print(f"  {qi+1:>3}/{n} Q{qnum:<3d} | {r['elapsed']:6.1f}s | "
                  f"p={r['prompt_tokens']:>4d} c={r['comp_tokens']:>5d} "
                  f"(t={r['think_tokens']:>5d}+v={r['visible_tokens']:>4d}) "
                  f"{r['tok_s']:>5.1f}t/s | {temp_str:>5s} {ram_str} | "
                  f"{status:5}{trunc_flag}{detail} | "
                  f"score: {score_so_far:.0f}%")
            sys.stdout.flush()

    elapsed_total = time.time() - start_time + sum(row['elapsed_s'] for row in earlier)
    score = correct_count / total_count if total_count > 0 else 0
    truncated = sum(1 for q in open(log_file) if '"finish_reason": "length"' in q)
    final_state = get_system_state()

    # Summary — includes everything needed to reproduce
    summary = {
        'run_name': run_name,
        'benchmark': benchmark,
        'model': model_id,
        'score': score,
        'score_pct': f"{score*100:.1f}%",
        'correct': correct_count,
        'total': total_count,
        'truncated': truncated,
        'elapsed_s': round(elapsed_total),
        'elapsed_min': round(elapsed_total / 60, 1),
        # Params
        'max_tokens': max_tokens,
        'temperature': TEMPERATURE,
        'seed': SEED,
        'timeout_s': TIMEOUT,
        # Model config
        'model_config': model_config,
        # Hardware
        'hardware': hardware,
        # System state
        'initial_state': initial_state,
        'final_state': final_state,
        # Run info
        'timestamp_start': datetime.fromtimestamp(start_time).isoformat(),
        'timestamp_end': datetime.now().isoformat(),
        'log_file': str(log_file),
        'only_questions': only_questions,
        'resumed_at': sorted({at for at in [resumed_at, *(row.get('resumed_at') for row in earlier)] if at}),
        'questions_run': [q['question_num'] for q in questions],
    }
    with open(summary_file, 'w') as f:
        json.dump(summary, f, indent=2)

    print(f"\n  >>> {benchmark.upper()}: {score*100:.0f}% ({correct_count}/{total_count}) in {elapsed_total:.0f}s ({elapsed_total/60:.1f}m)")
    if truncated > 0:
        print(f"  >>> {truncated} questions truncated at {max_tokens} tokens")
    print(f"  >>> GPU: {initial_state['gpu_temp_c']}°C → {final_state['gpu_temp_c']}°C")
    print(f"  >>> RAM: {initial_state['process_ram_mb']}MB | Swap: {initial_state['swap_used_mb']}MB → {final_state['swap_used_mb']}MB")
    print(f"  >>> Log: {log_file}")
    print(f"  >>> Summary: {summary_file}")

    return score, summary

# ---- CLI ----

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Benchmark harness v2 with full logging")
    parser.add_argument("benchmark", choices=["mmlu", "math", "humaneval", "gpqa", "drop", "livecodebench"])
    parser.add_argument("--examples", type=int, default=100)
    parser.add_argument("--model", type=str, default="local")
    parser.add_argument("--max-tokens", type=int, default=MAX_TOKENS)
    parser.add_argument("--only", type=str, help="Comma-separated question numbers to run (1-indexed)")
    parser.add_argument("--lcb-version", type=str, default="release_v6",
                        choices=["release_v1","release_v2","release_v3","release_v4","release_v5","release_v6"],
                        help="LiveCodeBench release window (default release_v6 — through ~Apr 2025)")
    parser.add_argument("--lcb-difficulty", choices=["easy", "medium", "hard"], default=None,
                        help="Sample LiveCodeBench problems of this level only. For the standard set, use --lcb-list lcb-hard-100")
    parser.add_argument("--lcb-list", choices=sorted(p.stem for p in LCB_LISTS.glob("lcb-*.json")), default=None,
                        help="Run a named list of LiveCodeBench problems, benchmarks/<name>.json. It sets the release and the number "
                             "of problems")
    parser.add_argument("--reasoning-effort", choices=["none", "low", "medium", "high", "xhigh"], default=None,
                        help="Send reasoning_effort in every request (default: omit, server default applies)")
    parser.add_argument("--temperature", type=float, default=TEMPERATURE)
    parser.add_argument("--top-p", type=float, default=None)
    parser.add_argument("--top-k", type=int, default=None)
    parser.add_argument("--min-p", type=float, default=None)
    parser.add_argument("--presence-penalty", type=float, default=None)
    parser.add_argument("--repetition-penalty", type=float, default=None)
    parser.add_argument("--no-sandbox", action="store_true",
                        help="Run the graded programs without sandbox-exec (no isolation from the network and the home directory)")
    parser.add_argument("--out-dir", type=Path, default=OUTPUT_DIR,
                        help="Folder of the results, for example bench/<campaign>/results (default: benchmarks/runs of this runner)")
    parser.add_argument("--resume", action="store_true",
                        help="Go on with the newest run of this benchmark and model in --out-dir: ask only the questions that "
                             "have no answer there. Exit 64 when it has other settings or questions")
    args = parser.parse_args()
    OUTPUT_DIR = args.out_dir
    SANDBOX_ENABLED = not args.no_sandbox
    REASONING_EFFORT = args.reasoning_effort
    TEMPERATURE = args.temperature
    SAMPLING = sampling_from_args(top_p=args.top_p, top_k=args.top_k, min_p=args.min_p,
                                  presence_penalty=args.presence_penalty,
                                  repetition_penalty=args.repetition_penalty)

    if args.lcb_list and (args.benchmark != 'livecodebench' or args.lcb_difficulty):
        parser.error("--lcb-list is for livecodebench, and it does not go with --lcb-difficulty")

    # Parse --only
    only = None
    if args.only:
        only = [int(x.strip()) for x in args.only.split(',')]

    # Load questions
    print(f"Loading {args.benchmark} dataset...")
    loader = LOADERS[args.benchmark]
    if args.lcb_list:
        chosen = lcb_list(args.lcb_list)
        questions = loader(len(chosen['ids']), version=chosen['release'], ids=chosen['ids'])
        for q in questions:
            q['lcb_list'] = args.lcb_list
        print(f"Loaded {len(questions)} questions (LiveCodeBench list {args.lcb_list})")
    elif args.benchmark == 'livecodebench':
        questions = loader(args.examples, version=args.lcb_version, difficulty=args.lcb_difficulty)
        print(f"Loaded {len(questions)} questions (LiveCodeBench {args.lcb_version})")
    else:
        questions = loader(args.examples)
        print(f"Loaded {len(questions)} questions")

    # Detect model if "local"
    model_id = args.model
    if model_id == "local":
        try:
            import requests
            base = BASE_URL.replace("/v1", "") if BASE_URL.endswith("/v1") else BASE_URL
            r = requests.get(f"{base}/api/v1/models", timeout=5)
            for m in r.json().get('models', []):
                if m.get('loaded_instances'):
                    model_id = m['key']
                    break
        except:
            pass

    # Pre-flight check
    print(f"\n--- Pre-flight ---")
    state = get_system_state()
    mcfg = get_model_config()
    hw = get_hardware_info()
    print(f"  Model: {model_id}")
    if mcfg:
        print(f"  Config: ctx={mcfg.get('context_length','?')}, quant={mcfg.get('quantization','?')}, "
              f"size={mcfg.get('size_gb','?')}GB, arch={mcfg.get('architecture','?')}")
    print(f"  Hardware: {hw.get('cpu','?')}, {hw.get('total_ram_gb','?')}GB RAM, macOS {hw.get('macos_version','?')}")
    print(f"  GPU: {state['gpu_temp_c']}°C | CPU: {state['cpu_temp_c']}°C" if state['gpu_temp_c'] else "  Temps: ?")
    print(f"  RAM: {state['process_ram_mb']}MB process | Swap: {state['swap_used_mb']}MB")
    print(f"  max_tokens: {args.max_tokens}  reasoning_effort: {REASONING_EFFORT}  "
          f"temperature: {TEMPERATURE}  sampling: {SAMPLING}")

    # Warmup
    print(f"  Warmup...", end=' ')
    sys.stdout.flush()
    wr = api_call([{"role": "user", "content": "What is 2+2? Just the number."}],
                  max_tokens=200, model=model_id)
    print(f"'{wr['content'].strip()[:20]}' | p={wr['prompt_tokens']} c={wr['comp_tokens']} "
          f"(t={wr['think_tokens']}+v={wr['visible_tokens']}) {wr['tok_s']:.1f}t/s | {wr['finish_reason']}")
    if '4' not in wr['content']:
        print(f"  WARNING: Warmup response doesn't contain '4': '{wr['content'][:50]}'")

    # Run
    try:
        score, summary = run_benchmark(
            args.benchmark, questions, model_id,
            only_questions=only, max_tokens=args.max_tokens, resume=args.resume
        )
    except OtherSettings as error:
        print(f"bench2: {error}. Use another --out-dir", file=sys.stderr)
        sys.exit(64)
