#!/usr/bin/env python3
"""Compare a converted PEFT adapter with the BF16 weights of the base model, Qwen/Qwen3.8-Flash-Next.

usage: uv run --no-project --with numpy python check_lora.py OUT_DIR [--revision SHA]
Reads W of four modules over HTTP range requests (layers 0 and 30 linear_attn.out_proj, layer 3 self_attn.o_proj,
layer 0 mlp.shared_expert.down_proj) and prints, per module, cos(A, B^T.W) and the strength |B|^2.|A| / |B^T.W|.
An abliteration edit dW = -s.r.r^T.W (r a unit vector of the output space) gives cos -1 and strength s.
A lora_A in the wrong column order gives a cosine near 0. Exit 0 = every |cos| >= 0.99, 1 = not.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np

REPO = "Qwen/Qwen3.8-Flash-Next"
REVISION = "812d96e10a0dd82b69d749e68693698cf6c36daa"  # main on 2026-12-21
CHECKS = [(0, "linear_attn.out_proj"), (30, "linear_attn.out_proj"), (3, "self_attn.o_proj"),
          (0, "mlp.shared_expert.down_proj")]
MIN_COS = 0.99
PREFIX = "base_model.model.model.language_model.layers"


def get(url: str, start: int | None = None, end: int | None = None) -> bytes:
    headers = {"User-Agent": "check-lora"}
    if start is not None:
        headers["Range"] = f"bytes={start}-{end}"
    with urlopen(Request(url, headers=headers), timeout=600) as r:
        return r.read()


def safetensors_header(raw: bytes) -> dict:
    (n,) = struct.unpack("<Q", raw[:8])
    return json.loads(raw[8:8 + n])


def adapter(out_dir: Path) -> dict[str, np.ndarray]:
    raw = (out_dir / "adapter_model.safetensors").read_bytes()
    (n,) = struct.unpack("<Q", raw[:8])
    h = json.loads(raw[8:8 + n])
    h.pop("__metadata__", None)
    out = {}
    for name, t in h.items():
        a, b = t["data_offsets"]
        dtype = {"F32": np.float32, "F16": np.float16}[t["dtype"]]
        out[name] = np.frombuffer(raw[8 + n + a:8 + n + b], dtype=dtype).astype(np.float64).reshape(t["shape"])
    return out


def base_weight(revision: str, index: dict, name: str) -> np.ndarray:
    url = f"https://huggingface.co/{REPO}/resolve/{revision}/{index['weight_map'][name]}"
    (n,) = struct.unpack("<Q", get(url, 0, 7))
    h = json.loads(get(url, 8, 8 + n - 1))
    t = h[name]
    if t["dtype"] != "BF16":
        raise SystemExit(f"{name}: dtype {t['dtype']}, not BF16")
    a, b = t["data_offsets"]
    raw = get(url, 8 + n + a, 8 + n + b - 1)
    bits = np.frombuffer(raw, dtype="<u2").astype(np.uint32) << 16
    return bits.view(np.float32).astype(np.float64).reshape(t["shape"])


def measure(a: np.ndarray, b: np.ndarray, w: np.ndarray) -> tuple[float, float]:
    """(cos(A, B^T.W), strength). a [1, in], b [out, 1], w [out, in]."""
    a, b = a.reshape(-1), b.reshape(-1)
    v = b @ w
    cos = float(a @ v / (np.linalg.norm(a) * np.linalg.norm(v)))
    strength = float((b @ b) * np.linalg.norm(a) / np.linalg.norm(v))
    return cos, strength


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--revision", default=REVISION)
    args = ap.parse_args(argv)
    tensors = adapter(args.out_dir)
    index = json.loads(get(f"https://huggingface.co/{REPO}/resolve/{args.revision}/model.safetensors.index.json"))
    print(f"base {REPO}@{args.revision[:8]}, adapter {args.out_dir}")
    print("| module | cos(A, B^T.W) | strength |")
    print("|---|---:|---:|")
    bad = []
    for layer, mod in CHECKS:
        p = f"{PREFIX}.{layer}.{mod}"
        w = base_weight(args.revision, index, f"model.language_model.layers.{layer}.{mod}.weight")
        cos, strength = measure(tensors[f"{p}.lora_A.weight"], tensors[f"{p}.lora_B.weight"], w)
        print(f"| layers.{layer}.{mod} | {cos:+.4f} | {strength:.3f} |")
        if abs(cos) < MIN_COS:
            bad.append(f"layers.{layer}.{mod} |cos| {abs(cos):.4f}")
    print(f"CHECK: {'fail (' + '; '.join(bad) + ')' if bad else 'pass'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
