#!/usr/bin/env python3
"""Convert the source weights of one arm to an oQ4e pack with Lightning MTP. RUNS ON THE RIG, with the driver stopped,
under the Python of oMLX 0.8.9:

  ~/.local/opt/qwen38/omlx-v0.8.9/bin/python scripts/convert.py cv2

oMLX 0.8.9 is the first release that rounds the trunk to FP8, like the original model (jundot/omlx#6837). The pack is
written beside the sources and moves to the model root only when it is complete, so a failed conversion never looks
like a pack. Writes results/etapa0-conversao-<arm>.json: arguments, times and the SHA-256 of every shard.
Exit 0: converted. 64: the arm has a ready pack. 65: another oMLX version. 67: the source weights are not complete.
73: the pack, or the folder of a conversion that failed, already exists. This script deletes nothing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
import time
from pathlib import Path
from typing import Callable, Optional

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import arms  # noqa: E402

CACHE = Path.home() / ".cache" / "local-llms"
OMLX_VERSION = "0.8.9"
# The settings of the control pack: its oq_imatrix_report.json records 128 samples of 512 tokens.
ARGS = {"oq_level": 4, "group_size": 64, "dtype": "bfloat16", "preserve_mtp": True, "enhanced": True,
        "imatrix_num_samples": 128, "imatrix_seq_length": 512}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(64 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main(argv: Optional[list] = None, quantize: Optional[Callable] = None, version: Optional[str] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("arm", choices=sorted(arms.ARMS))
    ap.add_argument("--source-root", type=Path, default=CACHE / "nemochonk-sources")
    ap.add_argument("--model-root", type=Path, default=CACHE / "qwen3.8-prefix-cache")
    ap.add_argument("--results", type=Path, default=HERE / "results")
    a = ap.parse_args(argv)
    arm = arms.ARMS[a.arm]
    if not arm["convert"]:
        print(f"convert: {a.arm} has a ready pack", file=sys.stderr)
        return 64
    if version is None:
        from importlib.metadata import version as installed
        version = installed("omlx")
    if version != OMLX_VERSION:
        print(f"convert: oMLX {version}, want {OMLX_VERSION}", file=sys.stderr)
        return 65
    source, pack = a.source_root / arms.source_name(a.arm), a.model_root / arms.pack_name(a.arm)
    got = sum(f.stat().st_size for f in source.glob("*.safetensors"))
    if got != arm["weight_bytes"]:
        print(f"convert: {got} bytes of weights in {source}, want {arm['weight_bytes']}", file=sys.stderr)
        return 67
    work = a.source_root / f"{pack.name}.partial"
    for folder in (pack, work):
        if folder.exists():
            print(f"convert: {folder} exists; look at it and move it away", file=sys.stderr)
            return 73
    if quantize is None:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
        from omlx.oq import quantize_oq_streaming as quantize
    kwargs = dict(ARGS, imatrix_cache_path=str(a.source_root / f"{pack.name}-imatrix.npz"))
    wall_start = time.time()
    quantize(str(source), str(work), **kwargs)
    convert_s = round(time.time() - wall_start, 1)
    shards = {f.name: sha256(f) for f in sorted(work.glob("*.safetensors"))}
    size = sum(f.stat().st_size for f in work.glob("*.safetensors"))
    work.rename(pack)
    a.results.mkdir(parents=True, exist_ok=True)
    (a.results / f"etapa0-conversao-{a.arm}.json").write_text(json.dumps(
        {"arm": a.arm, "repo": arm["repo"], "revision": arm["revision"], "pack": pack.name, "omlx_version": version,
         "args": kwargs, "convert_s": convert_s, "weight_bytes": size, "shards": shards,
         "wall_start": wall_start, "wall_end": time.time()}, indent=1) + "\n", encoding="utf-8")
    print(f"convert: {pack} ({size} bytes, {len(shards)} shards, {convert_s} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
