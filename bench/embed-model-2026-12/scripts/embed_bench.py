"""Measure embedding servers beside the daily driver. It starts and stops only its own embedding server.

usage: embed_bench.py <command> <arm>... [--data DIR] [--weights DIR] [--results DIR] [--logs DIR]
commands: check, quality, speed (latency, batch speed and memory), loaded (wired memory of the load), driver (the effect
on the driver of port 8585)
An arm is <model>@<engine>, for example gemma2@llama. The tables below hold the models and the engines.
Python 3.9 or later, with numpy. Each record goes to results/<command>.jsonl.
"""
import argparse
import http.client
import json
import os
import random
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np

HOME = Path.home()
OPT = HOME / ".local/opt/qwen38"
LMS = HOME / ".lmstudio/bin/lms"
WEB = "Given a web search query, retrieve relevant passages that answer the query"
CODE = "Given a question about coding, retrieve code that answers the question"
# query and code: the prefix of a question. doc: the prefix of a document. From the model cards.
MODELS = {
    "gemma2": dict(gguf="embeddinggemma-2-Q8_0.gguf", mlx="embeddinggemma-2-bf16", pooling="mean", dims=768, ctx=8192,
                   query="task: search result | query: ", code="task: code retrieval | query: ",
                   doc="title: none | text: "),
    "harrier": dict(gguf="harrier-oss-v1-0.6b.Q8_0.gguf", mlx="harrier-oss-v1-0.6b", pooling="last", dims=1024, ctx=8192,
                    query=f"Instruct: {WEB}\nQuery: ", code=f"Instruct: {CODE}\nQuery: ", doc=""),
    "qwen3": dict(gguf="Qwen3-Embedding-0.6B-Q8_0.gguf", mlx="Qwen3-Embedding-0.6B-bf16", pooling="last", dims=1024,
                  ctx=8192, query=f"Instruct: {WEB}\nQuery:", code=f"Instruct: {CODE}\nQuery:", doc=""),
    "granite": dict(gguf="granite-embedding-311M-multilingual-r2-Q8_0.gguf", mlx="granite-embedding-311m-multilingual-r2",
                    pooling="cls", dims=768, ctx=8192, query="", code="", doc=""),
    "nomic": dict(gguf="nomic-embed-text-v1.5.Q4_K_M.gguf", mlx=None, pooling="mean", dims=768, ctx=2048,
                  query="search_query: ", code="search_query: ", doc="search_document: "),
}
SETS = {"pt": ["Quati", "NanoMSMARCO-pt", "NanoNQ-pt", "NanoSciFact-pt"],
        "en": ["NanoMSMARCO-en", "NanoNQ-en", "NanoSciFact-en"], "code": ["CosQA"]}
PORT = 8589
DRIVER = ("127.0.0.1", 8585)


def lines(path):
    return [json.loads(line) for line in open(path, encoding="utf-8")]


def post(conn, path, body):
    conn.request("POST", path, json.dumps(body), {"Content-Type": "application/json"})
    response = conn.getresponse()
    return response.status, response.read()


def footprint_mb(pids):
    """The physical footprint of the processes, in MB, and its peak."""
    now = peak = 0.0
    for pid in pids:
        out = subprocess.run(["footprint", str(pid)], capture_output=True, text=True).stdout
        for key in ("phys_footprint", "phys_footprint_peak"):
            m = re.search(rf"\b{key}: ([\d.]+) (KB|MB|GB)", out)
            value = float(m[1]) * {"KB": 0.001, "MB": 1, "GB": 1000}[m[2]] if m else 0.0
            now, peak = (now + value, peak) if key == "phys_footprint" else (now, peak + value)
    return round(now), round(peak)


