"""bench2.py --resume goes on after an interruption: `rig pause --now`, a signal or a crash. It asks no answered question again."""
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/bench2.py"
MARKER = "if __name__ == '__main__':\n"


class Model(ThreadingHTTPServer):
    """It answers "4" to each question, and it does not answer a question in `slow`. `asked` has the question of each request."""

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.asked, self.slow, self.end = [], set(), threading.Event()
        self.text = "\\boxed{4}"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        text = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["messages"][0]["content"]
        self.server.asked.append(text)
        if text in self.server.slow:
            self.server.end.wait(60)
            return
        body = json.dumps({"model": "m", "choices": [{"finish_reason": "stop", "message": {"content": self.server.text}}],
                           "usage": {"prompt_tokens": 1, "completion_tokens": 1}}).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def bench(tmp_path):
    model = Model()
    threading.Thread(target=model.serve_forever, daemon=True).start()

    class Bench:
        out, server = tmp_path / "answers", model

        def start(self, *extra):
            questions = [{"question_num": i, "dataset_idx": i + 100, "expected": "4",
                          "messages": [{"role": "user", "content": f"q{i}"}]} for i in (1, 2, 3)]
            copy = tmp_path / "bench2.py"
            copy.write_text(SCRIPT.read_text().replace(MARKER, f"LOADERS['math'] = lambda n: {questions!r}\n{MARKER}")
                            .replace("SCRIPT_DIR = Path(__file__).parent", f"SCRIPT_DIR = Path({str(SCRIPT.parent)!r})"))
            model.asked.clear()
            return subprocess.Popen([sys.executable, str(copy), "math", "--model", "m", "--out-dir", str(self.out), *extra],
                                    env={**os.environ, "LMSTUDIO_URL": f"http://127.0.0.1:{model.server_port}/v1",
                                         "PYTHONPATH": str(SCRIPT.parent)}, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

        def run(self, *extra, code=0):
            process = self.start(*extra)
            text = process.communicate(timeout=60)[0]
            assert process.returncode == code, text
            return text

        def interrupt(self, question, *extra):
            """Stop the process while it waits for the answer to this question."""
            model.slow = {question}
            process = self.start(*extra)
            end = time.monotonic() + 30
            while question not in model.asked and time.monotonic() < end:
                time.sleep(0.02)
            process.terminate()
            process.communicate(timeout=30)
            model.slow = set()
            assert question in model.asked

        def asked(self):
            return [q for q in model.asked if q.startswith("q")]

        def log(self):
            (file,) = self.out.glob("*.jsonl")
            return file

        def rows(self):
            return [json.loads(line) for line in self.log().open()]

        def summary(self):
            (file,) = self.out.glob("*_summary.json")
            return json.loads(file.read_text())

    yield Bench()
    model.end.set()
    model.shutdown()


def test_it_goes_on_with_the_question_that_was_interrupted(bench):
    bench.interrupt("q2", "--resume")
    assert [r["question_num"] for r in bench.rows()] == [1] and not list(bench.out.glob("*_summary.json"))
    bench.run("--resume")
    assert bench.asked() == ["q2", "q3"]
    assert [r["question_num"] for r in bench.rows()] == [1, 2, 3]
    assert [bool(r["resumed_at"]) for r in bench.rows()] == [False, True, True]
    summary = bench.summary()
    assert (summary["correct"], summary["total"], len(summary["resumed_at"])) == (3, 3, 1)


def test_the_time_of_the_summary_has_the_earlier_answers(bench):
    bench.interrupt("q3", "--resume")
    rows = bench.rows()
    rows[0]["elapsed_s"] = 1000
    bench.log().write_text("".join(json.dumps(r) + "\n" for r in rows))
    bench.run("--resume")
    assert 1000 <= bench.summary()["elapsed_s"] < 1060


def test_a_line_that_was_cut_is_asked_again(bench):
    bench.interrupt("q3", "--resume")
    with bench.log().open("a") as f:
        f.write('{"question_num": 3, "corr')
    bench.run("--resume")
    assert bench.asked() == ["q3"] and [r["question_num"] for r in bench.rows()] == [1, 2, 3]


def test_an_answer_with_a_unicode_line_separator_stays_one_answer(bench):
    """json.dumps writes U+2028, U+0085 and others as they are, and str.splitlines() breaks a line there."""
    bench.server.text = "a\u2028b\u0085c \\boxed{4}"
    bench.interrupt("q3", "--resume")
    bench.run("--resume")
    assert bench.asked() == ["q3"] and bench.summary()["correct"] == 3 and not list(bench.out.glob("*.retried"))


def test_a_line_that_is_not_an_answer_is_put_aside(bench):
    bench.interrupt("q3", "--resume")
    with bench.log().open("a") as f:
        f.write("3\n{}\n")
    bench.run("--resume")
    assert bench.asked() == ["q3"] and [r["question_num"] for r in bench.rows()] == [1, 2, 3]


def test_an_answer_lost_with_the_server_is_asked_again_but_not_a_timeout(bench):
    """The server can end a moment before bench2.py. A timeout is a result of the model."""
    bench.interrupt("q3", "--resume")
    rows = bench.rows()
    rows[0].update(error="timed out", correct=False)
    rows[1].update(error="[Errno 54] Connection reset by peer", correct=False)
    bench.log().write_text("".join(json.dumps(r) + "\n" for r in rows))
    bench.run("--resume")
    assert bench.asked() == ["q2", "q3"] and bench.summary()["correct"] == 2
    assert [r["question_num"] for r in bench.rows()] == [1, 2, 3]
    (kept,) = bench.out.glob("*.retried")
    assert "Connection reset" in kept.read_text()


def test_the_run_index_has_the_progress(bench, tmp_path, monkeypatch):
    """The live page reads the answers of a step while the test runs (tools/bench/state.py)."""
    index = tmp_path / "logs/state.json"
    monkeypatch.setenv("BENCH_STATE", str(index))
    monkeypatch.setenv("BENCH_STEP", "gpqa")
    bench.interrupt("q3", "--resume")
    (step,) = json.loads(index.read_text())["steps"]
    assert step["files"]["answers"] == str(bench.log().relative_to(tmp_path))
    assert (step["parts_total"], step["parts"]["answers"]["done"]) == (3, 2)
    assert (step["parts"]["answers"]["total"], step["parts"]["answers"]["resumes"]) == (3, True)   # rig pause waits for one answer
    bench.run("--resume")
    (step,) = json.loads(index.read_text())["steps"]
    assert step["parts"]["answers"]["done"] == 3


def test_a_run_without_resume_does_not_say_that_it_goes_on(bench, tmp_path, monkeypatch):
    """`rig pause` then waits for its end: a new start asks every question again."""
    monkeypatch.setenv("BENCH_STATE", str(tmp_path / "logs/state.json"))
    monkeypatch.setenv("BENCH_STEP", "gpqa")
    bench.run()
    (step,) = json.loads((tmp_path / "logs/state.json").read_text())["steps"]
    assert step["parts"]["answers"]["done"] == 3 and "resumes" not in step["parts"]["answers"]


def test_the_questions_are_saved_before_the_first_answer(bench):
    """The live page shows their texts. The file is not *.jsonl, because a campaign joins those files."""
    bench.interrupt("q1", "--resume")
    (file,) = bench.out.glob("*_questions.json")
    assert file.name == bench.log().stem + "_questions.json"
    assert json.loads(file.read_text())[0] == {"question": 1, "name": None, "detail": None, "text": "q1"}
    bench.run("--resume")
    assert len(json.loads(file.read_text())) == 3 and len(list(bench.out.glob("*_questions.json"))) == 1


@pytest.mark.parametrize("fields, name, detail", [
    ({"title": "Two Sum", "platform": "leetcode", "difficulty": "hard"}, "Two Sum", "leetcode, hard"),
    ({"entry_point": "sort_it"}, "sort_it", None), ({"subject": "law"}, None, "law"), ({"type": "Algebra", "level": "Level 5"}, None, "Algebra, Level 5")])
def test_the_name_of_a_question(tmp_path, monkeypatch, fields, name, detail):
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    import bench2
    question = {"question_num": 4, "messages": [{"role": "system", "content": "s"}, {"role": "user", "content": "solve"}], **fields}
    bench2.write_questions(tmp_path / "q.json", [question])
    assert json.loads((tmp_path / "q.json").read_text()) == [{"question": 4, "name": name, "detail": detail, "text": "solve"}]


def test_a_finished_run_is_not_repeated(bench):
    bench.run("--resume")
    before = bench.log().read_text()
    assert "finished" in bench.run("--resume") and bench.asked() == [] and bench.log().read_text() == before


@pytest.mark.parametrize("change", [["--temperature", "0.7"], ["--reasoning-effort", "high"], ["--max-tokens", "9"], ["--top-p", "0.9"]])
def test_answers_of_other_settings_are_not_mixed(bench, change):
    bench.interrupt("q2", "--resume")
    before = bench.log().read_text()
    assert "other settings" in bench.run("--resume", *change, code=64)
    assert bench.asked() == [] and bench.log().read_text() == before


def test_other_questions_are_not_mixed(bench):
    bench.interrupt("q2", "--resume")
    bench.log().write_text(bench.log().read_text().replace('"dataset_idx": 101', '"dataset_idx": 7'))
    assert "other settings" in bench.run("--resume", code=64)


def test_without_the_flag_each_run_is_new(bench):
    bench.interrupt("q2")
    time.sleep(1)       # the name of the file has the second
    bench.run()
    assert bench.asked() == ["q1", "q2", "q3"] and len(list(bench.out.glob("*.jsonl"))) == 2


def test_each_record_has_the_detail_of_its_grade(bench):
    bench.server.text = "\\boxed{5}"
    bench.run()
    assert [(r["correct"], r["grade_reason"], r["grade_detail"]["reason"]["got"]) for r in bench.rows()] == [(False, "wrong", "5")] * 3
