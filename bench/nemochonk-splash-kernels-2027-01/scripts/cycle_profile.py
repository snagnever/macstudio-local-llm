#!/usr/bin/env python3
"""Time of one decode cycle of `base` and `paired` with the same rows in each step. Python 3.9 (the rig's), no dependency.

usage: cycle_profile.py [--smoke] [--print]
It runs decode-profile of each engine, 4 times for each side and number of rows, in the order a b b a. Each run loads the
model again. One record per run in results/profile.jsonl, and the output in logs/profile/. A run that is there does not run again.
--smoke  one short run of `base`, in logs/ only: does decode-profile open this model?
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

CAMPAIGN = Path(__file__).resolve().parents[1]
ENGINES = Path(os.environ.get("ENGINE_ROOT", Path.home() / ".local/opt/qwen38"))
MODELS = Path(os.environ.get("SPLASH_MODELS", Path.home() / "Library/Application Support/Splash/models")) / ".selections"
PACK = "NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-IQ3_XXS.gguf"
DRAFT = "models--tlwu--NemoChonk-Nano-95B-A7B-DFlash2/snapshots/9ab9d4aa5aa89e631f4f2e8b640e96e03943abd6"
ROWS, REPEATS, CONTEXT, CYCLES = (4, 8), 4, 32768, 64


def plan() -> list[tuple[str, int, int]]:
    """(engine, rows, repeat): the sides change places in each repeat, so a slow drift of the chip does not favour one."""
    return [(engine, rows, repeat) for repeat in range(1, REPEATS + 1) for rows in ROWS
            for engine in (("base", "paired") if repeat % 2 else ("paired", "base"))]


def model_root() -> Path:
    """The prepared folder that holds this pack and this draft."""
    found = [d for d in sorted(MODELS.iterdir()) if os.path.lexists(d / "target" / PACK)
             and os.path.islink(d / "draft/model.safetensors") and DRAFT in os.readlink(d / "draft/model.safetensors")]
    if not found:
        raise SystemExit(f"profile: no prepared model in {MODELS} has {PACK} and the draft tlwu. Run the smoke of run-arm.sh first")
    return found[0]


def command(engine: str, rows: int, context: int, cycles: int, root: Path) -> list[str]:
    home = ENGINES / f"splash-v1.9.3-{engine}"
    return [str(home / "checks/decode-profile"), str(home / "engine/splash.metallib"), str(root), "--prompt-tokens", str(context),
            "--cycles", str(cycles), "--widths", "1", "--step-rows", str(rows), "--attribute", "off",
            "--chat-tokens", str(CAMPAIGN / "scripts/chat-tokens.txt")]


def read(text: str) -> dict:
    """The numbers of one run. wall_ms is the mean time of a cycle: the time per token by the tokens per cycle."""
    gpu = re.search(r"mean fused gpu ([\d.]+) ms", text)
    line = re.search(r"([\d.]+) tokens per cycle, ([\d.]+) wall ms per token", text)
    digest = re.search(r"output digest ([0-9a-f]{16})", text)
    if not (gpu and line and digest):
        raise ValueError("the output of decode-profile has no result")
    return {"gpu_ms": float(gpu[1]), "wall_ms": float(line[1]) * float(line[2]), "tokens_per_cycle": float(line[1]), "digest": digest[1]}


def run(engine: str, rows: int, repeat: int, context: int, cycles: int, root: Path) -> dict:
    words = command(engine, rows, context, cycles, root)
    record = {"record_type": "profile", "arm": engine, "rows": rows, "repeat": repeat, "context": context, "cycles": cycles, "command": words,
              "wall_start": time.time()}
    done = subprocess.run(words, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    record.update(wall_end=time.time(), exit_code=done.returncode, error=None)
    log = CAMPAIGN / "logs/profile" / f"{engine}-rows{rows}-{repeat}-{context}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(done.stdout, encoding="utf-8")
    try:
        if done.returncode:
            raise ValueError(f"exit {done.returncode}: {done.stdout.strip()[-300:]}")
        record.update(read(done.stdout))
    except ValueError as error:
        record["error"] = str(error)
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--print", action="store_true", dest="show")
    args = parser.parse_args()
    if args.show:
        for engine, rows, repeat in plan():
            print(*command(engine, rows, CONTEXT, CYCLES, Path("MODEL_ROOT")))
        return 0
    root = model_root()
    if args.smoke:
        record = run("base", 4, 0, 2048, 8, root)
        print(json.dumps(record))
        return 1 if record["error"] else 0
    out = CAMPAIGN / "results/profile.jsonl"
    old = [json.loads(line) for line in out.read_text().splitlines()] if out.exists() else []
    seen = {(r["arm"], r["rows"], r["repeat"]) for r in old if not r["error"]}
    failed = 0
    for engine, rows, repeat in plan():
        if (engine, rows, repeat) in seen:
            continue
        record = run(engine, rows, repeat, CONTEXT, CYCLES, root)
        with out.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record) + "\n")
        print(engine, rows, repeat, record["error"] or f"{record['wall_ms']:.2f} ms, gpu {record['gpu_ms']:.2f} ms, {record['digest']}", flush=True)
        failed += bool(record["error"])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
