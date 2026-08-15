#!/usr/bin/env python3
"""
Qwen3.8-27B Task 1b — sustained decode + prefill probe.

The 3-question speed_probe gens are short (36-150 tokens), so they are dominated
by per-request overhead. This adds the two numbers that actually decided the
Qwen3.6-27B's role on this rig:

  * sustained decode  — 3.6 MLX 6-bit baseline: ~20 t/s
  * prefill @ 8.5k    — 3.6 MLX 6-bit baseline: 67 s (effective collapses to 1.9 t/s)

Streaming, so TTFT is measured directly rather than inferred. Thinking stays ON
(the model's default) — reasoning tokens are counted as generated tokens because
they cost the same wall-clock.

Usage: python3 q38_prefill_probe.py <model_id> [out.json]
"""
import json, os, sys, time
from datetime import datetime
from urllib.request import Request, urlopen

MODEL = sys.argv[1] if len(sys.argv) > 1 else "qwen3.8-27b-mlx@6bit"
OUT = sys.argv[2] if len(sys.argv) > 2 else (
    "bench/qwen3.8-27b/results/q38-prefill-probe.json")
BASE_URL = os.environ.get("LMSTUDIO_URL", "http://127.0.0.1:1234/v1")

# ~8.5k tokens of filler, matching the depth the 3.6's 67 s prefill was measured at.
FILLER_UNIT = ("The deployment pipeline validates each artifact against the "
               "signed manifest before promotion to the staging environment. ")


def stream(messages, max_tokens, label):
    """One streaming request; returns TTFT, decode rate, token counts."""
    payload = json.dumps({
        "model": MODEL,
        "messages": messages,
        "temperature": 0,
        "max_tokens": max_tokens,
        "stream": True,
        "stream_options": {"include_usage": True},
    }).encode()
    req = Request(f"{BASE_URL}/chat/completions", data=payload,
                  headers={"Content-Type": "application/json"})
    t0 = time.time()
    ttft = None
    chunks = 0
    usage = {}
    with urlopen(req, timeout=1800) as r:
        for raw in r:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data: "):
                continue
            body = line[6:]
            if body == "[DONE]":
                break
            try:
                d = json.loads(body)
            except json.JSONDecodeError:
                continue
            if d.get("usage"):
                usage = d["usage"]
            for ch in d.get("choices", []):
                delta = ch.get("delta") or {}
                # LM Studio streams reasoning in a separate field; both cost time.
                if delta.get("content") or delta.get("reasoning") or delta.get("reasoning_content"):
                    if ttft is None:
                        ttft = time.time() - t0
                    chunks += 1
    total = time.time() - t0
    gen = usage.get("completion_tokens") or chunks
    decode_s = max(total - (ttft or 0), 1e-6)
    row = {
        "label": label,
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": gen,
        "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
        "ttft_s": round(ttft or 0, 2),
        "total_s": round(total, 2),
        "decode_tok_s": round(gen / decode_s, 1),
        "effective_tok_s": round(gen / total, 1),
    }
    print(f"  {label:24s} | prompt {str(row['prompt_tokens']):>6s} | "
          f"TTFT {row['ttft_s']:>7.2f}s | gen {gen:>5d} tok | "
          f"decode {row['decode_tok_s']:>5.1f} t/s | eff {row['effective_tok_s']:>5.1f} t/s")
    return row


def main():
    print(f"Prefill/decode probe: {MODEL}  ({datetime.now():%Y-%m-%d %H:%M:%S})")
    rows = []

    # 1. Sustained decode at shallow context — the clean raw-speed read.
    rows.append(stream(
        [{"role": "user", "content":
          "Write a detailed technical explanation of how a write-ahead log "
          "guarantees durability in a database, covering fsync, checkpointing, "
          "and crash recovery. Aim for about 900 words."}],
        max_tokens=1600, label="sustained_decode"))

    # 2. Prefill at ~8.5k — the number that cost the 3.6 the agent slot.
    filler = FILLER_UNIT * 560
    rows.append(stream(
        [{"role": "user", "content":
          f"{filler}\n\nBased on the passage above, answer in one short sentence: "
          "what does the pipeline validate before promotion?"}],
        max_tokens=256, label="prefill_8k5"))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump({"model": MODEL, "timestamp": datetime.now().isoformat(),
               "base_url": BASE_URL, "rows": rows}, open(OUT, "w"), indent=2)
    print(f"\nSaved: {OUT}")


if __name__ == "__main__":
    main()