def neural_mb(pids):
    """The memory of the Neural Engine, in MB: owned now, wired now, and the peak. phys_footprint leaves it out."""
    owned = wired = peak = 0.0
    unit = {"B": 0, "KB": 0.001, "MB": 1, "GB": 1000}
    for pid in pids:
        out = subprocess.run(["footprint", "-w", str(pid)], capture_output=True, text=True).stdout
        for line in out.splitlines():
            if "(neural)" in line:
                dirty, _, clean, _, wire = [float(n) * unit[u] for n, u in re.findall(r"([\d.]+) (B|KB|MB|GB)\b", line)[:5]]
                owned, wired = owned + dirty + clean, wired + wire
        m = re.search(r"neural_peak: ([\d.]+) (KB|MB|GB)", out)
        peak += float(m[1]) * unit[m[2]] if m else 0
    return round(owned), round(wired), round(peak)


def system_memory():
    out = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
    wired = int(re.search(r"wired down:\s+(\d+)", out)[1]) * 16384 / 1e9
    swap = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True).stdout
    return {"wired_gb": round(wired, 2), "swap_mb": float(re.search(r"used = ([\d.]+)M", swap)[1])}


class Server:
    """One embedding server: started by start(), stopped by stop()."""

    def __init__(self, arm, args):
        self.arm, self.args = arm, args
        self.name, self.engine = arm.split("@")
        self.model = MODELS[self.name]
        self.port = 1234 if self.engine.startswith("lmstudio") else PORT
        self.id = self.name if self.engine != "omlx" else self.model["mlx"]
        self.process = None
        self.load_s = None

    def command(self):
        m, weights = self.model, Path(self.args.weights)
        address = ["--host", "127.0.0.1", "--port", str(PORT)]
        if self.engine.startswith("llama"):
            ctx = str(m["ctx"])
            slots = {"llama": "4", "llama-p1": "1", "llama-p8": "8"}[self.engine]
            return [str(OPT / "llama-b11609/llama-server"), "--embedding", *address, "--model", str(weights / m["gguf"]),
                    "--alias", self.id, "--pooling", m["pooling"], "-c", ctx, "-b", ctx, "-ub", ctx,
                    "--parallel", slots, "--kv-unified", "--cache-ram", "0", "--offline", "--no-ui"]
        if self.engine.startswith("mlxserve2612"):  # -embed: no image tower, no draft, kernels compiled before the first request
            flags = ["--no-vision", "--no-pld", "--warmup-full", "--embedding-max-length", str(m["ctx"])]
            return [str(weights / "engines/mlx-serve-v26.12.6/mlx-serve"), "--model", str(weights / "mlx" / m["mlx"]), "--serve",
                    *address, *(flags if self.engine.endswith("-embed") else [])]
        if self.engine.startswith("mlxserve"):
            return [str(OPT / "mlx-serve-v26.10.3/mlx-serve"), "--model", str(weights / "mlx" / m["mlx"]), "--serve", *address]
        if self.engine == "omlx":
            return [str(OPT / "omlx-v0.8.9/bin/omlx"), "serve", "--model-dir", str(weights / "mlx"), *address, "--no-cache",
                    "--headless", "--base-path", str(Path(self.args.logs) / "omlx-state")]
        if self.engine == "ane":
            return [sys.executable, "-B", str(Path(__file__).with_name("ane_server.py")), str(weights / "coreml")]
        raise SystemExit(f"unknown engine: {self.engine}")

    def start(self):
        begin = time.time()
        if self.engine.startswith("lmstudio"):
            slots = self.engine.partition("-p")[2]  # lmstudio-p4 loads with 4 parallel requests; lmstudio keeps the default
            subprocess.run([str(LMS), "load", self.lms_key(), "-y", "--identifier", self.id, "-c", str(self.model["ctx"]),
                            "--gpu", "max", *(["--parallel", slots] if slots else [])], check=True)
        else:
            busy = subprocess.run(["lsof", "-nP", f"-iTCP:{PORT}", "-sTCP:LISTEN"], capture_output=True).stdout
            if busy:
                raise SystemExit(f"port {PORT} is in use")
            log = open(Path(self.args.logs) / f"{self.arm}.log", "ab")
            env = dict(os.environ)
            if self.engine.startswith("mlxserve-c"):  # mlxserve-c512: at most 512 MB of free buffers kept by MLX
                env["MLX_SERVE_CACHE_LIMIT"] = str(int(self.engine.partition("-c")[2]) * 2 ** 20)
            self.process = subprocess.Popen(self.command(), stdout=log, stderr=log, env=env)
        for _ in range(600):
            if self.process and self.process.poll() is not None:
                raise SystemExit(f"{self.arm}: the server ended with {self.process.returncode}; read the log")
            try:
                if self.embed(["warm up"])[0].size:
                    self.load_s = round(time.time() - begin, 1)
                    return self
            except (OSError, http.client.HTTPException, ValueError):
                pass
            time.sleep(0.2)
        self.stop()
        raise SystemExit(f"{self.arm}: no answer after 120 s")

    def lms_key(self):
        out = subprocess.run([str(LMS), "ls", "--json"], capture_output=True, text=True, check=True).stdout
        for m in json.loads(out):
            if Path(m.get("path", "")).name == self.model["gguf"]:
                return m["modelKey"]
        raise SystemExit(f"{self.model['gguf']} is not in LM Studio")

    def stop(self):
        if self.engine.startswith("lmstudio"):
            subprocess.run([str(LMS), "unload", self.id], check=False)
        elif self.process:
            self.process.terminate()
            try:
                self.process.wait(20)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            self.process = None

    def pids(self):
        if self.process:
            children = subprocess.run(["pgrep", "-P", str(self.process.pid)], capture_output=True, text=True).stdout.split()
            return [self.process.pid, *(children if self.engine == "ane" else [])]
        out = subprocess.run(["pgrep", "-f", r"LM Studio|/\.lmstudio/"], capture_output=True, text=True).stdout
        return out.split()

    def connect(self):
        return http.client.HTTPConnection("127.0.0.1", self.port, timeout=300)

    def embed(self, texts, conn=None):
        """The vectors of the texts (float32, one row per text) and the prompt tokens that the server reports."""
        own = conn is None
        conn = conn or self.connect()
        status, raw = post(conn, "/v1/embeddings", {"model": self.id, "input": texts, "encoding_format": "float"})
        if own:
            conn.close()
        if status != 200:
            raise ValueError(f"{status}: {raw[:200]!r}")
        body = json.loads(raw)
        rows = sorted(body["data"], key=lambda r: r["index"])
        if len(rows) != len(texts):
            raise ValueError(f"{len(rows)} vectors for {len(texts)} texts")
        vectors = np.array([r["embedding"] for r in rows], dtype=np.float32)
        return vectors, (body.get("usage") or {}).get("prompt_tokens") or 0


