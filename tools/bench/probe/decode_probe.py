#!/usr/bin/env python3
"""Decode speed by type of text, over a long cached context. For engines or drafts that guess the next tokens: their speed
depends on the text, and cache_probe.py measures one type only.

usage: decode_probe.py --help. Run it through ../with_server.py (../README.md).

For each context: one cold request (max_tokens 1) gives the prefill. Then 8 tasks x --reps replies of at most --max-tokens
run over the same cached context. Every arm gets the same prompts and seeds. The texts still differ between engines, so
compare the tasks and not single replies. --no-seed sends no seed: Sushi 2.0.0 turns off its sampled draft for a request with a
seed, so a seed there does not measure normal use. A warm-up comes first, because an engine can build its draft on the first request.
Each context has its own first line, so the longer one does not reuse the prefix of the shorter one.
The sampling has no default: a wrong one changes the text, and so the speed.

One JSONL record for each request. decode_tps = (completion_tokens - 1) / (end - first token), thinking included.
Exit 1 when a request fails; its record keeps the error. Python 3.9 stdlib (the rig's).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sse_client import stream_chat  # noqa: E402

ROOM = 2048  # tokens left for the task and the template, beside the reply
CALIBRATION_LINES = 400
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


def context_text(context: int, tokens_per_line: float, max_tokens: int) -> str:
    return f"Log of the {context} context.\n" + log_lines(int((context - ROOM - max_tokens) / tokens_per_line), seed=context)


def ask(base_url: str, model: str, sampling: dict, content: str, max_tokens: int, seed: Optional[int]) -> dict:
    payload = dict(sampling, model=model, messages=[{"role": "user", "content": content}], max_tokens=max_tokens)
    if seed is not None:
        payload["seed"] = seed
    row = {"wall_start": time.time(), "error": None}
    try:
        r = stream_chat(base_url, payload)
    except Exception as exc:  # noqa: BLE001  the record must keep any failure of the server
        return dict(row, wall_end=time.time(), error=f"{type(exc).__name__}: {exc}"[:300])
    out, prompt = r.usage.get("completion_tokens"), r.usage.get("prompt_tokens")
    decode_s = (r.e2e_ms - r.ttft_ms) / 1000
    row.update(wall_end=time.time(), prompt_tokens=prompt, completion_tokens=out,
               cached_tokens=(r.usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
               ttft_s=round(r.ttft_ms / 1000, 3), decode_s=round(decode_s, 3), finish_reason=r.finish_reason,
               decode_tps=round((out - 1) / decode_s, 2) if out and out > 1 and decode_s > 0 else None)
    if not prompt or not out:
        row["error"] = "no usage in the stream"
    return row


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("--base-url", "--model", "--arm", "--reasoning-effort"):
        parser.add_argument(name, required=True)
    parser.add_argument("--output", type=Path, required=True)
    for name, kind in (("--temperature", float), ("--top-p", float), ("--top-k", int), ("--min-p", float)):
        parser.add_argument(name, type=kind, required=True)
    parser.add_argument("--contexts", type=lambda text: [int(c) for c in text.split(",")], default=[32768, 131072])
    parser.add_argument("--reps", type=int, default=2)
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--no-seed", action="store_true")
    return parser


def main(argv: Optional[list] = None) -> int:
    a = build_parser().parse_args(argv)
    sampling = {"temperature": a.temperature, "top_p": a.top_p, "top_k": a.top_k, "min_p": a.min_p,
                "reasoning_effort": a.reasoning_effort}
    a.output.parent.mkdir(parents=True, exist_ok=True)
    failed = 0
    with a.output.open("a", encoding="utf-8") as f:
        def record(kind: str, content: str, max_tokens: int, seed: int, **more) -> dict:
            nonlocal failed
            row = ask(a.base_url, a.model, sampling, content, max_tokens, None if a.no_seed else seed)
            failed += bool(row["error"])
            f.write(json.dumps({"record_type": kind, "arm": a.arm, "sampling": sampling, "seeded": not a.no_seed, **more, **row}) + "\n")
            f.flush()
            return row

        warm = record("warmup", "Count from 1 to 200 in words.", 512, 1)
        sample = record("calibration", log_lines(CALIBRATION_LINES, seed=0), 1, 1)
        if warm["error"] or sample["error"]:
            return 1
        for context in a.contexts:
            text = context_text(context, sample["prompt_tokens"] / CALIBRATION_LINES, a.max_tokens)
            if record("cold", f"{text}\n\nReply with OK.", 1, 1, context=context)["error"]:
                return 1
            for rep in range(a.reps):
                for i, (task, words) in enumerate(TASKS.items()):
                    record("decode", f"{text}\n\n{words}", a.max_tokens, 100 * rep + i, context=context, task=task, rep=rep)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
