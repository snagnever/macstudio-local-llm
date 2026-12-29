#!/usr/bin/env python3
"""Find the tests of lcb-hard that a person must read: a wrong test rejects answers that pass almost all the other tests.

usage: suspect_tests.py --out FILE [--jobs N]   run each stored answer on every test of its problem, then each timeout again alone
       suspect_tests.py --report FILE           list the suspect tests of a stored FILE

Use the Python of the runner (BENCH_PYTHON in run-arm.sh) and HF_HUB_OFFLINE=1. The grader is the one of bench2.py, with its rules
(LCB_RULES), but no test is skipped and the first failure does not stop the answer. An answer with no code or with finish_reason
"length" is skipped. FILE has one line per answer: "fails" is {test: mismatch, error or timeout}, and "alone" is the second result of
each timeout, with nothing else in parallel.

Group 1: two or more answers fail the test, and each of them fails at most two tests. Method: https://github.com/guregodevo/memdoor/pull/380
Group 2: the test is the only failure of one answer.
A suspect test is not a wrong test. It is invalid only with a proof from the statement.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tools/local-llm-bench-m4-32gb/scripts"))
import bench2  # noqa: E402

RUNS = ("flashnext-lcb-hard-r1", "flashnext-lcb-hard-r2", "qwen4-lcb-hard-r1")
MOST_FAILURES = 2


def one_test(code: str, question: dict, number: int) -> str:
    test = question["test_cases"][number]
    if test.get("testtype", question.get("testtype")) == "functional":
        ok, reason = bench2._run_lcb_functional_test(code, test, question["fn_name"], question["starter_code"])
    else:
        ok, reason = bench2._run_lcb_stdin_test(code, test, bench2.LCB_RULES.get(question["question_id"]))
    return "ok" if ok else reason if reason in ("mismatch", "timeout") else "error"


def run_all(name: str, question: dict, row: dict) -> dict:
    out = {"id": row["lcb_question_id"], "run": name, "tests": len(question["test_cases"])}
    code = bench2.extract_python_code(row.get("raw_response") or "")
    if row.get("finish_reason") == "length" or not code:
        return {**out, "skipped": "truncated" if row.get("finish_reason") == "length" else "no code"}
    start = time.time()
    results = {str(n): one_test(code, question, n) for n in range(out["tests"])}
    return {**out, "fails": {n: r for n, r in results.items() if r != "ok"}, "wall_start": start, "wall_end": time.time()}


def suspects(rows: list[dict], known: dict) -> tuple[list[dict], list[dict]]:
    """The two groups. The tests in `known` ({problem: tests}) are out of the count, and so is a timeout that passes alone."""
    failed: dict[str, dict[str, set]] = {}
    for row in rows:
        alone = row.get("alone", {})
        failed.setdefault(row["id"], {})[row["run"]] = {int(n) for n in row.get("fails", {}) if alone.get(n) != "ok"} - set(known.get(row["id"], ()))
    groups: tuple[list, list] = ([], [])
    for problem, runs in failed.items():
        for test in sorted(set().union(*runs.values())):
            near = [run for run, tests in runs.items() if test in tests and len(tests) <= MOST_FAILURES]
            only = [run for run, tests in runs.items() if tests == {test}]
            if len(near) >= 2:
                groups[0].append({"id": problem, "test": test, "runs": near})
            if only:
                groups[1].append({"id": problem, "test": test, "runs": only})
    return groups


def report(rows: list[dict]) -> None:
    for title, known in (("with every test", {}), ("without the tests of LCB_INVALID_TESTS", bench2.LCB_INVALID_TESTS)):
        for number, group in enumerate(suspects(rows, known), 1):
            print(f"group {number}, {title}: {len(group)}")
            for s in group:
                print(f"  {s['id']} test {s['test']}: {', '.join(s['runs'])}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--out", type=Path)
    action.add_argument("--report", type=Path)
    parser.add_argument("--jobs", type=int, default=3)
    a = parser.parse_args(argv)
    if a.report:
        report([json.loads(line) for line in a.report.read_text(encoding="utf-8").splitlines()])
        return 0
    questions = {q["question_id"]: q for q in bench2.load_livecodebench_questions(100, difficulty="hard")}
    stored = [(name, row) for name in RUNS for row in map(json.loads, (HERE.parent / f"results/{name}.jsonl").open(encoding="utf-8"))]
    with ThreadPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(lambda job: run_all(job[0], questions[job[1]["lcb_question_id"]], job[1]), stored))
    for row, (_, source) in zip(rows, stored):
        late = [n for n, why in row.get("fails", {}).items() if why == "timeout"]
        if late:
            code = bench2.extract_python_code(source["raw_response"])
            row["alone"] = {n: one_test(code, questions[row["id"]], int(n)) for n in late}
    a.out.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    report(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
