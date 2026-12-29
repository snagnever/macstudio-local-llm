#!/usr/bin/env python3
"""Count the tests that each stored answer passes with the exact text and with the rule of the statement (LCB_RULES in bench2.py).
The first verdict of the campaign used it to find the invalid items: at that time bench2.py had the exact comparison only.

usage: check_items.py [ID...]     with the Python of the runner (BENCH_PYTHON in run-arm.sh) and HF_HUB_OFFLINE=1

It writes one JSON line per problem and answer to stdout: "exact" and "valid" are the numbers of tests that pass each comparison, and
"first_bad" is the first test that is not valid. It changes no grade. A problem without a rule gets the exact comparison only.
It runs the tests of LCB_INVALID_TESTS too.
"""
from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tools/local-llm-bench-m4-32gb/scripts"))
RUNS = ("flashnext-lcb-hard-r1", "flashnext-lcb-hard-r2", "qwen4-lcb-hard-r1")


def lines(text: str) -> list[str]:
    return [line.rstrip() for line in text.strip().split("\n")]


def check(name: str, question: dict, row: dict) -> dict:
    import bench2
    code, rule = bench2.extract_python_code(row["raw_response"]), bench2.LCB_RULES.get(question["question_id"])
    out = {"id": question["question_id"], "run": name, "tests": len(question["test_cases"]), "exact": 0, "valid": 0, "first_bad": None}
    if not code:
        return {**out, "first_bad": "no code"}
    for i, test in enumerate(question["test_cases"]):
        if test.get("testtype") == "functional":
            same, why = bench2._run_lcb_functional_test(code, test, question["fn_name"], question["starter_code"])
            good = same
        else:
            try:
                run = bench2._run_lcb_program(code, stdin=test["input"])
            except subprocess.TimeoutExpired:
                same, good, why = False, False, "timeout"
            else:
                same = run.returncode == 0 and lines(run.stdout) == lines(test["output"])
                good = same or bool(rule and run.returncode == 0 and bench2.lcb_rule_accepts(rule, test["input"], test["output"], run.stdout))
                why = "mismatch" if run.returncode == 0 else f"rc={run.returncode}: {run.stderr.strip()[-160:]}"
        out["exact"] += same
        out["valid"] += good
        if not good and out["first_bad"] is None:
            out["first_bad"] = f"test {i}: {why}"
    return out


def main(argv: list[str]) -> int:
    import bench2
    ids = set(argv or bench2.LCB_RULES)
    questions = [q for q in bench2.load_livecodebench_questions(100, difficulty="hard") if q["question_id"] in ids]
    jobs = []
    for name in RUNS:
        rows = {r["lcb_question_id"]: r for r in map(json.loads, (HERE.parent / f"results/{name}.jsonl").open())}
        jobs += [(name, q, rows[q["question_id"]]) for q in questions]
    with ThreadPoolExecutor(6) as pool:
        for out in pool.map(lambda job: check(*job), jobs):
            print(json.dumps(out), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
