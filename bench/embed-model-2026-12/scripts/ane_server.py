"""Serve /v1/embeddings of EmbeddingGemma 2 on the Neural Engine, for the test of plan.md. One request at a time.

usage: ane_server.py <folder> [--port 8589] [--load 512]   serve; load the functions of at most that many tokens at the start
       ane_server.py <folder> --selftest [<function>...]    run the self-test of the package and exit
The folder has embeddinggemma-2-ane/ (the package) and ane_worker, built with
swiftc -O -swift-version 5 -framework CoreML -o <folder>/ane_worker ane_worker.swift
Another worker binary makes macOS compile every function for the Neural Engine again. Needs numpy and tokenizers.
"""
import argparse
import json
import struct
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer

DIMS, BOS, EOS = 768, 2, 1
PACKED = {64: "embed_64", 128: "embed_128", 256: "embed_256", 512: "embed_512", 768: "embed_768", 1024: "embed_1024",
          1280: "embed_1280", 1536: "winp1536_b512", 2048: "winp2048_b512"}  # many texts in one call
LONG = {n: f"winl{n}_b512" for n in (3072, 4096, 6144, 8192)}  # one text in one call
SIZES = {**PACKED, **LONG}
BEST = 256  # the size with the most tokens per second, so short texts share a call of this size


class Worker:
    def __init__(self, folder):
        self.process = subprocess.Popen([str(folder / "ane_worker"), str(folder / "embeddinggemma-2-ane"),
                                         str(folder / "text.mlmodelc")], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def run(self, calls):
        """calls: (function, list of token id lists). Return one array of vectors per call, or None for a failed call."""
        def send():
            for name, texts in calls:
                head = struct.pack("<I", len(name)) + name.encode() + struct.pack(f"<{len(texts) + 1}I", len(texts), *map(len, texts))
                self.process.stdin.write(head + b"".join(np.asarray(t, dtype="<u4").tobytes() for t in texts))
            self.process.stdin.flush()
        sender, out = threading.Thread(target=send), []
        sender.start()
        for _, texts in calls:
            status = self.process.stdout.read(4)
            if len(status) < 4:
                raise SystemExit("the worker ended")
            size = 0 if any(status) else len(texts) * DIMS * 4
            out.append(None if any(status) else np.frombuffer(self.process.stdout.read(size), dtype="<f4").reshape(-1, DIMS))
        sender.join()
        return out


def pack(lengths):
    """Put the texts in calls: longest first, each in the fullest call that has room. Return (function, text numbers)."""
    calls = []  # [room, limit of texts, numbers]
    for i in sorted(range(len(lengths)), key=lambda i: -lengths[i]):
        size = next(s for s in SIZES if s >= lengths[i])
        fits = [c for c in calls if c[0] >= lengths[i] and len(c[2]) < c[1]]
        if fits:
            call = min(fits, key=lambda c: c[0])
        else:
            size = max(size, BEST)
            call = [size, 1 if size in LONG else max(8, size // 32), []]
            calls.append(call)
        call[0] -= lengths[i]
        call[2].append(i)
    out = []
    for _, _, numbers in calls:
        used = sum(lengths[i] for i in numbers)
        size = next(s for s in SIZES if s >= used)
        out.append((SIZES[size], numbers))
    return out


def selftest(worker, folder, names):
    data = json.load(open(folder / "embeddinggemma-2-ane/selftest.json"))
    blob, bad = (folder / "embeddinggemma-2-ane/selftest.bin").read_bytes(), 0
    for test in data["tests"]:
        name = test["function"]
        if test["kind"] == "vision" or (names and name not in names):
            continue
        texts = test.get("sequences") or [data["doc_ids"][:test["doc_rows"]]]
        start = time.time()
        got = worker.run([(name, []), (name, texts)])[1]
        want = np.frombuffer(blob, "<f4", len(texts) * DIMS, test["expected"]["offset"]).reshape(-1, DIMS)
        cosine = -1.0 if got is None else float(min((got * want).sum(1) / np.linalg.norm(got, axis=1) / np.linalg.norm(want, axis=1)))
        ok = cosine >= 0.999
        bad += not ok
        print(json.dumps(dict(function=name, texts=len(texts), min_cosine=round(cosine, 6), ok=ok, wall_start=start,
                              wall_end=time.time())), flush=True)
    return bad


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--port", type=int, default=8589)
    parser.add_argument("--load", type=int, default=512)
    parser.add_argument("--selftest", nargs="*")
    args = parser.parse_args()
    worker = Worker(args.folder)
    if args.selftest is not None:
        sys.exit(selftest(worker, args.folder, args.selftest) > 0)
    tokenizer = Tokenizer.from_file(str(args.folder / "embeddinggemma-2-ane/tokenizer.json"))
    worker.run([(name, []) for size, name in SIZES.items() if size <= args.load])

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):
            pass

        def answer(self, status, body):
            raw = json.dumps(body, separators=(",", ":")).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            texts = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["input"]
            texts = [texts] if isinstance(texts, str) else texts
            ids = [[BOS, *e.ids, EOS] for e in tokenizer.encode_batch(texts, add_special_tokens=False)]
            lengths = [len(i) for i in ids]
            if self.path != "/v1/embeddings" or not ids or max(lengths) > max(SIZES):
                return self.answer(400, {"error": f"{max(lengths, default=0)} tokens; the limit is {max(SIZES)}"})
            calls, rows = pack(lengths), [None] * len(ids)
            for (_, numbers), vectors in zip(calls, worker.run([(name, [ids[i] for i in numbers]) for name, numbers in calls])):
                if vectors is None:
                    return self.answer(500, {"error": "the worker failed; read its log"})
                for i, vector in zip(numbers, vectors.astype(float).round(8).tolist()):
                    rows[i] = {"object": "embedding", "index": i, "embedding": vector}
            self.answer(200, {"object": "list", "data": rows, "usage": {"prompt_tokens": sum(lengths), "total_tokens": sum(lengths)}})

    HTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
