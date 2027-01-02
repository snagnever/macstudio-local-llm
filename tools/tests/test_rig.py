"""tools/scripts/rig.py against a small HTTP server in place of the model panel. It touches no rig and loads no model."""
import http.server
import importlib.util
import json
import subprocess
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
        self.model, self.calls, self.refuse, self.no_lock = None, [], False, False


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
        if self.path in ("/api/models/pause", "/api/models/resume"):
            action = self.path.rsplit("/", 1)[1]
            self.server.calls.append(action)
            if self.server.no_lock:
                return self.answer(500, "failed to save pause state")
            if action == "pause":           # the real panel unloads the model too
                self.server.model = None
            return self.answer(200, {"paused": action == "pause"})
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
    monkeypatch.setenv("RIG_REPO", str(SCRIPT.parents[2]))      # this copy is the main checkout
    monkeypatch.setattr(module, "PANEL", f"http://127.0.0.1:{panel.server_port}")
    monkeypatch.setenv("BENCH_REGISTRY", str(tmp_path / "registry"))
    monkeypatch.setattr(module, "answers", lambda url: True)
    monkeypatch.setattr(module, "HOLD_FILE", tmp_path / "state" / "hold.json")
    monkeypatch.setattr(module, "campaigns", lambda: [])
    module.real_manifests = module.running_manifests
    monkeypatch.setattr(module, "running_manifests", lambda: [])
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


def test_hold_locks_the_panel_and_status_shows_it_between_two_queues(rig, capsys):
    assert rig.main(["hold", "splash-2026-12"]) == 0
    assert rig.fake.calls == ["pause"]
    capsys.readouterr()
    assert rig.main(["status"]) == 0
    out = capsys.readouterr().out
    assert "splash-2026-12" in out and "no campaign process now" in out


