"""LiveCodeBench problems whose statement accepts more than the expected text, and the tests that break a statement."""
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bench2  # noqa: E402

GRID = "3\n1 2 3\n2 1 3\n"
XOR = "2 1\n1 2 1\n"
TRIPLE = "5 9\n3 3 3 3 1\n"
COVER = "5 4\n2 4\n3 5\n1 4\n2 5\n"
CLAIMS = "3 3\n1 2 1\n1 3 0\n2 3 0\n"
BOOKS = "6\n3 2 3 4\n2 3 5\n0\n1 5\n0\n0\n"

# (problem, input, expected text, other right answers, wrong answers)
CASES = [
    ("abc315_e", BOOKS, "5 3 4 2", ["3 5 2 4", "3 5 4 2\n"],
     ["2 3 5 4", "5 3 4", "5 3 4 2 6", "5 3 3 4 2", "5 3 4 2 1", "5 3\n4 2", "3 5 2 4\ndone", "order: 3 5 2 4", ""]),
    ("abc324_f", "", "0.7500000000000000", ["0.75", "0.7500000005", "7.5e-1"],
     ["0.750000002", "0.75001", "nan", "inf", "0.75 0.75", "0.75\n0.75", "3/4", ""]),
    ("abc324_f", "", "9835.0000000000000000", ["9835", "9835.000009"], ["9835.00001", "9834.9999"]),
    ("abc396_e", XOR, "0 1", ["1 0"], ["2 3", "0 0", "-1", "-1 2", "1", "1 0 0", "1\n0", "1 0\n1 0", "1.0 0.0"]),
    ("abc396_e", "3 3\n1 2 0\n2 3 0\n1 3 1\n", "-1", [], ["0 0 0", "-1 -1"]),
    ("abc396_e", "1 0\n", "0", [], ["-1", "1"]),
    ("arc181_c", GRID, "001\n101\n110", ["001\n101\n111"],
     ["000\n000\n000", "001\n101", "001\n101\n111\n111", "0 0 1\n1 0 1\n1 1 1", "001 101 111", "002\n101\n111", "110\n101\n001"]),
    ("arc185_c", TRIPLE, "1 2 3", ["2 3 4"], ["3 2 1", "2 2 3", "1 2 5", "0 1 2", "3 4 6", "-1", "2 3", "2 3 4 5", "2\n3\n4", "2 3 4\n1 2 3"]),
    ("arc185_c", "5 20\n1 8 5 10 13\n", "-1", [], ["1 2 3", "-1 -1"]),
    # The three testimonies agree when villager 2 is confused, and the others can be anything.
    ("arc188_c", CLAIMS, "010", ["110", "011", "111\n"], ["000", "101", "001", "100", "01", "0100", "0 1 0", "012", "-1", "010\n010", ""]),
    ("arc188_c", "3 0\n", "000", ["111", "010"], ["00", "-1"]),
    ("arc188_c", "3 6\n1 2 1\n1 3 0\n2 1 1\n2 3 0\n3 1 1\n3 2 0\n", "-1", ["-1\n"], ["000", "011", "111"]),
    ("arc190_a", COVER, "2\n2 0 1 0", ["2\n0 0 1 1"],
     ["2\n1 1 0 0", "3\n2 0 1 1", "1\n0 0 1 1", "2\n0 0 1", "2\n0 0 1 3", "-1", "2 0 0 1 1", "2\n0 0 1 1\nok", "2"]),
    ("arc190_a", "5 2\n1 3\n2 4\n", "-1", [], ["2\n1 1", "0\n0 0"]),
    ("arc191_c", "2\n3\n1\n", "2 7\n20250126 1", ["4 7\n5 1", "100 777\n1 1"],
     ["6 7\n5 1", "2 7", "2 7\n5 1\n5 1", "2 7 5 1", "1 1\n5 1", "0 7\n5 1", "2 -7\n5 1", "2000000000000000000 7\n5 1", "3 7\n5 1"]),
]


