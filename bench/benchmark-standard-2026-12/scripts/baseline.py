#!/usr/bin/env python3
"""Write the baseline of the list lcb-hard-100: the result of each problem, for each round of the two arms.

usage: baseline.py [--check]   write results/lcb-hard-100-baseline.json, or exit 1 when the stored file is another

99 results come from results/regraded/, and the one of 3531 from results/<arm>-lcb-3531-r<N>.jsonl. 3531 replaced abc355_e on
2026-12-29, after the decision of the campaign. The rules are applied again to the new list as information: decision.md stays.
A later campaign compares its records with "solved": it has the problems that each round got right. The file has no time and no
token fields, because the campaign tracker would count the answers twice.
"""
from __future__ import annotations

import json
import sys

import decide

RESULTS = decide.HERE.parent / "results"
LIST = json.loads(decide.HARD.read_text(encoding="utf-8"))


def replace(sides: dict, folder) -> dict:
    """The rounds with the answers of the present list, in its order."""
    out = {r["out"]: r["in"] for r in LIST["replaced"]}
    new = {}
    for arm, rounds in sides.items():
        new[arm] = []
        for number, rows in enumerate(rounds, 1):
            extra = [r for problem in out.values() for r in decide.stats.read([folder / f"{arm}-lcb-{problem}-r{number}.jsonl"])]
            by_id = {decide.item(r): r for r in rows + extra}
            new[arm].append([by_id[i] for i in LIST["ids"]])
    return new


def baseline(sides: dict) -> dict:
    d = decide.decide("lcb-hard", sides, {})
    names = {f"{arm}-r{n}": rows for arm, rounds in sides.items() for n, rows in enumerate(rounds, 1)}
    right = {name: {decide.item(r) for r in rows if r["correct"]} for name, rows in names.items()}
    return {
        "list": LIST["name"], "problems": len(LIST["ids"]), "engine": "Splash 1.9.2",
        "arms": {arm: title.replace("`", "") for arm, (title, _) in decide.ARMS.items()},
        "score": {name: len(ids) for name, ids in right.items()},
        "round_hours": {name: round(decide.hours(rows), 2) for name, rows in names.items()},
        "difference_points": [round(100 * v, 1) for v in d["difference"]], "mcnemar": d["mcnemar"], "changed": d["changed"], "rules": d["rules"],
        "areas": {area: {"problems": len(ids), **{name: len(got & set(ids)) for name, got in right.items()}} for area, ids in LIST["areas"].items()},
        "solved": {name: [i for i in LIST["ids"] if i in got] for name, got in right.items()},
    }


def main(argv: list[str]) -> int:
    sides, bad = decide.load(RESULTS, "lcb-hard")
    bad = bad or decide.with_regrade(sides, RESULTS / "regraded")
    if bad:
        print("baseline: " + "\n  ".join(bad), file=sys.stderr)
        return 66
    text = json.dumps(baseline(replace(sides, RESULTS)), indent=1) + "\n"
    path = RESULTS / "lcb-hard-100-baseline.json"
    if "--check" in argv:
        return int(not path.exists() or path.read_text(encoding="utf-8") != text)
    path.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
