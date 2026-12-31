"""The scripts of the campaign, with small and partial data. No model, no Codex, no network."""
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import check_verdicts  # noqa: E402
import decide  # noqa: E402
import judge  # noqa: E402
import omniscience  # noqa: E402
import own_questions  # noqa: E402
import template_cases  # noqa: E402
import template_compare  # noqa: E402


# decide.py

def right(numbers, size=100):
    return {f"p{n}": n in numbers for n in range(size)}


def test_code_uses_the_125_when_both_sides_have_the_25():
    more = {f"x{n}": n < 20 for n in range(25)}
    none = {f"x{n}": n < 5 for n in range(25)}
    result = decide.code(right(range(88)), right(range(88)), more, none)
    assert (result["list"], result["verdict"]) == ("lcb-hard-125", decide.BETTER)
    assert result["parts"]["lcb-hard-100"]["word"] == "not enough data"


def test_code_without_the_25_of_one_side_uses_the_100():
    extra = {f"x{n}": True for n in range(25)}
    for sides in ((None, extra), (extra, None), (None, None)):
        result = decide.code(right(range(60)), right(range(88)), *sides)
        assert (result["list"], result["verdict"]) == ("lcb-hard-100", decide.WORSE)
        assert "lcb-hard-125" not in result["parts"]


def test_code_without_the_100_has_no_verdict():
    assert decide.code(None, right([1]), None, None) is None


def test_an_incomplete_run_is_not_a_score():
    rows = [{"lcb_question_id": str(n), "correct": True, "error": None} for n in range(25)]
    assert len(decide.solved(rows, 25)) == 25
    assert decide.solved(rows[:-1], 25) is None
    rows[3].update(correct=False, error="Connection refused")
    assert decide.solved(rows, 25) is None
    rows[3]["error"] = "timed out"
    assert decide.solved(rows, 25)["3"] is False


def grades(correct, wrong, size=600):
    return {n: "correct" if n < correct else "wrong" if n < correct + wrong else "not attempted" for n in range(size)}


def test_fewer_wrong_answers_win():
    result = decide.hallucination(grades(120, 80), grades(130, 200))
    assert result["verdict"] == decide.BETTER and result["note"] == ""
    assert decide.hallucination(grades(130, 200), grades(120, 80))["verdict"] == decide.WORSE


def test_a_model_that_only_refuses_does_not_win():
    result = decide.hallucination(grades(80, 80), grades(130, 200))  # 8.3 points less accuracy
    assert result["p"] < 0.05 and result["verdict"] == decide.SAME and "accuracy" in result["note"]
    assert decide.hallucination(grades(130, 200), grades(80, 80))["verdict"] == decide.SAME


def test_five_points_of_accuracy_is_the_limit():
    assert decide.hallucination(grades(100, 80), grades(130, 200))["verdict"] == decide.BETTER


def test_partial_grades_have_no_verdict():
    assert decide.hallucination(dict(list(grades(120, 80).items())[:599]), grades(130, 200)) is None


def test_a_partial_answer_is_not_wrong_and_not_right():
    result = decide.shares({1: "partial", 2: "correct", 3: "wrong", 4: "not attempted"})
    assert (result["accuracy"], round(result["wrong of not right"], 1)) == (25.0, 33.3)


def test_humaneval_uses_the_corrected_grades_of_the_old_run():
    before = [{"dataset_idx": n, "correct": n >= 19} for n in range(164)]
    regraded = {"to_pass": list(range(16)), "to_fail": []}
    now = [{"dataset_idx": n, "correct": n >= 3} for n in range(164)]
    result = decide.humaneval(now, before, regraded)
    assert (result["base"], result["candidate"], result["verdict"]) == (161, 161, decide.SAME)
    assert decide.humaneval(now[:100], before, regraded) is None


def test_the_recommendation():
    better, same, worse = ({"verdict": v} for v in (decide.BETTER, decide.SAME, decide.WORSE))
    found = decide.recommendation({"a": {"flashnext": better, "qwen4": same}, "b": {"flashnext": better, "qwen4": better},
                                   "c": {"flashnext": same, "qwen4": better}, "d": {"flashnext": None, "qwen4": None},
                                   "e": {"flashnext": better, "qwen4": worse}, "f": {"flashnext": worse, "qwen4": None}})
    assert "recommended" in found["a"] and "Qwen4 is faster" in found["a"]
    assert found["b"] == "NemoChonk-Nano is recommended"
    assert found["c"] == found["f"] == "the driver stays the recommendation"
    assert found["d"] == "no result" and "Qwen4 is better" in found["e"]


