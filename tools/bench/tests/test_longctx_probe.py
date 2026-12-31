"""The long-context probe: the same text as the older campaigns, exact grades, and a server that refuses the size."""
import hashlib
import re

import pytest
from chat_server import run

import longctx_probe as lp

TIMES_AND_TOKENS = ("wall_start", "wall_end", "prompt_tokens", "completion_tokens")


def test_the_text_is_the_one_of_the_older_campaigns():
    """A change here makes new results different from those of October to December 2026."""
    text, questions = lp.build_case(131072, chars_per_token=3.6)
    assert hashlib.sha256(text.encode()).hexdigest() == "3ff08ebef604ad4abba3b52b682263d5924598cbfa0ab2e22329e9a7c5b4a2d1"
    assert [(q["kind"], q["answer"]) for q in questions] == [
        ("lookup", 8825), ("lookup", 9961), ("lookup", 2507), ("sum", 6899), ("sum", 6817), ("sum", 17106), ("hop", 1749), ("hop", 7213)]


@pytest.mark.parametrize("seed", range(5))
def test_the_records_in_the_text_give_the_answers(seed):
    text, questions = lp.build_case(20000, seed, chars_per_token=4.0)
    records = [(a, int(n), b) for a, n, b in re.findall(r"ledger: ([A-Z]+) moved (\d+) units to ([A-Z]+)", text)]
    assert len(records) == 16
    for q in questions:
        names = re.findall(r"\b[A-Z]{4,}\b", q["question"])
        sent = [(n, b) for a, n, b in records if a == names[0]]
        if q["kind"] == "lookup":
            assert [n for n, b in sent if b == names[1]] == [q["answer"]]
        elif q["kind"] == "sum":
            assert len(sent) == 2 and sum(n for n, _ in sent) == q["answer"]
        else:
            assert [n for a, n, _ in records if a == sent[0][1]] == [q["answer"]]


def test_a_larger_answer_leaves_a_smaller_text():
    assert len(lp.build_case(65536, max_tokens=32768)[0]) < len(lp.build_case(65536, max_tokens=4096)[0])
    assert lp.build_case(65536, max_tokens=4096) == lp.build_case(65536, max_tokens=8192)


@pytest.mark.parametrize("text,right", [
    ("ANSWER: 8825", True), ("It moved 8,825 units.\n\n**ANSWER: 8,825**", True), ("8825", True), ("ANSWER: 8826", False),
    ("8825 is wrong. ANSWER: 12", False), ("ANSWER: ", False), ("", False)])
def test_the_grade_is_exact(text, right):
    assert lp.is_right(text, 8825) is right


def model(wrong=()):
    """A server with the right answers, except for the ones in `wrong`."""
    answers = {q["question"]: q["answer"] for q in lp.build_case(20000)[1]}

    def reply(body):
        prompt = body["messages"][0]["content"]
        found = [a for q, a in answers.items() if q in prompt]
        return "ANSWER: 0" if not found or found[0] in wrong else f"ANSWER: {found[0]}"
    return reply


def test_two_sizes_have_a_record_for_each_question(tmp_path, capsys):
    code, rows, bodies = run(lp, model(wrong=(6817,)), tmp_path / "new" / "o.jsonl", "--context", 20000, 30000, "--top-k", 20,
                             "--reasoning-effort", "high")
    assert code == 0 and [(r["benchmark"], r["case_id"]) for r in rows] == [
        (f"longctx-{size}", f"q0{n}") for size in (20000, 30000) for n in range(1, 9)]
    assert [r["case_id"] for r in rows if not r["correct"]] == ["q05", "q05"]
    assert all(r[field] for r in rows for field in TIMES_AND_TOKENS)
    assert rows[0]["arm"] == "a" and rows[0]["effort"] == "high" and rows[0]["content_tail"] == "ANSWER: 8825"
    assert bodies[0]["max_tokens"] == 1 and all(b["max_tokens"] == 4096 and b["top_k"] == 20 for b in bodies[1:])
    texts = {b["messages"][0]["content"].rsplit("region=", 1)[0] for b in bodies[1:9]}
    assert len(texts) == 1  # one cold read, then the cache
    assert "longctx-20000: 7 of 8" in capsys.readouterr().out


def test_a_server_that_does_not_answer_ends_the_probe_with_a_record(tmp_path):
    code, rows, bodies = run(lp, lambda body: 503, tmp_path / "o.jsonl", "--context", 20000)
    assert code == 3 and len(bodies) == len(rows) == 1 and rows[0]["error"].startswith("HTTP 503") and rows[0]["wall_end"]


def test_a_refused_first_question_is_asked_again_with_less_text(tmp_path):
    refused = []

    def reply(body):
        if body["max_tokens"] > 1 and len(refused) < 2:
            refused.append(1)
            return 400
        return model()(body)
    code, rows, _ = run(lp, reply, tmp_path / "o.jsonl", "--context", 20000)
    assert code == 0 and len(rows) == 8 and all(r["correct"] for r in rows)
    assert {r["fill"] for r in rows} == {round(0.97 * 0.9 * 0.9, 4)}


def test_a_size_that_does_not_fit_is_an_error_and_not_a_wrong_answer(tmp_path):
    code, rows, bodies = run(lp, lambda body: "x" if body["max_tokens"] == 1 else 507, tmp_path / "o.jsonl", "--context", 20000)
    assert code == 3 and len(rows) == 8 and len(bodies) == 9
    assert all(r["correct"] is None and r["error"].startswith("HTTP 507") for r in rows)
