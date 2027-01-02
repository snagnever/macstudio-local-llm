#!/usr/bin/env python3
"""Time of one decode cycle of a Splash build, with decode-profile of its source. Python 3.9 (the rig's) and no dependency.

It is a module: the script of a campaign has the arms and the order of the runs. deploy_splash.sh puts decode-profile in the
folder checks/ of each build. Each run loads the model again, so no server can run at the same time.

model_root(pack, draft)   the prepared folder of Splash that holds this pack and this draft. A first start of the server makes it
command(...)              the words of one run
run(words, log)           run it, keep its output in `log`, and return the record: wall_start, wall_end, error and the numbers

Measure 1, 2, 4 and 8 rows. nemochonk-splash-kernels-2027-01 measured 4 and 8 only, and its filter refused a build that writes 5% faster.
"""
from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path
from typing import Iterable

MODELS = Path(os.environ.get("SPLASH_MODELS", Path.home() / "Library/Application Support/Splash/models")) / ".selections"
ROWS = (1, 2, 4, 8)


def model_root(pack: str, draft: str) -> Path:
    """pack: a part of the real path of the first weight file. draft: a part of the real path of the draft."""
    for folder in sorted(MODELS.iterdir()):
        link = folder / "draft/model.safetensors"
        if not link.is_symlink() or draft not in os.readlink(link):
            continue
        if any(f.is_symlink() and pack in os.readlink(f) for f in (folder / "target").iterdir()):
            return folder
    raise SystemExit(f"splash_profile: no prepared model in {MODELS} has {pack} and {draft}. Start the server once with them")


def command(home: Path, root: Path, rows: int, context: int, cycles: int, chat_tokens: Path, extra: Iterable[str] = ()) -> list[str]:
    return [str(home / "checks/decode-profile"), str(home / "engine/splash.metallib"), str(root), "--prompt-tokens", str(context),
            "--cycles", str(cycles), "--widths", "1", "--step-rows", str(rows), "--attribute", "off", "--chat-tokens", str(chat_tokens), *extra]


def read(text: str) -> dict:
    """The numbers of one run. wall_ms is the mean time of a cycle: the time per token by the tokens per cycle.
    steps_ms is the GPU time of each cycle, in order. The live page draws it, and it is left out when the output does not have it."""
    gpu = re.search(r"mean fused gpu ([\d.]+) ms", text)
    line = re.search(r"([\d.]+) tokens per cycle, ([\d.]+) wall ms per token", text)
    digest = re.search(r"output digest ([0-9a-f]{16})", text)
    steps = re.search(r"fused gpu ms in order:([ \d.]+)", text)
    if not (gpu and line and digest):
        raise ValueError("the output of decode-profile has no result")
    return {"gpu_ms": float(gpu[1]), "wall_ms": float(line[1]) * float(line[2]), "tokens_per_cycle": float(line[1]), "digest": digest[1],
            **({"steps_ms": [float(v) for v in steps[1].split()]} if steps else {})}


def run(words: list[str], log: Path) -> dict:
    record = {"record_type": "profile", "command": words, "wall_start": time.time()}
    done = subprocess.run(words, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    record.update(wall_end=time.time(), exit_code=done.returncode, error=None)
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(done.stdout, encoding="utf-8")
    try:
        if done.returncode:
            raise ValueError(f"exit {done.returncode}: {done.stdout.strip()[-300:]}")
        record.update(read(done.stdout))
    except ValueError as error:
        record["error"] = str(error)
    return record