@pytest.mark.parametrize("problem,given,want,right,wrong", CASES)
def test_the_rule_of_the_statement(problem, given, want, right, wrong):
    rule = bench2.LCB_RULES[problem]
    for got in [want, *right]:
        assert bench2.lcb_rule_accepts(rule, given, want, got), got
    for got in wrong:
        assert not bench2.lcb_rule_accepts(rule, given, want, got), got


def test_every_rule_has_a_case():
    assert {case[0] for case in CASES} == set(bench2.LCB_RULES)


def test_the_largest_input_of_the_order_rule_is_quick():
    # 10^4 primes near 10^9. A division by each number up to the square root takes much longer than the limit.
    n = 999999937
    start = time.monotonic()
    assert bench2.lcb_rule_accepts(bench2.LCB_RULES["arc191_c"], f"10000\n{f'{n} ' * 10000}", "", f"{n + 1} {n * n}\n" * 10000)
    assert time.monotonic() - start < 10


def question(problem, tests, **more):
    return {"question_id": problem, "testtype": "stdin", "test_cases": [{"testtype": "stdin", "input": i, "output": o} for i, o in tests], **more}


def grade(q, program):
    ok, _, reason = bench2.grade_livecodebench(q, f"```python\n{program}\n```")
    return ok, reason


@pytest.mark.mac
@pytest.mark.parametrize("problem,program,result", [
    ("arc185_c", "print(2, 3, 4)", (True, "pass")),
    ("arc185_c", "print(1, 2, 3)", (True, "pass")),
    ("arc185_c", "print(1, 2, 5)", (False, "fail_test0:mismatch")),
    ("arc185_c", "print(2, 3, 4)\nprint('done')", (False, "fail_test0:mismatch")),
    ("arc185_c", "print(2, 3, 4)\nraise SystemExit(1)", (False, "fail_test0:rc=1: ")),
    ("abc000_a", "print(2, 3, 4)", (False, "fail_test0:mismatch")),  # no rule: the text must be the same
])
def test_the_grader_uses_the_rule_of_the_problem_only(problem, program, result):
    assert grade(question(problem, [(TRIPLE, "1 2 3")]), program) == result


@pytest.mark.mac
@pytest.mark.parametrize("problem,invalid,size", [("abc392_f", {16, 25}, 42), ("arc190_a", {14}, 44), ("arc192_b", {20}, 43),
                                                  ("abc378_g", {2, 3, 5, 6, 12, 17, 21, 22, 23, 24, 27, 28, 30, 32, 37, 40, 41}, 43)])
def test_the_tests_that_break_the_statement_are_skipped(problem, invalid, size):
    def echo(bad):
        return question(problem, [(str(i), "wrong" if i in bad else str(i)) for i in range(size)])
    assert bench2.LCB_INVALID_TESTS[problem] == invalid
    assert grade(echo(invalid), "print(input())") == (True, "pass")
    assert grade(echo({max(invalid) + 1}), "print(input())") == (False, f"fail_test{max(invalid) + 1}:mismatch")


@pytest.mark.mac
@pytest.mark.parametrize("problem,invalid,size", [("3344", {6, 14, 19}, 27), ("3025", {13, 14}, 15), ("3364", {4, 14, 20}, 28),
                                                  ("3376", {9, 10, 17, 18}, 27), ("3402", {12}, 28), ("3482", {18, 20}, 37), ("3531", {7, 24}, 43)])
def test_the_invalid_tests_of_a_functional_problem_are_skipped(problem, invalid, size):
    def echo(bad):
        return {"question_id": problem, "testtype": "functional", "fn_name": "same", "starter_code": "class Solution:",
                "test_cases": [{"testtype": "functional", "input": str(i), "output": str(-1 if i in bad else i)} for i in range(size)]}
    program = "class Solution:\n    def same(self, x):\n        return x"
    assert bench2.LCB_INVALID_TESTS[problem] == invalid
    assert grade(echo(invalid), program) == (True, "pass")
    assert grade(echo({0}), program) == (False, "fail_test0:mismatch")
