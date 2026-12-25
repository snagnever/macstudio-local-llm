#!/usr/bin/env python3
"""Compare two arms question by question with the fixed grades of results/regrade-fixed/: right answers, only the first
right / only the second right, exact McNemar p, and the ratio of thinking tokens (second/first) with its 95% interval.
These comparisons decide nothing: the rules of decide.py compare each arm with nch only.

usage: compare_arms.py <first>:<second>...     (writes results/comparisons-fixed.json, prints markdown)
"""
from __future__ import annotations

import json
import sys

import decide as R

NAMES = {"gpqa": "GPQA", "livecodebench": "LiveCodeBench", "humaneval": "HumanEval", "total": "total"}


def rows_of(arm: str) -> tuple:
    old = R.S.load_battery(R.CONTROLS if arm == R.arms.CONTROL else R.HERE / "results", arm)
    fixed = R.fixed_battery(R.HERE, arm, old)
    if fixed is None:
        sys.exit(f"{arm}: no complete fixed grades in results/regrade-fixed/")
    return old, fixed[0]


def pairs(a: dict, b: dict) -> dict:
    out = {}
    for m in NAMES:
        keys = [k for k in a if k in b and m in ("total", k[0])]
        only_a = sum(bool(a[k]["correct"]) and not b[k]["correct"] for k in keys)
        only_b = sum(bool(b[k]["correct"]) and not a[k]["correct"] for k in keys)
        out[m] = {"n": len(keys), "first": sum(bool(a[k]["correct"]) for k in keys),
                  "second": sum(bool(b[k]["correct"]) for k in keys), "only_first": only_a, "only_second": only_b,
                  "p": round(R.S.mcnemar(only_a, only_b), 4)}
    return out


def main(argv: list) -> int:
    if not argv or any(p.count(":") != 1 for p in argv):
        print(__doc__, file=sys.stderr)
        return 64
    out = []
    print("| pair | suite | first | second | only first | only second | p | p, old grades |\n|---|---|---:|---:|---:|---:|---:|---:|")
    for spec in argv:
        a, b = spec.split(":")
        (old_a, new_a), (old_b, new_b) = rows_of(a), rows_of(b)
        fixed, old = pairs(new_a, new_b), pairs(old_a, old_b)
        think = [round(x, 3) for x in R.S.compare(old_a, old_b)["think"]]
        out.append({"first": a, "second": b, "fixed": fixed, "old": old, "think_ratio_ci95": think})
        for m, v in fixed.items():
            print(f"| {a}:{b} | {NAMES[m]} | {v['first']} | {v['second']} | {v['only_first']} | {v['only_second']} | {v['p']} | {old[m]['p']} |")
        print(f"| {a}:{b} | thinking ratio | | | | | {think[0]} [{think[1]}, {think[2]}] | |")
    (R.HERE / "results" / "comparisons-fixed.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
