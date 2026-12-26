#!/usr/bin/env python3
"""Decode, cold prefill and prefix-cache hit of one server start, for the A/B of two oMLX versions.

For each context: one cold request (max_tokens 1) gives the prefill, then 8 tasks x 2 repetitions of up to 1024 tokens
run over the same cached context. Both arms get the same prompts and seeds. The texts still differ between versions,
because oMLX 0.8.9 rounds the router weights differently, so decide.py compares many requests and not one text.
A warm-up comes first: oMLX 0.8.9 builds its coarse draft head on the first min_p request.
Each context has its own first line, so the 128K request does not reuse the 32K prefix.
decode_tps = (completion_tokens - 1) / (end - first token), thinking included.
Exit 1 when a request fails; its record keeps the error. Python 3.9 stdlib (the rig's).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "qwen3.8-prefix-cache" / "scripts"))
from sse_client import stream_chat  # noqa: E402

CONTEXTS = (32768, 131072)
REPS, MAX_TOKENS, ROOM = 2, 1024, 3072  # ROOM: tokens left for the task and the reply
SAMPLING = {"temperature": 1.0, "top_p": 1.0, "top_k": 0, "min_p": 0.005, "reasoning_effort": "high"}
TASKS = {
    "code-python": "Ignore the log. Write a Python module with an LRU cache with time-based expiry, plus its unit tests.",
    "code-swift": "Ignore the log. Write a Swift actor that limits concurrent downloads and retries with backoff.",
    "code-sql": "Ignore the log. Design a SQL schema for a library and write ten queries over it, each with a comment.",
    "refactor": "Ignore the log. Explain, step by step, how to split a 2000-line shell script into tested modules.",
    "prose-pt": "Ignore o log. Escreva em português um texto de 900 palavras sobre a história das ferrovias no Brasil.",
    "prose-en": "Ignore the log. Write a 900-word essay on how lighthouses changed coastal trade.",
    "analysis": "Ignore the log. Compare optimistic and pessimistic locking for a ticket shop, with worked examples.",
    "log-summary": "Describe the structure of the log above and write a regular expression for each kind of line.",
}
SERVICES = ("auth", "billing", "search", "mailer", "gateway", "catalog", "ledger", "worker")
EVENTS = ("request served", "cache refreshed", "retry scheduled", "session closed", "index merged", "lease renewed")


def log_lines(n: int, seed: int) -> str:
    rng = random.Random(seed)
    return "\n".join(f"2026-12-{rng.randint(1, 28):02d}T{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}Z "
                     f"{rng.choice(SERVICES)}[{rng.randint(100, 9999)}] {rng.choice(EVENTS)} in {rng.randint(1, 900)} ms"
                     for _ in range(n))


def context_text(ctx: int, tokens_per_line: float) -> str:
    return f"Log of the {ctx} context.\n" + log_lines(int((ctx - ROOM) / tokens_per_line), seed=ctx)


def request(base: str, model: str, content: str, max_tokens: int, seed: int) -> dict:
    payload = dict(SAMPLING, model=model, messages=[{"role": "user", "content": content}], max_tokens=max_tokens, seed=seed)
    row = {"wall_start": time.time(), "error": None}
    try:
        r = stream_chat(base, payload)
    except Exception as exc:  # noqa: BLE001  the record must keep any failure of the server
        return dict(row, wall_end=time.time(), error=f"{type(exc).__name__}: {exc}"[:300])
    out, prompt = r.usage.get("completion_tokens"), r.usage.get("prompt_tokens")
    cached = (r.usage.get("prompt_tokens_details") or {}).get("cached_tokens")
    decode_s = (r.e2e_ms - r.ttft_ms) / 1000
    row.update(wall_end=time.time(), prompt_tokens=prompt, completion_tokens=out, cached_tokens=cached,
               ttft_s=round(r.ttft_ms / 1000, 3), decode_s=round(decode_s, 3), finish_reason=r.finish_reason,
               decode_tps=round((out - 1) / decode_s, 2) if out and out > 1 and decode_s > 0 else None)
    if not prompt or not out:
        row["error"] = "no usage in the stream"
    return row


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--arm", required=True)
    ap.add_argument("--block", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    failed = 0
    with a.out.open("w", encoding="utf-8") as f:
        def record(kind, **row):
            nonlocal failed
            failed += bool(row.get("error"))
            f.write(json.dumps(dict(record_type=kind, arm=a.arm, block=a.block, **row)) + "\n")
            f.flush()
            return row

        warm = record("warmup", context=0, **request(a.base_url, a.model, "Count from 1 to 200 in words.", 512, 1))
        sample = record("calibration", context=0, **request(a.base_url, a.model, log_lines(400, seed=0), 1, 1))
        if warm["error"] or sample["error"]:
            return 1
        per_line = sample["prompt_tokens"] / 400
        for ctx in CONTEXTS:
            text = context_text(ctx, per_line)
            cold = record("cold", context=ctx, **request(a.base_url, a.model, text + "\n\nReply with OK.", 1, 1))
            if cold["error"]:
                return 1
            for rep in range(REPS):
                for i, (task, ask) in enumerate(TASKS.items()):
                    record("decode", context=ctx, task=task, rep=rep,
                           **request(a.base_url, a.model, f"{text}\n\n{ask}", MAX_TOKENS, 100 * rep + i))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