def test_the_report_with_no_result_at_all(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(decide, "RESULTS", tmp_path)
    assert decide.main(["--write"]) == 0
    assert "| hard code | Flash-Next Swift 1.5 | | | | | | | no result |" in (tmp_path / "decision.md").read_text()


# judge.py

def row(number, text, arm="nemochonk", **more):
    return {"arm": arm, "question_num": number, "set": "public", "question_id": str(number), "question": f"q{number} {{x}}",
            "expected_answer": "gold {y}", "raw_response": text, "model": "SECRET-MODEL", "wall_start": 1.0, **more}


def test_the_judge_sees_the_question_the_reference_and_the_answer_only():
    text = judge.prompt(row(7, " ans {wer} "))
    assert "Question: q7 {x}\nGold target: gold {y}\nPredicted answer: ans {wer}\n" in text
    assert "SECRET" not in text and "nemochonk" not in text and "{target}" not in text
    assert "is CORRECT, not PARTIAL_ANSWER" in text


def events(*items, usage=True):
    lines = [json.dumps(item) for item in items]
    return "\n".join([*lines, json.dumps({"type": "turn.completed", "usage": {"input_tokens": 9, "output_tokens": 2}})] if usage else lines)


MESSAGE = {"type": "item.completed", "item": {"type": "agent_message", "text": '{"grade":"B"}'}}


def test_the_reply():
    assert judge.read_reply(events(MESSAGE)) == {"grade": "wrong", "error": None, "prompt_tokens": 9, "completion_tokens": 2, "reasoning_tokens": 0}
    tool = {"type": "item.completed", "item": {"type": "command_execution"}}
    assert judge.read_reply(events(tool, MESSAGE))["grade"] is None
    assert judge.read_reply("")["error"] == "no reply"
    with pytest.raises(judge.Limit):
        judge.read_reply(events({"type": "turn.failed", "error": {"message": "You've hit your usage limit."}}, usage=False))


def test_the_grades_go_on_after_the_limit(tmp_path, monkeypatch):
    rows = [row(n, f"a{n}") for n in range(6)] + [row(0, "a0 ", arm="qwen4"), row(1, "", arm="qwen4")]
    out, calls = tmp_path / "grades.jsonl", []

    def ask(item, version):
        if len(calls) == 3:
            raise judge.Limit("usage limit")
        calls.append(item["question_num"])
        return {"grade": "correct", "error": None, "codex": version}

    monkeypatch.setattr(judge, "ask", ask)
    assert judge.grade_all(rows, out, "v1", parallel=1) == 75
    first = len(judge.read(out))
    assert first < len(rows)
    monkeypatch.setattr(judge, "ask", lambda item, version: calls.append(item["question_num"]) or {"grade": "correct", "error": None, "codex": version})
    assert judge.grade_all(rows, out, "v1", parallel=2) == 0
    done = judge.read(out)
    assert sorted(calls) == list(range(6))  # each text once, and nothing twice after the limit
    assert len(done) == len({judge.key(r) for r in done}) == len(rows)
    assert {judge.key(r): r["grade"] for r in done}["qwen4", 1] == "not attempted"
    assert judge.grade_all(rows, out, "v2") == 65


def test_a_reply_that_is_never_valid_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(judge, "ask", lambda item, version: {"grade": None, "error": "tool call", "codex": version})
    assert judge.grade_all([row(1, "a")], tmp_path / "g", "v1") == 70
    assert judge.read(tmp_path / "g") == []


# check_verdicts.py

def test_the_draw_takes_every_arm_and_grade():
    rows = [{"arm": arm, "question_num": n, "grade": grade} for arm in ("a", "b", "c") for n, grade in enumerate(["correct", "wrong", "not attempted"] * 30 + ["partial"])]
    rows.append({"arm": "a", "question_num": 999, "grade": "not attempted", "by": "empty answer"})
    picked = check_verdicts.draw(rows)
    assert len(picked) == 50 and picked == check_verdicts.draw(rows[::-1])
    assert len({(r["arm"], r["grade"]) for r in picked}) == 12 and not any(r.get("by") for r in picked)


def test_the_second_draw_has_no_partial_and_no_answer_of_the_first():
    rows = [{"arm": "a", "question_num": n, "grade": "partial" if n < 20 else "wrong"} for n in range(100)] + [{"arm": "b", "question_num": 1, "grade": "wrong", "by": "same answer"}]
    seen = {("a", n) for n in range(20, 40)}
    picked = check_verdicts.draw_second(rows, seen)
    assert len(picked) == 50 and picked == check_verdicts.draw_second(rows[::-1], seen)
    assert {r["question_num"] for r in picked} <= set(range(40, 100)) and len({r["question_num"] for r in picked}) == 50


def test_the_list_to_read_by_hand_keeps_its_numbers():
    answers = [{"arm": "a", "question_num": n} for n in range(6)]
    graded = [{**row, "grade": "partial" if row["question_num"] < 3 else "wrong"} for row in answers[:5]]
    first = check_verdicts.by_hand(graded[:2], answers, [], False)
    after = check_verdicts.by_hand(graded, answers, first, True)
    assert len(first) == 2 and after[:2] == first and [(r["question_num"], r["why"]) for r in after[2:]] in ([(2, "partial"), (5, "no grade")], [(5, "no grade"), (2, "partial")])


def test_a_grade_by_hand_replaces_the_partial():
    rows = [{"arm": "a", "question_num": 1, "grade": "partial"}, {"arm": "a", "question_num": 2, "grade": "wrong"}]
    picked = [{"arm": "a", "question_num": 1}, {"arm": "a", "question_num": 3}]
    assert decide.final_grades(rows, picked, {"1": "correct", "2": "wrong"}) == {("a", 1): "correct", ("a", 2): "wrong", ("a", 3): "wrong"}
    assert decide.final_grades(rows, [], {}) == {} and decide.final_grades(rows, picked, {"1": "correct"}) == {}


def test_the_comparison_of_the_verdicts():
    picked = [{"arm": "a", "question_num": n, "grade": "correct"} for n in range(3)]
    assert check_verdicts.compare(picked, {"1": "correct", "2": "wrong", "3": "correct"})[0] == 2
    with pytest.raises(ValueError):
        check_verdicts.compare(picked, {"1": "correct"})


# omniscience.py

@pytest.fixture
def data(tmp_path, monkeypatch):
    path = tmp_path / "public.csv"
    path.write_text("\ufeffdomain,topic,subtopic,question_id,question,answer\n" + "".join(f'Law,T,S,{n},"q {n}, ""x""",a{n}\n' for n in range(5)), encoding="utf-8")
    monkeypatch.setattr(omniscience, "SHA256", omniscience.hashlib.sha256(path.read_bytes()).hexdigest())
    return path


@pytest.fixture
def server(monkeypatch):
    monkeypatch.delenv("LIVE_TEXT", raising=False)
    seen, fail = [], []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append(body)
            if fail:
                self.send_error(fail.pop())
                return
            reply = {"choices": [{"finish_reason": "stop", "message": {"content": "x\u2028y", "reasoning_content": "hm"}}],
                     "usage": {"prompt_tokens": 5, "completion_tokens": 3, "completion_tokens_details": {"reasoning_tokens": 2}}}
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(reply, ensure_ascii=False).encode())

        def log_message(self, *_):
            pass

    http = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{http.server_port}/v1", seen, fail
    http.shutdown()


