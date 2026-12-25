#!/usr/bin/env python3
"""Compare the pack of one arm with the control pack (nch), before the arm uses rig time. Reads files only, no server.

Items, all of which must be true:
  model_type         oMLX loads the pack (mistral_large5)
  quantization_map   the map equals the control's, and it has 58 mxfp4 modules of 4 bits and 217 modules of 8 bits
  tensor_names       the two packs hold the same tensors
  experts_identical  every tensor of a mxfp4 module equals the control's byte by byte: the pack did not requantize them
  mtp_head           the pack has the Lightning MTP tensors
The detail names what differs, and whether the chat template is the control's (recorded, not a condition).

usage: check_pack.py <arm> [--pack DIR] [--control DIR] [--out F]        writes results/pack-<arm>.json
Exit 0: all true. 1: an item is false. 66: a pack is missing or unreadable. Python 3.9 stdlib (the rig's).
"""
from __future__ import annotations

import argparse
import json
import mmap
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Optional

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import arms  # noqa: E402

MODEL_ROOT = Path.home() / ".cache" / "local-llms" / "qwen3.8-prefix-cache"
WANT_MODES = {"mxfp4-4-32": 58, "affine-8-64": 217}  # <mode>-<bits>-<group size>: modules
CHUNK = 64 * 1024 * 1024


class Pack:
    def __init__(self, folder: Path):
        self.folder = folder
        self.config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        self.tensors, self.maps = {}, {}
        for path in sorted(folder.glob("*.safetensors")):
            with open(path, "rb") as fh:
                size = int.from_bytes(fh.read(8), "little")
                header = json.loads(fh.read(size))
                self.maps[path.name] = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
            for name, t in header.items():
                if name != "__metadata__":
                    start, end = t["data_offsets"]
                    self.tensors[name] = (t["dtype"], t["shape"], path.name, 8 + size + start, end - start)
        if not self.tensors:
            raise OSError(f"no tensor in {folder}")

    def modules(self) -> dict:
        return {k: v for k, v in (self.config.get("quantization") or {}).items() if isinstance(v, dict)}

    def modes(self) -> dict:
        return dict(Counter(f"{m.get('mode', 'affine')}-{m['bits']}-{m['group_size']}" for m in self.modules().values()))

    def same(self, other: "Pack", name: str) -> bool:
        (dtype, shape, file, at, size), (o_dtype, o_shape, o_file, o_at, o_size) = self.tensors[name], other.tensors[name]
        if (dtype, shape, size) != (o_dtype, o_shape, o_size):
            return False
        a, b = self.maps[file], other.maps[o_file]
        return all(a[at + i:at + min(i + CHUNK, size)] == b[o_at + i:o_at + min(i + CHUNK, size)]
                   for i in range(0, size, CHUNK))


def template(folder: Path) -> str:
    path = folder / "chat_template.jinja"
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def compare(cand: Pack, control: Pack, want_modes: dict) -> tuple:
    experts = {m for m, v in control.modules().items() if v.get("mode") == "mxfp4"}
    names = sorted(n for n in control.tensors if n.rsplit(".", 1)[0] in experts)
    different = [n for n in names if n not in cand.tensors or not cand.same(control, n)]
    missing = sorted(set(control.tensors) - set(cand.tensors))
    extra = sorted(set(cand.tensors) - set(control.tensors))
    same_map = cand.config.get("quantization") == control.config.get("quantization")
    items = {"model_type": cand.config.get("model_type") == "mistral_large5",
             "quantization_map": same_map and cand.modes() == want_modes,
             "tensor_names": not missing and not extra,
             "experts_identical": bool(names) and not different,
             "mtp_head": any(".mtp." in n for n in cand.tensors)}
    detail = {"model_type": cand.config.get("model_type"), "modes": cand.modes(), "modes_control": control.modes(),
              "same_map": same_map, "missing": missing[:20], "extra": extra[:20], "experts_compared": len(names),
              "experts_different": different[:20], "experts_different_n": len(different),
              "chat_template_is_the_control": template(cand.folder) == template(control.folder)}
    return items, detail


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("arm", choices=sorted(arms.ARMS))
    ap.add_argument("--pack", type=Path)
    ap.add_argument("--control", type=Path, default=MODEL_ROOT / arms.pack_name(arms.CONTROL))
    ap.add_argument("--out", type=Path)
    ap.add_argument("--want-modes", type=json.loads, default=WANT_MODES, help="for the tests")
    a = ap.parse_args(argv)
    folder = a.pack or MODEL_ROOT / arms.pack_name(a.arm)
    wall_start = time.time()
    try:
        cand, control = Pack(folder), Pack(a.control)
    except (OSError, ValueError, KeyError) as exc:
        print(f"check_pack: cannot read a pack: {exc}", file=sys.stderr)
        return 66
    items, detail = compare(cand, control, a.want_modes)
    out = a.out or HERE / "results" / f"pack-{a.arm}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"arm": a.arm, "pack": folder.name, "control": a.control.name, "items": items,
                               "detail": detail, "wall_start": wall_start, "wall_end": time.time()}, indent=1) + "\n",
                   encoding="utf-8")
    for name, value in items.items():
        print(f"pack {a.arm}: {name} = {value}")
    return 0 if all(items.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
