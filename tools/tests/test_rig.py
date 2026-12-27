"""tools/scripts/rig.py against a small HTTP server in place of the model panel. It touches no rig and loads no model."""
import http.server
import importlib.util
import json
import threading
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "rig.py"
KEY = "sk-test"
PORTS = {"flashnext-concise": 8585, "qwen4-concise": 8585, "nemochonk-concise": 8000}


class Panel(http.server.ThreadingHTTPServer):
    """The answers of llama-swap v286 that rig.py uses. `calls` holds each request that changes the model."""

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.model, self.calls, self.refuse = None, [], False


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def answer(self, status, body):
        data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        panel = self.server
        if self.headers["Authorization"] != f"Bearer {KEY}":
            return self.answer(401, "unauthorized")
        if self.path == "/running":
            return self.answer(200, {"running": [] if panel.model is None else [
                {"model": panel.model, "state": "ready", "proxy": f"http://127.0.0.1:{PORTS[panel.model]}"}]})
        if self.path == "/v1/models":
            return self.answer(200, {"data": [
                {"id": m, "description": f"About {m}.", "status": {"value": "loaded" if m == panel.model else "unloaded"}}
                for m in PORTS]})
        if self.path.startswith("/upstream/"):
            name = self.path.split("/")[2]
            panel.calls.append(f"load {name}")
            panel.model = None if panel.refuse else name
            # Splash has no page there: 404 after the model is ready. It answers 403 to an unknown host name.
            ok = self.headers["Host"].split(":")[0] == "mac-studio"
            return self.answer(502 if panel.refuse else 404 if ok else 403, "stop the running server first" if panel.refuse else "")
        return self.answer(404, "")

    def do_POST(self):
        if self.path.startswith("/api/models/unload/") and self.headers["Authorization"] == f"Bearer {KEY}":
            self.server.calls.append("unload " + self.path.rsplit("/", 1)[1])
            self.server.model = None
            return self.answer(200, "OK")
        return self.answer(404, "")