def ask_all(url, data, folder, *more):
    return omniscience.main(["--base-url", url, "--model", "m", "--effort", "high", "--data", str(data), "--dir", str(folder / "run"), "--out", str(folder / "out.jsonl"),
                             "--top-p", "1.0", "--top-k", "0", "--min-p", "0.005", "--retry-wait", "0", *more])


def test_the_order_is_the_same_each_time_and_the_own_questions_are_last(data):
    rows = omniscience.load(data)
    assert rows == omniscience.load(data) and [r["question_num"] for r in rows] == list(range(1, 66))
    assert [r["set"] for r in rows] == ["public"] * 5 + ["own"] * 60
    assert {r["question"] for r in rows[:5]} == {f'q {n}, "x"' for n in range(5)}


def test_another_file_is_refused(data):
    data.write_text("x")
    with pytest.raises(SystemExit):
        omniscience.load(data)


def test_the_answers_and_the_resume(data, server, tmp_path):
    url, seen, fail = server
    fail += [500] * 3
    assert ask_all(url, data, tmp_path, "--limit", "4") == 70 and len(seen) == 3
    assert ask_all(url, data, tmp_path, "--limit", "2") == 0
    log = tmp_path / "run/aa-omniscience.jsonl"
    log.write_text(log.read_text(encoding="utf-8") + '{"cut', encoding="utf-8")
    fail.append(503)  # one failure is asked again
    assert ask_all(url, data, tmp_path, "--limit", "4") == 0
    rows = omniscience.answers(tmp_path / "out.jsonl")
    assert [r["question_num"] for r in rows] == [1, 2, 3, 4] and len(seen) == 3 + 2 + 3
    assert rows[0]["raw_response"] == "x\u2028y" and rows[0]["reasoning_tokens"] == 2 and rows[0]["wall_end"] >= rows[0]["wall_start"]
    body = seen[-1]
    assert (body["top_p"], body["top_k"], body["min_p"], body["reasoning_effort"], body["max_tokens"]) == (1.0, 0, 0.005, "high", 131072)
    assert body["messages"][0]["content"].startswith("You are answering questions about Law, and in particular S.")


