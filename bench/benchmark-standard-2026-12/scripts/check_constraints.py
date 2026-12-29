#!/usr/bin/env python3
"""Check every test input of the lcb-hard problems that some arm gets wrong against the constraints of the statement.

usage: check_constraints.py --out FILE   exit 0 when every input that breaks a constraint is in LCB_INVALID_TESTS of bench2.py, 1 when not

Use the Python of the runner (BENCH_PYTHON in run-arm.sh) and HF_HUB_OFFLINE=1. A bad input can reject no stored answer and still be
wrong, so this check does not use the answers. CHECKS has one function per problem. It reads the input and returns nothing, or raises
Broken with the constraint that the input breaks. An input with more or fewer values than the format is broken too.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tools/local-llm-bench-m4-32gb/scripts"))
import bench2  # noqa: E402

# No input of this problem can be right for this grader: a program asks questions and reads the answers of a judge.
INTERACTIVE = {"abc355_e"}
RUNS = ("flashnext-lcb-hard-r1", "flashnext-lcb-hard-r2", "qwen4-lcb-hard-r1")


class Broken(Exception):
    pass


def need(ok: bool, constraint: str) -> None:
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
        need(word.lstrip("-").isdigit(), f"{name} is an integer")
        need(low <= int(word) <= high, f"{low} <= {name} <= {high}")
        return int(word)

    def ints(self, count: int, low: int, high: int, name: str) -> list[int]:
        return [self.int(low, high, name) for _ in range(count)]

    def text(self, length: int, letters: str, name: str) -> str:
        word = self.word()
        need(len(word) == length, f"the length of {name} is {length}")
        need(set(word) <= set(letters), f"{name} has only the characters {letters}")
        return word

    def end(self) -> None:
        need(self.at == len(self.words), "the input has more values than the format")


LOWER = "abcdefghijklmnopqrstuvwxyz"


def numbers(values, low: int, high: int, name: str) -> None:
    need(isinstance(values, list) and all(type(v) is int for v in values), f"{name} is a list of integers")
    need(all(low <= v <= high for v in values), f"{low} <= {name}[i] <= {high}")


def number(value, low: int, high: int, name: str) -> None:
    need(type(value) is int and low <= value <= high, f"{low} <= {name} <= {high}")


def size(values, low: int, high: int, name: str) -> None:
    need(low <= len(values) <= high, f"{low} <= {name}.length <= {high}")


def string(value, low: int, high: int, letters: str, name: str) -> None:
    need(isinstance(value, str), f"{name} is a string")
    size(value, low, high, name)
    need(set(value) <= set(letters), f"{name} has only the characters {letters}")


def permutation(values: list[int], name: str) -> None:
    need(sorted(values) == list(range(1, len(values) + 1)), f"{name} is a permutation")


def groups(n: int, edges) -> list[int]:
    """The root of each node 0..n, with every edge joined."""
    root = list(range(n + 1))

    def find(x: int) -> int:
        while root[x] != x:
            root[x] = root[root[x]]
            x = root[x]
        return x
    for u, v in edges:
        root[find(u)] = find(v)
    return [find(x) for x in range(n + 1)]


# LeetCode: each line of the input is one argument.

def _3025(nums, target):
    size(nums, 1, 1000, "nums")
    numbers(nums, 1, 2**30, "nums")
    need(all(v & (v - 1) == 0 for v in nums), "nums has only powers of two")
    number(target, 1, 2**31 - 1, "target")


def _3196(nums, k):
    size(nums, 1, 10**5, "nums")
    numbers(nums, 1, 10**9, "nums")
    number(k, 0, 10**14, "k")


def _3344(points):
    size(points, 3, 10**5, "points")
    for point in points:
        numbers(point, 1, 10**8, "points[i]")
        size(point, 2, 2, "points[i]")


def _3364(nums, values):
    size(nums, 1, 10**4, "nums")
    size(values, 1, min(len(nums), 10), "andValues")
    numbers(nums, 1, 10**5 - 1, "nums")
    numbers(values, 0, 10**5 - 1, "andValues")


def _3376(container, query):
    for name, words in (("wordsContainer", container), ("wordsQuery", query)):
        size(words, 1, 10**4, name)
        for word in words:
            string(word, 1, 5000, LOWER, f"{name}[i]")
        need(sum(map(len, words)) <= 5 * 10**5, f"the sum of {name}[i].length <= 500000")


def _3402(nums, cost1, cost2):
    size(nums, 1, 10**5, "nums")
    numbers(nums, 1, 10**6, "nums")
    number(cost1, 1, 10**6, "cost1")
    number(cost2, 1, 10**6, "cost2")


def _3482(target, words, costs):
    string(target, 1, 5 * 10**4, LOWER, "target")
    size(words, 1, 5 * 10**4, "words")
    size(costs, len(words), len(words), "costs")
    for word in words:
        string(word, 1, len(target), LOWER, "words[i]")
    need(sum(map(len, words)) <= 5 * 10**4, "the sum of words[i].length <= 50000")
    numbers(costs, 1, 10**4, "costs")


def _3531(power, damage, health):
    number(power, 1, 10**4, "power")
    size(damage, 1, 10**5, "damage")
    size(health, len(damage), len(damage), "health")
    numbers(damage, 1, 10**4, "damage")
    numbers(health, 1, 10**4, "health")


def _3548(n, k):
    number(n, 1, 10, "n")
    number(k, 1, 9, "k")


def _3550(board):
    size(board, 3, 100, "board")
    for row in board:
        numbers(row, -10**9, 10**9, "board[i]")
        size(row, 3, 100, "board[i]")
        size(row, len(board[0]), len(board[0]), "board[i]")


def _3571(points, k):
    size(points, 1, 10**5, "coordinates")
    for point in points:
        numbers(point, 0, 10**9, "coordinates[i]")
        size(point, 2, 2, "coordinates[i]")
    need(len({tuple(p) for p in points}) == len(points), "the coordinates are distinct")
    number(k, 0, len(points) - 1, "k")


def _3583(nums, queries):
    size(nums, 2, 10**5, "nums")
    numbers(nums, 1, 5 * 10**4, "nums")
    size(queries, 1, 10**5, "queries")
    numbers(queries, 0, len(nums) * (len(nums) - 1) // 2 - 1, "queries")


def _3701(caption):
    string(caption, 1, 5 * 10**4, LOWER, "caption")


def _3770(str1, str2):
    string(str1, 1, 10**4, "TF", "str1")
    string(str2, 1, 500, LOWER, "str2")


def _3777(nums, k, limit):
    size(nums, 1, 150, "nums")
    numbers(nums, 0, 12, "nums")
    number(k, -10**5, 10**5, "k")
    number(limit, 1, 5000, "limit")


# AtCoder

def abc301_f(i):
    word = i.word()
    need(4 <= len(word) <= 3 * 10**5, "4 <= the length of S <= 300000")
    need(all(c == "?" or c.isascii() and c.isalpha() for c in word), "S has only letters and ?")


def abc302_f(i):
    n, m = i.int(1, 2 * 10**5, "N"), i.int(2, 2 * 10**5, "M")
    total = 0
    for _ in range(n):
        count = i.int(1, 5 * 10**5, "A_i")
        total += count
        need(len(set(i.ints(count, 1, m, "S_i,j"))) == count, "the values of one set are distinct")
    need(total <= 5 * 10**5, "the sum of A_i <= 500000")


def abc306_e(i):
    n = i.int(1, 5 * 10**5, "N")
    i.int(1, n, "K")
    for _ in range(i.int(1, 5 * 10**5, "Q")):
        i.int(1, n, "X_i")
        i.int(0, 10**9, "Y_i")


def abc312_f(i):
    n = i.int(1, 2 * 10**5, "N")
    i.int(1, n, "M")
    for _ in range(n):
        i.int(0, 2, "T_i")
        i.int(1, 10**9, "X_i")


def abc315_e(i):
    n = i.int(2, 2 * 10**5, "N")
    needs = []
    for k in range(n):
        count = i.int(0 if k else 1, n - 1, "C_i")
        needs.append(i.ints(count, 1, n, "P_i,j"))
        need(len(set(needs[-1])) == count, "the books that one book needs are distinct")
    need(sum(map(len, needs)) <= 2 * 10**5, "the sum of C_i <= 200000")
    left, users = [len(row) for row in needs], [[] for _ in range(n + 1)]
    for book, row in enumerate(needs, 1):
        for other in row:
            users[other].append(book)
    ready = [book for book in range(1, n + 1) if not left[book - 1]]
    for book in ready:  # the list grows during the loop
        for user in users[book]:
            left[user - 1] -= 1
            if not left[user - 1]:
                ready.append(user)
    need(len(ready) == n, "it is possible to read all the books")


def abc321_e(i):
    for _ in range(i.int(1, 10**5, "T")):
        n = i.int(1, 10**18, "N")
        i.int(1, n, "X")
        i.int(0, n - 1, "K")


def edges_of(i, n: int, m: int, ordered: bool, weight=None) -> list[tuple[int, int]]:
    edges = []
    for _ in range(m):
        u, v = i.ints(2, 1, n, "the node of an edge")
        need(u < v if ordered else u != v, "u < v" if ordered else "u != v")
        edges.append((u, v))
        if weight:
            i.int(*weight, "the weight of an edge")
    return edges


def simple(edges) -> None:
    need(len({frozenset(e) for e in edges}) == len(edges), "the graph has no repeated edge")


def connected(n: int, edges) -> None:
    need(len(set(groups(n, edges)[1:])) == 1, "the graph is connected")


def abc324_f(i):
    n = i.int(2, 2 * 10**5, "N")
    reached, edges = {1}, []
    for _ in range(i.int(1, 2 * 10**5, "M")):
        u = i.int(1, n - 1, "u_i")
        edges.append((u, i.int(u + 1, n, "v_i")))
        i.ints(2, 1, 10**4, "b_i and c_i")
    for u, v in sorted(edges):  # each edge goes to a larger number
        if u in reached:
            reached.add(v)
    need(n in reached, "there is a path from 1 to N")


def abc328_e(i):
    n = i.int(2, 8, "N")
    m, k = i.int(n - 1, n * (n - 1) // 2, "M"), i.int(1, 10**15, "K")
    edges = edges_of(i, n, m, True, (0, k - 1))
    simple(edges)
    connected(n, edges)


def abc334_e(i):
    h, w = i.ints(2, 1, 1000, "H and W")
    need(any("." in row for row in [i.text(w, ".#", "S_i") for _ in range(h)]), "one cell or more is .")


def abc338_f(i):
    n = i.int(2, 20, "N")
    far = [[0 if a == b else 10**18 for b in range(n + 1)] for a in range(n + 1)]
    seen = set()
    for _ in range(i.int(1, n * (n - 1), "M")):
        u, v = i.ints(2, 1, n, "U_i and V_i")
        need(u != v, "U_i != V_i")
        need((u, v) not in seen, "the graph has no repeated edge")
        seen.add((u, v))
        far[u][v] = i.int(-10**6, 10**6, "W_i")
    for k in range(1, n + 1):
        for a in range(1, n + 1):
            for b in range(1, n + 1):
                if far[a][k] < 10**17 and far[k][b] < 10**17:
                    far[a][b] = min(far[a][b], far[a][k] + far[k][b])
    need(all(far[a][a] >= 0 for a in range(1, n + 1)), "the graph has no negative cycle")


def abc341_f(i):
    n = i.int(2, 5000, "N")
    simple(edges_of(i, n, i.int(1, min(n * (n - 1) // 2, 5000), "M"), False))
    i.ints(n, 1, 5000, "W_i")
    i.ints(n, 0, 10**9, "A_i")


def abc369_g(i):
    n = i.int(2, 2 * 10**5, "N")
    connected(n, edges_of(i, n, n - 1, True, (1, 10**9)))


def abc371_g(i):
    n = i.int(1, 2 * 10**5, "N")
    permutation(i.ints(n, 1, n, "P_i"), "P")
    permutation(i.ints(n, 1, n, "A_i"), "A")


def abc376_g(i):
    total = 0
    for _ in range(i.int(1, 2 * 10**5, "T")):
        n = i.int(1, 2 * 10**5, "N")
        total += n
        for k in range(1, n + 1):
            i.int(0, k - 1, "p_i")
        need(sum(i.ints(n, 1, 10**8, "a_i")) <= 10**8, "the sum of a_i <= 10^8")
    need(total <= 2 * 10**5, "the sum of N <= 200000")


def abc379_f(i):
    n, q = i.int(2, 2 * 10**5, "N"), i.int(1, 2 * 10**5, "Q")
    permutation(i.ints(n, 1, n, "H_i"), "H")
    for _ in range(q):
        i.int(i.int(1, n, "l_i") + 1, n, "r_i")


def abc380_f(i):
    counts = i.ints(3, 1, 10, "N, M and L")
    need(sum(counts) <= 12, "N + M + L <= 12")
    i.ints(sum(counts), 1, 10**9, "A_i, B_i and C_i")


def abc389_g(i):
    need(i.int(2, 30, "N") % 2 == 0, "N is even")
    p = i.int(10**8, 10**9, "P")
    need(all(p % d for d in range(2, int(p**0.5) + 2)), "P is prime")


def abc392_f(i):
    for k in range(1, i.int(1, 5 * 10**5, "N") + 1):
        i.int(1, k, "P_i")


def abc393_d(i):
    need("1" in i.text(i.int(2, 5 * 10**5, "N"), "01", "S"), "S has one 1 or more")


def abc396_e(i):
    n = i.int(1, 2 * 10**5, "N")
    for _ in range(i.int(0, 10**5, "M")):
        i.ints(2, 1, n, "X_i and Y_i")
        i.int(0, 10**9, "Z_i")


def abc397_f(i):
    n = i.int(3, 3 * 10**5, "N")
    i.ints(n, 1, n, "A_i")


def abc398_g(i):
    n = i.int(1, 2 * 10**5, "N")
    edges = edges_of(i, n, i.int(0, 2 * 10**5, "M"), True)
    simple(edges)
    # Node v has the two sides v and v + n. An odd cycle joins the two sides of a node.
    side = groups(2 * n, [e for u, v in edges for e in ((u, v + n), (v, u + n))])
    need(all(side[v] != side[v + n] for v in range(1, n + 1)), "the graph has no odd cycle")


def abc399_e(i):
    n = i.int(1, 2 * 10**5, "N")
    i.text(n, LOWER, "S")
    i.text(n, LOWER, "T")


def arc181_c(i):
    n = i.int(2, 500, "N")
    permutation(i.ints(n, 1, n, "P_i"), "P")
    permutation(i.ints(n, 1, n, "Q_i"), "Q")


def arc184_c(i):
    a = i.ints(i.int(1, 1000, "N"), 0, 10**18, "A_i")
    need(a[0] == 0 and all(x < y for x, y in zip(a, a[1:])), "0 = A_1 < A_2 < ... < A_N")


def arc184_e(i):
    n, m = i.ints(2, 1, 10**6, "N and M")
    need(n * m <= 10**6, "N x M <= 10^6")
    i.ints(n * m, 0, 1, "A_i,j")


def arc185_c(i):
    n, x = i.int(3, 10**6, "N"), i.int(1, 10**6, "X")
    i.ints(n, 1, x, "A_i")


def arc190_a(i):
    n = i.int(1, 10**6, "N")
    for _ in range(i.int(1, 2 * 10**5, "M")):
        i.int(i.int(1, n, "L_i"), n, "R_i")


def arc190_c(i):
    h, w = i.ints(2, 2, 200000, "H and W")
    need(h * w <= 200000, "HW <= 200000")
    i.ints(h * w, 0, 998244352, "A_h,w")
    q, row, column = i.int(1, 200000, "Q"), i.int(1, h, "sh"), i.int(1, w, "sw")
    for _ in range(q):
        down, right = {"L": (0, -1), "R": (0, 1), "U": (-1, 0), "D": (1, 0)}[i.text(1, "LRUD", "d_i")]
        row, column = row + down, column + right
        need(1 <= row <= h and 1 <= column <= w, "each move stays in the grid")
        i.int(0, 998244352, "a_i")


def arc191_c(i):
    i.ints(i.int(1, 10**4, "T"), 1, 10**9, "N")


def arc193_d(i):
    total = 0
    for _ in range(i.int(1, 2 * 10**5, "T")):
        n = i.int(1, 10**6, "N")
        total += n
        need(all("1" in i.text(n, "01", name) for name in "AB"), "A and B have one 1 or more")
    need(total <= 10**6, "the sum of N <= 10^6")


def arc195_d(i):
    total = 0
    for _ in range(i.int(1, 10**5, "T")):
        n = i.int(2, 2 * 10**5, "N")
        total += n
        i.ints(n, 1, n, "A_i")
    need(total <= 2 * 10**5, "the sum of N <= 200000")


def arc196_c(i):
    n = i.int(1, 2 * 10**5, "N")
    need(i.text(2 * n, "WB", "S").count("W") == n, "S has N Ws and N Bs")


CHECKS = {name.lstrip("_"): f for name, f in list(globals().items()) if name.startswith(("_3", "abc", "arc")) and callable(f)}


def broken(problem: str, test: dict) -> str:
    """The constraint that the input breaks, or an empty string."""
    try:
        if problem.isdigit():
            CHECKS[problem](*[json.loads(line) for line in test["input"].split("\n") if line.strip()])
        else:
            given = Input(test["input"])
            CHECKS[problem](given)
            given.end()
    except Broken as e:
        return str(e)
    except TypeError as e:  # a value with another shape, such as a number where the format has a list
        return f"the input does not have the format of the statement ({e})"
    return ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args(argv)
    start = time.time()
    wrong = {r["lcb_question_id"] for name in RUNS for r in map(json.loads, (HERE.parent / f"results/{name}.jsonl").open(encoding="utf-8"))
             if not r["correct"]}
    problems = sorted(set(CHECKS))
    questions = {q["question_id"]: q for q in bench2.load_livecodebench_questions(0, ids=problems)}
    result: dict = {"problems": 0, "tests": 0, "interactive": sorted(wrong & INTERACTIVE), "no_check": sorted(wrong - set(CHECKS) - INTERACTIVE), "broken": {}}
    for problem in problems:
        tests = questions[problem]["test_cases"]
        result["problems"] += 1
        result["tests"] += len(tests)
        found = {str(n): why for n, why in ((n, broken(problem, t)) for n, t in enumerate(tests)) if why}
        if found:
            result["broken"][problem] = found
    result |= {"wall_start": start, "wall_end": time.time()}
    a.out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))
    return int(any(set(map(int, found)) - set(bench2.LCB_INVALID_TESTS.get(problem, ())) for problem, found in result["broken"].items()))


if __name__ == "__main__":
    sys.exit(main())