@pytest.fixture
def rig(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("rig", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    panel = Panel()
    threading.Thread(target=panel.serve_forever, args=(0.02,), daemon=True).start()
    (tmp_path / "panel.key").write_text(KEY)
    monkeypatch.setattr(module, "KEY_FILE", tmp_path / "panel.key")
    monkeypatch.setattr(module, "PANEL", f"http://127.0.0.1:{panel.server_port}")
    monkeypatch.setenv("BENCH_REGISTRY", str(tmp_path / "registry"))
    monkeypatch.setattr(module, "answers", lambda url: True)
    monkeypatch.setattr(module, "campaigns", lambda: [])
    monkeypatch.setattr(module.rig_state, "memory", lambda: {"wired_gb": 75.9, "free_gb": 50.0, "swap_used_gb": 0.0})
    module.outside = []         # the ports of servers that the panel did not start
    monkeypatch.setattr(module.rig_state, "busy_ports",
                        lambda: module.outside + ([PORTS[panel.model]] if panel.model else []))
    module.fake = panel
    yield module
    panel.shutdown()
    panel.server_close()


def test_list_shows_each_slot_and_marks_the_one_that_runs(rig, capsys):
    rig.fake.model = "qwen4-concise"
    assert rig.main(["list"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == len(PORTS)
    assert [line.split()[1] for line in lines if line.startswith("*")] == ["qwen4-concise"]
    assert "About nemochonk-concise." in lines[2]


def test_load_starts_a_model_without_a_question_when_none_runs(rig, capsys):
    assert rig.main(["load", "qwen4-concise"]) == 0
    assert rig.fake.calls == ["load qwen4-concise"]
    assert "qwen4-concise is ready" in capsys.readouterr().out


def test_load_of_the_model_that_runs_changes_nothing(rig):
    rig.fake.model = "qwen4-concise"
    assert rig.main(["load", "qwen4-concise"]) == 0
    assert rig.fake.calls == []


def test_an_unknown_slot_is_refused_with_the_names(rig, capsys):
    assert rig.main(["load", "qwen4"]) == 64
    assert rig.fake.calls == [] and "qwen4-concise" in capsys.readouterr().err


@pytest.mark.parametrize("command", [["load", "qwen4-concise"], ["unload"]])
def test_a_stop_of_the_running_model_needs_a_yes(rig, monkeypatch, command):
    rig.fake.model = "flashnext-concise"
    monkeypatch.setattr(rig.sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr("builtins.input", lambda question: "")
    assert rig.main(command) == 75
    assert rig.fake.calls == []
    monkeypatch.setattr("builtins.input", lambda question: "y")
    assert rig.main(command) == 0
    assert len(rig.fake.calls) == 1


@pytest.mark.parametrize("command", [["load", "qwen4-concise"], ["unload"]])
def test_without_a_terminal_only_yes_stops_the_running_model(rig, monkeypatch, command):
    rig.fake.model = "flashnext-concise"
    monkeypatch.setattr(rig.sys.stdin, "isatty", lambda: False, raising=False)
    assert rig.main(command) == 75
    assert rig.fake.calls == []
    assert rig.main([*command, "--yes"]) == 0


@pytest.mark.parametrize("command", [["load", "qwen4-concise", "--yes"], ["unload", "--yes"]])
def test_a_campaign_stops_each_change_also_with_yes(rig, monkeypatch, capsys, command):
    rig.fake.model = "flashnext-concise"
    monkeypatch.setattr(rig, "campaigns", lambda: ["123 python3 tools/bench/run_queue.py"])
    assert rig.main(command) == 75
    assert rig.fake.calls == [] and "run_queue.py" in capsys.readouterr().err


@pytest.mark.parametrize("command", [["load", "qwen4-concise", "--yes"], ["unload", "--yes"]])
@pytest.mark.parametrize("model", [None, "flashnext-concise"])
def test_a_server_from_outside_the_panel_is_not_touched(rig, capsys, command, model):
    rig.fake.model, rig.outside = model, [8080]
    assert rig.main(command) == 69
    assert rig.fake.calls == [] and "8080" in capsys.readouterr().err


def test_a_load_that_fails_says_why_and_that_no_model_runs(rig, capsys):
    rig.fake.refuse = True
    assert rig.main(["load", "qwen4-concise"]) == 69
    error = capsys.readouterr().err
    assert "stop the running server first" in error and "no model" in error


def test_unload_with_no_model_is_not_an_error(rig):
    assert rig.main(["unload"]) == 0
    assert rig.fake.calls == []


def test_status_names_the_model_and_who_started_it(rig, monkeypatch, capsys):
    rig.fake.model, rig.outside = "flashnext-concise", [8080]
    monkeypatch.setattr(rig, "campaigns", lambda: ["123 python3 tools/bench/run_queue.py"])
    assert rig.main(["status"]) == 0
    out = capsys.readouterr().out
    assert "flashnext-concise (ready, port 8585)" in out and "8080" in out and "run_queue.py" in out and "75.9 GB" in out


def test_status_works_when_the_panel_does_not_answer(rig, monkeypatch, capsys):
    monkeypatch.setattr(rig, "PANEL", "http://127.0.0.1:1")
    rig.outside = [8585]
    assert rig.main(["status"]) == 0
    out = capsys.readouterr().out
    assert "does not answer" in out and "8585" in out


def index(name, kind, since, **more):
    step = {"id": "a128-1", "status": "running", "stage": None, "stage_since": None, "started": since, **more}
    return {"campaign": name, "updated": since, "runner": {"pid": 1}, "current": "a128-1" if kind == "step" else None,
            "activity": {"kind": kind, "since": since}, "steps": [step]}


def test_status_shows_what_each_campaign_does(rig, monkeypatch, capsys):
    now = time.time()
    dead = index("dead", "step", now - 9000)
    monkeypatch.setattr(rig.state, "alive", lambda document: document is not dead)
    monkeypatch.setattr(rig.state, "read_all", lambda: [
        index("one", "step", now - 9000, stage="measure", stage_since=now - 12.5 * 60), index("two", "cooldown", now - 200),
        index("three", "step", now - 60), dead, index("over", "done", now), index("halted", "stopped", now), {"campaign": "x"}])
    assert rig.main(["status"]) == 0
    lines = [line for line in capsys.readouterr().out.splitlines() if line.startswith("index")]
    when = time.strftime("%Y-%m-%d %H:%M", time.localtime(now - 9000))
    assert lines == ["index       one: a128-1, measure, 12 min", "index       two: cooldown, 3 min",
                     "index       three: a128-1, running, 1 min", f"index       dead: ended without closing, last change {when}"]


def test_an_index_that_cannot_be_read_does_not_stop_status(rig, monkeypatch, capsys):
    def fail():
        raise OSError("no permission")
    monkeypatch.setattr(rig.state, "read_all", fail)
    assert rig.main(["status"]) == 0
    out = capsys.readouterr().out
    assert "no permission" in out and "embeddings" in out


def test_the_index_does_not_stop_a_load(rig, monkeypatch):
    """A dead queue must not lock the rig: only the processes decide."""
    monkeypatch.setattr(rig.state, "alive", lambda document: True)
    monkeypatch.setattr(rig.state, "read_all", lambda: [index("one", "step", time.time())])
    assert rig.main(["load", "qwen4-concise"]) == 0


def test_load_fails_when_the_panel_does_not_answer(rig, monkeypatch, capsys):
    monkeypatch.setattr(rig, "PANEL", "http://127.0.0.1:1")
    assert rig.main(["load", "qwen4-concise"]) == 69
    assert "does not answer" in capsys.readouterr().err


def test_the_key_is_never_printed(rig, capsys):
    (rig.KEY_FILE).write_text("sk-old")
    assert rig.main(["list"]) == 69
    text = "".join(capsys.readouterr())
    assert "401" in text and "sk-old" not in text


def test_on_another_machine_the_command_goes_to_the_rig(rig, tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(rig, "KEY_FILE", tmp_path / "absent")
    monkeypatch.setattr(rig.sys.stdin, "isatty", lambda: False, raising=False)
    monkeypatch.setattr(rig.subprocess, "call", lambda command: sent.append(command) or 75)
    monkeypatch.setenv("RIG_REPO", "a folder")
    assert rig.main(["load", "qwen4-concise", "--yes"]) == 75
    assert sent == [["ssh", "vitor@mac-studio", "python3 'a folder/tools/scripts/rig.py' load qwen4-concise --yes"]]


@pytest.mark.parametrize("line, found", [
    ("python3 tools/bench/run_queue.py queue.yaml", True), ("bash bench/x-2026/scripts/run-all.sh", True),
    ("python3 LocalProjects/local-llms/tools/scripts/rig.py status", False), ("splash serve --port 8585", False)])
def test_what_counts_as_a_campaign(rig, line, found):
    assert bool(rig.re.search(rig.CAMPAIGN, line)) is found