def test_status_without_a_hold_says_so(rig, capsys):
    assert rig.main(["status"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert "hold        none" in out and "campaign    no campaign process now" in out


@pytest.mark.parametrize("command", [["load", "qwen4-concise", "--yes"], ["unload", "--yes"]])
def test_a_hold_stops_each_change_also_with_yes(rig, capsys, command):
    rig.main(["hold", "splash-2026-12"])
    rig.fake.model = "flashnext-concise"
    assert rig.main(command) == 75
    assert rig.fake.calls == ["pause"] and "splash-2026-12" in capsys.readouterr().err


def test_hold_asks_before_it_stops_the_running_model(rig, monkeypatch):
    rig.fake.model = "flashnext-concise"
    monkeypatch.setattr(rig.sys.stdin, "isatty", lambda: False, raising=False)
    assert rig.main(["hold", "splash-2026-12"]) == 75
    assert rig.fake.calls == [] and not rig.HOLD_FILE.exists()
    assert rig.main(["hold", "splash-2026-12", "--yes"]) == 0
    assert rig.fake.model is None


def test_a_second_campaign_does_not_get_the_rig(rig, capsys):
    rig.main(["hold", "splash-2026-12"])
    assert rig.main(["hold", "other-2026-12", "--yes"]) == 75
    assert "splash-2026-12" in capsys.readouterr().err
    assert rig.fake.calls == ["pause"]


def test_the_same_campaign_can_hold_again_and_keeps_the_first_time(rig):
    """A restart of the panel removes its lock, so a second hold sets it again."""
    rig.main(["hold", "splash-2026-12"])
    before = rig.HOLD_FILE.read_text()
    assert rig.main(["hold", "splash-2026-12"]) == 0
    assert rig.fake.calls == ["pause", "pause"] and rig.HOLD_FILE.read_text() == before


def test_hold_is_refused_while_another_campaign_runs(rig, monkeypatch, capsys):
    monkeypatch.setattr(rig, "campaigns", lambda: ["1 python3 run_queue.py --campaign bench/other-2026-12 queue.txt"])
    assert rig.main(["hold", "splash-2026-12", "--yes"]) == 75
    assert rig.fake.calls == [] and "other-2026-12" in capsys.readouterr().err


def test_a_campaign_that_runs_already_can_hold_with_its_own_server(rig, monkeypatch):
    rig.outside = [8585]
    monkeypatch.setattr(rig, "campaigns", lambda: ["1 python3 run_queue.py --campaign bench/splash-2026-12 queue.txt"])
    assert rig.main(["hold", "splash-2026-12"]) == 0


def test_a_campaign_name_inside_another_name_does_not_count_as_its_own(rig, monkeypatch):
    monkeypatch.setattr(rig, "campaigns", lambda: ["1 python3 run_queue.py --campaign bench/splash-2026-12b queue.txt"])
    assert rig.main(["hold", "splash-2026-12"]) == 75


def test_hold_is_refused_while_a_server_from_outside_the_panel_runs(rig, capsys):
    rig.outside = [8080]
    assert rig.main(["hold", "splash-2026-12", "--yes"]) == 69
    assert rig.fake.calls == [] and "8080" in capsys.readouterr().err


def test_a_hold_that_cannot_lock_the_panel_leaves_no_hold(rig, capsys):
    rig.fake.no_lock = True
    assert rig.main(["hold", "splash-2026-12"]) == 69
    assert not rig.HOLD_FILE.exists() and "pause state" in capsys.readouterr().err


def test_release_unlocks_the_panel_and_a_load_works_again(rig):
    rig.main(["hold", "splash-2026-12"])
    assert rig.main(["release", "splash-2026-12"]) == 0
    assert rig.main(["load", "qwen4-concise"]) == 0
    assert rig.fake.calls == ["pause", "resume", "load qwen4-concise"]


def test_only_the_name_of_the_campaign_that_holds_releases_the_rig(rig, capsys):
    rig.main(["hold", "splash-2026-12"])
    assert rig.main(["release", "other-2026-12"]) == 75
    assert rig.fake.calls == ["pause"] and rig.HOLD_FILE.exists()
    assert "splash-2026-12" in capsys.readouterr().err


def test_release_is_refused_while_a_campaign_runs(rig, monkeypatch):
    rig.main(["hold", "splash-2026-12"])
    monkeypatch.setattr(rig, "campaigns", lambda: ["1 python3 run_queue.py"])
    assert rig.main(["release", "splash-2026-12"]) == 75
    assert rig.fake.calls == ["pause"] and rig.HOLD_FILE.exists()


def test_a_release_that_cannot_unlock_the_panel_keeps_the_hold(rig):
    rig.main(["hold", "splash-2026-12"])
    rig.fake.no_lock = True
    assert rig.main(["release", "splash-2026-12"]) == 69
    assert rig.HOLD_FILE.exists()


def test_release_without_a_hold_changes_nothing(rig, capsys):
    assert rig.main(["release", "splash-2026-12"]) == 0
    assert rig.fake.calls == [] and "not held" in capsys.readouterr().out


def test_a_hold_file_that_is_not_readable_still_holds_the_rig(rig, capsys):
    rig.HOLD_FILE.parent.mkdir()
    rig.HOLD_FILE.write_text("")
    assert rig.main(["load", "qwen4-concise", "--yes"]) == 75
    assert rig.fake.calls == [] and str(rig.HOLD_FILE) in capsys.readouterr().err


@pytest.mark.parametrize("name", ["", "../x", "two words"])
def test_hold_refuses_a_name_that_is_not_a_campaign(rig, name):
    assert rig.main(["hold", name]) == 64
    assert not rig.HOLD_FILE.exists()


class Queue:
    """The index of a queue that this test process runs, written by the real tools/bench/state.py."""

    def __init__(self, rig, folder, name):
        self.index = rig.state.State(folder / "bench" / name)
        self.index.start_runner("queue", "scripts/queue.txt")
        self.index.begin_step("e1-a")
        self.pause = self.index.campaign / "logs" / "PAUSE"

    def answer(self, act, asked=lambda pause: pause.exists()):
        """Do `act` after rig.py asked for the pause, as the queue does at the end of its line."""
        def work():
            while not asked(self.pause):
                time.sleep(0.01)
            time.sleep(0.1)
            act()
        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        return thread

    def paused(self):
        self.index.activity("paused")


@pytest.fixture
def queue(rig, tmp_path, monkeypatch):
    """splash-2026-12 holds the rig and runs a line of its queue, with its own server."""
    monkeypatch.setattr(rig, "POLL_S", 0.01)
    rig.main(["hold", "splash-2026-12"])
    rig.fake.calls.clear()
    monkeypatch.setattr(rig, "campaigns", lambda: ["1 python3 run_queue.py --campaign bench/splash-2026-12 queue.txt"])
    return Queue(rig, tmp_path, "splash-2026-12")


def test_pause_waits_for_the_queue_and_then_a_person_can_load(rig, queue, capsys):
    queue.answer(queue.paused)
    assert rig.main(["pause"]) == 0
    assert queue.pause.read_text() == "part\n" and rig.fake.calls == ["resume"]
    assert "e1-a" in capsys.readouterr().out       # what it waits for
    assert rig.main(["load", "qwen4-concise"]) == 0 and rig.main(["unload", "--yes"]) == 0
    assert rig.HOLD_FILE.exists() and rig.main(["hold", "other-2026-12"]) == 75


def test_resume_stops_the_model_of_the_person_and_locks_the_panel(rig, queue, monkeypatch):
    queue.answer(queue.paused)
    rig.main(["pause"])
    rig.main(["load", "qwen4-concise"])
    monkeypatch.setattr(rig.sys.stdin, "isatty", lambda: False, raising=False)
    assert rig.main(["resume"]) == 75 and queue.pause.exists() and rig.fake.model == "qwen4-concise"
    assert rig.main(["resume", "--yes"]) == 0
    assert not queue.pause.exists() and rig.fake.model is None and rig.fake.calls[-1] == "pause"
    assert json.loads(rig.HOLD_FILE.read_text())["campaign"] == "splash-2026-12"


def test_pause_now_asks_for_an_interruption_also_after_a_normal_pause(rig, queue):
    queue.pause.write_text("line\n")
    queue.answer(queue.paused, lambda pause: pause.read_text() == "now\n")
    assert rig.main(["pause", "--now"]) == 0


def test_pause_line_waits_for_the_end_of_the_line(rig, queue, capsys):
    queue.index.part("e1-a", "answers", done=3, total=100, resumes=True)
    queue.answer(queue.paused)
    assert rig.main(["pause", "--line"]) == 0 and queue.pause.read_text() == "line\n"
    assert "the end of this line" in capsys.readouterr().out


def test_an_option_changes_a_request_that_waits(rig, queue):
    queue.pause.write_text("part\n")
    queue.answer(queue.paused, lambda pause: pause.read_text() == "line\n")
    assert rig.main(["pause", "--line"]) == 0


def test_now_and_line_do_not_go_together(rig, queue):
    with pytest.raises(SystemExit) as stop:
        rig.main(["pause", "--now", "--line"])
    assert stop.value.code == 64 and not queue.pause.exists()


@pytest.mark.parametrize("resumes, older, waits", [
    (True, False, "the end of the answer in progress"),
    (False, False, "the end of this line, because its test cannot go on after an interruption"),
    (True, True, "the end of this line, because the tools of the queue are older"),
    (None, False, "the end of the answer in progress if the test can go on after an interruption, or else the end of this line"),
])
def test_pause_says_what_it_waits_for(rig, queue, capsys, resumes, older, waits):
    if resumes is not None:     # None: the model still loads, and the test did not say it yet
        queue.index.part("e1-a", "answers", done=3, total=100, resumes=resumes)
    if older:
        queue.index.apply(lambda document: document["runner"].pop("pauses_at_part"))
    queue.answer(queue.paused)
    assert rig.main(["pause"]) == 0
    out = capsys.readouterr().out
    assert f"Waiting for {waits}. rig pause --now" in out


def test_a_pause_between_two_lines_names_no_line(rig, queue, capsys):
    queue.index.end_step("e1-a", 0)
    queue.index.activity("cooldown", time.time() + 60)
    queue.answer(queue.paused)
    assert rig.main(["pause"]) == 0
    assert "Waiting for the queue, which has no line now" in capsys.readouterr().out


def test_a_normal_pause_does_not_weaken_a_pause_now(rig, queue):
    queue.pause.write_text("now\n")
    queue.paused()
    assert rig.main(["pause"]) == 0 and queue.pause.read_text() == "now\n"


def test_no_model_starts_before_the_queue_is_paused(rig, queue, capsys):
    """The request is there, and the line still measures."""
    queue.pause.write_text("line\n")
    assert rig.main(["load", "qwen4-concise", "--yes"]) == 75 and rig.fake.calls == []
    rig.main(["status"])
    assert "splash-2026-12: pause requested, waits for the end of this line. rig pause --now" in capsys.readouterr().out


def test_an_index_that_is_lost_does_not_look_like_a_pause(rig, queue):
    queue.pause.write_text("line\n")
    queue.index.path.write_text("")
    assert rig.main(["load", "qwen4-concise", "--yes"]) == 75 and rig.fake.calls == []


def test_status_shows_the_pause(rig, queue, capsys):
    queue.pause.write_text("line\n")
    queue.paused()
    rig.main(["status"])
    out = capsys.readouterr().out
    assert "rig resume" in out and "splash-2026-12: paused" in out


def test_pause_holds_the_rig_for_a_campaign_that_did_not(rig, queue):
    rig.HOLD_FILE.unlink()
    queue.answer(queue.paused)
    assert rig.main(["pause"]) == 0
    assert json.loads(rig.HOLD_FILE.read_text())["campaign"] == "splash-2026-12"


def test_resume_before_the_queue_paused_cancels_the_request(rig, queue, capsys):
    rig.outside = [8591]            # the server of the line
    queue.pause.write_text("line\n")
    assert rig.main(["resume"]) == 0
    assert not queue.pause.exists() and rig.fake.calls == [] and "cancelled" in capsys.readouterr().out


def test_a_queue_that_ends_before_the_pause_also_frees_the_rig(rig, queue, monkeypatch):
    def end():
        monkeypatch.setattr(rig, "campaigns", lambda: [])
        queue.index.end_runner("done")
    queue.answer(end)
    assert rig.main(["pause"]) == 0 and rig.fake.calls == ["resume"]
    assert queue.pause.exists()     # the next queue of the campaign waits


def test_resume_tells_how_to_start_a_queue_that_is_gone(rig, queue, monkeypatch, capsys):
    """For example after a restart of the Mac."""
    queue.pause.write_text("line\n")
    monkeypatch.setattr(rig, "campaigns", lambda: [])
    queue.index.end_runner("stopped", "signal")
    assert rig.main(["resume"]) == 0
    out = capsys.readouterr().out
    assert "run_queue.py --campaign bench/splash-2026-12 bench/splash-2026-12/scripts/queue.txt" in out and not queue.pause.exists()


def test_resume_is_refused_while_a_server_from_outside_the_panel_runs(rig, queue):
    queue.pause.write_text("line\n")
    queue.paused()
    rig.outside = [8080]
    assert rig.main(["resume", "--yes"]) == 69 and queue.pause.exists() and rig.fake.calls == []


def test_a_load_during_a_pause_is_refused_while_another_queue_runs(rig, queue, tmp_path, capsys):
    queue.pause.write_text("line\n")
    queue.paused()
    Queue(rig, tmp_path, "other-2026-12")
    assert rig.main(["load", "qwen4-concise"]) == 75 and "other-2026-12" in capsys.readouterr().err


def test_with_two_queues_the_name_is_necessary(rig, queue, tmp_path, capsys):
    other = Queue(rig, tmp_path, "other-2026-12")
    assert rig.main(["pause"]) == 64 and not queue.pause.exists() and not other.pause.exists()
    assert "other-2026-12" in capsys.readouterr().err
    assert rig.main(["pause", "other-2026-12"]) == 75 and not other.pause.exists()      # splash-2026-12 holds the rig


def test_a_queue_with_older_tools_cannot_pause(rig, queue, capsys):
    queue.index.apply(lambda document: document["runner"].pop("can_pause"))
    assert rig.main(["pause"]) == 75 and not queue.pause.exists()
    assert "logs/STOP" in capsys.readouterr().err


def test_pause_without_a_queue_changes_nothing(rig, capsys):
    assert rig.main(["pause"]) == 75 and rig.main(["pause", "splash-2026-12"]) == 75
    assert rig.main(["resume"]) == 0 and "no campaign is paused" in capsys.readouterr().out
    assert rig.fake.calls == [] and not rig.HOLD_FILE.exists()


def test_a_campaign_does_not_take_the_rig_back_with_hold(rig, queue, capsys):
    queue.pause.write_text("line\n")
    queue.paused()
    rig.fake.model = "qwen4-concise"
    assert rig.main(["hold", "splash-2026-12", "--yes"]) == 75 and rig.fake.model == "qwen4-concise"
    assert "rig resume" in capsys.readouterr().err


def test_release_removes_the_request_of_a_queue_that_is_gone(rig, queue, monkeypatch):
    queue.pause.write_text("line\n")
    monkeypatch.setattr(rig, "campaigns", lambda: [])
    queue.index.end_runner("done")
    assert rig.main(["release", "splash-2026-12"]) == 0 and not queue.pause.exists()


def recorded(rig, name="splash-2026-12"):
    path = rig.state.recordings() / name / "logs/state.json"
    return [s["id"] for s in json.loads(path.read_text())["steps"]] if path.exists() else None


def ended(queue, step="p1-a"):
    """A step that ended with older tools: the queue did not copy it."""
    queue.index.begin_step(step, "p1", files={"memory": "logs/a-mem.jsonl"})
    (queue.index.campaign / "logs/a-mem.jsonl").write_text("{}\n")
    queue.index.end_step(step, 0)


def test_release_saves_the_recordings(rig, queue, monkeypatch, capsys):
    ended(queue)
    monkeypatch.setattr(rig, "campaigns", lambda: [])
    queue.index.end_runner("done")
    assert rig.main(["release", "splash-2026-12"]) == 0
    assert recorded(rig) == ["p1-a"] and "1 step" in capsys.readouterr().out


def test_a_copy_that_fails_does_not_keep_the_rig_held(rig, queue, monkeypatch, capsys):
    ended(queue)
    monkeypatch.setattr(rig, "campaigns", lambda: [])
    queue.index.end_runner("done")
    rig.state.recordings().write_text("a file where the folder must be")
    assert rig.main(["release", "splash-2026-12"]) == 0 and not rig.HOLD_FILE.exists()
    assert "rig save splash-2026-12" in capsys.readouterr().out


def test_save_copies_one_campaign_or_all_of_them(rig, queue, tmp_path):
    ended(queue)
    ended(Queue(rig, tmp_path, "other-2026-12"))
    assert rig.main(["save", "other-2026-12"]) == 0
    assert recorded(rig) is None and recorded(rig, "other-2026-12") == ["p1-a"]
    assert rig.main(["save"]) == 0 and recorded(rig) == ["p1-a"]
    assert rig.fake.calls == []


def test_save_says_when_the_worktree_is_gone(rig, queue, capsys):
    ended(queue)
    assert rig.main(["save", "splash-2026-12"]) == 0
    queue.index.path.unlink()
    assert rig.main(["save", "splash-2026-12"]) == 0 and "worktree is gone" in capsys.readouterr().out
    assert rig.main(["save", "unknown"]) == 64


def test_save_fails_when_the_worktree_is_gone_and_there_is_no_copy(rig, queue, capsys):
    queue.index.path.unlink()
    assert rig.main(["save", "splash-2026-12"]) == 69 and "no copy" in capsys.readouterr().err


def git(folder, *arguments):
    subprocess.run(["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@t", *arguments], check=True,
                   capture_output=True)


def manifest(folder, name, status, branch):
    path = folder / "bench" / name / "campaign.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"id: {name}\nstatus: {status}\nlinks:\n  plans:\n  - plan.md\n  branch: {branch}\n")


@pytest.fixture
def worktrees(tmp_path):
    """A main checkout, and one worktree for each of the campaigns a and b. b was cut from a, so it has a copy of a."""
    main = tmp_path / "main"
    main.mkdir()
    git(main, "init", "-q", "-b", "main")
    manifest(main, "a", "proposed", "bench/a")
    git(main, "add", "-A")
    git(main, "commit", "-q", "-m", "x")
    for name in ("a", "b"):
        git(main, "worktree", "add", "-q", "-b", f"bench/{name}", str(tmp_path / name))
    manifest(tmp_path / "a", "a", "running", "bench/a")
    manifest(tmp_path / "b", "a", "running", "bench/a")
    manifest(tmp_path / "b", "b", "running", "'bench/b'")
    return tmp_path


def test_the_manifests_of_each_worktree_count_only_on_their_own_branch(rig, worktrees):
    found = rig.real_manifests(worktrees / "main")
    assert [(name, Path(folder).name) for name, folder in found] == [("a", "a"), ("b", "b")]


def test_a_closed_campaign_is_not_listed(rig, worktrees):
    manifest(worktrees / "a", "a", "done", "bench/a")
    assert [name for name, _ in rig.real_manifests(worktrees / "main")] == ["b"]


def test_status_shows_the_running_manifests(rig, monkeypatch, capsys):
    monkeypatch.setattr(rig, "running_manifests", lambda: [("splash-2026-12", "/x/splash")])
    assert rig.main(["status"]) == 0
    out = capsys.readouterr().out
    assert "splash-2026-12" in out and "/x/splash" in out and "no campaign process now" in out


def test_status_says_when_the_manifests_cannot_be_read(rig, monkeypatch, tmp_path, capsys):
    """The absence of a campaign must not look like an answer of git that failed."""
    monkeypatch.setattr(rig, "running_manifests", lambda: rig.real_manifests(tmp_path))
    assert rig.main(["status"]) == 0
    assert "cannot read the manifests" in capsys.readouterr().out


def main_checkout(folder):
    """A checkout with a rig.py that writes its arguments and ends with 75."""
    script = folder / "tools" / "scripts" / "rig.py"
    script.parent.mkdir(parents=True)
    script.write_text("import pathlib, sys\npathlib.Path(__file__).with_name('called').write_text(' '.join(sys.argv[1:]))\nsys.exit(75)\n")
    return script.with_name("called")


@pytest.mark.parametrize("absolute", [True, False])
def test_on_the_rig_another_worktree_uses_the_copy_of_the_main_checkout(rig, tmp_path, monkeypatch, absolute):
    """An old worktree has an old rig.py, which does not know the newer rules."""
    called = main_checkout(tmp_path / "main")
    monkeypatch.setattr(rig.Path, "home", lambda: tmp_path)
    monkeypatch.setenv("RIG_REPO", str(tmp_path / "main") if absolute else "main")
    assert rig.main(["load", "qwen4-concise", "--yes"]) == 75
    assert called.read_text() == "load qwen4-concise --yes" and rig.fake.calls == []


def test_a_link_to_the_main_checkout_does_not_call_itself(rig, tmp_path, monkeypatch):
    (tmp_path / "link").symlink_to(SCRIPT.parents[2])
    monkeypatch.setenv("RIG_REPO", str(tmp_path / "link"))
    monkeypatch.setattr(rig.subprocess, "call", lambda command: pytest.fail(f"it called {command}"))
    assert rig.main(["load", "qwen4-concise"]) == 0


def test_without_the_main_checkout_the_command_uses_its_own_copy(rig, tmp_path, monkeypatch):
    monkeypatch.setenv("RIG_REPO", str(tmp_path / "absent"))
    assert rig.main(["load", "qwen4-concise"]) == 0
    assert rig.fake.calls == ["load qwen4-concise"]


# rig note

SIGNS = ("CLAUDECODE", "CODEX_THREAD_ID", "QWEN_CODE", "OPENCODE")


@pytest.fixture
def noted(rig, tmp_path, monkeypatch):
    """A campaign that holds the rig and has a run index. No agent runs the tests, also when one does."""
    for sign in SIGNS:
        monkeypatch.delenv(sign, raising=False)
    rig.write_hold("alpha")
    queue = Queue(rig, tmp_path, "alpha")
    queue.file = queue.index.campaign / "logs/notes.jsonl"
    queue.rows = lambda: [json.loads(line) for line in queue.file.read_text().splitlines()]
    return queue


def test_a_note_goes_to_the_campaign_that_holds_the_rig(rig, noted, capsys):
    noted.index.apply(lambda d: d["steps"][0].update(phase="p1"))
    before = time.time()
    assert rig.main(["note", "--agent", "claude", "  Both engines\n load the model. "]) == 0
    assert rig.main(["note", "--agent", "codex", "Não cabe: 128k."]) == 0
    first, second = noted.rows()
    assert before <= first.pop("t") <= time.time()
    assert first == {"agent": "claude", "text": "Both engines load the model.", "phase": "p1"}
    assert (second["agent"], second["text"]) == ("codex", "Não cabe: 128k.")
    assert "alpha" in capsys.readouterr().out and rig.fake.calls == []


@pytest.mark.parametrize("sign, agent", [*zip(SIGNS, ("claude", "codex", "qwen", "opencode"))])
def test_the_program_that_runs_the_command_signs_the_note(rig, noted, monkeypatch, sign, agent):
    monkeypatch.setenv(sign, "1")
    assert rig.main(["note", "The tests start."]) == 0
    assert noted.rows()[0]["agent"] == agent


@pytest.mark.parametrize("signs", [(), ("CLAUDECODE", "CODEX_THREAD_ID")])
def test_with_no_agent_or_with_two_the_command_asks_for_the_name(rig, noted, monkeypatch, capsys, signs):
    """An agent that another one started has the variables of both, so neither is sure."""
    for sign in signs:
        monkeypatch.setenv(sign, "1")
    assert rig.main(["note", "The tests start."]) == 64
    assert "--agent" in capsys.readouterr().err and not noted.file.exists()
    assert rig.main(["note", "--agent", "codex", "The tests start."]) == 0
    assert noted.rows()[0]["agent"] == "codex"


@pytest.mark.parametrize("name, agent", [("Claude Code", "claude"), ("qwen-code", "qwen"), ("OpenCode", "opencode"), ("Hermes", "Hermes")])
def test_the_name_of_a_known_agent_has_one_form(rig, noted, name, agent):
    assert rig.main(["note", "--agent", name, "The tests start."]) == 0
    assert noted.rows()[0]["agent"] == agent


@pytest.mark.parametrize("command", [["note", "--agent", "claude", " \n "], ["note", "--agent", "claude", "x" * 281],
                                     ["note", "--agent", "", "Text."], ["note", "--agent", "x" * 25, "Text."], ["note", "--agent", "a\nb", "Text."]])
def test_a_note_that_the_page_cannot_show_is_refused(rig, noted, command):
    assert rig.main(command) == 64
    assert not noted.file.exists()


def test_a_note_with_280_characters_is_not_cut(rig, noted):
    assert rig.main(["note", "--agent", "claude", "x" * 280]) == 0
    assert noted.rows()[0]["text"] == "x" * 280


TOKEN = "ghp" + "_" + "a1B2c3D4" * 5       # invented, and in two parts for the secret scan


@pytest.mark.parametrize("key", ["0123456789abcdef" * 2, TOKEN, "100.101.102.103", "ana@example.com", "/Users/ana/a.log", "rig.tail0a1b2c.ts.net"])
def test_a_note_with_a_key_is_refused_and_the_key_is_not_repeated(rig, noted, capsys, key):
    assert rig.main(["note", "--agent", "claude", f"The router refuses {key} now."]) == 64
    said = capsys.readouterr()
    assert "it has" in said.err and key not in said.err + said.out and not noted.file.exists()


def test_a_note_with_a_key_does_not_go_over_ssh(rig, noted, tmp_path, monkeypatch):
    monkeypatch.setattr(rig, "KEY_FILE", tmp_path / "absent")
    monkeypatch.setattr(rig.subprocess, "call", lambda command: pytest.fail("it called ssh"))
    assert rig.main(["note", "--agent", "claude", f"The key is {TOKEN}."]) == 64


def test_a_note_before_the_first_queue_says_when_to_send_it(rig, noted, capsys):
    assert rig.main(["note", "--agent", "claude", "--campaign", "beta", "The tests start."]) == 75
    assert "beta" in (said := capsys.readouterr().err) and "first queue" in said


def test_a_note_needs_a_campaign(rig, noted, capsys):
    rig.HOLD_FILE.unlink()
    assert rig.main(["note", "--agent", "claude", "It runs without a hold."]) == 0      # its queue is the only one
    noted.index.end_runner("done")
    assert rig.main(["note", "--agent", "claude", "Who reads this?"]) == 75
    assert "--campaign" in capsys.readouterr().err
    assert rig.main(["note", "--agent", "claude", "--campaign", "alpha", "All the tests are done."]) == 0
    assert len(noted.rows()) == 2


def test_a_note_to_a_worktree_that_is_gone_is_refused(rig, noted, capsys):
    noted.index.campaign.joinpath("logs").rename(noted.index.campaign / "moved")
    assert rig.main(["note", "--agent", "claude", "The tests start."]) == 69
    assert "alpha" in capsys.readouterr().err


def test_from_another_machine_the_note_keeps_its_agent(rig, noted, tmp_path, monkeypatch):
    """SSH does not send the variables of the agent."""
    sent = []
    monkeypatch.setenv("CLAUDECODE", "1")
    monkeypatch.setattr(rig, "KEY_FILE", tmp_path / "absent")
    monkeypatch.setattr(rig.sys.stdin, "isatty", lambda: False, raising=False)
    monkeypatch.setattr(rig.subprocess, "call", lambda command: sent.append(command[-1]) or 0)
    monkeypatch.setenv("RIG_REPO", "main")
    assert rig.main(["note", "It's ready."]) == 0
    assert rig.shlex.split(sent[0]) == ["python3", "main/tools/scripts/rig.py", "note", "--agent=claude", "It's ready."]
    assert rig.main(["note", "--at", "question:12", "Ready."]) == 0
    assert rig.shlex.split(sent[1])[2:] == ["note", "--agent=claude", "--at", "question:12", "Ready."]
    assert rig.main(["note", "--at", "word:x", "Ready."]) == 64 and len(sent) == 2
    monkeypatch.delenv("CLAUDECODE")
    assert rig.main(["note", "No agent."]) == 64 and len(sent) == 2


def test_a_note_has_the_phase_of_the_test_that_runs_or_of_the_last_one(rig, noted):
    def steps(current):
        noted.index.apply(lambda d: d.update(current=current, steps=[
            {**d["steps"][0], "id": "again", "phase": "p1", "ended": 20.0 if not current else None},
            {**d["steps"][0], "id": "old", "phase": "p2", "ended": 10.0}]))
        assert rig.main(["note", "--agent", "claude", "A note."]) == 0
        return noted.rows()[-1]["phase"]
    assert [steps("again"), steps(None)] == ["p1", "p1"]


# rig notes

def listed(rig, capsys, *options):
    """{text: id} of the notes that the command shows."""
    capsys.readouterr()
    assert rig.main(["notes", *options]) == 0
    return {line.split("  ", 3)[3]: line.split()[0] for line in capsys.readouterr().out.splitlines()}


def send(rig, *texts):
    for text in texts:
        assert rig.main(["note", "--agent", "claude", text]) == 0


def saved(rig, campaign):
    """The notes in the copy of the recordings."""
    rig.recordings.save(campaign)
    return rig.state.recordings() / "alpha" / rig.state.NOTES


def test_the_notes_of_the_campaign_are_listed(rig, noted, capsys):
    send(rig, "First.", "Second.")
    assert list(listed(rig, capsys)) == ["First.", "Second."] == list(listed(rig, capsys, "--campaign", "alpha"))


def test_a_listed_note_hides_its_key(rig, noted, capsys):
    """A note from before the check can have one."""
    noted.file.write_text(json.dumps({"t": 10.0, "agent": "claude", "text": f"The key is {TOKEN} on 10.0.0.7."}) + "\n")
    assert list(listed(rig, capsys)) == ["The key is [hidden] on [hidden]."]


def test_a_campaign_with_no_note_says_so(rig, noted, capsys):
    assert rig.main(["notes"]) == 0
    assert "no note" in capsys.readouterr().out


def test_a_deleted_note_goes_away_from_the_campaign_and_from_the_recording(rig, noted, capsys):
    noted.index.apply(lambda d: d["steps"][0].update(status="ok", ended=20.0))
    send(rig, "First.", "Wrong.", "Third.")
    copy = saved(rig, noted.index.campaign)
    assert "Wrong." in copy.read_text()
    with noted.file.open("a") as f:
        f.write("broken\n")
    assert rig.main(["notes", "--delete", listed(rig, capsys)["Wrong."]]) == 0
    assert "Wrong." in capsys.readouterr().out
    assert list(listed(rig, capsys)) == ["First.", "Third."]
    assert "Wrong." not in noted.file.read_text() + copy.read_text() and "broken" in noted.file.read_text()
    assert "Wrong." not in saved(rig, noted.index.campaign).read_text()     # the next copy does not bring it back
    send(rig, "Fourth.")
    assert list(listed(rig, capsys)) == ["First.", "Third.", "Fourth."]


def test_two_notes_are_deleted_with_one_command(rig, noted, capsys):
    send(rig, "First.", "Second.", "Third.")
    found = listed(rig, capsys)
    assert rig.main(["notes", "--delete", found["First."], found["Third."]]) == 0
    assert list(listed(rig, capsys)) == ["Second."]


def test_an_unknown_note_deletes_nothing(rig, noted, capsys):
    send(rig, "First.")
    found = listed(rig, capsys)
    assert rig.main(["notes", "--delete", found["First."], "zzzzzzzz"]) == 64
    assert "zzzzzzzz" in capsys.readouterr().err and list(listed(rig, capsys)) == ["First."]


def test_a_note_is_deleted_after_its_worktree_is_gone(rig, noted, capsys):
    noted.index.apply(lambda d: d["steps"][0].update(status="ok", ended=20.0))
    send(rig, "First.")
    copy = saved(rig, noted.index.campaign)
    noted.index.campaign.joinpath("logs").rename(noted.index.campaign / "moved")
    assert rig.main(["notes", "--campaign", "alpha", "--delete", listed(rig, capsys, "--campaign", "alpha")["First."]]) == 0
    assert copy.read_text() == ""


def test_the_notes_need_a_campaign(rig, noted, capsys):
    rig.HOLD_FILE.unlink()
    noted.index.end_runner("done")
    assert rig.main(["notes"]) == 75
    assert "--campaign" in capsys.readouterr().err


def test_from_another_machine_the_notes_are_deleted_on_the_rig(rig, noted, tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(rig, "KEY_FILE", tmp_path / "absent")
    monkeypatch.setattr(rig.sys.stdin, "isatty", lambda: False, raising=False)
    monkeypatch.setattr(rig.subprocess, "call", lambda command: sent.append(command[-1]) or 0)
    monkeypatch.setenv("RIG_REPO", "main")
    assert rig.main(["notes", "--delete", "a1b2c3d4"]) == 0
    assert rig.shlex.split(sent[0]) == ["python3", "main/tools/scripts/rig.py", "notes", "--delete", "a1b2c3d4"]


def aimed(noted, **fields):
    """The campaign runs one test, s1 of the phase p1, since ten minutes ago. No step uses the phase p2."""
    noted.index.apply(lambda d: d.update(current="s1", phases=[{"id": "p1", "title": "Speed"}, {"id": "p2", "title": "Quality"}],
                                         steps=[{**d["steps"][0], "id": "s1", "phase": "p1", "started": time.time() - 600, "ended": None, **fields}]))


@pytest.mark.parametrize("target, at", [("question:12", {"kind": "question", "id": 12}), ("phase:p1", {"kind": "phase", "id": "p1"}),
                                        ("part:test", {"kind": "part", "id": "test"}), ("part:timer", {"kind": "part", "id": "timer"})])
def test_a_note_points_at_a_place(rig, noted, target, at):
    aimed(noted)
    assert rig.main(["note", "--agent", "claude", "--at", target, "Look."]) == 0
    found = noted.rows()[0]["at"]
    if at["kind"] == "question":
        assert found.pop("step") == "s1" and abs(found.pop("started") - (time.time() - 600)) < 5
    assert found == at


@pytest.mark.parametrize("target, ago", [("chart:writing", 0), ("chart:writing@4", 360), ("chart:memory@9.5", 30)])
def test_a_chart_target_has_a_time(rig, noted, target, ago):
    aimed(noted)
    assert rig.main(["note", "--agent", "claude", "--at", target, "Look."]) == 0
    at = noted.rows()[0]["at"]
    assert set(at) == {"kind", "id", "t", "step", "started"}
    assert at["step"] == "s1" and abs(time.time() - ago - at["t"]) < 5


def test_a_chart_target_with_no_minute_in_a_test_that_ended_is_its_end(rig, noted):
    aimed(noted, ended=(end := time.time() - 60))
    noted.index.apply(lambda d: d.update(current=None))
    assert rig.main(["note", "--agent", "claude", "--at", "chart:reading", "Look."]) == 0
    assert noted.rows()[0]["at"]["t"] == end
    assert rig.main(["note", "--agent", "claude", "--at", "chart:reading@9.5", "Look."]) == 64  # the test ran for 9 minutes


@pytest.mark.parametrize("target", ["", "question", "question:0", "question:x", "question:12@3", "chart:power", "chart:writing@", "chart:writing@-1",
                                    "chart:writing@nan", "chart:writing@11", "phase:gone", "phase:p2", "phase:", "part:charts", "part:engine", "part:", "word:x"])
def test_a_target_that_the_page_cannot_find_is_refused(rig, noted, capsys, target):
    aimed(noted)
    assert rig.main(["note", "--agent", "claude", "--at", target, "Look."]) == 64
    assert not noted.file.exists() and capsys.readouterr().err


def test_a_wrong_target_says_the_right_ones(rig, noted, capsys):
    aimed(noted)
    assert rig.main(["note", "--agent", "claude", "--at", "word:x", "Look."]) == 64
    said = capsys.readouterr().err
    for form in ("question:<number>", "chart:<reading|writing|memory>[@<minute>]", "phase:<id>", "part:<name>", "rig note --targets"):
        assert form in said
    assert rig.main(["note", "--agent", "claude", "--at", "phase:gone", "Look."]) == 64
    assert "p1" in (said := capsys.readouterr().err) and "p2" not in said
    assert rig.main(["note", "--agent", "claude", "--at", "chart:writing@11", "Look."]) == 64
    assert "10.0 minutes" in capsys.readouterr().err


@pytest.mark.parametrize("target", ["question:1", "chart:writing"])
def test_a_target_in_a_test_needs_a_test_that_started(rig, noted, target):
    aimed(noted, started=None)
    assert rig.main(["note", "--agent", "claude", "--at", target, "Look."]) == 64 and not noted.file.exists()


@pytest.fixture
def live_page(rig, monkeypatch):
    """The live page of the rig. It sends a snapshot first, as the real one, and keeps the connection open."""
    asked = []

    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            self.send_response(200)
            self.end_headers()
            pause = {"since": 1.0, "until": 9.0, "before": None, "next": None}
            data = {"now": 2.0, "campaign": {"live": True, "phases": [], "steps": []}, "situation": {"key": "cooldown", "pause": pause}, "mac": None, "step": None}
            self.wfile.write(f"event: snapshot\ndata: {json.dumps(data)}\n\n".encode())
            self.wfile.flush()
            self.rfile.read(1)      # until the command closes the connection

        def log_message(self, *_):
            pass

    page = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
    threading.Thread(target=page.serve_forever, args=(0.02,), daemon=True).start()
    monkeypatch.setattr(rig, "LIVE", f"http://127.0.0.1:{page.server_port}")
    yield asked
    page.shutdown()


def test_the_targets_are_what_the_page_shows_now(rig, noted, live_page, capsys):
    assert rig.main(["note", "--targets"]) == 0
    now, later = capsys.readouterr().out.split("\nNot on the page now")
    assert live_page == ["/api/events?campaign=alpha"]
    assert "alpha" in now and "part:timer" in now and "part:test" in later and "part:timer" not in later


def test_the_targets_have_all_the_names_when_the_page_does_not_answer(rig, noted, capsys, monkeypatch):
    monkeypatch.setattr(rig, "LIVE", "http://127.0.0.1:9")
    assert rig.main(["note", "--targets"]) == 0
    said = capsys.readouterr().out
    assert "does not answer" in said and "part:timer" in said and "part:test" in said and "question:<number>" in said


@pytest.mark.parametrize("words", [[], ["--targets", "Look."], ["--targets", "--at", "part:timer"]])
def test_a_note_has_a_text_or_asks_for_the_targets(rig, noted, capsys, words):
    assert rig.main(["note", "--agent", "claude", *words]) == 64
    assert not noted.file.exists() and "--targets" in capsys.readouterr().err


def test_a_note_with_no_target_has_no_field_for_it(rig, noted):
    assert rig.main(["note", "--agent", "claude", "Look."]) == 0 and "at" not in noted.rows()[0]
