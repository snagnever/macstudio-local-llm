#!/usr/bin/env python3
"""Check 50 grades of the judge by hand, without the model and without the grade of the judge.

usage: check_verdicts.py draw      write results/check-50-blind.md and results/check-50.json (which answers they are)
       check_verdicts.py compare   compare results/check-50-mine.json, {"1": "correct", ...}, with the judge

The 50 come from the three arms and the four grades in turns, with a fixed seed. The limit of the plan: at least 47 agree.
The first check failed (41 of 50). The user approved a second one on 2026-12-31, with the rules of plan.md, "Segunda conferência":

       check_verdicts.py hand [--missing]   write results/hand-blind.md and results/hand.json: every "partial" of the judge, and with
                                            --missing the answers that the judge did not grade. Their grades go to results/hand-mine.json,
                                            and decide.py uses them in place of the grade of the judge
       check_verdicts.py draw2     write results/check2-blind.md and results/check2.json: 50 other answers, with no choice by model or grade
       check_verdicts.py compare2  compare results/check2-mine.json with the judge, with the same limit

Exit 0 at least 47 agree, 1 fewer, 65 a grade of the check is missing or has another word.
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
SIZE, LIMIT, SEED, SEED_2 = 50, 47, 42, 43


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


def draw_second(grades: list[dict], seen: set, size: int = SIZE) -> list[dict]:
    """A simple random sample of the grades that the judge gave and that stay: no "partial", and no answer of the first check."""
    return random.Random(SEED_2).sample(sorted((r for r in grades if not r.get("by") and r["grade"] != "partial" and judge.key(r) not in seen), key=judge.key), size)


def by_hand(grades: list[dict], answers: list[dict], old: list[dict], missing: bool) -> list[dict]:
    """The answers to read by hand. The ones of `old` keep their number, and the new ones come after them in a random order."""
    graded, known = {judge.key(r) for r in grades}, {judge.key(r) for r in old}
    new = [{"arm": r["arm"], "question_num": r["question_num"], "why": "partial"} for r in grades if r["grade"] == "partial"]
    if missing:
        new += [{"arm": r["arm"], "question_num": r["question_num"], "why": "no grade"} for r in answers if judge.key(r) not in graded]
    new = sorted((r for r in new if judge.key(r) not in known), key=judge.key)
    random.Random(SEED_2).shuffle(new)
    return old + new


def blind(title: str, picked: list[dict], questions: dict) -> str:
    text = [f"# {title}", ""]
    for n, row in enumerate(picked, 1):
        source = questions[judge.key(row)]
        text += [f"## {n}", "", f"- **Question:** {source['question']}", f"- **Reference:** {source['expected_answer']}", f"- **Answer:** {source['raw_response'].strip()}", ""]
    return "\n".join(text)


def compare(picked: list[dict], mine: dict[str, str]) -> tuple[int, list[str]]:
    """The number of grades that agree, and one line for each one that does not."""
    odd = [n for n in map(str, range(1, len(picked) + 1)) if mine.get(n) not in judge.GRADES.values()]
    if odd:
        raise ValueError(f"no valid grade for {', '.join(odd)}")
    lines = [f"{n}: {row['arm']} question {row['question_num']}: the judge says {row['grade']}, the person says {mine[str(n)]}"
             for n, row in enumerate(picked, 1) if row["grade"] != mine[str(n)]]
    return len(picked) - len(lines), lines


def main(argv: list[str]) -> int:
    answers = judge.answers(sorted(RESULTS.glob("*-omniscience-r1.jsonl")))
    questions = {judge.key(row): row for row in answers}
    if argv in (["hand"], ["hand", "--missing"]):
        path = RESULTS / "hand.json"
        picked = by_hand(judge.read(GRADES), answers, json.loads(path.read_text()) if path.exists() else [], "--missing" in argv)
        path.write_text(json.dumps(picked, indent=1) + "\n")
        (RESULTS / "hand-blind.md").write_text(blind("Answers to read by hand, without the model", picked, questions), encoding="utf-8")
        print(f"{len(picked)} answers")
        return 0
    if argv == ["draw2"]:
        picked = draw_second(judge.read(GRADES), {judge.key(row) for row in json.loads((RESULTS / "check-50.json").read_text())})
        (RESULTS / "check2.json").write_text(json.dumps([{k: row[k] for k in ("arm", "question_num", "grade")} for row in picked], indent=1) + "\n")
        (RESULTS / "check2-blind.md").write_text(blind("50 other answers, without the model and without the grade", picked, questions), encoding="utf-8")
        return 0
    if argv == ["draw"]:
        picked = draw(judge.read(GRADES))
        (RESULTS / "check-50.json").write_text(json.dumps([{k: row[k] for k in ("arm", "question_num", "grade")} for row in picked], indent=1) + "\n")
        text = ["# 50 answers, without the model and without the grade", ""]
        for n, row in enumerate(picked, 1):
            source = questions[judge.key(row)]
            text += [f"## {n}", "", f"- **Question:** {source['question']}", f"- **Reference:** {source['expected_answer']}", f"- **Answer:** {row['answer']}", ""]
        (RESULTS / "check-50-blind.md").write_text("\n".join(text), encoding="utf-8")
        return 0
    if argv in (["compare"], ["compare2"]):
        name = "check-50" if argv == ["compare"] else "check2"
        try:
            agree, lines = compare(json.loads((RESULTS / f"{name}.json").read_text()), json.loads((RESULTS / f"{name}-mine.json").read_text()))
        except ValueError as error:
            print(f"check_verdicts: {error}", file=sys.stderr)
            return 65
        print("\n".join([f"{agree} agree, the limit is {LIMIT}", *lines]))
        return 0 if agree >= LIMIT else 1
    print(__doc__)
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
