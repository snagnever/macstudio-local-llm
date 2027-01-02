#!/usr/bin/env python3
"""Stage 2: the time of one decode cycle with 1, 2, 4 and 8 fixed rows. Python 3.9 (the rig's), no dependency.

usage: cycles.py <gsq|oq> <repeat 1-4>    12 runs of about 1 min: 3 arms x 4 numbers of rows, and the arms change places in each repeat
       cycles.py <gsq|oq> smoke           one short run with 1 row, in logs/ only: does decode-profile open this model?
One record per run in results/cycles.jsonl, and the output in logs/cycles/. A run that is there does not run again.
"""
from __future__ import annotations

import json
import sys

import arms
import splash_profile
import state

CONTEXT, CYCLES, REPEATS = 32768, 64, 4
ORDERS = ((0, 1, 2), (2, 1, 0), (1, 2, 0), (0, 2, 1))


def plan(pack: str, repeat: int) -> list[tuple[str, int]]:
    return [(arms.CYCLE_ARMS[pack][i], rows) for rows in splash_profile.ROWS for i in ORDERS[repeat - 1]]


def words(pack_root, arm: str, rows: int, context: int = CONTEXT, cycles: int = CYCLES) -> list[str]:
    build, extra = arms.split(arm)
    return splash_profile.command(arms.home(build), pack_root, rows, context, cycles, arms.CAMPAIGN / "scripts/chat-tokens.txt", extra)


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in arms.PACKS or argv[1] not in ("smoke", "1", "2", "3", "4"):
        print(__doc__, file=sys.stderr)
        return 64
    pack, logs = argv[0], arms.LOGS / "cycles"
    root = splash_profile.model_root(arms.PACKS[pack], arms.DRAFT)
    if argv[1] == "smoke":
        record = splash_profile.run(words(root, "paired", 1, 2048, 8), logs / f"{pack}-smoke.log")
        print(json.dumps(record))
        return 1 if record["error"] else 0
    repeat, out = int(argv[1]), arms.RESULTS / "cycles.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    old = [json.loads(line) for line in out.read_text().splitlines()] if out.exists() else []
    seen = {(r["pack"], r["arm"], r["rows"], r["repeat"]) for r in old if not r["error"]}
    failed, runs = 0, plan(pack, repeat)
    names = [f"{arms.side(pack, arm)['name']}, {rows} rows" for arm, rows in runs]
    for done, (arm, rows) in enumerate(runs):
        if (pack, arm, rows, repeat) in seen:
            continue
        state.announce("runs", plan=names, current=names[done], done=done)
        record = {"pack": pack, "arm": arm, "rows": rows, "repeat": repeat, "context": CONTEXT, "cycles": CYCLES, **arms.side(pack, arm)}
        record.update(splash_profile.run(words(root, arm, rows), logs / f"{pack}-{arm}-rows{rows}-{repeat}.log"))
        with out.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record) + "\n")
        print(pack, arm, rows, repeat, record["error"] or f"{record['wall_ms']:.2f} ms, {record['digest']}", flush=True)
        failed += bool(record["error"])
    state.announce("runs", plan=names, current=None, done=len(runs))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
