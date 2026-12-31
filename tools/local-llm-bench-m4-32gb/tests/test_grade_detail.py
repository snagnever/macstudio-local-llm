"""The grader says why an answer is wrong. The grade itself does not change."""
import json
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bench2  # noqa: E402


def told(benchmark, question, answer, finish="stop"):
    check = bench2.Check()

    def grade(**more):  # each run has another name for the file of the program
        ok, extracted, reason = bench2.grade(benchmark, question, answer, finish, **more)
        return ok, extracted, re.sub(r"lcb_\w+", "lcb_X", reason)
    assert grade(check=check) == grade()  # the grade does not change
    return check.detail()


def stdin_question(*tests, number="q"):
    return {"question_id": number, "testtype": "stdin", "test_cases": [{"input": i, "output": o} for i, o in tests]}


ECHO = "```python\nprint(input())\n```"


@pytest.mark.mac
def test_a_right_answer_has_its_number_of_tests():
    assert told("livecodebench", stdin_question(("1", "1"), ("2", "2")), ECHO) == {"done": 2, "of": 2, "reason": None}


@pytest.mark.mac
def test_another_output():
    assert told("livecodebench", stdin_question(("1", "1"), ("2", "9"), ("3", "3")), ECHO) == {
        "done": 2, "of": 3, "reason": {"kind": "output", "test": 2, "input": "2", "expected": "9", "got": "2"}}


@pytest.mark.mac
def test_a_program_that_stops():
    found = told("livecodebench", stdin_question(("1", "1")), "```python\nopen('/private/tmp/no/such.txt')\n```")["reason"]
    assert found["kind"] == "error" and found["error"].startswith(("PermissionError", "FileNotFoundError")) and "'such.txt'" in found["error"]
    assert (found["test"], found["input"], found["expected"]) == (1, "1", "1") and "got" not in found


@pytest.mark.mac
def test_a_program_that_is_too_slow(monkeypatch):
    monkeypatch.setattr(bench2, "LCB_TIMEOUT_S", 1)
    assert told("livecodebench", stdin_question(("1", "1")), "```python\nwhile True: pass\n```")["reason"] == {
        "kind": "timeout", "test": 1, "input": "1", "expected": "1"}


@pytest.mark.mac
def test_a_skipped_test_does_not_count(monkeypatch):
    monkeypatch.setitem(bench2.LCB_INVALID_TESTS, "q", {0})
    found = told("livecodebench", stdin_question(("0", "x"), ("1", "1"), ("2", "9")), ECHO)
    assert (found["done"], found["of"], found["reason"]["test"]) == (2, 2, 2)


@pytest.mark.mac
def test_a_problem_with_more_than_one_right_output():
    number = next(iter(bench2.LCB_RULES))
    assert told("livecodebench", stdin_question(("1", "9"), number=number), "```python\nprint('no')\n```")["reason"]["many"] is True


@pytest.mark.mac
@pytest.mark.parametrize("code, more", [
    ("print('é' * 1_000_000)", {"kind": "output", "got": "é" * 299 + "…"}),
    ("import sys; sys.stdout.buffer.write(b'\\xff\\xfe')",  # not UTF-8
     {"kind": "error", "error": "'utf-8' codec can't decode byte 0xff in position 0: invalid start byte"})])
def test_a_strange_output_has_a_short_reason(code, more):
    found = told("livecodebench", stdin_question(("i" * 1000, "1")), f"```python\n{code}\n```")["reason"]
    assert found == {"test": 1, "input": "i" * 299 + "…", "expected": "1", **more}


@pytest.mark.parametrize("given, kept", [("\ud800", "?"), ("é" * 298 + "\ud83d" * 9, "é" * 298 + "?…"), (["\ud800"], "['\\ud800']")])
def test_a_record_can_always_be_written(monkeypatch, tmp_path, given, kept):
    """A test can have half of a letter, which no UTF-8 file can have. run_benchmark writes the record like this."""
    monkeypatch.setattr(bench2, "_run_lcb_stdin_test", lambda code, test: (False, "mismatch"))
    found = told("livecodebench", stdin_question((given, "\udfff")), ECHO)
    with open(tmp_path / "r.jsonl", "w", encoding="utf-8") as file:
        file.write(json.dumps({"grade_detail": found}, ensure_ascii=False) + "\n")
    assert found["reason"] == {"kind": "output", "test": 1, "input": kept, "expected": "?"}


@pytest.mark.mac
def test_the_output_of_a_program_does_not_stay_after_the_grade(monkeypatch):
    assert told("livecodebench", stdin_question(("1", "2")), ECHO)["reason"]["got"] == "1" and bench2._last_run.proc is None
    real = bench2._run_lcb_stdin_test

    def stops(*args):
        real(*args)
        assert bench2._last_run.proc.stdout == "1\n"
        raise bench2.SandboxUnavailable("no")
    monkeypatch.setattr(bench2, "_run_lcb_stdin_test", stops)
    with pytest.raises(bench2.SandboxUnavailable):
        told("livecodebench", stdin_question(("1", "1")), ECHO)
    assert bench2._last_run.proc is None


