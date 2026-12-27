"""The image check against a small server: both API formats, the tool call, the grades and a failed request."""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "probe"))
import vision_probe as vp  # noqa: E402

ITEMS = [{"name": "Dish soap", "price": 15.45}, {"name": "Notebook A5", "price": 9.06}]
RECEIPTS = [{"id": f"receipt-{n}", "image": "a.png", "store": "Old Mill", "date": "2026-09-07", "items": ITEMS, "total": 24.51}
            for n in (1, 2)]
TRUTH = {"receipts": RECEIPTS, "sketches": [{"id": "sketch-1", "image": "a.png", "elements": ["Search", "Card", "Card"]}]}
RIGHT = json.dumps({k: RECEIPTS[0][k] for k in ("store", "date", "items", "total")})


class Model(BaseHTTPRequestHandler):
    seen: list = []
    fail_on = None

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Model.seen.append((self.path, body))
        text = json.dumps(body)
        if Model.fail_on and Model.fail_on in text:
            self.send_error(500)
            return
        if self.path == "/v1/messages":
            out = {"content": [{"type": "thinking", "thinking": "{"}, {"type": "text", "text": RIGHT}],
                   "usage": {"input_tokens": 7, "output_tokens": 8}}
        else:
            message = {"content": f"```json\n{RIGHT}\n```"}
            if "tools" in body:
                message = {"content": None, "tool_calls": [{"function": {"name": "save_total", "arguments": '{"total": 24.51}'}}]}
            elif "wireframe" in text:
                message = {"content": "<div>Search</div><div>Card</div>"}
            out = {"choices": [{"message": message}], "usage": {"prompt_tokens": 5, "completion_tokens": 6}}
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture
def run(tmp_path):
    (tmp_path / "truth.json").write_text(json.dumps(TRUTH))
    (tmp_path / "a.png").write_bytes(b"image")
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    Model.seen, Model.fail_on = [], None

    def go():
        out = tmp_path / "out.jsonl"
        code = vp.main(["--base-url", f"http://127.0.0.1:{server.server_port}/v1", "--model", "m", "--arm", "a",
                        "--runtime-revision", "1", "--fixtures", str(tmp_path), "--output", str(out)])
        return code, [json.loads(line) for line in out.read_text().splitlines()]
    yield go
    server.shutdown()
    server.server_close()


def test_every_request_is_graded_and_recorded(run):
    code, rows = run()
    assert code == 0 and [(r["kind"], r["correct"]) for r in rows] == [
        ("receipt", True), ("receipt", True), ("sketch", False), ("tool", True), ("messages", True)]
    assert rows[2]["wrong"] == ["label card"]  # the sketch has two, the page has one
    assert all(r["wall_end"] >= r["wall_start"] and r["completion_tokens"] for r in rows) and rows[-1]["prompt_tokens"] == 7
    assert [path for path, _ in Model.seen] == ["/v1/chat/completions"] * 4 + ["/v1/messages"]
    assert not any(key in body for _, body in Model.seen for key in ("temperature", "reasoning_effort", "thinking"))


def test_a_failed_request_is_an_error_and_the_others_run(run):
    Model.fail_on = "save_total"
    code, rows = run()
    assert code == 3 and len(rows) == 5 and [r["kind"] for r in rows if r["error"]] == ["tool"]


@pytest.mark.parametrize("reply,wrong", [
    ("no json", ["item Dish soap", "item Notebook A5", "store", "date", "total"]),
    ('{"store": "OLD MILL", "date": "2026-09-07", "items": [{"name": "dish soap", "price": "$15.45"}], "total": 24.5}',
     ["item Notebook A5", "total"]),
    ("[1]", ["item Dish soap", "item Notebook A5", "store", "date", "total"])])
def test_the_grade_of_a_receipt(reply, wrong):
    assert vp.grade_receipt(reply, RECEIPTS[0]) == wrong


@pytest.mark.parametrize("message", [{}, {"tool_calls": [{"function": {"name": "other", "arguments": "{}"}}]},
                                     {"tool_calls": [{"function": {"name": "save_total", "arguments": '{"total": 1}'}}]}])
def test_a_wrong_tool_call(message):
    assert vp.grade_tool(message, RECEIPTS[0])
