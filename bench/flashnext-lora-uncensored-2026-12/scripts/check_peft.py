#!/usr/bin/env python3
"""Check the header of the Heretic v2 PEFT adapter (arm h8k) with the stdlib only.

usage: check_peft.py DIR/adapter_model.safetensors   (or DIR)
Pass: 16 F16 tensors, one lora_A [1, 6144] and one lora_B [2560, 1] per layer, in the layers 30 to 37, on
self_attn.o_proj in the layers 31 and 35 and on linear_attn.out_proj in the others.
Prints one line per layer and "PEFT: pass" or "PEFT: fail (<reasons>)". Exit 0 = pass, 1 = fail.
"""
from __future__ import annotations

import json
import re
import struct
import sys
from pathlib import Path

LAYERS = range(30, 38)
ATTENTION = (31, 35)
NAME = re.compile(r"^base_model\.model\.model\.language_model\.layers\.(\d+)\.(.+)\.(lora_[AB])\.weight$")
SHAPES = {"lora_A": [1, 6144], "lora_B": [2560, 1]}


def header(path: Path) -> dict:
    with open(path, "rb") as f:
        (n,) = struct.unpack("<Q", f.read(8))
        h = json.loads(f.read(n))
    h.pop("__metadata__", None)
    return h


def check(h: dict) -> tuple[list[str], list[str]]:
    """(lines per layer, reasons to fail)."""
    reasons, seen = [], {}
    if len(h) != 16:
        reasons.append(f"{len(h)} tensors, not 16")
    for name, t in sorted(h.items()):
        m = NAME.match(name)
        if not m:
            reasons.append(f"unexpected name {name}")
            continue
        layer, mod, part = int(m.group(1)), m.group(2), m.group(3)
        seen.setdefault(layer, {})[part] = (mod, t)
        if t.get("dtype") != "F16":
            reasons.append(f"{name}: dtype {t.get('dtype')}, not F16")
        if t.get("shape") != SHAPES[part]:
            reasons.append(f"{name}: shape {t.get('shape')}, not {SHAPES[part]}")
    lines = []
    for layer in LAYERS:
        want = "self_attn.o_proj" if layer in ATTENTION else "linear_attn.out_proj"
        got = seen.get(layer, {})
        if set(got) != {"lora_A", "lora_B"}:
            reasons.append(f"layer {layer}: parts {sorted(got)}, not lora_A and lora_B")
            continue
        mods = {mod for mod, _ in got.values()}
        if mods != {want}:
            reasons.append(f"layer {layer}: module {sorted(mods)}, not {want}")
        lines.append(f"layer {layer}: {', '.join(sorted(mods))} A {got['lora_A'][1].get('shape')} "
                     f"B {got['lora_B'][1].get('shape')} {got['lora_A'][1].get('dtype')}")
    extra = sorted(set(seen) - set(LAYERS))
    if extra:
        reasons.append(f"layers outside 30-37: {extra}")
    return lines, reasons


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__.splitlines()[2], file=sys.stderr)
        return 64
    path = Path(argv[0])
    if path.is_dir():
        path = path / "adapter_model.safetensors"
    lines, reasons = check(header(path))
    print("\n".join(lines))
    print(f"PEFT: {'fail (' + '; '.join(reasons) + ')' if reasons else 'pass'}")
    return 1 if reasons else 0


if __name__ == "__main__":
    raise SystemExit(main())