@pytest.mark.mac
def test_threads_do_not_mix_their_reasons():
    def one(n):
        return told("livecodebench", stdin_question((str(n), "x")), ECHO)["reason"]["got"]
    with ThreadPoolExecutor(8) as pool:
        assert list(pool.map(one, range(16))) == [str(n) for n in range(16)]


def test_a_replaced_runner_gives_a_reason_with_no_output(monkeypatch):
    """Two closed campaigns put a function with no `rule` in the place of this one."""
    monkeypatch.setattr(bench2, "_run_lcb_stdin_test", lambda code, test: (False, "mismatch"))
    assert told("livecodebench", stdin_question(("1", "2")), ECHO)["reason"] == {"kind": "output", "test": 1, "input": "1", "expected": "2"}


@pytest.mark.parametrize("benchmark, question, answer, finish, reason", [
    ("gpqa", {"expected": "D"}, "The answer is B", "stop", {"kind": "choice", "expected": "D", "got": "B"}),
    ("math", {"expected": "4"}, "\\boxed{5}", "stop", {"kind": "value", "expected": "4", "got": "5"}),
    ("drop", {"expected_answers": ["4", "four"]}, "five", "stop", {"kind": "value", "expected": "4 or four", "got": "five"}),
    ("math", {"expected": "4"}, "five", "stop", {"kind": "missing", "what": "result"}),
    ("livecodebench", stdin_question(("1", "1")), "", "stop", {"kind": "missing", "what": "code"}),
    ("math", {"expected": "4"}, "\\boxed{", "length", {"kind": "cut"})])
def test_the_reason_of_the_other_tests(benchmark, question, answer, finish, reason):
    assert told(benchmark, question, answer, finish) == {"done": None, "of": None, "reason": reason}


@pytest.mark.parametrize("text, clean", [
    ('File "/var/folders/td/x/T/lcb_a.py", line 3', 'File "lcb_a.py", line 3'), ("'/Users/name/a/b.txt'", "'b.txt'"),
    ("3/4 of http://127.0.0.1:8591/v1/chat", "3/4 of http://127.0.0.1:8591/v1/chat")])
def test_no_paths(text, clean):
    assert bench2.no_paths(text) == clean


def test_a_page_that_fails_does_not_stop_the_grader(capsys):
    class Broken:
        def begin(self, of):
            raise RuntimeError("no")
    check = bench2.Check(Broken())
    check.begin(2)
    check.ran(1)
    assert check.detail() == {"done": 1, "of": 2, "reason": None} and "the check is not shown" in capsys.readouterr().err


HUMANEVAL = {"entry_point": "double", "prompt": "def double(x):\n", "test_code": "def check(f):\n    assert f(2) == 4\n"}


@pytest.mark.mac
@pytest.mark.parametrize("answer, reason", [
    ("def double(x):\n    return 2 * x\n", None),
    ("def double(x):\n    return x\n", {"kind": "error", "error": "AssertionError"}),
    ("", {"kind": "missing", "what": "code"})])
def test_the_reason_of_humaneval(answer, reason):
    assert told("humaneval", HUMANEVAL, answer) == {"done": None, "of": None, "reason": reason}


def test_a_humaneval_program_that_is_too_slow(monkeypatch):
    def slow(path, stdin=None, timeout=None):
        raise bench2.subprocess.TimeoutExpired("python", timeout)
    monkeypatch.setattr(bench2, "run_isolated", slow)
    check = bench2.Check()
    assert bench2.grade("humaneval", HUMANEVAL, "x", "stop", check)[0] is False and check.detail()["reason"] == {"kind": "timeout"}


@pytest.mark.mac
def test_a_function_and_a_program_that_only_gives_a_number():
    question = {"question_id": "q", "testtype": "functional", "fn_name": "f", "test_cases": [{"input": "[1, 2]", "output": "7"}]}
    assert told("livecodebench", question, "```python\ndef f(x):\n    return sum(x)\n```")["reason"] == {
        "kind": "output", "test": 1, "input": "[1, 2]", "expected": "7", "got": "3"}
    assert told("livecodebench", question, "```python\nraise SystemExit(3)\n```")["reason"]["error"] == "exit code 3"


@pytest.mark.parametrize("question, of", [({"question_id": "q", "test_cases": []}, None),
                                          ({"question_id": "q", "testtype": "functional", "test_cases": [{}]}, 1)])
def test_a_fault_of_the_test_has_no_reason(question, of):
    assert told("livecodebench", question, ECHO) == {"done": None, "of": of, "reason": None}


@pytest.mark.parametrize("benchmark, question, answer", [
    ("gpqa", {"expected": "D"}, "no letter"), ("math", {"expected": "4"}, "\\boxed{ }"), ("drop", {"expected_answers": ["4"]}, " \n")])
