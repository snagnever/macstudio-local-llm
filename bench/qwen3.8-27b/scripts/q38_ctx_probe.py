#!/usr/bin/env python3
"""Qwen3.8-27B Task 2 — context-vs-speed sweep (LM Studio MLX).

Per target depth: a synthetic prompt of ~depth tokens + a 256-token generation at
temp 0, streamed so TTFT (= prefill) is measured directly. MLX via LM Studio does
not return llama.cpp's `timings` block and ignores `cache_prompt`, so prefill is
derived from TTFT and cache reuse is defeated structurally instead:

  **Every depth gets its own filler text.** The ds4 sweep tripped "Context size
  has been exceeded" because all depths shared one filler prefix and the server's
  prefix cache accumulated KV across requests. Sharing a prefix would also make
  deep points look artificially fast here. Each depth draws a distinct sentence
  and embeds its own depth number, so no two prompts share a prefix.

Memory is read system-wide from vm_stat, not per-process RSS: MLX holds weights
and KV in unified-memory buffers that a process's RSS does not account for
(a loaded 21 GiB model leaves no 21 GB process in `ps`).

Usage: .venv/bin/python bench/qwen3.8-27b/scripts/q38_ctx_probe.py <model_id> [out.json]
"""
import json, os, subprocess, sys, time
from datetime import datetime
from urllib.request import Request, urlopen

MODEL = sys.argv[1] if len(sys.argv) > 1 else "qwen3.8-27b-mlx@6bit"
OUT = sys.argv[2] if len(sys.argv) > 2 else "bench/qwen3.8-27b/results/q38-ctxspeed.json"
BASE_URL = os.environ.get("LMSTUDIO_URL", "http://127.0.0.1:1234/v1")

# ctx is 65,536; deepest point leaves headroom for the 256-token gen + reasoning.
DEPTHS = [512, 2048, 4096, 8192, 16384, 24576, 40960, 57344]

# One distinct filler per depth — no shared prefix, so nothing is served from cache.
FILLERS = [
    "The deployment pipeline validates each artifact against the signed manifest before promotion.",
    "Quarterly reconciliation matches every subaccount to the custodial statement before period close.",
    "Seismic retrofitting of the viaduct proceeds in stages gated by independent structural review.",
    "The greenhouse logs soil moisture hourly and adjusts the drip schedule when readings drift low.",
    "Archivists rehouse each brittle folio in buffered enclosures and record the shelfmark twice.",
    "The ferry timetable shifts in winter because the northern channel silts up after heavy rain.",
    "Apprentice luthiers plane the spruce top until the tap tone settles into a clear sustained ring.",
    "Migratory terns navigate by polarized light and refuel on the estuary flats before crossing.",
]


def mem_used_gb():
    """System-wide used memory (active + wired + compressed) — MLX buffers land here."""
    out = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
    pg = {}
    for line in out.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            v = v.strip().rstrip(".")
            if v.isdigit():
                pg[k.strip()] = int(v)
    used = sum(pg.get(k, 0) for k in
               ("Pages active", "Pages wired down", "Pages occupied by compressor"))
    return round(used * 16384 / 1024**3, 1)


def swap_used_gb():
    s = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True).stdout
    for part in s.split():
        if part.endswith("M") and "used" in s.split(part)[0][-8:]:
            return round(float(part.rstrip("M")) / 1024, 2)
    return 0.0


def probe(depth, filler):
    # ~1.33 words per token for this filler; oversupply slightly, then read the
    # server's own prompt_tokens as the authoritative depth.
    reps = max(1, int(depth * 0.75 / len(filler.split())) + 1)
    prompt = (f"[dataset {depth}] " + (filler + " ") * reps +
              "\n\nIgnore the passage above. In one short paragraph, explain what a hash map is.")
    payload = json.dumps({
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 256, "temperature": 0,
        "stream": True, "stream_options": {"include_usage": True},
    }).encode()
    req = Request(f"{BASE_URL}/chat/completions", data=payload,
                  headers={"Content-Type": "application/json"})
    t0 = time.time()
    ttft = None
    usage = {}
    with urlopen(req, timeout=3600) as r:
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
                if (delta.get("content") or delta.get("reasoning")
                        or delta.get("reasoning_content")) and ttft is None:
                    ttft = time.time() - t0
    total = time.time() - t0
    pt = usage.get("prompt_tokens") or 0
    gen = usage.get("completion_tokens") or 0
    ttft = ttft or total
    return {
        "target_depth": depth,
        "prompt_tokens": pt,
        "completion_tokens": gen,
        "ttft_s": round(ttft, 2),
        "prefill_tok_s": round(pt / ttft, 1) if ttft else None,
        "decode_tok_s": round(gen / max(total - ttft, 1e-6), 1),
        "effective_tok_s": round(gen / total, 1),
        "total_s": round(total, 2),
        "mem_used_gb": mem_used_gb(),
        "swap_gb": swap_used_gb(),
    }


def main():
    print(f"Context-vs-speed sweep: {MODEL}  ({datetime.now():%Y-%m-%d %H:%M:%S})")
    print(f"{'depth':>7} {'prompt':>7} {'TTFT':>8} {'prefill':>9} {'decode':>8} {'eff':>7} {'mem':>7}")
    rows = []
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    for i, depth in enumerate(DEPTHS):
        row = probe(depth, FILLERS[i % len(FILLERS)])
        rows.append(row)
        print(f"{depth:>7} {row['prompt_tokens']:>7} {row['ttft_s']:>7.2f}s "
              f"{row['prefill_tok_s']:>8.1f} {row['decode_tok_s']:>7.1f} "
              f"{row['effective_tok_s']:>6.1f} {row['mem_used_gb']:>6.1f}G", flush=True)
        # write-through: a wedged deep point does not cost the shallow results
        json.dump({"model": MODEL, "timestamp": datetime.now().isoformat(), "rows": rows},
                  open(OUT, "w"), indent=1)
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
