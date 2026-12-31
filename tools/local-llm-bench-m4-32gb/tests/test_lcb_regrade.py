"""lcb_regrade.py grades stored answers again, writes new files and keeps the stored ones."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lcb_regrade  # noqa: E402

QUESTIONS = {
    "abc000_a": {"question_id": "abc000_a", "testtype": "stdin", "test_cases": [{"testtype": "stdin", "input": "4", "output": "4"}]},
    "arc185_c": {"question_id": "arc185_c", "testtype": "stdin", "test_cases": [
        {"testtype": "stdin", "input": "5 9\n3 3 3 3 1\n", "output": "1 2 3"}]},
}


def row(problem, program, correct, **more):
    return {"question_num": 1, "lcb_question_id": problem, "lcb_version": "release_v6", "correct": correct, "grade_reason": "old",
            "finish_reason": "stop", "raw_response": f"```python\n{program}\n```", "prompt_tokens": 5, "completion_tokens": 9,
            "wall_start": 1.0, "wall_end": 2.0, **more}


@pytest.fixture
def stored(tmp_path, monkeypatch):
    monkeypatch.setattr(lcb_regrade, "load_questions", lambda ids, version: {i: QUESTIONS[i] for i in ids})
    rows = [row("arc185_c", "print(2, 3, 4)", False), row("abc000_a", "print(input())", True),
            row("abc000_a", "print(input())", False, finish_reason="length"), row("abc000_a", "print(5)", True)]
    path = tmp_path / "arm-r1.jsonl"
    # An answer can have U+2028: a line of the file ends at the line feed only.
    path.write_text("".join(json.dumps({**r, "note": "a\u2028b"}, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return path


@pytest.mark.mac
def test_the_new_file_has_the_new_result_and_the_old_one(stored, tmp_path, capsys):
    before = stored.read_bytes()
    assert lcb_regrade.main(["--out", str(tmp_path / "regraded"), str(stored)]) == 0
    rows = [json.loads(line) for line in (tmp_path / "regraded/arm-r1.jsonl").read_text().splitlines()]
    assert [(r["original_correct"], r["correct"], r["grade_reason"]) for r in rows] == [
        (False, True, "pass"), (True, True, "pass"), (False, False, "truncated"), (True, False, "fail_test0:mismatch")]
    assert stored.read_bytes() == before
    # The tokens of a model call count once, in the stored record.
    assert not any({"prompt_tokens", "completion_tokens", "raw_response"} & set(r) for r in rows)
    assert all(r["wall_end"] >= r["wall_start"] > 1000 and r["grader"] for r in rows)
    text = capsys.readouterr().out
    assert "2 of 4 before, 2 of 4 now" in text and "arc185_c: wrong to right" in text and "abc000_a: right to wrong" in text


def test_the_stored_file_is_never_the_output(stored, capsys):
    assert lcb_regrade.main(["--out", str(stored.parent), str(stored)]) == 64
    assert "would replace" in capsys.readouterr().err


def test_a_question_that_the_dataset_does_not_have_stops_the_regrade(stored, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(lcb_regrade, "load_questions", lambda ids, version: {})
    assert lcb_regrade.main(["--out", str(tmp_path / "regraded"), str(stored)]) == 66
    assert "abc000_a" in capsys.readouterr().err and not (tmp_path / "regraded").exists()


@pytest.mark.mac
def test_a_humaneval_answer_can_use_an_import_of_the_prompt(tmp_path, monkeypatch):
    prompt = "from typing import List\n\ndef first(a: List[int]) -> int:\n"
    question = {"dataset_idx": 7, "entry_point": "first", "prompt": prompt, "test_code": "def check(f):\n    assert f([4]) == 4\n"}
    monkeypatch.setattr(lcb_regrade, "load_humaneval", lambda: {7: question})
    program = "def first(a: List[int]) -> int:\n    return a[0]"
    path = tmp_path / "humaneval.jsonl"
    path.write_text(json.dumps({"benchmark": "humaneval", "dataset_idx": 7, "correct": False, "grade_reason": "old", "finish_reason": "stop",
                                "raw_response": f"```python\n{program}\n```"}) + "\n", encoding="utf-8")
    assert lcb_regrade.main(["--out", str(tmp_path / "regraded"), str(path)]) == 0
    row = json.loads((tmp_path / "regraded/humaneval.jsonl").read_text())
    assert (row["benchmark"], row["dataset_idx"], row["original_correct"], row["correct"]) == ("humaneval", 7, False, True)
