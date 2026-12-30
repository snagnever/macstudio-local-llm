import fcntl
import json
import os
import subprocess
import sys
import threading
import time

import pytest

import state
from conftest import TOOLS


@pytest.fixture
def campaign(tmp_path, monkeypatch):
    monkeypatch.setenv("BENCH_REGISTRY", str(tmp_path / "registry"))
    monkeypatch.delenv("BENCH_STATE", raising=False)
    monkeypatch.delenv("BENCH_STEP", raising=False)
    (tmp_path / "camp").mkdir()
    return tmp_path / "camp"


def read(campaign):
    return json.loads((campaign / "logs/state.json").read_text())


def test_a_new_state_has_the_title_and_a_pointer(campaign):
    (campaign / "campaign.yaml").write_text("id: camp\ntitle: 'Splash: it''s | 1.9.2'\n")
    state.State(campaign).start_runner("queue", "scripts/q.txt")
    now = read(campaign)
    assert (now["schema"], now["campaign"], now["title"]) == (1, "camp", "Splash: it's | 1.9.2")
    assert now["runner"]["pid"] == os.getpid() and now["runner"]["ended"] is None and state.alive(now)
    pointer = json.loads((state.registry() / "camp.json").read_text())
    assert pointer["state"] == str((campaign / "logs/state.json").resolve())
    assert (pointer["schema"], pointer["campaign"]) == (1, "camp") and pointer["updated"] > 1e9


@pytest.mark.parametrize("line, title", [
    ('title: "A \\"quoted\\" one"', 'A "quoted" one'), ("title: Plain: with a colon", "Plain: with a colon"),
    ("title: >-", "camp"), ('title: "cut', "camp"), ("id: camp", "camp"), (None, "camp")])
def test_the_title_of_the_manifest(campaign, line, title):
    if line:
        (campaign / "campaign.yaml").write_text(f"{line}\n  title: not this one\n")
    state.State(campaign).start_runner("queue", "q.txt")
    assert read(campaign)["title"] == title


def test_a_step_from_start_to_end(campaign):
    s = state.State(campaign)
    s.start_runner("queue", "q.txt")
    s.begin_step("p-a", phase="p", title="First", files={"line_log": "logs/lines/p-a.log"})
    s.step("p-a", stage="measure", files={"records": "results/a.jsonl"})
    now = read(campaign)
    (step,) = now["steps"]
    assert (now["current"], now["activity"]["kind"]) == ("p-a", "step")
    assert (step["status"], step["phase"], step["title"], step["stage"]) == ("running", "p", "First", "measure")
    assert step["files"] == {"line_log": "logs/lines/p-a.log", "records": "results/a.jsonl"}
    s.end_step("p-a", 3)
    now = read(campaign)
    (step,) = now["steps"]
    assert (step["status"], step["exit_code"], step["stage"], now["current"]) == ("failed", 3, None, None)
    assert step["started"] <= step["ended"]
    s.begin_step("p-a")
    (step,) = read(campaign)["steps"]
    assert (step["status"], step["exit_code"], step["ended"], step["files"]) == ("running", None, None, {})


def test_two_processes_lose_no_change(campaign):
    code = ("import sys, state, pathlib\ns = state.State(pathlib.Path(sys.argv[1]))\n"
            "for i in range(50): s.step(f'{sys.argv[2]}{i}')\nwhile not s.flush(): pass")
    jobs = [subprocess.Popen([sys.executable, "-c", code, str(campaign), n], cwd=TOOLS) for n in "ab"]
    assert [j.wait(60) for j in jobs] == [0, 0]
    assert len(read(campaign)["steps"]) == 100


def test_two_threads_lose_no_change(campaign):
    """The sampler of with_server.py writes from a thread."""
    s = state.State(campaign)
    threads = [threading.Thread(target=lambda n=n: [s.step(f"{n}{i}") for i in range(30)]) for n in "ab"]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert s.flush() and len(read(campaign)["steps"]) == 60


