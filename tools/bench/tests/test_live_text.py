"""A streamed answer gives the same result as a whole one, and its text goes to a file while it comes."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import live_text


def chunk(delta=None, finish=None, **rest):
    return {"choices": [{"index": 0, "delta": delta or {}, "finish_reason": finish}], **rest}


ANSWER = [chunk({"role": "assistant", "content": ""}),
          chunk(prompt_progress={"total": 500, "cache": 64, "processed": 500, "time_ms": 400}),
          chunk({"reasoning_content": "Let me "}), chunk({"reasoning_content": "see. é"}),
          chunk({"content": "\n\nThe answer"}), chunk({"content": " is 4.\n"}), chunk(finish="stop"),
          {"choices": [], "usage": {"prompt_tokens": 500, "completion_tokens": 9,
                                    "completion_tokens_details": {"reasoning_tokens": 5}}}]


@pytest.fixture
def server():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            self.server.asked.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response_only(200)
            self.send_header("Server", self.server.name)
            self.end_headers()
            try:
                for piece in self.server.chunks:
                    if isinstance(piece, float):
                        time.sleep(piece)
                    else:
                        self.wfile.write((piece if isinstance(piece, str) else f"data: {json.dumps(piece)}\n\n").encode())
                if self.server.done:
                    self.wfile.write(b"data: [DONE]\n\n")
            except OSError:
                self.server.left.set()

    one = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    one.asked, one.chunks, one.done, one.name, one.left = [], ANSWER, True, "Splash", threading.Event()
    one.url = f"http://127.0.0.1:{one.server_port}/v1/chat/completions"
    threading.Thread(target=one.serve_forever, daemon=True).start()
    yield one
    one.shutdown()
    one.server_close()


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def text(path, kind):
    return "".join(row["value"] for row in rows(path) if row["kind"] == kind)


def test_the_answer_has_the_format_of_a_whole_one(server, tmp_path):
    before = time.time()
    data = live_text.ask(server.url, {"model": "m", "messages": []}, 7, tmp_path / "text.jsonl", 10)
    assert data["choices"][0] == {"finish_reason": "stop", "message": {"content": "\n\nThe answer is 4.\n",
                                                                       "reasoning_content": "Let me see. é"}}
    assert data["usage"]["completion_tokens"] == 9 and data["usage"]["completion_tokens_details"]["reasoning_tokens"] == 5
    (asked,) = server.asked
    assert asked == {"model": "m", "messages": [], "stream": True, "stream_options": {"include_usage": True}, "return_progress": True}
    found = rows(tmp_path / "text.jsonl")
    assert [row["kind"] for row in found] == ["start", "read", "think", "answer", "end"]
    assert found[1]["value"] == [500, 500, 64] and found[-1]["value"] is True
    assert text(tmp_path / "text.jsonl", "think") == "Let me see. é" and text(tmp_path / "text.jsonl", "answer") == "\n\nThe answer is 4.\n"
    assert all(row["question"] == 7 and before - .001 <= row["t"] <= time.time() + .001 for row in found)


def test_omlx_strips_a_whole_answer_so_the_streamed_one_is_stripped_too(server, tmp_path):
    server.name = "uvicorn"
    data = live_text.ask(server.url, {}, 1, tmp_path / "text.jsonl", 10)
    assert data["choices"][0]["message"]["content"] == "The answer is 4."


def test_the_text_is_in_the_file_before_the_answer_ends(server, tmp_path):
    server.chunks = [chunk({"content": "one "}), 0.4, chunk({"content": "two "}), 1.5, chunk({"content": "three"}), *ANSWER[-2:]]
    asking = threading.Thread(target=live_text.ask, args=(server.url, {}, 1, tmp_path / "text.jsonl", 10))
    asking.start()
    time.sleep(1)
    assert asking.is_alive() and text(tmp_path / "text.jsonl", "answer") == "one two "
    asking.join()
    assert text(tmp_path / "text.jsonl", "answer") == "one two three"


def test_many_small_pieces_make_few_rows(server, tmp_path):
    server.chunks = [chunk({"content": "x"})] * 5000 + ANSWER[-2:]
    start = time.time()
    data = live_text.ask(server.url, {}, 1, tmp_path / "text.jsonl", 30)
    assert data["choices"][0]["message"]["content"] == "x" * 5000 == text(tmp_path / "text.jsonl", "answer")
    assert len(rows(tmp_path / "text.jsonl")) <= 4 + (time.time() - start) / live_text.EVERY_S


@pytest.mark.parametrize("chunks, done, words", [
    ([chunk({"content": "a"}), {"error": {"message": "request timed out", "type": "server_error", "code": "request_timeout"}}], True,
     "the server ended the stream: request_timeout"),
    ([chunk({"content": "a"}), {"error": "bad"}], True, "the server ended the stream: bad"),
    ([chunk({"content": "a"})], False, "the stream ended before the answer"),
    ([], True, "the stream ended before the answer"),
    ([chunk({"content": "a"}, "stop")], False, "the stream ended before the number of tokens"),
])
def test_an_answer_that_did_not_come_is_an_error(server, tmp_path, chunks, done, words):
    server.chunks, server.done = chunks, done
    with pytest.raises(live_text.Broken) as error:
        live_text.ask(server.url, {}, 1, tmp_path / "text.jsonl", 10)
    assert str(error.value) == words and "timed out" not in words  # bench2.py asks again, except after a timeout
    assert rows(tmp_path / "text.jsonl")[-1]["kind"] == "end" and rows(tmp_path / "text.jsonl")[-1]["value"] is False


def test_the_time_limit_is_for_the_whole_answer(server, tmp_path):
    server.chunks = [piece for _ in range(100) for piece in (chunk({"content": "x"}), 0.05)]
    start = time.time()
    with pytest.raises(TimeoutError, match="timed out"):
        live_text.ask(server.url, {}, 1, tmp_path / "text.jsonl", 0.5)
    assert time.time() - start < 2 and server.left.wait(5)  # the server sees that nobody waits


@pytest.mark.parametrize("rest", [[3.0], [": keep-alive\n\n", 0.05] * 60])
def test_the_time_limit_holds_when_no_text_comes(server, tmp_path, rest):
    server.chunks = [chunk({"content": "x"}), 0.3, *rest]
    start = time.time()
    with pytest.raises(TimeoutError, match="timed out"):
        live_text.ask(server.url, {}, 1, tmp_path / "text.jsonl", 0.6)
    assert time.time() - start < .85


def test_a_file_that_cannot_be_written_does_not_change_the_answer(server, tmp_path, capsys):
    data = live_text.ask(server.url, {}, 1, tmp_path / "absent" / "text.jsonl", 10)
    assert data["choices"][0]["message"]["content"] == "\n\nThe answer is 4.\n"
    assert capsys.readouterr().err.count("live text is not written") == 1


def test_the_file_keeps_the_earlier_questions(server, tmp_path):
    for question in (1, 2):
        live_text.ask(server.url, {}, question, tmp_path / "text.jsonl", 10)
    assert [row["question"] for row in rows(tmp_path / "text.jsonl") if row["kind"] == "start"] == [1, 2]


DETAIL = {"done": 3, "of": 3, "reason": None}


def grading(path):
    one = live_text.Grading(path, 7)
    one.begin(3)
    for done in (1, 2, 3):
        one.ran(done)
    one.verdict(True, DETAIL)
    return [(row["question"], row["kind"], row["value"]) for row in rows(path)]


def test_the_grader_writes_its_steps(tmp_path, monkeypatch):
    monkeypatch.setattr(live_text, "EVERY_S", 0)
    assert grading(tmp_path / "text.jsonl") == [(7, "check", 3), (7, "test", 1), (7, "test", 2), (7, "test", 3),
                                                (7, "verdict", {"correct": True, **DETAIL})]


def test_fast_tests_make_one_row(tmp_path, monkeypatch):
    monkeypatch.setattr(live_text, "EVERY_S", 60)
    assert [row[1:] for row in grading(tmp_path / "text.jsonl")] == [("check", 3), ("test", 3), ("verdict", {"correct": True, **DETAIL})]


def test_a_grader_that_cannot_write_goes_on(tmp_path, capsys):
    one = live_text.Grading(tmp_path, 7)  # a folder
    one.begin(None)
    one.verdict(False, DETAIL)
    assert capsys.readouterr().err.count("the live text is not written") == 1
