#!/usr/bin/env python3
"""Compare the speed of the same answers in three ways: whole, live text, and live text with the live page open.

usage: ab.py --engine NAME --url http://127.0.0.1:PORT/v1 --model ID [--effort xhigh] [--blocks 24] [--tokens 1536] [--status]

whole      bench2.py asks for a whole answer, as before
live       bench2.py asks for a stream and writes its text to a file (LIVE_TEXT)
page       live, and one browser has the live page of this checkout open. This script starts the page on port 4013 and waits for
           a connection: run `watch.sh` on another computer

Each block has the same prompt in the three ways, in an order that changes. The temperature is 0.
--status reads the counters of Splash before and after each request: the decode cycles, their time and the drafted tokens.
It uses the model server that runs, and starts and stops none. Each record goes to results/<engine>.jsonl.
"""
import argparse
import hashlib
import itertools
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

CAMPAIGN = Path(__file__).resolve().parents[1]
TOOLS = CAMPAIGN.parents[1] / "tools"
PORT = "4013"
PROMPTS = ["Explain step by step how a B-tree splits a full node, with an example of order 4.",
           "Prove that the square root of 2 is irrational, then prove it for every prime number.",
           "Write a Python class for an LRU cache with no import, and explain each method.",
           "A train leaves at 9:00 at 80 km/h and a second one at 9:45 at 110 km/h. When and where do they meet? Then make the case general.",
           "Compare quicksort, mergesort and heapsort: the worst case, the memory and the stability. Show each one on 5, 2, 9, 1, 7.",
           "Describe how TCP starts a connection, controls the flow and ends the connection, with the fields of each segment.",
           "Find all the integer solutions of x^2 - 7y^2 = 1 with x below 10000, and explain the method.",
           "Design a schema for a library with members, copies, loans and fines. Write the SQL and explain each index.",
           "Explain how the Krebs cycle gives energy, one reaction after the other.",
           "Write a function that parses arithmetic expressions with parentheses, and explain the grammar.",
           "Derive the formula of the period of a pendulum for small angles, and estimate the error at 30 degrees.",
           "Explain the causes of the First World War in the order of their time, with the date of each event."]


def connected() -> bool:
    done = subprocess.run(["lsof", "-nP", f"-iTCP:{PORT}", "-sTCP:ESTABLISHED"], capture_output=True, text=True)
    return PORT in done.stdout


def counters(url: str) -> dict:
    with urllib.request.urlopen(url.replace("/v1", "/status"), timeout=10) as response:
        metrics = json.loads(response.read())["metrics"]
    gaps = metrics["decode_gap_ms"]
    return {"cycles": gaps["samples"], "cycles_ms": gaps["total"], "drafted": metrics["drafted_tokens"], "decode_ms": metrics["decode_wall_ms"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--engine", required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--effort", default="xhigh")
    parser.add_argument("--blocks", type=int, default=24)
    parser.add_argument("--tokens", type=int, default=1536)
    parser.add_argument("--status", action="store_true")
    args = parser.parse_args()
    os.environ["LMSTUDIO_URL"] = args.url
    os.environ.pop("LIVE_TEXT", None)
    folder = Path(tempfile.mkdtemp())
    os.environ["BENCH_REGISTRY"] = str(folder / "registry")  # the page shows this run only, and the real index does not change
    sys.path[:0] = [str(TOOLS / "local-llm-bench-m4-32gb/scripts"), str(TOOLS / "bench")]
    import bench2
    from state import State
    bench2.REASONING_EFFORT = args.effort

    run = folder / "ab"
    (run / "logs").mkdir(parents=True)
    text = run / "logs/ab-text.jsonl"
    index = State(run)
    index.start_runner("server", None)
    index.begin_step("ab", None, None)
    index.step("ab", stage="measure", files={"text": "logs/ab-text.jsonl"})
    page = None
    commit = subprocess.run(["git", "-C", str(TOOLS), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    ways = list(itertools.permutations(["whole", "live", "page"]))
    out = CAMPAIGN / "results" / f"{args.engine}.jsonl"
    out.parent.mkdir(exist_ok=True)
    try:
        bench2.api_call([{"role": "user", "content": "What is 2+2?"}], max_tokens=200, model=args.model)
        for block in range(args.blocks):
            for place, way in enumerate(ways[block % len(ways)]):
                if way == "page":
                    page = subprocess.Popen(["nice", "-n", "10", "/usr/bin/python3", "-B", str(TOOLS / "scripts/rig-live/server.py"), "--port", PORT],
                                            stderr=subprocess.DEVNULL)
                    until = time.time() + 30
                    while not connected():
                        if time.time() > until:
                            sys.exit("no browser came: run watch.sh on another computer")
                        time.sleep(.5)
                bench2.LIVE_TEXT = None if way == "whole" else str(text)
                before = counters(args.url) if args.status else {}
                start = time.time()
                r = bench2.api_call([{"role": "user", "content": PROMPTS[block % len(PROMPTS)]}], max_tokens=args.tokens, model=args.model,
                                    question=block + 1)
                end = time.time()
                if page:
                    seen = connected()
                    page.terminate()
                    page.wait()
                    page = None
                    if not seen:
                        r["error"] = r["error"] or "the browser left"
                row = {"engine": args.engine, "way": way, "block": block + 1, "place": place + 1, "wall_start": start, "wall_end": end,
                       "elapsed_s": round(r["elapsed"], 3), "prompt_tokens": r["prompt_tokens"], "completion_tokens": r["comp_tokens"],
                       "reasoning_tokens": r["think_tokens"], "reasoning_chars": r["reasoning_chars"], "finish_reason": r["finish_reason"],
                       "answer_sha": hashlib.sha256(r["content"].encode()).hexdigest()[:12], "error": r["error"], "model": args.model,
                       "reasoning_effort": args.effort, "tools_commit": commit}
                if args.status:
                    row.update({name: round(value - before[name], 3) for name, value in counters(args.url).items()})
                with out.open("a") as f:
                    f.write(json.dumps(row) + "\n")
                print(f"{block + 1:>2} {way:<5} {r['comp_tokens']:>5} tokens {r['elapsed']:7.2f} s {r['tok_s']:6.1f} tok/s {r['error'] or ''}", flush=True)
                time.sleep(1)
    finally:
        if page:
            page.terminate()
        index.end_step("ab", 0)
        index.end_runner("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
