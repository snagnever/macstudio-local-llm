#!/usr/bin/env python3
"""Check every test of lcb-hard-extra-25: the input against the constraints of the statement, and the expected output with a solution
that Claude wrote for this check (lcb_solutions/). No model answered anything.

usage: check_extra.py [--write]   exit 0 when every test passes both checks, 1 when not

Use the Python of the runner (BENCH_PYTHON in run-arm.sh) and HF_HUB_OFFLINE=1. It takes about 20 s. --write saves
results/lcb-extra-check.json. A solution runs in the grader, so its time also shows that Python is fast enough.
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

LIST = "lcb-hard-extra-25"
BIG = 2 * 10**5


class Broken(Exception):
    pass


def need(ok, constraint: str) -> None:
    if not ok:
        raise Broken(constraint)


class Input:
    """The words of a stdin input, in order."""

    def __init__(self, text: str):
        self.words, self.at = text.split(), 0

    def word(self) -> str:
        need(self.at < len(self.words), "the input ends too early")
        self.at += 1
        return self.words[self.at - 1]

    def int(self, low: int, high: int, name: str) -> int:
        word = self.word()
        need(word.lstrip("-").isdigit() and low <= int(word) <= high, f"{low} <= {name} <= {high}")
        return int(word)

    def ints(self, count: int, low: int, high: int, name: str) -> list[int]:
        return [self.int(low, high, name) for _ in range(count)]


def connected(n: int, edges, start: int = 1, directed: bool = False) -> set[int]:
    near: dict[int, list[int]] = {}
    for u, v in edges:
        near.setdefault(u, []).append(v)
        if not directed:
            near.setdefault(v, []).append(u)
    seen, stack = {start}, [start]
    while stack:
        for v in near.get(stack.pop(), ()):
            if v not in seen:
                seen.add(v)
                stack.append(v)
    return seen


def permutation(values, name: str) -> None:
    need(sorted(values) == list(range(1, len(values) + 1)), f"{name} is a permutation")


def _3527(colors, queries):
    n = len(colors)
    need(4 <= n <= 5 * 10**4 and set(colors) <= {0, 1}, "4 <= colors.length <= 50000, and the colors are 0 or 1")
    need(1 <= len(queries) <= 5 * 10**4, "1 <= queries.length <= 50000")
    for q in queries:
        need(len(q) == 2 and q[0] == 1 and 3 <= q[1] <= n - 1 or len(q) == 3 and q[0] == 2 and 0 <= q[1] < n and q[2] in (0, 1), "the query is valid")


def _3688(nums):
    need(1 <= len(nums) <= 10**5 and all(abs(v) <= 10**6 for v in nums), "1 <= nums.length <= 100000 and |nums[i]| <= 1000000")


def abc319_e(i):
    n = i.int(2, 10**5, "N")
    i.ints(2, 1, 10**9, "X and Y")
    for _ in range(n - 1):
        i.int(1, 8, "P_i"), i.int(1, 10**9, "T_i")
    i.ints(i.int(1, BIG, "Q"), 0, 10**9, "q_i")


def abc367_g(i):
    n = i.int(1, BIG, "N")
    i.int(1, 100, "M"), i.int(1, BIG, "K"), i.ints(n, 0, 2**20 - 1, "A_i")


def abc370_g(i):
    i.int(1, 10**10, "N"), i.int(1, 10**5, "M")


def abc372_f(i):
    n, m = i.int(2, BIG, "N"), i.int(0, 50, "M")
    i.int(1, BIG, "K")
    edges = [(v, v % n + 1) for v in range(1, n + 1)] + [tuple(i.ints(2, 1, n, "X_i and Y_i")) for _ in range(m)]
    need(all(u != v for u, v in edges) and len(set(edges)) == n + m, "the edges are distinct and have two ends")


def abc376_f(i):
    n, q = i.int(3, 3000, "N"), i.int(1, 3000, "Q")
    for _ in range(q):
        need(i.word() in "LR", "H_i is L or R")
        i.int(1, n, "T_i")


def prime(p: int) -> bool:
    return p > 1 and all(p % d for d in range(2, int(p**0.5) + 1))


def abc378_g(i):
    a, b = i.int(2, 60, "A"), i.int(2, 60, "B")
    need(a * b <= 120, "AB <= 120")
    need(prime(i.int(10**8, 10**9, "M")), "M is prime")


def abc388_f(i):
    n, m, a = i.int(2, 10**12, "N"), i.int(0, 2 * 10**4, "M"), i.int(1, 20, "A")
    i.int(a, 20, "B")
    last = 1
    for _ in range(m):
        last = i.int(i.int(last + 1, n - 1, "L_i"), n - 1, "R_i")


def abc397_g(i):
    n, m = i.int(2, 30, "N"), i.int(1, 100, "M")
    i.int(1, m, "K")
    edges = [i.ints(2, 1, n, "u and v") for _ in range(m)]
    need(all(u != v for u, v in edges) and n in connected(n, edges, directed=True), "u != v, and N is reachable from 1")


def arc181_d(i):
    n = i.int(2, BIG, "N")
    permutation(i.ints(n, 1, n, "P_i"), "P")
    a = i.ints(i.int(1, BIG, "M"), 2, n, "A_i")
    need(a == sorted(a), "A_i <= A_(i+1)")


def arc182_d(i):
    n, m = i.int(2, BIG, "N"), i.int(2, 10**6, "M")
    for name in "AB":
        row = i.ints(n, 0, m - 1, name)
        need(all(x != y for x, y in zip(row, row[1:])), f"two neighbours of {name} differ")


def arc182_e(i):
    n, m = i.int(1, 10**5, "N"), i.int(1, 10**9, "M")
    i.int(0, m - 1, "C"), i.int(1, 10**9, "K"), i.ints(n, 0, m - 1, "A_i")


def arc183_b(i):
    total = 0
    for _ in range(i.int(1, 125000, "T")):
        n = i.int(2, 250000, "N")
        total += n
        i.int(1, n - 1, "K"), i.ints(2 * n, 1, n, "A_i and B_i")
    need(total <= 250000, "the sum of N <= 250000")


def arc184_d(i):
    n = i.int(1, 300, "N")
    xy = i.ints(2 * n, 1, n, "X_i and Y_i")
    permutation(xy[::2], "X"), permutation(xy[1::2], "Y")


def arc185_d(i):
    i.ints(2, 1, BIG, "N and M")


def arc186_a(i):
    n = i.int(2, 30, "N")
    q = i.int(1, n * n + 1, "Q")
    need(len(set(i.ints(q, 0, n * n, "K_i"))) == q, "the K_i are distinct")


def arc186_b(i):
    stack = []
    for k in range(1, i.int(1, 3 * 10**5, "N") + 1):
        left = i.int(0, k - 1, "A_i")
        while stack and stack[-1] > left:
            stack.pop()
        need(not left or stack and stack[-1] == left, "a permutation exists")
        stack.append(k)


def arc188_c(i):
    n = i.int(2, BIG, "N")
    m, pairs = i.int(0, min(BIG, n * (n - 1)), "M"), set()
    for _ in range(m):
        a, b = i.ints(2, 1, n, "A_i and B_i")
        need(a != b, "A_i != B_i")
        pairs.add((a, b))
        i.int(0, 1, "C_i")
    need(len(pairs) == m, "the pairs are distinct")


def arc191_d(i):
    n = i.int(2, BIG, "N")
    m = i.int(n - 1, min(n * (n - 1) // 2, BIG), "M")
    s, t = i.ints(2, 1, n, "S and T")
    edges = [tuple(i.ints(2, 1, n, "u_i and v_i")) for _ in range(m)]
    need(s != t and all(u < v for u, v in edges) and len(set(edges)) == m, "S != T, u < v, and the graph is simple")
    need(len(connected(n, edges)) == n, "the graph is connected")


def arc192_e(i):
    w, h = i.ints(2, 0, 10**6, "W and H")
    left = i.int(0, w, "L")
    right = i.int(left, w, "R")
    low = i.int(0, h, "D")
    need((right - left + 1) * (i.int(low, h, "U") - low + 1) < (w + 1) * (h + 1), "there is one block or more")


def arc193_b(i):
    n, s = i.int(3, 10**6, "N"), i.word()
    need(len(s) == n and set(s) <= set("01"), "s has N characters 0 or 1")


def arc194_c(i):
    n = i.int(1, BIG, "N")
    i.ints(2 * n, 0, 1, "A_i and B_i"), i.ints(n, 1, 10**6, "C_i")


def arc196_a(i):
    i.ints(i.int(2, 3 * 10**5, "N"), 1, 10**9, "A_i")


def arc196_d(i):
    n, m, q = i.int(3, 4 * 10**5, "N"), i.int(1, BIG, "M"), i.int(1, BIG, "Q")
    trips = [tuple(i.ints(2, 1, n, "S_i and T_i")) for _ in range(m)]
    need(all(abs(s - t) > 1 for s, t in trips) and len(set(trips)) == m, "|S_i - T_i| > 1, and the pairs are distinct")
    for _ in range(q):
        i.int(i.int(1, m, "L_k"), m, "R_k")


def check_input(problem: str, text: str) -> None:
    check = globals().get(problem) or globals()[f"_{problem}"]
    if problem.isdigit():
        check(*[json.loads(line) for line in text.split("\n") if line.strip()])
    else:
        data = Input(text)
        check(data)
        need(data.at == len(data.words), "the input has more values than the format")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    write = parser.parse_args().write
    start = time.time()
    questions = bench2.load_livecodebench_questions(0, ids=bench2.lcb_list(LIST)["ids"])

    def run(job):
        q, index = job
        test, code, begin = q["test_cases"][index], (HERE / f"lcb_solutions/{q['question_id']}.py").read_text(), time.time()
        problems = []
        try:
            check_input(q["question_id"], test["input"])
        except Broken as error:
            problems.append(f"input: {error}")
        if q["testtype"] == "functional":
            ok, reason = bench2._run_lcb_functional_test(code, test, q["fn_name"], q["starter_code"])
        else:
            ok, reason = bench2._run_lcb_stdin_test(code, test, bench2.LCB_RULES.get(q["question_id"]))
        return problems + ([] if ok else [f"output: {reason}"]), time.time() - begin

    rows = {}
    with ThreadPoolExecutor(8) as pool:
        for q in questions:
            rows[q["question_id"]] = [pool.submit(run, (q, i)) for i in range(len(q["test_cases"]))]
        problems = {}
        for problem, jobs in rows.items():
            done = [job.result() for job in jobs]
            problems[problem] = {"tests": len(done), "slowest_s": round(max(s for _, s in done), 1),
                                 "rule": problem in bench2.LCB_RULES, "skipped": sorted(bench2.LCB_INVALID_TESTS.get(problem, ())),
                                 "defects": {i: found for i, (found, _) in enumerate(done) if found}}
            print(problem, problems[problem])
    bad = {p: row["defects"] for p, row in problems.items() if set(row["defects"]) - set(row["skipped"])}
    print(f"{len(problems)} problems, {sum(row['tests'] for row in problems.values())} tests, defects: {bad or 'none'}")
    if write:
        record = {"list": LIST, "wall_start": start, "wall_end": time.time(), "problems": problems}
        (HERE.parent / "results/lcb-extra-check.json").write_text(json.dumps(record, indent=1) + "\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
