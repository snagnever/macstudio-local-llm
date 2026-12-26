#!/usr/bin/env python3
"""Task 3 — Qwen3.8-27B MTP A/B via mlx-vlm (the ONLY path that can enable it).

Why not LM Studio: the LM Studio MLX engine (1.10.0 / 1.11.0) rejects speculation
with "Speculative decoding is not supported for batched MLX models". The 6-bit
build carries 0 embedded MTP tensors, and load-time draft-model is llama.cpp-only.
So MTP on the MLX 6-bit is only reachable through the vendor's documented path,
`mlx_vlm.generate --draft-model <MTP head> --draft-kind mtp --draft-block-size N`.

Method: decode t/s = (gen-1)/(t_full - t_load), with t_load measured once per
config as a max-tokens=1 run (model load is workload/config-independent, ~2.4 s).
`draft-block-size N` drafts N-1 tokens per verification round. temp 0 (greedy) is
the acceptance ceiling; vendor temps (0.7 instruct / 1.0 thinking) accept less.

Requires: mlx-vlm (`uv pip install --python .venv/bin/python mlx-vlm`).
Usage:    .venv/bin/python bench/qwen3.8-27b/scripts/q38_mtp_ab.py
"""
import subprocess, time, re, json, sys

PY = ".venv/bin/python"
MAIN = "/Users/vitor/.lmstudio/models/lmstudio-community/Qwen3.8-27B-MLX-6bit"
DRAFT = "/Users/vitor/.lmstudio/models/mlx-community/Qwen3.8-27B-MTP-8bit"
GEN = 320

WORKLOADS = {
    "code": "Write a complete, idiomatic Python implementation of an LRU cache "
            "class with get and put methods, full docstrings and type hints. Only code.",
    "prose": "Write about 300 words of plain expository prose on the history and "
             "engineering of lighthouses. No lists, no headings.",
    "creative": "Write a surreal, imaginative short story about a city made entirely "
                "of glass where nobody is able to tell a lie.",
}
# (label, draft-block-size or None for OFF)
ARMS = [("OFF", None), ("block2", 2), ("block3", 3)]


def call(prompt, block, maxtok):
    cmd = [PY, "-m", "mlx_vlm.generate", "--model", MAIN, "--prompt", prompt,
           "--max-tokens", str(maxtok), "--temperature", "0"]
    if block is not None:
        cmd += ["--draft-model", DRAFT, "--draft-kind", "mtp",
                "--draft-block-size", str(block)]
    t = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, text=True)
    el = time.perf_counter() - t
    m = re.search(r"([\d.]+)% of drafted", p.stdout + p.stderr)
    return el, (float(m.group(1)) if m else None)


def main():
    rows = []
    for wl, prompt in WORKLOADS.items():
        for label, block in ARMS:
            t_load, _ = call(prompt, block, 1)
            t_full, acc = call(prompt, block, GEN)
            dec = (GEN - 1) / max(t_full - t_load, 1e-6)
            rows.append({"workload": wl, "arm": label, "block": block,
                         "decode_tps": round(dec, 1), "acceptance_pct": acc})
            print(f"{wl:9s} {label:7s} decode={dec:5.1f} t/s  accept="
                  f"{acc if acc is not None else '-'}")
    json.dump(rows, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
