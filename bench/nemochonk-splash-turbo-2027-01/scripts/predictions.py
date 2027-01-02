#!/usr/bin/env python3
"""Stage 1: how far each change moves the predictions of the next token. Python 3.9 (the rig's), no dependency.

usage: predictions.py <gsq|oq>
teacher-logits writes the logits of the same 258 positions of one text for each arm. KL is the mean of KL(reference || arm) in nats.
The noise is the same build with the prompt read in parts of 1,024 tokens. The reference is the build `turbo` on the GPU alone:
only that build has the options --ane and --command-rows. The logits are about 270 MB per arm, and they are deleted after the comparison.
One record per arm in results/predictions.jsonl. An arm that is there does not run again, but the reference does.
"""
from __future__ import annotations

import array
import json
import math
import subprocess
import sys
import tempfile
import time
from multiprocessing import Pool
from pathlib import Path

import arms
import decide
import splash_profile
import state

WINDOWS = ((16384, 128), (32768, 128))  # (end, rows): rows + 1 positions each
NOISE = ("turbo", ("--command-rows", "1024"))
RUNS = {"gsq": {"noise": NOISE, "p1706": ("p1706", ()), "st16": ("turbo", ("--state-format", "bf16")), "turbo": ("turbo", ("--ane", "on"))},
        "oq": {"noise": NOISE, "p1699": ("p1699", ()), "turbo": ("turbo", ("--ane", "on"))}}

REFERENCE_NAME = "Splash-turbo build, GPU alone"


def side(pack: str, arm: str) -> dict:
    """What the live page shows of a record: no rule reads it. The page does not permit an underscore."""
    name = {"noise": "No change, prompt read in smaller parts", "st16": "State in BF16"}.get(arm) or arms.NAMES[arm].replace("_", " ")
    return {"name": name, "group": arms.GROUPS[pack], "limit": decide.KL_LIMIT, **({"noise": True} if arm == "noise" else {})}


def kl(reference, other) -> float:
    """KL(reference || other) of two rows of logits, in nats."""
    tops = max(reference), max(other)
    p = [math.exp(v - tops[0]) for v in reference]
    sums = math.fsum(p), math.fsum(math.exp(v - tops[1]) for v in other)
    shift = (tops[1] + math.log(sums[1])) - (tops[0] + math.log(sums[0]))
    return math.fsum(w * (a - b) for w, a, b in zip(p, reference, other) if w > 1e-12) / sums[0] + shift


def row_pair(job) -> tuple[float, bool]:
    rows = []
    for path in job[:2]:
        values = array.array("f")
        with open(path, "rb") as file:
            file.seek(job[2] * job[3] * 4)
            values.fromfile(file, job[3])
        rows.append(values)
    return kl(*rows), rows[0].index(max(rows[0])) == rows[1].index(max(rows[1]))


def compare(reference: Path, other: Path, windows=WINDOWS) -> dict:
    jobs = []
    for end, rows in windows:
        pair = f"{reference}-{end}.f32", f"{other}-{end}.f32"
        sizes = {Path(path).stat().st_size for path in pair}
        if len(sizes) != 1 or min(sizes) % (4 * (rows + 1)):
            raise ValueError(f"the two files of the window {end} do not have the same rows")
        jobs += [(*pair, row, min(sizes) // (4 * (rows + 1))) for row in range(rows + 1)]
    with Pool(8) as pool:
        found = pool.map(row_pair, jobs, chunksize=8)
    values = sorted(v for v, _ in found)
    return {"positions": len(values), "kl": math.fsum(values) / len(values), "kl_median": values[len(values) // 2], "kl_max": values[-1],
            "same_first_choice": sum(same for _, same in found) / len(found)}


def command(pack_root, build: str, extra, out: Path) -> list[str]:
    home = arms.home(build)
    windows = [word for end, rows in WINDOWS for word in ("--window", f"{end}:{rows}")]
    return [str(home / "checks/teacher-logits"), str(home / "engine/splash.metallib"), str(pack_root), str(arms.CAMPAIGN / "scripts/kl-tokens.u32"), str(out), *windows, *extra]


def run(words: list[str], log: Path) -> str | None:
    done = subprocess.run(words, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(done.stdout, encoding="utf-8")
    return f"exit {done.returncode}: {done.stdout.strip()[-300:]}" if done.returncode else None


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in RUNS:
        print(__doc__, file=sys.stderr)
        return 64
    pack, out = argv[0], arms.RESULTS / "predictions.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    old = [json.loads(line) for line in out.read_text().splitlines()] if out.exists() else []
    seen, failed = {r["arm"] for r in old if r["pack"] == pack and not r["error"]}, 0
    root, logs = splash_profile.model_root(arms.PACKS[pack], arms.DRAFT), arms.LOGS / "predictions"
    logs.mkdir(parents=True, exist_ok=True)
    left = [name for name in RUNS[pack] if name not in seen]
    names = [side(pack, name)["name"] for name in left]
    state.announce("predictions", plan=names, current=REFERENCE_NAME, done=0)
    with tempfile.TemporaryDirectory(dir=logs) as folder:
        reference = Path(folder) / "reference"
        error = run(command(root, "turbo", (), reference), logs / f"{pack}-reference.log")
        if error:
            print("reference:", error, file=sys.stderr)
            return 1
        for done, name in enumerate(left):
            build, extra = RUNS[pack][name]
            state.announce("predictions", plan=names, current=names[done], done=done)
            record = {"record_type": "predictions", "pack": pack, "arm": name, "build": build, "options": list(extra), **side(pack, name), "wall_start": time.time()}
            path = Path(folder) / "arm"
            record["error"] = run(command(root, build, extra, path), logs / f"{pack}-{name}.log")
            record["wall_end"] = time.time()
            if not record["error"]:
                record.update(compare(reference, path))
            with out.open("a", encoding="utf-8") as file:
                file.write(json.dumps(record) + "\n")
            print(pack, name, record["error"] or f"KL {record['kl']:.6f}, same first choice {record['same_first_choice']:.3f}", flush=True)
            failed += bool(record["error"])
    state.announce("predictions", plan=names, current=None, done=len(left))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