def test_an_answer_with_no_result(benchmark, question, answer):
    assert told(benchmark, question, answer)["reason"] == {"kind": "missing", "what": "result"}


def test_the_same_right_answer_is_told_once():
    assert told("drop", {"expected_answers": ["4", "4", "four"]}, "five")["reason"]["expected"] == "4 or four"


def test_clip():
    assert bench2.clip("x" * 300) == "x" * 300 and bench2.clip("x" * 301) == "x" * 299 + "…" and bench2.clip(4) == "4"


def reply(content="\\boxed{5}", finish="stop", error=None):
    return {"content": content, "finish_reason": finish, "error": error}


@pytest.fixture
def text(tmp_path, monkeypatch):
    path = tmp_path / "text.jsonl"
    monkeypatch.setattr(bench2, "LIVE_TEXT", str(path))
    monkeypatch.setattr(bench2, "get_system_state", lambda: {"gpu_temp_c": 50})
    return lambda: [(row["kind"], row["value"]) for row in map(json.loads, path.read_text().splitlines())] if path.exists() else []


@pytest.fixture
def files(monkeypatch):
    """The file of each check, to see that it is closed."""
    opened, writer = [], bench2.live_text().Grading

    class Kept(writer):
        def __init__(self, *args):
            super().__init__(*args)
            opened.append(self.file)
    monkeypatch.setattr(bench2.live_text(), "Grading", Kept)
    return opened


SUM = {"question_num": 3, "expected": "4"}
WRONG = {"done": None, "of": None, "reason": {"kind": "value", "expected": "4", "got": "5"}}


def test_the_check_goes_to_the_live_text(text, files):
    assert bench2.after_answer("math", SUM, reply()) == ({"gpu_temp_c": 50}, False, "5", "wrong", WRONG)
    assert text() == [("check", None), ("verdict", {"correct": False, **WRONG})] and [f.closed for f in files] == [True]


def test_without_the_live_text_the_reason_stays(text, monkeypatch):
    monkeypatch.setattr(bench2, "LIVE_TEXT", None)
    assert bench2.after_answer("math", SUM, reply())[-1] == WRONG and text() == []


@pytest.mark.parametrize("r", [reply("", "error", "refused"), reply("", "error", ""), reply(" \n", "length")])
def test_an_answer_that_did_not_come_has_no_check(text, r):
    _, correct, _, reason, detail = bench2.after_answer("math", SUM, r)
    assert correct is False and detail is None and text() == []
    assert reason == bench2.grade("math", SUM, r["content"], r["finish_reason"])[2]


def test_an_answer_that_was_cut_and_an_empty_one_have_a_check(text):
    assert bench2.after_answer("math", SUM, reply("so far", "length"))[-1]["reason"] == {"kind": "cut"}
    assert bench2.after_answer("math", SUM, reply(""))[-1]["reason"] == {"kind": "missing", "what": "result"}
    assert [kind for kind, _ in text()] == ["check", "verdict"] * 2


def test_the_grader_does_not_wait_for_the_state_of_the_system(text, monkeypatch):
    graded = threading.Event()
    monkeypatch.setattr(bench2, "get_system_state", lambda: {"waited": graded.wait(5)})
    real = bench2.grade
    monkeypatch.setattr(bench2, "grade", lambda *a, **k: (real(*a, **k), graded.set())[0])
    assert bench2.after_answer("math", SUM, reply())[0] == {"waited": True}


@pytest.mark.parametrize("broken", [("__init__",), ("verdict",), ("begin", "verdict")])
def test_a_check_that_is_not_shown_gives_one_warning(text, files, monkeypatch, capsys, broken):
    def fail(*args):
        raise RuntimeError("no")
    for step in broken:
        monkeypatch.setattr(bench2.live_text().Grading, step, fail)
    assert bench2.after_answer("math", SUM, reply()) == ({"gpu_temp_c": 50}, False, "5", "wrong", WRONG)
    assert capsys.readouterr().err.count("the check is not shown") == 1 and all(f.closed for f in files)


def test_the_verdict_comes_after_a_step_that_was_not_shown(text, monkeypatch):
    monkeypatch.setattr(bench2.live_text().Grading, "begin", lambda self, of: 1 / 0)
    bench2.after_answer("math", SUM, reply())
    assert text() == [("verdict", {"correct": False, **WRONG})]


def test_no_sandbox_ends_the_test_with_no_verdict(text, files, monkeypatch):
    monkeypatch.setattr(bench2, "SANDBOX_EXEC", "/no/such/program")
    with pytest.raises(bench2.SandboxUnavailable):
        bench2.after_answer("livecodebench", {"question_num": 3, **stdin_question(("1", "1"))}, reply(ECHO))
    assert text() == [("check", 1)] and [f.closed for f in files] == [True]


def test_a_state_that_fails_ends_the_test(text, monkeypatch):
    monkeypatch.setattr(bench2, "get_system_state", lambda: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        bench2.after_answer("math", SUM, reply())