def test_a_lock_that_is_held_delays_the_change_and_loses_nothing(campaign, monkeypatch):
    monkeypatch.setattr(state, "LOCK_WAIT_S", 0.1)
    s = state.State(campaign)
    s.step("a")
    with (campaign / "logs/state.lock").open("w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        started = time.monotonic()
        assert s.apply(lambda d: d.update(current="a")) is False and time.monotonic() - started < 1
    assert s.flush() and read(campaign)["current"] == "a"


def test_a_folder_that_refuses_writes_raises_nothing_and_says_it_once(campaign, monkeypatch, capfd):
    def refuse(*_):
        raise OSError("read-only")
    monkeypatch.setattr(state.os, "replace", refuse)
    s = state.State(campaign)
    s.start_runner("queue", "q.txt")
    assert s.apply(lambda d: None) is False and s.flush() is False
    assert capfd.readouterr().err.count("the run index is not written") == 1


def test_a_change_that_fails_does_not_block_the_next_ones(campaign):
    s = state.State(campaign)
    s.apply(lambda d: d["no such key"]["x"])
    s.apply(lambda d: d.update(current=object()))  # JSON cannot hold it
    s.step("a")
    assert [x["id"] for x in read(campaign)["steps"]] == ["a"] and read(campaign)["current"] is None


@pytest.mark.parametrize("broken", ["{cut", "[]", '{"schema": 1}'])
def test_a_broken_file_is_kept_aside_and_the_runner_starts_a_new_one(campaign, broken):
    s = state.State(campaign)
    s.start_runner("queue", "q.txt", lambda d: d["phases"].append({"id": "p"}))
    s.path.write_text(broken)
    state.State(campaign).step("a", stage="measure")  # another process, with_server.py for example, writes first
    s.activity("gap")
    now = read(campaign)
    assert now["runner"]["file"] == "q.txt" and now["phases"] == [{"id": "p"}] and now["steps"][0]["stage"] == "measure"
    assert now["activity"]["kind"] == "gap"
    (old,) = (campaign / "logs").glob("state.json.bad-*")
    assert old.read_text() == broken


def test_a_dead_runner(campaign):
    s = state.State(campaign)
    s.start_runner("queue", "q.txt")
    now = read(campaign)
    assert not state.alive({**now, "runner": {**now["runner"], "pid_started": "Mon Jan  1 00:00:00 2001"}})  # reused pid
    child = subprocess.Popen(["true"])
    child.wait()
    assert not state.alive({**now, "runner": {**now["runner"], "pid": child.pid}})
    s.end_runner("stopped", "disk")
    now = read(campaign)
    assert not state.alive(now) and now["activity"]["reason"] == "disk" and now["runner"]["ended"]


def test_a_live_runner_stays_and_an_ended_one_is_replaced(campaign):
    s = state.State(campaign)
    s.start_runner("queue", "q.txt")
    code = ("import sys, state, pathlib\ns = state.State(pathlib.Path(sys.argv[1]))\n"
            "s.start_runner('server', None); s.begin_step('solo'); s.end_step('solo', 0); s.end_runner('done')")
    other = [sys.executable, "-c", code, str(campaign)]
    subprocess.run(other, cwd=TOOLS, check=True)
    now = read(campaign)
    assert (now["runner"]["kind"], now["activity"]["kind"], now["steps"][0]["status"]) == ("queue", "check", "ok")
    s.end_runner("done")
    subprocess.run(other, cwd=TOOLS, check=True)
    now = read(campaign)
    assert now["runner"]["kind"] == "server" and now["runner"]["file"] is None and now["runner"]["ended"]
    s.activity("gap")  # the queue has ended, so it changes nothing
    assert read(campaign)["activity"]["kind"] == "done"


def test_the_start_time_does_not_depend_on_the_environment(monkeypatch):
    found = set()
    for language, zone in (("pt_BR.UTF-8", "America/Sao_Paulo"), ("C", "UTC")):
        monkeypatch.setenv("LANG", language)
        monkeypatch.setenv("LC_ALL", language)
        monkeypatch.setenv("TZ", zone)
        found.add(state.process_start(os.getpid()))
    assert len(found) == 1 and None not in found


def test_the_pointer_goes_to_the_worktree_that_started_last(tmp_path, campaign):
    other = tmp_path / "other/camp"
    other.mkdir(parents=True)
    old, new = state.State(campaign), state.State(other)
    old.start_runner("queue", "q.txt")
    new.start_runner("queue", "q.txt")
    old.end_runner("done")
    assert json.loads((state.registry() / "camp.json").read_text())["state"].startswith(str(other.resolve()))


def test_read_all_skips_what_it_cannot_read(campaign):
    assert state.read_all() == []
    state.State(campaign).start_runner("queue", "q.txt")
    (state.registry() / "gone.json").write_text('{"schema": 1, "campaign": "gone", "state": "/no/such/file"}')
    (state.registry() / "cut.json").write_text("{")
    (state.registry() / "list.json").write_text("[]")
    assert [s["campaign"] for s in state.read_all()] == ["camp"]


def test_announce(campaign, monkeypatch):
    state.announce("s1", plan=["cold"])  # no campaign: nothing to do
    assert not (campaign / "logs").exists()
    s = state.State(campaign)
    s.step("p-a")
    monkeypatch.setenv("BENCH_STATE", str(s.path))
    monkeypatch.setenv("BENCH_STEP", "p-a")
    state.announce("s1", plan=["cold", "append"], current="cold", done=0)
    state.announce("s1", current=None, done=1)
    assert read(campaign)["steps"][0]["parts"] == {"s1": {"plan": ["cold", "append"], "current": None, "done": 1}}
    assert not state.goes_on(read(campaign)["steps"][0])
    state.announce("s1", done=2, total=9, resumes=True)
    (step,) = read(campaign)["steps"]
    assert (step["parts"]["s1"]["total"], step["parts"]["s1"]["resumes"]) == (9, True) and state.goes_on(step)
    state.announce("s2", done=0)            # a second part that starts again from its first answer
    assert not state.goes_on(read(campaign)["steps"][0])
    state.announce("s1", done=0)            # another command with the same key does not get the promise of the first one
    assert "resumes" not in read(campaign)["steps"][0]["parts"]["s1"]


def test_the_command(campaign):
    s = state.State(campaign)
    s.step("p-a")
    plain = dict(os.environ)
    env = {**plain, "BENCH_STATE": str(s.path), "BENCH_STEP": "p-a"}

    def run(*args, env=env):
        return subprocess.run([sys.executable, str(TOOLS / "state.py"), *args], env=env, cwd=campaign).returncode

    assert run("part", "--key", "s1", "--plan", "cold,append", "--current", "append", "--done", "1") == 0
    assert run("part", "--key", "s2", "--current", "") == 0  # an empty value ends the current part
    assert run("file", "--key", "requests", "results/x.jsonl") == 0
    (step,) = read(campaign)["steps"]
    assert step["parts"] == {"s1": {"plan": ["cold", "append"], "done": 1, "current": "append"},
                             "s2": {"plan": [], "done": 0, "current": None}}
    assert step["files"] == {"requests": "results/x.jsonl"}
    assert run("file", "--key", "x", "/etc/hosts") == 64  # outside the campaign
    assert run("part", "--key", "s3", "--done", "4", "--resumes") == 0
    assert read(campaign)["steps"][0]["parts"]["s3"]["resumes"] is True
    assert run("part") == 64
    assert run("part", "--key", "s1", env=plain) == 0  # no campaign: nothing to do


def test_nothing_is_raised_when_stderr_cannot_be_written_too(campaign):
    code = """import os, sys, state, pathlib
read, write = os.pipe(); os.close(read); os.dup2(write, 2)
s = state.State(pathlib.Path(sys.argv[1])); s.start_runner('queue', 'q'); s.step('a'); s.end_runner('done')
state.announce('k', done=1)
print('alive')"""
    (campaign / "logs/state.json").mkdir(parents=True)
    env = {**os.environ, "BENCH_STATE": str(campaign / "logs/state.json"), "BENCH_STEP": "a"}
    r = subprocess.run([sys.executable, "-c", code, str(campaign)], cwd=TOOLS, env=env, stdout=subprocess.PIPE, text=True)
    assert (r.returncode, r.stdout) == (0, "alive\n")


@pytest.mark.parametrize("word, change, point", [
    ("part", {}, "answer"),
    ("part", {"parts": {"a": {"done": 1}}}, "step"),
    ("part", {"parts": {"a": {"done": 1, "resumes": True}, "b": {"done": 0}}}, "step"),
    ("part", {"parts": {}}, "unknown"),
    ("part", {"parts": {"a": {"done": 9, "total": 9, "resumes": True}}}, "step"),   # the queue does not interrupt the end of a test
    ("part", {"runner": {}}, "older"),
    ("line", {}, "step"),
    ("now", {}, "soon"),
    ("part", {"current": None}, "soon"),
])
def test_where_a_pause_starts(word, change, point):
    parts = change.get("parts", {"a": {"done": 1, "resumes": True}})
    document = {"runner": change.get("runner", {"pauses_at_part": True}), "current": change.get("current", "s"), "steps": [{"id": "s", "parts": parts}]}
    assert state.pause_point(document, word) == point


def test_a_pause_that_its_queue_did_not_end_stays_open(tmp_path, monkeypatch):
    """For example after a power cut: nothing says when the person finished."""
    monkeypatch.setenv("BENCH_REGISTRY", str(tmp_path / "registry"))
    index = state.State(tmp_path / "alpha")
    index.start_runner("queue", "q.txt")
    index.begin_pause(10.0, "a", True)
    index.start_runner("queue", "q.txt")
    index.begin_pause(20.0, "a", False)
    index.end_pause()
    first, second = json.loads(index.path.read_text())["pauses"]
    assert (first["requested"], first["ended"]) == (10.0, None) and second["ended"] >= second["started"] > 20.0


def test_the_end_of_a_pause_without_a_start_changes_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("BENCH_REGISTRY", str(tmp_path / "registry"))
    index = state.State(tmp_path / "alpha")
    index.start_runner("queue", "q.txt")
    index.end_pause()
    assert "pauses" not in json.loads(index.path.read_text())


def test_the_request_for_a_pause(tmp_path):
    """rig.py, the queue and the live page read it here. A word that a tool does not know is the one that loses nothing."""
    assert state.pause_request(tmp_path) is None
    before = time.time()
    for text, word in (("part\n", "part"), ("now", "now"), ("line\n", "line"), ("", "line"), ("later\n", "line")):
        (tmp_path / "PAUSE").write_text(text)
        found, since = state.pause_request(tmp_path)
        assert found == word and before - 2 < since < time.time() + 2
