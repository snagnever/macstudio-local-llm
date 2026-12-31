# Benchmark runner

The scripts that run and grade the knowledge, code and tool-calling tests of this repository, against any server with an
OpenAI-compatible API. The rig is a Mac Studio M4 Max with 128 GB. The models in use are in
[docs/official-drivers.md](../../docs/official-drivers.md).

The directory started as a separate project for a MacBook Air M4 with 32 GB (April 2026). The sections from
[Key Findings](#key-findings) to the end are the record of that project. Their winners are not the models of today.

## Run a test against the rig

```bash
cd tools/local-llm-bench-m4-32gb

# Knowledge and code. The server address comes from LMSTUDIO_URL, for every engine.
LMSTUDIO_URL=http://mac-studio:8585/v1 uv run --no-project --with datasets --with requests \
  python scripts/bench2.py livecodebench --examples 50 \
  --model <model id of /v1/models> --reasoning-effort xhigh --temperature 1.0 --top-p 0.95 --top-k 20

# Tool calling. The server address comes from --base-url.
uv run --no-project --with openai --with pyyaml \
  python scripts/tool_call_bench.py --suite jdhodges --base-url http://mac-studio:8585/v1 --no-cooldown \
  --model <model id> --reasoning-effort xhigh --temperature 1.0 --top-p 0.95 --top-k 20
```

Read [Share the rig](../../AGENTS.md#share-the-rig) before you send a request to a model there. Always send the effort and
the sampling that the maker recommends: without the flags, `bench2.py` uses temperature 0 and the effort of the server.

| Option | `bench2.py` | `tool_call_bench.py` |
|---|---|---|
| Server | `LMSTUDIO_URL` in the environment | `--base-url` |
| Model | `--model` | `--model` (required) |
| Part of the test | `--examples N`, `--only 4,13` (question numbers) | `--suite jdhodges` or `veerman`, `--only <case ids>` |
| Effort | `--reasoning-effort none, low, medium, high, xhigh` | the same |
| Sampling | `--temperature`, `--top-p`, `--top-k`, `--min-p`, `--presence-penalty`, `--repetition-penalty` | the same |
| Token limit of an answer | `--max-tokens` (default 32768) | `TOOLBENCH_MAX_TOKENS` in the environment (default 4096) |
| Go on after an interruption | `--resume` | always |
| Time limit of a request | `BENCH_TIMEOUT` in the environment, in seconds (default 1800) | 600 s |
| Folder of the results | `--out-dir` | `--out-dir` |
| Text of the answers while they come, and their check | `LIVE_TEXT=<file>` in the environment; `with_server.py --live-text` sets it ([use and limits](../bench/README.md#the-live-text-of-the-answers)) | no |
| Other | `--lcb-version`, `--lcb-difficulty`, `--lcb-list`, `--no-sandbox` | `--force` (run finished cases again), `--no-cooldown`, `--run-prefix` |

**Output.** Each run writes `<test>_<model>_<time>.jsonl`, one line per question with the full answer, and
`<test>_<model>_<time>_summary.json`, both in the folder of `--out-dir`. Give the absolute path of
`bench/<campaign>/results/` and commit both files ([policy](../../AGENTS.md#benchmark-outputs-policy)). Without the option they go
to `benchmarks/runs/` here, where git ignores new files. `tool_call_bench.py` skips the cases that the same model, by its API name,
finished in that folder, also at another effort: give each arm its own `--out-dir` or `--run-prefix`, or use `--force`.

**The check of an answer.** Each record of `bench2.py` has `grade_detail`, with or without `LIVE_TEXT`. `of` is the number of tests
of the question that the grader is set to run, and `done` is how many ran: the grader stops at the first failure. Both are null when the grade does not
come from tests with a number, as in every test other than LiveCodeBench. `reason` says why the answer is wrong ([format](../scripts/rig-live/README.md#format-of-the-data)).
`grade_detail` is null for a request that failed, and for an answer with no text at the token limit.

`bench2.py` reads the state of the system after a question at the same time as it grades the answer, so `gpu_temp_after_c` and `swap_after_mb` can include
the load of the graded program. Older records do not include that load.

**Resume.** `bench2.py --resume` goes on with the newest run of the same test and model in `--out-dir`. It asks again only the
questions with no answer, the ones that failed because the server ended included; a timeout is an answer. It ends with exit 64
when that run has other settings or questions. The replaced lines stay in `<name>.jsonl.retried`, and `resumed_at` in the
records shows each new start.

**Terminal-Bench.** `scripts/harbor_to_summary.py <job folder> --model-label <name> --lm-studio-id <id>` turns a Harbor job
into the same two files. The options of Harbor are in [scripts/HARBOR_CLI.md](scripts/HARBOR_CLI.md).

## Paths in the older notes

The notes in `results/` are a record and do not change, so some of their paths are old:

| Path in the notes | Today |
|---|---|
| `results/runs/` as the output of `bench2.py` and `tool_call_bench.py` | `benchmarks/runs/`. `results/runs/` has the runs of the MacBook Air |
| `docs/benchmark-plans/2026-05-20-gemma-4-phase-2.md` | [bench/gemma-4-phase2/plan.md](../../bench/gemma-4-phase2/plan.md) |
| `docs/benchmark-plans/2026-05-22-livecodebench-phase-1.md` | [bench/lcb-phase1/plan.md](../../bench/lcb-phase1/plan.md) |
| `docs/benchmark-plans/2026-05-24-terminal-bench-phase-a-plus-b.md` | [bench/terminal-bench/plan.md](../../bench/terminal-bench/plan.md) |
| `docs/benchmark-plans/2026-05-29-deepseek-v4-flash-*.md`, `2026-05-30-deepseek-v4-flash-*.md` | [bench/deepseek-v4-flash/](../../bench/deepseek-v4-flash) |
| `docs/benchmark-plans/2026-07-03-minimax-m2.5-feasibility.md` | [bench/minimax-m2.5/plan.md](../../bench/minimax-m2.5/plan.md) |
| `docs/benchmark-plans/2026-07-04-agents-a1-xl.md` | [bench/agents-a1-xl/plan.md](../../bench/agents-a1-xl/plan.md) |
| `docs/benchmark-plans/2026-07-05-phase-5-new-arrivals.md` | [bench/phase-5-new-arrivals/plan.md](../../bench/phase-5-new-arrivals/plan.md) |
| `docs/deepseek-v4-flash-<topic>.md` | [docs/models/deepseek-v4-flash/](../../docs/models/deepseek-v4-flash) |
| `patches/` | [fixes/mlx-lm/](../../fixes/mlx-lm) |
| `TESTING_PLAN.md`, `local-llm-reference.md` | [docs/testing-plan.md](../../docs/testing-plan.md), [docs/local-llm-reference.md](../../docs/local-llm-reference.md) |

## Directory Map

```
local-llm-bench-m4/
├── README.md                        ← you are here
├── LICENSE
├── .env.example                     ← template for LMSTUDIO_URL / optional API keys
│
├── scripts/                         ← benchmark harnesses and runners
│   ├── bench2.py                    ← CURRENT knowledge-bench harness (LM Studio)
│   ├── lcb_regrade.py               ← Grades stored LiveCodeBench and HumanEval answers again with the present grader; no model runs
│   ├── mlx_bench.py                 ← MLX knowledge-bench harness (mlx_vlm Python API)
│   ├── tool_call_bench.py           ← Tool-calling harness (LM Studio OR mlx_vlm.server via --base-url)
│   ├── tool_call_report.py          ← Aggregates tool-calling JSONL → tool_calling_results.md
│   ├── run_tool_call_overnight.sh   ← Overnight 10-model tool-calling runner
│   ├── run_mlx_full.sh              ← MLX knowledge-bench sweep (4 benches × 100q)
│   ├── lms.py                       ← LM Studio model loader / checker
│   ├── speed_probe.py               ← Fast 10q speed tests
│   ├── update_master_data.py        ← Aggregates runs/ → extracted/
│   ├── extract_final.py             ← Parses LM Studio server logs
│   ├── context_speed_bench.py       ← Context size × speed benchmark
│   ├── long_context_test.py         ← Needle-in-haystack long-context probe
│   ├── mlx_probe.py / probe.py      ← Quick probes for new models
│   ├── probe_compare.py             ← Quick comparison of two endpoints on cached questions
│   ├── engine_benchmark.py          ← The same few questions on different engines
│   ├── run_speed_probe.sh           ← speed_probe.py on a list of models
│   ├── harbor_to_summary.py         ← Terminal-Bench job of Harbor → summary and JSONL (options: HARBOR_CLI.md)
│   ├── m4max_charts.py              ← Charts from the summaries in benchmarks/runs/
│   ├── build_combined_timing.py     ← One timing file from old and new runs (MacBook Air data)
│   ├── reddit_search.py             ← Reddit search for the April 2026 research
│   ├── turboquant_test.py           ← KV-cache quantization (TurboQuant)
│   └── bench.py                     ← DEPRECATED (see results/AUDIT_REPORT.md)
│
├── benchmarks/runs/                 ← default output of bench2.py and tool_call_bench.py; git ignores new files
│
├── results/                         ← record of the runs until July 2026; do not change it
│   ├── FINAL_100Q_RESULTS.md        ← knowledge-bench canonical results (3 LM Studio models × 5 benches)
│   ├── tool_calling_results.md      ← tool-calling canonical results (11 runs)
│   ├── AUDIT_REPORT.md              ← bug history (all fixed now)
│   ├── METHODOLOGY.md               ← how to run benchmarks correctly
│   ├── engine_comparison.md         ← LM Studio vs MLX head-to-head
│   ├── benchmark_analysis.ipynb     ← analysis notebook (pandas / matplotlib)
│   ├── benchmark_analysis_executed.ipynb
│   ├── pyproject.toml / uv.lock     ← notebook deps (reproduce with `cd results && uv sync`)
│   ├── charts/                      ← 16 PNG visualizations produced by the notebook
│   ├── runs/                        ← per-question JSONL logs of the MacBook Air runs
│   ├── extracted/                   ← aggregated summaries (JSON / CSV)
│   ├── probes/                      ← small / ad-hoc probe results
│   ├── speed_probe/                 ← early 10q speed tests
│   ├── tool_calling/                ← tool-calling test YAMLs (jdhodges + Veerman)
│   └── third_party_comparisons/     ← cross-Mac data (M1 Max / M2 Pro / M3 Max) from local-llm-bench
│
├── notes/                           ← research notes (what informed the model shortlist)
│   ├── models/                      ← candidate model lists
│   ├── raw/                         ← web / Reddit research
│   └── twitter/                     ← X threads (0xSero, Karpathy)
│
├── docs/                            ← historical narrative documents
│   ├── FINAL_SYNTHESIS.md           ← pre-benchmark research synthesis (ARCHIVED)
│   ├── ACTION_PLAN.md               ← original plan (ARCHIVED, executed)
│   ├── WORKLOG_NIGHT.md             ← detailed inference-engine investigation timeline
│   └── NIGHT_FINDINGS.md            ← executive summary of night investigation
│
└── remote-setup/                    ← package of April 2026, with older copies of bench2.py and lms.py, for running the same harness on a Windows PC
    ├── README.md
    ├── requirements.txt
    └── scripts/
```

---

## Quick Start with LM Studio

### Requirements

- macOS with Apple Silicon
- Python 3.11+
- [LM Studio](https://lmstudio.ai/) for the GGUF/llama.cpp path, **or** `mlx-vlm` / `mlx-lm` for the MLX path
- `uv` or `pip` for installing Python dependencies

```bash
# 1. Copy env template and fill in LMSTUDIO_URL if you want to hit a remote box
cp .env.example .env

# 2. (Optional) reproduce the analysis notebook environment
cd results && uv sync && cd ..
```

### Run a benchmark

```bash
# Pre-flight check (verifies model loaded, warmup, memory)
python3 scripts/lms.py check

# Run 100 questions on MATH against the currently loaded model
python3 scripts/bench2.py math --examples 100

# Run against a remote LM Studio instance (any reachable IP on your LAN)
LMSTUDIO_URL=http://<your-host>:1234/v1 python3 scripts/bench2.py math --examples 100

# Rerun only specific question numbers (e.g. ones that failed)
python3 scripts/bench2.py math --examples 100 --only 4,13,15,26

# LiveCodeBench (v5/v6 — contamination-resistant rolling-window coding bench)
python3 scripts/bench2.py livecodebench --examples 50 --lcb-version release_v6

# MLX path (direct mlx_vlm, no server)
python3 scripts/mlx_bench.py math --examples 100 \
  --model deadbydawn101/gemma-4-21b-REAP-Tool-Calling-mlx-4bit
```

**Supported benchmarks:** `mmlu`, `math`, `humaneval`, `gpqa`, `drop`, `livecodebench`.
LiveCodeBench loads JSONL shards directly from `livecodebench/code_generation_lite` on
HuggingFace Hub (no `datasets` loading script). Versions `release_v1`..`release_v6`
correspond to cumulative monthly snapshots — v6 covers problems through ~April 2025.
Both `functional` (LeetCode-style) and `stdin` (AtCoder/Codeforces-style) test types
are executed with a 12s per-test timeout; pass@1 = all tests pass.
`--lcb-list lcb-hard-100` runs the standard benchmark of this repository
([when, how and what it covers](../../docs/standard-benchmarks.md)). A list is a file
`benchmarks/lcb-<name>.json`, with the ids, their subjects and the problems that were replaced.

**The LiveCodeBench grader compares the exact text, with two exceptions.** `LCB_RULES` has a
rule for each of eight problems whose statement accepts more than one right output.
`LCB_INVALID_TESTS` lists the tests that contradict their statement, and the grader skips them.
The rules and 33 of these tests are from 2026-12-29. **A score from before that day is not
comparable with a new one when the sample has `abc315_e`, `abc324_f`, `abc396_e`, `arc181_c`,
`arc185_c`, `arc190_a`, `arc191_c`, `arc192_b`, `abc392_f`, `3025`, `3344`, `3364`, `3376`,
`3402`, `3482` or `3531`.** The sample of `--examples 50` has only `3025`. `abc355_e` is interactive and
cannot be graded, so it is not in `lcb-hard-100`: leave it out of a score of another sample. To grade stored answers again:
`python scripts/lcb_regrade.py --out <new folder> <answers>.jsonl`. The rule of `arc188_c` and the 17 skipped
tests of `abc378_g` are from 2026-12-30, and both problems are in `lcb-hard-extra-25` only.

**Isolation of the graded code.** `humaneval` and `livecodebench` run code that the model
wrote. `bench2.py` runs each program with `sandbox-exec` (macOS). The profile denies by
default. The program has no network, starts no other program and reaches no service of the
system. It reads only the system libraries, the interpreter, its own file and a new working
directory, the only place it can write. It gets a minimal environment. On a machine without
`sandbox-exec` the grader stops. Pass `--no-sandbox` to run without it. Known limit:
`sandbox-exec` has no rule that blocks the sysctl `KERN_PROCARGS2`, so the program can read
the arguments and the start environment of the processes of the same user. Do not start the
grader, or a server on the same machine, with a secret in an argument or in the environment.
The LiveCodeBench loader downloads one pinned commit of the dataset (`LCB_REVISION`).

### View results

```bash
# Latest aggregate scores
cat results/extracted/master_summary.json

# Detailed per-question JSONL from a specific run
ls benchmarks/runs/

# Open the analysis notebook
jupyter notebook results/benchmark_analysis_executed.ipynb
```

---

## Key Findings

Measured on the MacBook Air M4 with 32 GB, in April 2026.

### Knowledge benchmarks (100q each, MacBook Air M4 32GB, LM Studio GGUF)

| Benchmark | Qwen3-Coder 30B-A3B | Gemma 4 26B-A4B | huihui-ref 35B-A3B |
|-----------|--------------------:|----------------:|-------------------:|
| MMLU | 67% | **84%** | 78% |
| HumanEval | 94% | **99%** | 91% |
| MATH | 78% | **82%** | 73% |
| DROP | 80% | **89%** | **89%** |
| GPQA | 42% | **64%** | 54% |
| **Time (total)** | **2.3h** | 24h | 15.5h |

- **Gemma 4 26B A4B** wins on quality across all 5 benchmarks (83.6% avg, 24h runtime)
- **Qwen3-Coder 30B** wins on speed — 10× faster — still 72.2% avg
- **huihui-ref 35B** middle ground, no single strength
- Full write-up with time/quality tradeoffs: `results/FINAL_100Q_RESULTS.md`

**Additional MLX engine run (2026-04-13):** `deadbydawn101/gemma-4-21b-REAP-Tool-Calling-mlx-4bit` via `mlx_vlm` — 77.3% avg across 4 benches (no GPQA). Same 0xSero REAP weights but MLX-quantized; the REAP pruning costs ~11pp vs base Gemma 4 26B on knowledge. Daily driver because of speed + tool-calling quality, not knowledge accuracy.

### Tool-calling benchmark (jdhodges 40 + Veerman 12, 11 runs 2026-04-14)

| # | Model | Engine | Size | **Combined** | jd mean lat | **wall-clock t/s** |
|---|-------|--------|------|--------------|-------------|--------------------|
| **1** | **Gemma 4 21B REAP** (0xSero/barozp) | LM Studio GGUF Q4 | 12.9 GB | **96.2%** | **2.98s** | 22.8 |
| 2= | Gemma 4 26B A4B | LM Studio GGUF Q4 | 16.8 GB | 92.3% | 5.60s | 23.8 |
| 2= | Gemma 4 21B REAP (0xSero/deadbydawn101) | **mlx_vlm.server MLX 4-bit** | 12.0 GB | 92.3% | 5.59s | 9.5 wall / **35.3 decode** |
| 4 | **Qwen3.5-4B** | LM Studio GGUF Q4 | **2.7 GB** | **90.4%** | 10.35s | 20.0 |
| 10 | DeepHermes-ToolCalling-Atropos | LM Studio GGUF Q4 | 4.6 GB | 73.1% | 2.99s | 16.6 |
| 11 | **Qwen3-Coder 30B A3B** | LM Studio GGUF Q4 | 17.3 GB | **0%** (broken) | — | — |

- **Gemma 4 21B REAP dominates tool calling** — perfect 40/40 jdhodges, best accuracy AND fastest wall-clock.
- **Knowledge-bench ranking has zero correlation with tool-calling ranking.** Gemma REAP was worst on knowledge (77.3%), best on tool calling (96.2%). Qwen3-Coder was a solid generalist on knowledge, completely broken on tool calling (jinja template bug in LM Studio).
- **Engine rule-of-thumb confirmed:** llama.cpp for short outputs (tool calls, prefill-dominated); MLX for long generations (chat, decode-dominated). Same Gemma REAP weights: llama.cpp 1.9× faster end-to-end on tool calls, MLX 1.67× faster end-to-end on knowledge.

Full write-up: `results/tool_calling_results.md`

---

## Project History

1. **April 7-8, 2026** — Research phase. Web/Reddit/Twitter research (`notes/raw/`), candidate models identified (`notes/models/`), initial action plan (`docs/ACTION_PLAN.md`).
2. **April 8-9, 2026** — Initial benchmark runs using `bench.py`. Several bugs discovered (`results/AUDIT_REPORT.md`).
3. **April 10-11, 2026** — Rewrote as `bench2.py` with full logging. MATH bugs fixed.
4. **April 11-12, 2026** — Full 100q reruns for all 3 models with corrected harness. Canonical results in `results/FINAL_100Q_RESULTS.md`.
5. **April 12-13, 2026** — Inference engine investigation (LM Studio vs `mlx_vlm` vs `mlx_vlm.server` vs `mlx-openai-server`), REAP model testing, KV quantization (TurboQuant), long-context performance, kernel-panic thermal investigation. See `docs/NIGHT_FINDINGS.md` + `docs/WORKLOG_NIGHT.md`. MLX Gemma REAP 100q knowledge bench (4 benches, ~9h) completed.
6. **April 14, 2026** — Tool-calling benchmark suite: built `tool_call_bench.py` harness (reuses `bench2.py` logging conventions, adds thermal gate + auto-skip), reconstructed jdhodges 40-case suite from blog + harness code, integrated Mike Veerman's 12-prompt suite. 10 LM Studio models run overnight (3h13m), plus engine A/B run (`mlx_vlm.server`) for Gemma REAP. Canonical results in `results/tool_calling_results.md`.

---

## Environment Variables

- `LMSTUDIO_URL` — override LM Studio API URL. Default: `http://127.0.0.1:1234/v1`. Use this to run benchmarks against a remote LM Studio instance (e.g. Windows PC with RTX 3080 Ti).

---

## Related Work

- **0xSero's REAP models** — `notes/twitter/0xSero_tweets.json`. 0xSero publishes pruned versions of frontier models (Gemma 4, Qwen 3.5, GLM 5, etc.) at reduced VRAM. Tested extensively here; `gemma-4-21b-REAP` is the daily driver.
- **Karpathy's autoresearch** — `notes/twitter/karpathy_autoresearch.json`. Autonomous agent loop that iterates on training code to find hyperparameter improvements.
- **[LiveBench](https://github.com/LiveBench/LiveBench)** — upstream LiveBench benchmark suite. Not used here (public data only goes to Nov 2024); referenced for methodology.
- **[OpenAI simple-evals](https://github.com/openai/simple-evals)** — OpenAI's reference eval harness (deprecated July 2025). Studied for methodology but not used for the actual runs.
- **[famstack-dev/local-llm-bench](https://github.com/famstack-dev/local-llm-bench)** — cross-Mac performance data (M1 Max / M2 Pro / M3 Max). A subset of the data this repo relied on lives under `results/third_party_comparisons/`.

## License

MIT — see [`LICENSE`](./LICENSE).
