"""suspect_tests.py: which tests to read by hand. The two groups come from the results only, never from the name of the model."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import suspect_tests as s  # noqa: E402


def answer(run, fails, problem="p", tests=10):
    return {"id": problem, "run": run, "tests": tests, "fails": {str(t): "mismatch" for t in fails}}


def test_two_answers_that_fail_the_same_test_and_little_else():
    first, second = s.suspects([answer("a", [3]), answer("b", [3, 7]), answer("c", [])], {})
    assert first == [{"id": "p", "test": 3, "runs": ["a", "b"]}]
    assert second == [{"id": "p", "test": 3, "runs": ["a"]}]


def test_an_answer_with_three_failures_does_not_count():
    assert s.suspects([answer("a", [3, 4]), answer("b", [3, 4, 5]), answer("c", list(range(10)))], {}) == ([], [])


def test_the_only_failure_of_one_answer_is_the_second_group():
    first, second = s.suspects([answer("a", [9]), answer("b", []), answer("c", [1, 2])], {})
    assert (first, second) == ([], [{"id": "p", "test": 9, "runs": ["a"]}])


def test_the_known_invalid_tests_do_not_count_as_failures():
    rows = [answer("a", [1, 2, 3, 4]), answer("b", [1, 2, 3, 4])]
    assert s.suspects(rows, {}) == ([], [])
    assert s.suspects(rows, {"p": {1, 2, 3}})[0] == [{"id": "p", "test": 4, "runs": ["a", "b"]}]


def test_an_answer_of_another_problem_does_not_count():
    assert s.suspects([answer("a", [3, 4]), answer("b", [3, 4], problem="q")], {}) == ([], [])


def test_a_timeout_that_passes_alone_is_no_failure():
    row = answer("a", [3])
    row["fails"] = {"3": "timeout"}
    row["alone"] = {"3": "ok"}
    assert s.suspects([row], {}) == ([], [])
    row["alone"] = {"3": "timeout"}
    assert s.suspects([row], {})[1] == [{"id": "p", "test": 3, "runs": ["a"]}]


@pytest.mark.mac
def test_every_test_runs_after_a_failure():
    question = {"question_id": "arc185_c", "testtype": "stdin", "test_cases": [
        {"testtype": "stdin", "input": "5 9\n3 3 3 3 1\n", "output": "1 2 3"}, {"testtype": "stdin", "input": "3 9\n1 1 1\n", "output": "-1"},
        {"testtype": "stdin", "input": "0", "output": "x"}]}
    row = {"lcb_question_id": "arc185_c", "finish_reason": "stop", "raw_response": "```python\nn = int(input().split()[0])\nif n == 0: 1 / 0\nprint(2, 3, 4)\n```"}
    out = s.run_all("arm", question, row)
    assert out["tests"] == 3 and out["fails"] == {"1": "mismatch", "2": "error"}  # test 0 passes by the rule of the problem


@pytest.mark.parametrize("row,why", [({"finish_reason": "length", "raw_response": "```python\nprint(1)\n```"}, "truncated"),
                                     ({"finish_reason": "stop", "raw_response": ""}, "no code")])
def test_an_answer_without_a_program_is_skipped(row, why):
    out = s.run_all("arm", {"question_id": "p", "test_cases": [{}]}, {"lcb_question_id": "p", **row})
    assert out == {"id": "p", "run": "arm", "tests": 1, "skipped": why}


def test_the_report_reads_the_stored_matrix(tmp_path, capsys):
    path = tmp_path / "matrix.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in (answer("a", [3]), answer("b", [3]), {"id": "p", "run": "c", "skipped": "truncated"})))
    assert s.main(["--report", str(path)]) == 0
    assert "p test 3" in capsys.readouterr().out
