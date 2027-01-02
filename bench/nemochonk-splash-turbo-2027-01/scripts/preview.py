#!/usr/bin/env python3
"""A first look at the time of one decode cycle, asked for by the user on 2027-01-01 while another campaign downloads. Python 3.9 (the rig's).

usage: preview.py <pid of the download>
It is not a stage of plan.md: no rule reads results/preview.jsonl, and stage 2 measures everything again. The download loads the
computer, so a small difference here means nothing. No run starts after the download ends. Each run takes about 1 min.
"""
from __future__ import annotations

import json
import subprocess
import sys

import arms
import cycles
import splash_profile

ARMS = (("gsq", "paired"), ("gsq", "all"), ("oq", "base"), ("oq", "all"), ("gsq", "p1706"), ("gsq", "paired-st16"), ("oq", "paired"), ("oq", "p1699"))


def downloading(pid: str) -> bool:
    return "hf download" in subprocess.run(["ps", "-o", "command=", "-p", pid], stdout=subprocess.PIPE, text=True).stdout


def main(pid: str) -> int:
    failed = 0
    for repeat, rows, order in ((1, 2, ARMS), (1, 4, ARMS[::-1]), (2, 2, ARMS[::-1]), (2, 4, ARMS)):
        for pack, arm in order:
            if not downloading(pid):
                print("the download ended: no more runs")
                return 1 if failed else 0
            root = splash_profile.model_root(arms.PACKS[pack], arms.DRAFT)
            record = {"pack": pack, "arm": arm, "rows": rows, "repeat": repeat, "context": cycles.CONTEXT, "cycles": cycles.CYCLES, "during_download": True, **arms.side(pack, arm)}
            record.update(splash_profile.run(cycles.words(root, arm, rows), arms.LOGS / "preview" / f"{pack}-{arm}-rows{rows}-{repeat}.log"))
            arms.RESULTS.mkdir(exist_ok=True)
            with (arms.RESULTS / "preview.jsonl").open("a", encoding="utf-8") as file:
                file.write(json.dumps(record) + "\n")
            print(pack, arm, rows, repeat, record["error"] or f"{record['wall_ms']:.2f} ms, {record['digest']}", flush=True)
            failed += bool(record["error"])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) == 2 else 64)