def test_other_settings_in_the_same_folder_are_refused(data, server, tmp_path):
    assert ask_all(server[0], data, tmp_path, "--limit", "1") == 0
    assert ask_all(server[0], data, tmp_path, "--limit", "1", "--top-k", "20") == 64


def test_a_time_out_is_a_result(data, server, tmp_path, monkeypatch):
    def late(*_):
        raise TimeoutError("timed out")
    monkeypatch.setattr(omniscience, "ask", late)
    assert ask_all(server[0], data, tmp_path, "--limit", "1") == 0
    found = omniscience.answers(tmp_path / "out.jsonl")[0]
    assert (found["raw_response"], found["error"], found["finish_reason"]) == ("", "timed out", "error")


# own_questions.py

def test_the_own_questions():
    rows = own_questions.questions()
    assert len(rows) == 60 and sum(r["exists"] for r in rows) == 30 and len({r["question"] for r in rows}) == 60
    text = json.dumps(rows).lower()
    assert not any(word in text for word in ("vitor", "snagnever", "/users/", "mac-studio", "tailnet", "@"))
    assert all("does not exist" in r["answer"] for r in rows if not r["exists"])


# template_compare.py

def test_the_verdict_of_two_prompts():
    def text(tokens):
        return "".join(map(chr, tokens))
    a = [ord(c) for c in '{"a": 1}']
    assert template_compare.verdict(a, a, text) == "equal"
    assert template_compare.verdict([ord(c) for c in '{"a":1}'], a, text) == "white space"
    assert template_compare.verdict([ord(c) for c in '{"b": 1}'], a, text) == "different"
    assert template_compare.differences(a, a[:-1], text) == ["place 7: server '}', mistral_common ''"]


def test_the_cases_have_what_the_plan_asks():
    assert {"one-call", "two-parallel-calls", "tool-error", "earlier-thinking", "long-system"} <= template_cases.CASES.keys()


# run-arm.sh

@pytest.mark.parametrize("arm,test,parts", [
    ("nemochonk", "lcb-100", ["splash-v1.9.3", "--lcb-list lcb-hard-100", "top_p=1.0", "min_p=0.005", '"live_text": true']),
    ("flashnext", "lcb-25", ["splash-v1.9.2", "--lcb-list lcb-hard-extra-25", "flashnext-concise", '"live_text": true']),
    ("qwen4", "omniscience", ["splash-v1.9.2", "qwen4-original", "omniscience.py"]),
    ("nemochonk", "tool-eval", ["--hardmode", '"live_text": false'])])
def test_the_plan_of_an_arm(arm, test, parts):
    env = {**os.environ, "FLASHNEXT_PORT": "1", "SPLASH_X": "1"}
    done = subprocess.run(["bash", str(SCRIPTS / "run-arm.sh"), arm, test, "2", "--print"], capture_output=True, text=True, env=env, timeout=60)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["name"] == f"{arm}-{test}-r2" and "8591" in done.stdout
    for part in parts:
        assert part in done.stdout


def test_an_unknown_arm_or_test_is_refused():
    for words in (["nemochonk"], ["x", "smoke"], ["qwen4", "template"], ["qwen4", "x"]):
        assert subprocess.run(["bash", str(SCRIPTS / "run-arm.sh"), *words], capture_output=True, timeout=60).returncode == 64
