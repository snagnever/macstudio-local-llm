#!/usr/bin/env python3
"""Write results/specialist/auto-outcomes.json for the stage D categories without blind pairs (rules.py input).

longctx: one outcome per question of ferry_probe.py (262144 and 393216) and repo_qa.py, chosen against k2:
  "tie" when both are right or both wrong, else the arm that is right. The wall of a task is the sum of
  elapsed_s of its questions; wall_*_s is the median over the three tasks (ferry-262144, ferry-393216, repo-qa).
vision: one outcome per item of vision_probe.py (receipts: total_ok; sketches: label_recall == 1), and
  wall_*_s is the median wall_s over the items.
usage: auto_outcomes.py [--results results]
"""
from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path


def outcome(chosen_ok: bool, base_ok: bool) -> str:
    return "tie" if chosen_ok == base_ok else ("chosen" if chosen_ok else "base")


def rows(path: Path, kind: str) -> list:
    return [r for r in map(json.loads, path.read_text().splitlines()) if r.get("record_type") == kind]


def longctx(res: Path) -> dict:
    lc = res / "longctx"
    tasks = [("ferry-{}-262144.jsonl", "ferry"), ("ferry-{}-393216.jsonl", "ferry"), ("repo-qa-{}.jsonl", "repo_qa")]
    outcomes, walls = [], {"chosen": [], "k2": []}
    for pattern, kind in tasks:
        c, b = rows(lc / pattern.format("chosen"), kind), rows(lc / pattern.format("k2"), kind)
        cb = {r["id"]: r for r in b}
        for r in c:
            outcomes.append(outcome(bool(r.get("correct")), bool(cb.get(r["id"], {}).get("correct"))))
        walls["chosen"].append(sum(r.get("elapsed_s") or 0 for r in c))
        walls["k2"].append(sum(r.get("elapsed_s") or 0 for r in b))
    return {"outcomes": outcomes, "wall_chosen_s": round(statistics.median(walls["chosen"]), 1),
            "wall_base_s": round(statistics.median(walls["k2"]), 1)}


def vision(res: Path) -> dict:
    def items(name):
        return {r["id"]: r for r in json.loads((res / "vision" / f"{name}.jsonl").read_text())["results"]}

    def ok(r):
        return bool(r.get("total_ok")) if r.get("kind") == "receipt" else r.get("label_recall") == 1.0

    c, b = items("chosen"), items("k2")
    outcomes = [outcome(ok(c[i]), ok(b[i])) for i in sorted(c) if i in b]
    return {"outcomes": outcomes, "wall_chosen_s": statistics.median(r["wall_s"] for r in c.values()),
            "wall_base_s": statistics.median(r["wall_s"] for r in b.values())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", type=Path, default=Path(__file__).resolve().parents[1] / "results")
    a = ap.parse_args(argv)
    out = {"longctx": longctx(a.results), "vision": vision(a.results)}
    dest = a.results / "specialist" / "auto-outcomes.json"
    dest.write_text(json.dumps(out, indent=1))
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
