#!/usr/bin/env python3
"""Check 50 grades of the judge by hand, without the model and without the grade of the judge.

usage: check_verdicts.py draw      write results/check-50-blind.md and results/check-50.json (which answers they are)
       check_verdicts.py compare   compare results/check-50-mine.json, {"1": "correct", ...}, with the judge

The 50 come from the three arms and the four grades in turns, with a fixed seed. The limit of the plan: at least 47 agree.
Exit 0 at least 47 agree, 1 fewer, 65 a grade of the person is missing or has another word.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge  # noqa: E402

RESULTS = Path(__file__).resolve().parents[1] / "results"
GRADES = RESULTS / "omniscience-grades.jsonl"
SIZE, LIMIT, SEED = 50, 47, 42


def draw(grades: list[dict], size: int = SIZE) -> list[dict]:
    """One answer of each arm and grade in turns, until there are enough. A text comes once. Grades that no judge gave are out."""
    rng, cells = random.Random(SEED), {}
    for row in sorted((r for r in grades if not r.get("by")), key=judge.key):
        cells.setdefault((row["arm"], row["grade"]), []).append(row)
    for rows in cells.values():
        rng.shuffle(rows)
    picked: list[dict] = []
    while len(picked) < size and any(cells.values()):
        for cell in sorted(cells):
            if cells[cell] and len(picked) < size:
                picked.append(cells[cell].pop())
    rng.shuffle(picked)
    return picked


def compare(picked: list[dict], mine: dict[str, str]) -> tuple[int, list[str]]:
    """The number of grades that agree, and one line for each one that does not."""
    odd = [n for n in map(str, range(1, len(picked) + 1)) if mine.get(n) not in judge.GRADES.values()]
    if odd:
        raise ValueError(f"no valid grade for {', '.join(odd)}")
    lines = [f"{n}: {row['arm']} question {row['question_num']}: the judge says {row['grade']}, the person says {mine[str(n)]}"
             for n, row in enumerate(picked, 1) if row["grade"] != mine[str(n)]]
    return len(picked) - len(lines), lines


def main(argv: list[str]) -> int:
    if argv == ["draw"]:
        picked = draw(judge.read(GRADES))
        questions = {judge.key(row): row for row in judge.answers(sorted(RESULTS.glob("*-omniscience-r1.jsonl")))}
        (RESULTS / "check-50.json").write_text(json.dumps([{k: row[k] for k in ("arm", "question_num", "grade")} for row in picked], indent=1) + "\n")
        text = ["# 50 answers, without the model and without the grade", ""]
        for n, row in enumerate(picked, 1):
            source = questions[judge.key(row)]
            text += [f"## {n}", "", f"- **Question:** {source['question']}", f"- **Reference:** {source['expected_answer']}", f"- **Answer:** {row['answer']}", ""]
        (RESULTS / "check-50-blind.md").write_text("\n".join(text), encoding="utf-8")
        return 0
    if argv == ["compare"]:
        try:
            agree, lines = compare(json.loads((RESULTS / "check-50.json").read_text()), json.loads((RESULTS / "check-50-mine.json").read_text()))
        except ValueError as error:
            print(f"check_verdicts: {error}", file=sys.stderr)
            return 65
        print("\n".join([f"{agree} agree, the limit is {LIMIT}", *lines]))
        return 0 if agree >= LIMIT else 1
    print(__doc__)
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
