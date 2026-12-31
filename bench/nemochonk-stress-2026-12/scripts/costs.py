#!/usr/bin/env python3
"""The time, the tokens and the secondary comparisons that summary.md cites. It applies no rule: decide.py does.

usage: costs.py     It prints the numbers. Python 3.9 and no dependency.

The answers of Flash-Next and Qwen4 to lcb-hard-100 come from benchmark-standard-2026-12: the time and the tokens from the original
records, and the right answers from lcb-hard-100-baseline.json, which has the corrected grader.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import decide  # noqa: E402
import stats  # noqa: E402  decide.py adds the path of tools/bench

RESULTS, STANDARD = decide.RESULTS, decide.STANDARD


def hundred(name: str, solved: list, ids: list) -> dict[str, dict]:
    """{problem: record} of one older run of lcb-hard-100, for example flashnext-r1."""
    arm, turn = name.rsplit("-", 1)
    rows = decide.read(STANDARD / f"{arm}-lcb-hard-{turn}.jsonl") + decide.read(STANDARD / f"{arm}-lcb-3531-{turn}.jsonl")
    found = {row["lcb_question_id"]: {**row, "correct": row["lcb_question_id"] in solved} for row in rows}
    return {q: found[q] for q in ids}


def total(rows: list[dict]) -> str:
    return (f"{sum(r['correct'] for r in rows) if 'correct' in rows[0] else '-'} right of {len(rows)}, {sum(r['elapsed_s'] for r in rows) / 3600:.2f} h, "
            f"{sum(r['completion_tokens'] for r in rows) / 1e6:.2f} M tokens, {sum(r['finish_reason'] == 'length' for r in rows)} cut")


def against(name: str, base: dict, cand: dict) -> None:
    keys = sorted(base, key=str)
    for field in ("elapsed_s", "completion_tokens"):
        ratio = stats.ratio_paired([base[k][field] for k in keys], [cand[k][field] for k in keys])
        print(f"  {name}, {field}: {ratio[0]:.2f} (95% {ratio[1]:.2f} to {ratio[2]:.2f}), {stats.word(interval=ratio)}")


def right(name: str, base: dict, cand: dict) -> None:
    found = decide.paired({k: bool(r["correct"]) for k, r in base.items()}, {k: bool(r["correct"]) for k, r in cand.items()})
    print(f"  {name}: {found['candidate']} against {found['base']}, {found['won']} only first, {found['lost']} only second, p = {found['p']:.4f}, {found['word']}")


def main() -> int:
    baseline = json.loads((STANDARD / "lcb-hard-100-baseline.json").read_text())["solved"]
    ids = json.loads((decide.BENCH.parent / "tools/local-llm-bench-m4-32gb/benchmarks/lcb-hard-100.json").read_text())["ids"]
    old = {name: hundred(name, solved, ids) for name, solved in baseline.items()}
    new = {row["lcb_question_id"]: row for row in decide.read(RESULTS / "nemochonk-lcb-100-r1.jsonl")}
    extra = {arm: {row["lcb_question_id"]: row for row in decide.read(RESULTS / f"{arm}-lcb-25-r1.jsonl")} for arm in decide.NAMES}
    code = {"nemochonk": {**new, **extra["nemochonk"]}, "flashnext": {**old["flashnext-r1"], **extra["flashnext"]}, "qwen4": {**old["qwen4-r1"], **extra["qwen4"]}}
    print("hard code, 125 problems")
    for arm, rows in code.items():
        print(f"  {decide.NAMES[arm]}: {total(list(rows.values()))}")
    for arm in decide.OTHERS:
        against(f"NemoChonk-Nano over {decide.NAMES[arm]}", code[arm], code["nemochonk"])
    print("  wrong for NemoChonk-Nano:", ", ".join(sorted(q for q, r in code["nemochonk"].items() if not r["correct"])))
    print("  wrong for all three:", ", ".join(sorted(q for q in code["nemochonk"] if not any(rows[q]["correct"] for rows in code.values()))))
    print("descriptive, no rule")
    right("lcb-hard-100, NemoChonk-Nano against round 2 of the driver", old["flashnext-r2"], new)
    right("lcb-hard-125, NemoChonk-Nano against round 2 of the driver in the 100", {**old["flashnext-r2"], **extra["flashnext"]}, code["nemochonk"])
    right("lcb-hard-125, the driver against Qwen4", code["qwen4"], code["flashnext"])
    facts = {arm: {row["question_num"]: row for row in decide.read(RESULTS / f"{arm}-omniscience-r1.jsonl")} for arm in decide.NAMES}
    print("rare facts, 660 questions")
    for arm, rows in facts.items():
        print(f"  {decide.NAMES[arm]}: {sum(r['elapsed_s'] for r in rows.values()) / 3600:.2f} h, {sum(r['completion_tokens'] for r in rows.values()) / 1e6:.2f} M tokens")
    for arm in decide.OTHERS:
        against(f"NemoChonk-Nano over {decide.NAMES[arm]}", facts[arm], facts["nemochonk"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