def unit(vectors):
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def embed_all(server, texts, stats, batch=32):
    """Embed many texts, longest first. A text that is too long for the server is cut by a tenth until it fits."""
    order = sorted(range(len(texts)), key=lambda i: -len(texts[i]))
    out, conn = [None] * len(texts), server.connect()

    def run(ids, items):
        try:
            vectors, tokens = server.embed(items, conn)
        except ValueError:
            if len(ids) > 1:
                for i, item in zip(ids, items):
                    run([i], [item])
                return
            if len(items[0]) < 200:
                raise
            stats["cut"].add(ids[0])
            run(ids, [items[0][: int(len(items[0]) * 0.9)]])
            return
        stats["tokens"] += tokens
        for i, vector in zip(ids, vectors):
            out[i] = vector
    for k in range(0, len(order), batch):
        ids = order[k:k + batch]
        run(ids, [texts[i] for i in ids])
    conn.close()
    return np.stack(out)


def ndcg10(ranked, judged):
    gain = sum(judged.get(d, 0.0) / np.log2(i + 2) for i, d in enumerate(ranked[:10]))
    ideal = sum(s / np.log2(i + 2) for i, s in enumerate(sorted(judged.values(), reverse=True)[:10]))
    return float(gain / ideal) if ideal else None


def save(args, command, record):
    with open(Path(args.results) / f"{command}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    print(json.dumps({k: v for k, v in record.items() if k != "per_query"}), flush=True)


def speed_texts(args):
    """200 questions of at most 150 characters, and 640 passages of at most 1,000 characters (about 250 tokens)."""
    questions = [q["text"] for s in ("Quati", "NanoMSMARCO-pt", "NanoNQ-en", "NanoMSMARCO-en", "CosQA")
                 for q in lines(Path(args.data) / s / "queries.jsonl")]
    questions = [q for q in questions if len(q) <= 150]
    random.Random(0).shuffle(questions)
    passages = [d["text"][:1000] for d in lines(Path(args.data) / "Quati/corpus.jsonl") if len(d["text"]) >= 900]
    random.Random(0).shuffle(passages)
    return questions[:200], passages[:640]


def check(server, args):
    start, m = time.time(), server.model
    texts = ["São Paulo é a maior cidade do Brasil.", "def add(a, b): return a + b", "The driver runs on port 8585. " * 60]
    together, tokens = server.embed(texts)
    alone = np.concatenate([server.embed([t])[0] for t in texts])
    cosine = (unit(together) * unit(alone)).sum(axis=1)
    words = 1900 if m["ctx"] == 2048 else 7900
    size = words
    while True:  # one word is about one token
        try:
            long_tokens = server.embed(["the " * size])[1]
            break
        except ValueError:
            size -= 100
            if size < 1000:
                raise
    record = dict(arm=server.arm, dims=together.shape[1], norm=[round(float(n), 4) for n in np.linalg.norm(together, axis=1)],
                  batch_cosine=[round(float(c), 5) for c in cosine], long_words=size, long_tokens=long_tokens,
                  load_s=server.load_s, prompt_tokens=tokens, completion_tokens=0, wall_start=start, wall_end=time.time())
    record["ok"] = bool(together.shape[1] == m["dims"] and np.isfinite(together).all() and cosine.min() >= 0.999
                        and size >= words - 200)
    save(args, "check", record)


def quality(server, args):
    for group, names in SETS.items():
        for name in names:
            start, stats = time.time(), {"tokens": 0, "cut": set()}
            corpus, queries = lines(Path(args.data) / name / "corpus.jsonl"), lines(Path(args.data) / name / "queries.jsonl")
            judged = {}
            for r in lines(Path(args.data) / name / "qrels.jsonl"):
                judged.setdefault(r["q"], {})[r["d"]] = r["s"]
            m = server.model
            docs = unit(embed_all(server, [m["doc"] + d["text"] for d in corpus], stats))
            prefix = m["code"] if group == "code" else m["query"]
            asked = unit(embed_all(server, [prefix + q["text"] for q in queries], stats))
            np.save(Path(args.logs) / f"{server.arm}-{name}-queries.npy", asked)
            ids, scores = [d["id"] for d in corpus], asked @ docs.T
            top = np.argsort(-scores, axis=1)[:, :10]
            per_query = {q["id"]: ndcg10([ids[j] for j in row], judged.get(q["id"], {})) for q, row in zip(queries, top)}
            per_query = {q: round(v, 5) for q, v in per_query.items() if v is not None}
            save(args, "quality", dict(arm=server.arm, group=group, set=name, ndcg10=round(float(np.mean(list(per_query.values()))), 4),
                                       queries=len(per_query), documents=len(ids), cut=len(stats["cut"]),
                                       prompt_tokens=stats["tokens"], completion_tokens=0, wall_start=start,
                                       wall_end=time.time(), per_query=per_query))


def latencies(server, questions, seconds=None, rate=None, stop=None):
    """The time of each question in ms, one at a time. With a rate, questions start on a fixed clock until stop is set."""
    conn, out, begin = server.connect(), [], time.perf_counter()
    for i in range(10 ** 6 if rate else len(questions)):
        if stop is not None and stop.is_set():
            break
        if rate:
            time.sleep(max(0.0, begin + i / rate - time.perf_counter()))
        t = time.perf_counter()
        server.embed([server.model["query"] + questions[i % len(questions)]], conn)
        out.append((time.perf_counter() - t) * 1000)
    conn.close()
    return out


def batches(server, passages, seconds=None, stop=None, size=32):
    """Send batches of passages without a pause. Return the texts, the reported tokens and the seconds."""
    conn, done, tokens, begin = server.connect(), 0, 0, time.perf_counter()
    while (seconds is None or time.perf_counter() - begin < seconds) and not (stop is not None and stop.is_set()):
        k = done % len(passages)
        tokens += server.embed([server.model["doc"] + p for p in passages[k:k + size]], conn)[1]
        done += size
    conn.close()
    return done, tokens, time.perf_counter() - begin


def speed(server, args):
    questions, passages = speed_texts(args)
    start = time.time()
    after_load = footprint_mb(server.pids())
    latencies(server, questions[:5])
    ms = latencies(server, questions)
    texts, tokens, seconds = batches(server, passages, seconds=20, size=args.batch)
    memory, neural = footprint_mb(server.pids()), {}
    if server.engine == "ane":
        neural = dict(zip(("neural_mb", "neural_wired_mb", "neural_peak_mb"), neural_mb(server.pids())))
        time.sleep(90)  # the card of the package says that the memory is wired for about 60 s after the first calls
        neural.update(zip(("neural_idle_mb", "neural_idle_wired_mb"), neural_mb(server.pids())))
        neural["memory_idle_mb"] = footprint_mb(server.pids())[0]
    save(args, "speed", dict(arm=server.arm, batch=args.batch, load_s=server.load_s, p50_ms=round(float(np.percentile(ms, 50)), 1),
                             p95_ms=round(float(np.percentile(ms, 95)), 1), texts_s=round(texts / seconds, 1),
                             tokens_s=round(tokens / seconds), memory_load_mb=after_load[0], memory_after_mb=memory[0],
                             memory_peak_mb=memory[1], **neural, **system_memory(), prompt_tokens=tokens, completion_tokens=0,
                             wall_start=start, wall_end=time.time()))


def loaded(server, args):
    """The growth of wired memory from before the load to after it. main() starts the server, so stop it first."""
    server.stop()
    time.sleep(3)
    start, before = time.time(), system_memory()["wired_gb"]
    server.start()
    time.sleep(1)
    after = system_memory()["wired_gb"]
    save(args, "loaded", dict(arm=server.arm, wired_before_gb=before, wired_after_gb=after, wired_growth_gb=round(after - before, 2),
                              footprint_mb=footprint_mb(server.pids())[0], prompt_tokens=0, completion_tokens=0,
                              wall_start=start, wall_end=time.time()))


def ask_driver(nonce, filler):
    """One request to the daily driver: a new prompt of about 8K tokens and 512 tokens of answer. Times from Splash."""
    conn = http.client.HTTPConnection(*DRIVER, timeout=600)
    prompt = f"Session {nonce}.\n\n{filler}\n\nWrite a long technical essay, of at least 2,000 words, about the text above."
    conn.request("POST", "/v1/chat/completions", json.dumps({
        "model": "flashnext-concise", "messages": [{"role": "user", "content": prompt}], "max_tokens": 512, "temperature": 0,
        "stream": True, "stream_options": {"include_usage": True}}), {"Content-Type": "application/json"})
    response, last = conn.getresponse(), None
    if response.status != 200:
        raise SystemExit(f"driver: {response.status} {response.read()[:200]!r}")
    for line in response:
        if line.startswith(b"data: {"):
            chunk = json.loads(line[6:])
            last = chunk if chunk.get("usage") else last
    conn.close()
    t = last["metrics"]["request_latency"]
    return dict(first_token_ms=round(t["start_to_first_token_ms"], 1),
                decode_tok_s=round(last["metrics"]["decode"]["tokens"] / t["first_token_to_done_ms"] * 1000, 2),
                cached_tokens=last["usage"].get("prompt_tokens_details", {}).get("cached_tokens"),
                prompt_tokens=last["usage"]["prompt_tokens"], completion_tokens=last["usage"]["completion_tokens"])


def driver_requests():
    """The requests that the driver has received since it started. A step of more than 1 shows a request of someone else."""
    conn = http.client.HTTPConnection(*DRIVER, timeout=30)
    conn.request("GET", "/metrics")
    count = re.search(r"^splash_requests_submitted_total (\d+)", conn.getresponse().read().decode(), re.M)
    conn.close()
    return int(count[1])


def driver(server, args):
    """A: no embedding server. B: loaded and idle. C: 2 questions per second. D: batches without a pause."""
    questions, passages = speed_texts(args)
    filler = "\n".join(d["text"] for d in lines(Path(args.data) / "NanoSciFact-en/corpus.jsonl")[:26])
    ask_driver(f"warm-{time.time_ns()}", filler)
    for rep in range(args.reps):
        for condition in ("ABCD" * 2)[rep % 4:rep % 4 + 4]:
            if condition == "A":
                server.stop()
                time.sleep(2)
            elif server.engine.startswith("lmstudio") or server.process is None:
                server.stop()
                server.start()
            stop, load, thread = threading.Event(), {}, None
            if condition in "CD":
                def work():
                    if condition == "C":
                        load["ms"] = latencies(server, questions, rate=2, stop=stop)
                    else:
                        load["batch"] = batches(server, passages, stop=stop)
                thread = threading.Thread(target=work)
                thread.start()
                time.sleep(1)
            start, requests = time.time(), driver_requests()
            record = ask_driver(time.time_ns(), filler)
            end, others = time.time(), driver_requests() - requests - 1
            if thread:
                stop.set()
                thread.join()
            record.update(arm=server.arm, rep=rep, condition=condition, other_requests=others, wall_start=start,
                          wall_end=end, **system_memory())
            if "ms" in load:
                record["embed_ms"] = [round(x, 1) for x in load["ms"]]
            if "batch" in load:
                record["embed_texts_s"] = round(load["batch"][0] / load["batch"][2], 1)
                record["embed_tokens_s"] = round(load["batch"][1] / load["batch"][2])
            save(args, "driver", record)
    if not server.engine.startswith("lmstudio") and server.process is None:
        server.start()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["check", "quality", "speed", "loaded", "driver"])
    parser.add_argument("arms", nargs="+")
    here = Path(__file__).resolve().parents[1]
    parser.add_argument("--data", default=str(here / "logs/data"))
    parser.add_argument("--weights", default=str(HOME / ".cache/local-llms/embed-model-2026-12"))
    parser.add_argument("--results", default=str(here / "results"))
    parser.add_argument("--logs", default=str(here / "logs"))
    parser.add_argument("--reps", type=int, default=8)
    parser.add_argument("--batch", type=int, default=32, help="texts per request in the speed step")
    args = parser.parse_args()
    for folder in (args.logs, args.results):
        Path(folder).mkdir(parents=True, exist_ok=True)
    before = system_memory()["swap_mb"]
    for arm in args.arms:
        server = Server(arm, args)
        try:
            server.start()
            globals()[args.command](server, args)
        finally:
            server.stop()
        if system_memory()["swap_mb"] - before > 1000:
            raise SystemExit("stop rule: the swap grew more than 1 GB")


if __name__ == "__main__":
    main()
