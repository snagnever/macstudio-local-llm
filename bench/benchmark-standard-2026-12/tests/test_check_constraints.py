"""check_constraints.py: an input is broken only when it breaks a constraint of the statement."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_constraints as c  # noqa: E402


@pytest.mark.parametrize("problem,text,why", [
    ("3025", "[1, 2]\n7", ""),
    ("3025", "[1, 2]\n2147483648", "target"),
    ("3025", "[1, 3]\n7", "powers of two"),
    ("3344", "[[1, 2], [3, 4], [5, 6]]", ""),
    ("3344", "[[0, 2], [3, 4], [5, 6]]", "points"),
    ("3344", "[0, 0]", "points"),
    ("3364", "[99999]\n[0]", ""),
    ("3364", "[100000]\n[0]", "nums"),
    ("3402", "[1]\n1\n1000001", "cost2"),
    ("3482", '"ab"\n["a"]\n[5, 5]', "costs"),
    ("3531", "4\n[1, 2]\n[4, 10000]", ""),
    ("3531", "4\n[1, 2]\n[4, 10001]", "health"),
    ("3531", "4\n[1, 2]\n[4]", "health.length"),
    ("abc301_f", "a?B?\n", ""),
    ("abc301_f", "a?1?\n", "letters"),
    ("abc315_e", "3\n1 2\n1 3\n0\n", ""),
    ("abc315_e", "3\n1 2\n1 1\n0\n", "possible to read"),
    ("abc324_f", "3 2\n1 2 1 1\n2 3 1 1\n", ""),
    ("abc324_f", "3 1\n1 2 1 1\n", "path"),
    ("abc338_f", "2 2\n1 2 -1\n2 1 1\n", ""),
    ("abc338_f", "2 2\n1 2 -1\n2 1 0\n", "negative cycle"),
    ("abc389_g", "4 998244353", ""),
    ("abc389_g", "4 998244351", "prime"),
    ("abc392_f", "2\n1 2\n", ""),
    ("abc392_f", "2\n1 3\n", "P_i"),
    ("abc392_f", "2\n1\n", "too early"),
    ("abc392_f", "1\n1 1\n", "more values"),
    ("abc392_f", "1\nx\n", "integer"),
    ("abc398_g", "4 4\n1 2\n2 3\n3 4\n1 4", ""),
    ("abc398_g", "3 3\n1 2\n2 3\n1 3", "odd cycle"),
    ("arc190_c", "2 2\n1 1\n1 1\n1 1 1\nR 5", ""),
    ("arc190_c", "2 2\n1 1\n1 1\n1 1 1\nL 5", "stays in the grid"),
    ("arc196_c", "1\nWB", ""),
    ("arc196_c", "1\nWW", "Ws"),
])
def test_the_constraint_that_an_input_breaks(problem, text, why):
    got = c.broken(problem, {"input": text})
    assert (why in got) if why else got == ""


def test_a_problem_has_one_check_or_is_interactive():
    assert len(c.CHECKS) == 48 and not c.INTERACTIVE & set(c.CHECKS)
