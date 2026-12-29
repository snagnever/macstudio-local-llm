#!/usr/bin/env python3
"""Check the answers to the problems of lcb-hard that accept more than one right output. bench2.py compares the exact text, so it
marks a valid answer as wrong. This script runs each stored answer on all the tests and applies the rule of the statement.

usage: check_items.py [ID...]     with the Python of the runner (BENCH_PYTHON in run-arm.sh) and HF_HUB_OFFLINE=1

It writes one JSON line per problem and answer to stdout: "exact" and "valid" are the numbers of tests that pass each comparison, and
"first_bad" is the first test that is not valid. It changes no grade. A problem without a rule here gets the exact comparison only.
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


def ints(text: str) -> list[int]:
    return [int(w) for w in text.split()]


def books(given: str, want: str, got: str) -> bool:
    """abc315_e: the same books, and each one after the books that it needs."""
    rows = [ints(line)[1:] for line in given.strip().split("\n")[1:]]
    order = ints(got)
    place = {book: i for i, book in enumerate(order)}
    return len(place) == len(order) and set(order) == set(ints(want)) and \
        all(place.get(need, len(order)) < i for i, book in enumerate(order) for need in rows[book - 1])


def ratio(given: str, want: str, got: str) -> bool:
    """abc324_f: relative or absolute error of 1e-9."""
    a, b = float(want), float(got)
    return abs(a - b) <= 1e-9 * max(1.0, abs(a))


def restricted_sum(given: str, want: str, got: str) -> bool:
    """abc396_e: every XOR holds, and the sum is the minimum of the expected answer."""
    data, a, best = ints(given), ints(got), ints(want)
    n, m = data[:2]
    if best == [-1] or a == [-1]:
        return a == best
    rows = zip(data[2::3], data[3::3], data[4::3])
    return len(a) == n and min(a) >= 0 and sum(a) == sum(best) and all(a[x - 1] ^ a[y - 1] == z for x, y, z in list(rows)[:m])


def grid(given: str, want: str, got: str) -> bool:
    """arc181_c: the rows in the order P and the columns in the order Q, strictly increasing."""
    n, *rest = ints(given)
    p, q, rows = rest[:n], rest[n:2 * n], got.split()
    if len(rows) != n or any(len(r) != n or set(r) - {"0", "1"} for r in rows):
        return False
    columns = ["".join(c) for c in zip(*rows)]
    return all(rows[a - 1] < rows[b - 1] for a, b in zip(p, p[1:])) and all(columns[a - 1] < columns[b - 1] for a, b in zip(q, q[1:]))


def triple(given: str, want: str, got: str) -> bool:
    """arc185_c: i < j < k and the sum is X. -1 only when the expected answer is -1."""
    data, t = ints(given), ints(got)
    if t == [-1] or ints(want) == [-1]:
        return t == ints(want)
    n, x, a = data[0], data[1], data[2:]
    return len(t) == 3 and 1 <= t[0] < t[1] < t[2] <= n and sum(a[i - 1] for i in t) == x


def cover(given: str, want: str, got: str) -> bool:
    """arc190_a: the operations cover all cells at the minimum cost of the expected answer."""
    data, out, best = ints(given), ints(got), ints(want)
    if out == [-1] or best == [-1]:
        return out == best
    n, m = data[:2]
    ops, marks = out[1:], [0] * (n + 2)
    if out[0] != best[0] or len(ops) != m or set(ops) - {0, 1, 2} or sum(o > 0 for o in ops) != out[0]:
        return False
    for i, op in enumerate(ops):
        low, high = data[2 + 2 * i], data[3 + 2 * i]
        for a, b in {0: [], 1: [(low, high)], 2: [(1, low - 1), (high + 1, n)]}[op]:
            if a <= b:
                marks[a] += 1
                marks[b + 1] -= 1
    total = 0
    for i in range(1, n + 1):
        total += marks[i]
        if total <= 0:
            return False
    return True


def order(given: str, want: str, got: str) -> bool:
    """arc191_c: the multiplicative order of A modulo M is N."""
    numbers, rows = ints(given)[1:], [ints(line) for line in got.strip().split("\n")]
    if len(rows) != len(numbers):
        return False
    for n, row in zip(numbers, rows):
        if len(row) != 2 or not all(1 <= v <= 10 ** 18 for v in row):
            return False
        a, m = row
        primes, left, d = [], n, 2
        while d * d <= left:
            if left % d == 0:
                primes.append(d)
                while left % d == 0:
                    left //= d
            d += 1
        primes += [left] if left > 1 else []
        if (pow(a, n, m) - 1) % m or any((pow(a, n // p, m) - 1) % m == 0 for p in primes):
            return False
    return True


RULES = {"abc315_e": books, "abc324_f": ratio, "abc396_e": restricted_sum, "arc181_c": grid, "arc185_c": triple,
         "arc190_a": cover, "arc191_c": order}


def lines(text: str) -> list[str]:
    return [line.rstrip() for line in text.strip().split("\n")]


def valid(rule, test: dict, got: str) -> bool:
    try:
        return rule(test["input"], test["output"], got)
    except (ValueError, IndexError):  # the answer has another format
        return False


def check(name: str, question: dict, row: dict) -> dict:
    import bench2
    code, rule = bench2.extract_python_code(row["raw_response"]), RULES.get(question["question_id"])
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
                good = same or bool(rule and run.returncode == 0 and valid(rule, test, run.stdout))
                why = "mismatch" if run.returncode == 0 else f"rc={run.returncode}: {run.stderr.strip()[-160:]}"
        out["exact"] += same
        out["valid"] += good
        if not good and out["first_bad"] is None:
            out["first_bad"] = f"test {i}: {why}"
    return out


def main(argv: list[str]) -> int:
    import bench2
    ids = set(argv or RULES)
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
