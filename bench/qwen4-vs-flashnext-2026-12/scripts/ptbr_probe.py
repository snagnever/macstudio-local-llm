#!/usr/bin/env python3
"""Brazilian Portuguese language probe: 30 prompts (10 free text, 10 code explanation, 10 summary), one request each.

Writes one JSON line per prompt: id, kind (livre, codigo, resumo), content, reasoning_tokens, output_tokens,
finish_reason, elapsed_s, error. reasoning_tokens is usage.completion_tokens_details.reasoning_tokens, or an
estimate (4 characters per token) from reasoning_content when the server gives no count, or null. Count the
leaks with script_mix.py --jsonl <out> --field content. The request carries no sampling field and no effort: the server sets the provider sampling (--sampling-default) and
the effort (--reasoning-effort). This module also holds chat(), shared by the other probes.

usage: ptbr_probe.py --base-url http://127.0.0.1:8585/v1 --model ID --out F [--n 30] [--max-tokens 131072]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path
from typing import Optional
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parents[1]
PROMPTS = HERE / "prompts" / "ptbr-30.jsonl"


def chat(base_url: str, payload: dict, timeout: float) -> dict:
    req = Request(f"{base_url.rstrip('/')}/chat/completions", data=json.dumps(payload).encode(),
                  headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(req, timeout=timeout) as r:
        return json.load(r)


def fields(body: dict) -> dict:
    """content, reasoning_tokens, output_tokens and finish_reason of a chat completion."""
    choice = (body.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    usage = body.get("usage") or {}
    reasoning = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
    if reasoning is None and msg.get("reasoning_content"):
        reasoning = math.ceil(len(msg["reasoning_content"]) / 4)
    return {"content": msg.get("content") or "", "reasoning_tokens": reasoning,
            "output_tokens": usage.get("completion_tokens"), "finish_reason": choice.get("finish_reason"),
            "prompt_tokens": usage.get("prompt_tokens"),
            "cached_tokens": (usage.get("prompt_tokens_details") or {}).get("cached_tokens")}


def load_prompts(path: Path = PROMPTS, n: Optional[int] = None) -> list:
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    return rows[:n] if n else rows


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--max-tokens", type=int, default=131072)
    ap.add_argument("--timeout", type=float, default=3600)
    a = ap.parse_args(argv)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    failed = 0
    with a.out.open("w", encoding="utf-8") as out:
        for row in load_prompts(PROMPTS, a.n):
            payload = {"model": a.model, "max_tokens": a.max_tokens,
                       "messages": [{"role": "user", "content": row["prompt"]}]}
            t0, body, error = time.perf_counter(), {}, None
            try:
                body = chat(a.base_url, payload, a.timeout)
            except Exception as e:  # noqa: BLE001 - the record keeps the error
                error = f"{type(e).__name__}: {e}"
                failed += 1
            f = fields(body)
            rec = {"id": row["id"], "kind": row["kind"], "content": f["content"],
                   "reasoning_tokens": f["reasoning_tokens"], "output_tokens": f["output_tokens"],
                   "finish_reason": f["finish_reason"], "elapsed_s": round(time.perf_counter() - t0, 2),
                   "error": error}
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()
    print(f"ptbr_probe: wrote {a.out} ({failed} failed requests)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
