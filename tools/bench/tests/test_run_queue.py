import json
import os
import shlex
import signal
import socket
import subprocess
import sys
import time

import pytest

import run_queue
import state
from conftest import TOOLS


@pytest.fixture
def queue(rig):
    class Queue:
        file, logs = rig.tmp / "queue.txt", rig.campaign / "logs"

        def args(self, lines, *extra, sensors=False):
            self.file.write_text("\n".join(lines) + "\n")
            return ["run_queue.py", "--campaign", rig.campaign, self.file, "--idle-min", 0, "--gap-s", 0, "--disk-min", 0,
                    *(() if sensors else ("--no-sensors",)), *extra]

        def run(self, lines, *extra, **options):
            return rig.run(*self.args(lines, *extra, **options))

        def done(self):
            return {p.name: p.read_text().strip() for p in (self.logs / "done").iterdir()}

        def index(self):
            return rig.index()

    return Queue()


def wait_for(found, seconds=60):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            value = found()
        except (OSError, ValueError):  # not written yet
            value = None
        if value:
            return value
        time.sleep(0.05)
    raise AssertionError("it did not happen in time")


def last(result):
    return result.stdout.splitlines()[-1]


def test_a_failed_line_does_not_stop_the_queue_and_nothing_runs_twice(rig, queue):
    lines = ["# comment", "p1 bad echo oops; exit 3", "p1 good pwd; cat; echo x >> count"]
    r = queue.run(lines)
    assert last(r) == "QUEUE: done" and r.returncode == 1 and "1 of 2 lines failed: p1-bad" in r.stdout, r.stderr
    assert queue.done() == {"p1-bad": "3", "p1-good": "0"}
    assert (queue.logs / "lines/p1-bad.log").read_text() == "oops\n"
    assert (queue.logs / "lines/p1-good.log").read_text().strip().endswith("campaign")  # its folder, with no input
    queue.run(lines)
    assert (rig.campaign / "count").read_text() == "x\n"


def test_dry_run_starts_nothing(rig, queue):
    r = queue.run(["p1 a touch no", "p2 b true"], "--dry-run")
    assert r.stdout.splitlines() == ["pending  p1-a touch no", "pending  p2-b true"]
    assert not list(rig.campaign.iterdir())


@pytest.mark.parametrize("lines", [["p1 only-two"], ["p1 a true", "p1 a true"], ["p1 a/b true"]])
def test_a_bad_file_is_refused_before_the_first_line(rig, queue, lines):
    assert queue.run(["p0 first touch no", *lines]).returncode == 65
    assert not list(rig.campaign.iterdir())


def test_stop_file(queue):
    lines = [f'p1 a touch "{queue.logs}/STOP"', "p1 b true"]
    r = queue.run(lines)
    assert last(r) == "QUEUE: stopped" and r.returncode == 75 and queue.done() == {"p1-a": "0"}
    assert queue.index()["activity"]["reason"] == "stop_file"
    (queue.logs / "STOP").unlink()
    assert last(queue.run(lines)) == "QUEUE: done"


def test_a_line_stays_pending_when_another_model_runs(rig, queue):
    rig.set(ports=[8588])
    r = queue.run(["p1 a true"])
    assert r.returncode == 75 and queue.done() == {} and "8588" in r.stderr


def test_the_queue_stops_when_another_campaign_holds_the_rig(rig, queue):
    rig.hold("other-2026-12")
    r = queue.run(["p1 a true"])
    assert last(r) == "QUEUE: stopped" and r.returncode == 75 and queue.done() == {}
    assert "other-2026-12, since 2026-12-27 10:00" in r.stderr and queue.index()["activity"]["reason"] == "held"


def test_a_hold_that_comes_later_stops_the_next_line(rig, queue):
    later = shlex.quote(json.dumps({"campaign": "other-2026-12", "since": "now"}))
    r = queue.run([f"p1 a echo {later} > ../hold.json", "p1 b true"])
    assert r.returncode == 75 and queue.done() == {"p1-a": "0"}


def test_the_campaign_that_holds_the_rig_runs_its_queue(rig, queue):
    rig.hold(rig.campaign.name)
    r = queue.run(["p1 a true"])
    assert last(r) == "QUEUE: done" and queue.done() == {"p1-a": "0"}, r.stderr


def test_a_hold_that_cannot_be_read_stops_the_queue(rig, queue):
    (rig.tmp / "hold.json").write_text("")
    r = queue.run(["p1 a true"])
    assert r.returncode == 75 and queue.done() == {} and "not readable" in r.stderr


def test_the_guard_stops_the_queue(rig, queue):
    rig.set(wired_gb=119)
    assert queue.run(["p1 a true"]).returncode == 75 and queue.done() == {}


def test_a_hot_gpu_stops_the_queue(rig, queue, monkeypatch):
    calls = []
    monkeypatch.setattr(run_queue.rig_state, "check", lambda port: 0)
    monkeypatch.setattr(run_queue.rig_state, "idle", lambda *a, **k: calls.append(a) or 75)
    monkeypatch.setenv("BENCH_HOLD_FILE", str(rig.tmp / "hold.json"))
    options = type("Args", (), {"idle_min": 10, "disk_min": 0, "swap_max": 2, "wired_max": 118})
    monkeypatch.setenv("BENCH_REGISTRY", str(rig.tmp / "registry"))
    index = run_queue.State(rig.campaign)
    index.start_runner("queue", "queue.txt")
    before = time.time()
    assert run_queue.why_not_start(options, queue.logs, True, index) == "idle_timeout"
    assert calls == [(10, 50, 82, 30)]
    waiting = queue.index()["activity"]
    assert waiting["kind"] == "cooldown" and before + 600 <= waiting["until"] <= time.time() + 600
    monkeypatch.setattr(run_queue.rig_state, "guard_reasons", lambda *a: [])
    assert run_queue.why_not_start(options, queue.logs, False, index) is None and len(calls) == 1


def test_a_signal_ends_the_line_and_runs_the_end_command(rig, queue):
    process = rig.popen(*queue.args([f'p1 long touch "{rig.tmp}/started"; sleep 300; touch late'], "--at-end", "touch ended"))
    wait_for((rig.tmp / "started").exists)
    process.send_signal(signal.SIGTERM)
    out, _ = process.communicate(timeout=30)
    assert out.splitlines()[-1] == "QUEUE: stopped" and process.returncode == 75
    assert queue.done() == {} and (rig.campaign / "ended").exists() and not (rig.campaign / "late").exists()
    now = queue.index()
    assert (now["activity"]["kind"], now["activity"]["reason"]) == ("stopped", "signal") and now["runner"]["ended"]
    (step,) = now["steps"]
    assert (step["status"], step["exit_code"]) == ("interrupted", None) and step["ended"]


def test_a_signal_during_the_start_of_a_line_ends_the_line(rig, queue):
    assert rig.signal_in_start(1, *queue.args(["p1 a sleep 300"])) == (75, False)
    assert queue.done() == {} and queue.index()["activity"]["reason"] == "signal"


def test_a_second_signal_does_not_end_the_queue_before_its_line(rig, queue):
    line = f'cd "{rig.tmp}"; trap "touch stopping; sleep 2; touch stopped; exit" TERM; touch started; while :; do sleep 0.1; done'
    # The end command must not inherit an ignored SIGTERM: it can start a service.
    process = rig.popen(*queue.args(["p1 a " + line], "--at-end", "touch ended; kill -TERM $$; touch deaf"))
    for name in ("started", "stopping"):
        wait_for((rig.tmp / name).exists)
        process.send_signal(signal.SIGTERM)
    out, _ = process.communicate(timeout=30)
    assert (rig.tmp / "stopped").exists() and out.splitlines()[-1] == "QUEUE: stopped" and process.returncode == 75
    assert (rig.campaign / "ended").exists() and not (rig.campaign / "deaf").exists()


def test_a_signal_during_the_stop_of_a_pause_waits_for_the_line(rig, queue):
    line = f'cd "{rig.tmp}"; trap "touch stopping; sleep 2; touch stopped; exit" TERM; touch started; while :; do sleep 0.1; done'
    process = rig.popen(*queue.args(["p1 a " + line]))
    wait_for((rig.tmp / "started").exists)
    (queue.logs / "PAUSE").write_text("now\n")
    wait_for((rig.tmp / "stopping").exists)
    process.send_signal(signal.SIGTERM)
    out, _ = process.communicate(timeout=30)
    assert (rig.tmp / "stopped").exists() and out.splitlines()[-1] == "QUEUE: stopped" and queue.done() == {}


def test_with_server_in_a_queue(rig, queue, port):
    """The two tools together: a signal to the queue also ends the model server of the line."""
    from test_with_server import is_up
    words = [sys.executable, TOOLS / "with_server.py", "--campaign", rig.campaign, "--name", "a", "--port", port,
             "--run", f"touch {rig.tmp}/started; sleep 300", "--", *rig.server(port, "child")]
    process = rig.popen(*queue.args(["p1 a " + shlex.join(map(str, words))]))
    wait_for((rig.tmp / "started").exists)
    assert is_up(port)
    process.send_signal(signal.SIGTERM)
    process.communicate(timeout=60)
    assert not is_up(port) and '"exit_code": 143' in (rig.campaign / "results/runs.jsonl").read_text()


def test_titles(queue):
    queue.run(["#: p1 | One session, 32K", "#: p1 a | First | start", "p1 a true", "p2 b exit 3"])
    now = queue.index()
    assert [(p["id"], p["title"]) for p in now["phases"]] == [("p1", "One session, 32K"), ("p2", None)]
    a, b = now["steps"]
    assert (a["id"], a["phase"], a["title"], a["status"], a["exit_code"]) == ("p1-a", "p1", "First | start", "ok", 0)
    assert (b["title"], b["status"], b["exit_code"]) == (None, "failed", 3) and a["started"] <= a["ended"] <= b["started"]
    assert a["files"] == {"line_log": "logs/lines/p1-a.log"}
    assert now["activity"]["kind"] == "done" and now["current"] is None and now["runner"]["kind"] == "queue"
    assert now["runner"]["file"] == "queue.txt"  # it is outside the campaign, so only its name


def test_the_path_of_a_queue_file_in_the_campaign(rig, queue):
    queue.file = rig.campaign / "scripts/queue-a.txt"
    queue.file.parent.mkdir()
    queue.run(["p1 a true"])
    assert queue.index()["runner"]["file"] == queue.index()["phases"][0]["queue"] == "scripts/queue-a.txt"


@pytest.mark.parametrize("bad", ["#: p9 | No such phase", "#: p1 z | No such step", "#: p1 no bar", "#: p1 a b | Too many",
                                 "#: p1 |"])
def test_a_bad_title_is_refused(rig, queue, bad):
    for extra in ([], ["--dry-run"]):
        r = queue.run([bad, "p1 a true"], *extra)
        assert r.returncode == 65 and "line 1 of" in r.stderr
    assert not list(rig.campaign.iterdir())


def test_the_line_knows_its_step(queue):
    queue.run(['p1 a echo "$BENCH_STEP $BENCH_STATE"'])
    assert (queue.logs / "lines/p1-a.log").read_text().split() == ["p1-a", str((queue.logs / "state.json").resolve())]


def test_a_second_queue_keeps_the_steps_of_the_first(queue):
    queue.run(["#: p1 | One", "p1 a true"])
    first = queue.index()
    queue.run(["p2 b true"])
    now = queue.index()
    assert now["steps"][0] == first["steps"][0] and [s["id"] for s in now["steps"]] == ["p1-a", "p2-b"]
    assert [p["title"] for p in now["phases"]] == ["One", None]


def test_a_finished_line_with_no_index_has_its_status_and_no_times(queue):
    (queue.logs / "done").mkdir(parents=True)
    (queue.logs / "done/p1-a").write_text("4\n")
    queue.run(["p1 a true", "p1 b true"])
    a = queue.index()["steps"][0]
    assert (a["status"], a["exit_code"], a["started"], a["ended"]) == ("failed", 4, None, None)


def test_a_repeated_step_starts_clean(queue):
    queue.run([f'p1 a python3 "{TOOLS}/state.py" part --key old --done 1; exit 5'])
    assert queue.index()["steps"][0]["parts"]["old"]["done"] == 1
    (queue.logs / "done/p1-a").unlink()
    queue.run(["p1 a true"])
    a = queue.index()["steps"][0]
    assert a["parts"] == {} and a["exit_code"] == 0 and a["status"] == "ok"


@pytest.mark.parametrize("rig_is, reason", [({"ports": [8588]}, "server_running"), ({"wired_gb": 119}, "wired")])
def test_the_reason_of_a_stop(rig, queue, rig_is, reason):
    rig.set(**rig_is)
    queue.run(["p1 a true"])
    now = queue.index()
    assert (now["activity"]["kind"], now["activity"]["reason"]) == ("stopped", reason)
    assert now["steps"][0]["status"] == "pending"


def test_an_error_of_the_rig_is_the_reason(rig, queue):
    rig.command("vm_stat", "exit 1")
    r = queue.run(["p1 a true"])
    assert last(r) == "QUEUE: stopped" and queue.index()["activity"]["reason"] == "error"


def test_a_queue_that_was_killed_does_not_leave_a_step_that_runs(rig, queue):
    process = rig.popen(*queue.args(["p1 a sleep 15", "p1 b true"]))
    child = wait_for(lambda: queue.index()["current"] and queue.index())
    process.kill()
    process.communicate(timeout=30)
    assert child["steps"][0]["status"] == "running" and not run_queue.state.alive(queue.index())
    queue.run(["p2 c true"])
    assert [s["status"] for s in queue.index()["steps"]] == ["interrupted", "pending", "ok"]


def test_a_broken_index_changes_nothing(queue):
    (queue.logs / "state.json").mkdir(parents=True)
    r = queue.run(["p1 a true", "p1 b exit 2"])
    assert last(r) == "QUEUE: done" and r.returncode == 1 and queue.done() == {"p1-a": "0", "p1-b": "2"}
    assert r.stderr.count("the run index is not written") == 1


def test_waiting_is_visible(rig, queue):
    process = rig.popen(*queue.args(["p1 a true", "p1 b true"], "--idle-min", 0.05, "--gap-s", 2))
    seen = {}

    def ended():
        activity = queue.index()["activity"]
        seen.setdefault(activity["kind"], activity)
        return activity["kind"] == "done"

    wait_for(ended)
    process.communicate(timeout=30)
    assert 2.5 < seen["cooldown"]["until"] - seen["cooldown"]["since"] < 3.5
    assert 1.5 < seen["gap"]["until"] - seen["gap"]["since"] < 2.5


def test_the_wait_before_another_phase_is_one_pause(rig, queue):
    """The gap and the cooldown were two countdowns, one after the other. A person saw a wait that started again."""
    process = rig.popen(*queue.args(["p1 a true", "p1 b true", "p2 c true"], "--idle-min", 0.05, "--gap-s", 2))
    seen = []

    def ended():
        activity = queue.index()["activity"]
        if activity["kind"] in ("gap", "cooldown") and activity not in seen:
            seen.append(activity)
        return activity["kind"] == "done"

    wait_for(ended)
    process.communicate(timeout=30)
    assert [(a["kind"], a["next"], a["limit_c"]) for a in seen if a["next"] != "p1-a"][:2] == [("gap", "p1-b", None), ("cooldown", "p2-c", 50)]
    last = [a for a in seen if a["next"] == "p2-c"]
    assert len({a["since"] for a in last}) == 1  # one start, so the countdown does not start again
    assert all(4.5 < a["until"] - a["since"] < 7 for a in last)


MACMON = """echo $$ "$@" >> "{0}/macmon-calls"
[ "$2" = --samples ] && exec cat "{0}/macmon"
echo '{{"temp": {{"gpu_temp_avg": 3.9, "cpu_temp_avg": 41.5}}, "gpu_power": 1, "gpu_usage": [0, 0.25], "cpu_usage_pct": 0.07}}'
exec sleep 60"""


def test_the_sensors_run_from_the_start_to_the_end_of_the_queue(rig, queue):
    rig.command("macmon", MACMON.format(rig.tmp))
    file = queue.logs / "queue-sensors.jsonl"
    r = queue.run([f'p1 a for i in $(seq 300); do [ ! -s "{file}" ] || exit 0; sleep 0.1; done; exit 1'], sensors=True)
    assert r.returncode == 0, r.stdout
    (row,) = [json.loads(line) for line in file.read_text().splitlines()]
    assert (row["chip_temp_c"], row["gpu_use"], row["cpu_use"], row["wired_gb"]) == (41.5, 0.25, 0.07, 4.0)
    assert queue.index()["runner"]["sensors"] == "logs/queue-sensors.jsonl"
    pid = int((rig.tmp / "macmon-calls").read_text().split()[0])
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def test_a_new_queue_keeps_the_rows_of_the_earlier_one(rig, queue):
    rig.command("macmon", MACMON.format(rig.tmp))
    file = queue.logs / "queue-sensors.jsonl"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text('{"t": 1.0}\n')
    wait = f'for i in $(seq 300); do [ "$(wc -l < "{file}")" -lt 2 ] || exit 0; sleep 0.1; done; exit 1'
    assert queue.run([f"p1 a {wait}"], sensors=True).returncode == 0
    assert json.loads(file.read_text().splitlines()[0]) == {"t": 1.0}


def test_a_queue_with_no_sensors(rig, queue):
    rig.command("macmon", MACMON.format(rig.tmp))
    assert queue.run(["p1 a true"]).returncode == 0
    assert not (rig.tmp / "macmon-calls").exists() and "sensors" not in queue.index()["runner"]


def test_a_queue_goes_on_without_macmon(rig, queue):
    (rig.bin / "macmon").unlink()
    assert queue.run(["p1 a sleep 0.5"], sensors=True).returncode == 0 and queue.done() == {"p1-a": "0"}


def paused(queue):
    return queue.index()["activity"]["kind"] == "paused"


def finish(process):
    out, err = process.communicate(timeout=60)
    assert out.splitlines()[-1] == "QUEUE: done", out + err
    return out


def pauses(queue):
    return queue.index()["pauses"]


def test_a_pause_waits_for_the_end_of_the_line(rig, queue):
    line = f'touch "{rig.tmp}/started"; while [ ! -e "{rig.tmp}/go" ]; do sleep 0.1; done; echo x >> count'
    process = rig.popen(*queue.args([f"p1 a {line}", "p1 b true"], "--at-end", "touch ended"))
    wait_for((rig.tmp / "started").exists)
    (queue.logs / "PAUSE").write_text("line\n")
    time.sleep(1.5)
    assert queue.done() == {} and not paused(queue)
    (rig.tmp / "go").touch()
    wait_for(lambda: paused(queue))
    assert queue.done() == {"p1-a": "0"} and not (rig.campaign / "ended").exists()
    (one,) = pauses(queue)
    assert one["ended"] is None and 1 < one["started"] - one["requested"] < 60 and (one["next"], one["interrupted"]) == ("p1-b", False)
    (queue.logs / "PAUSE").unlink()
    finish(process)
    (after,) = pauses(queue)
    assert after == {**one, "ended": after["ended"]} and one["started"] < after["ended"] <= time.time()
    assert queue.done() == {"p1-a": "0", "p1-b": "0"} and (rig.campaign / "count").read_text() == "x\n"


def test_a_pause_now_interrupts_the_line_and_it_runs_again(rig, queue, port):
    line = server_line(rig, port, f'echo x >> count; touch "{rig.tmp}/started"; [ -e "{rig.tmp}/go" ] || sleep 60')
    process = rig.popen(*queue.args([f"p1 a {line}"]))
    wait_for((rig.tmp / "started").exists)
    (queue.logs / "PAUSE").write_text("now\n")
    wait_for(lambda: paused(queue))
    (step,) = queue.index()["steps"]
    assert queue.done() == {} and (step["status"], step["exit_code"]) == ("interrupted", None)
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), 1)    # the model server is gone, so the memory is free
    assert [(p["next"], p["interrupted"]) for p in pauses(queue)] == [("p1-a", True)]
    (rig.tmp / "go").touch()
    (queue.logs / "PAUSE").unlink()
    finish(process)
    assert queue.done() == {"p1-a": "0"} and (rig.campaign / "count").read_text() == "x\nx\n"


def test_a_pause_does_not_wait_for_the_gap_or_the_cooldown(rig, queue):
    for lines, extra, kind in ((["p1 a true", "p1 b true"], ("--gap-s", 50), "gap"), (["p2 c true"], ("--idle-min", 5), "cooldown")):
        process = rig.popen(*queue.args(lines, *extra))
        wait_for(lambda: queue.index()["activity"]["kind"] == kind)
        (queue.logs / "PAUSE").write_text("line\n")
        wait_for(lambda: paused(queue), 10)
        process.terminate()
        process.communicate(timeout=30)
        assert pauses(queue)[-1]["ended"]   # also when a signal ends the queue
        (queue.logs / "PAUSE").unlink()
    assert [p["next"] for p in pauses(queue)] == ["p1-b", "p2-c"]     # the next queue keeps the pauses of the one before it


def test_the_rig_can_change_during_a_pause(rig, queue):
    """The person loads a model, and the swap grows. After the pause the queue counts the swap from there."""
    process = rig.popen(*queue.args(["p1 a touch ../started; sleep 1", "p1 b true"]))
    wait_for((rig.tmp / "started").exists)
    (queue.logs / "PAUSE").write_text("line\n")
    wait_for(lambda: paused(queue))
    rig.set(ports=[8585], swap_mb=9000)
    time.sleep(1.5)
    assert paused(queue) and process.poll() is None
    rig.set(swap_mb=9000)
    (queue.logs / "PAUSE").unlink()
    finish(process)
    assert queue.done() == {"p1-a": "0", "p1-b": "0"}


def test_the_gpu_cools_down_after_a_pause(rig, queue):
    process = rig.popen(*queue.args(["p1 a touch ../started; sleep 1", "p1 b true"], "--idle-min", 0.01))
    wait_for((rig.tmp / "started").exists)
    (queue.logs / "PAUSE").write_text("line\n")
    wait_for(lambda: paused(queue))
    (queue.logs / "PAUSE").unlink()
    assert finish(process).count("idle: ready") == 2       # the phase, and the pause


def test_a_stop_file_ends_a_pause(rig, queue):
    queue.logs.mkdir()
    (queue.logs / "PAUSE").write_text("line\n")
    process = rig.popen(*queue.args(["p1 a true"]))
    wait_for(lambda: paused(queue))
    (queue.logs / "STOP").touch()
    out, _ = process.communicate(timeout=30)
    assert out.splitlines()[-1] == "QUEUE: stopped" and queue.done() == {}
    assert queue.index()["activity"]["reason"] == "stop_file" and pauses(queue)[0]["ended"]


ANSWERS = """
import json, os, sys, time
from pathlib import Path
sys.path.insert(0, {tools!r})
import state
file, total, options = Path("answers.txt"), int(sys.argv[1]), json.loads(sys.argv[2])
done = len(file.read_text().split()) if file.exists() else 0
index, step = state.from_env()
index.part(step, "answers", done=done, **options)
while done < total:
    while not Path("allow-%d" % (done + 1)).exists():
        time.sleep(0.05)
    done += 1
    with file.open("a") as f:
        f.write("%d\\n" % done)
    index.part(step, "answers", done=done, **options)
Path("end").touch()
time.sleep(float(sys.argv[3]) if len(sys.argv) > 3 else 0)
"""


@pytest.fixture
def answers(rig):
    """A line that writes its answers one at a time, each after allow(n), and that goes on from its file."""
    class Answers:
        def line(self, count, end_s=0, **options):
            (rig.tmp / "answers.py").write_text(ANSWERS.format(tools=str(TOOLS)))
            return shlex.join([sys.executable, str(rig.tmp / "answers.py"), str(count), json.dumps(options), str(end_s)])

        def allow(self, *numbers):
            for n in numbers:
                (rig.campaign / f"allow-{n}").touch()

        def written(self):
            file = rig.campaign / "answers.txt"
            return file.read_text().split() if file.exists() else []

    return Answers()


def announced(queue):
    return bool(queue.index()["steps"][0]["parts"])


def test_a_pause_waits_only_for_the_answer_in_progress(rig, queue, answers):
    process = rig.popen(*queue.args(["p1 a " + answers.line(3, resumes=True, total=3)]))
    answers.allow(1)
    wait_for(lambda: answers.written() == ["1"])
    (queue.logs / "PAUSE").write_text("part\n")
    time.sleep(2.5)
    assert not paused(queue) and answers.written() == ["1"]     # the answers from before the request do not count
    answers.allow(2)
    wait_for(lambda: paused(queue))
    assert queue.done() == {} and queue.index()["steps"][0]["status"] == "interrupted" and answers.written() == ["1", "2"]
    answers.allow(3)
    (queue.logs / "PAUSE").unlink()
    finish(process)
    assert queue.done() == {"p1-a": "0"} and answers.written() == ["1", "2", "3"]


def test_a_second_pause_before_the_line_runs_again_interrupts_nothing(rig, queue, answers):
    process = rig.popen(*queue.args(["p1 a " + answers.line(2, resumes=True, total=2)], "--idle-min", 0.05))
    wait_for(lambda: announced(queue))
    for number in (1, 2):
        (queue.logs / "PAUSE").write_text("now\n")
        wait_for(lambda: paused(queue) and len(pauses(queue)) == number)
        (queue.logs / "PAUSE").unlink()
        wait_for(lambda: queue.index()["activity"]["kind"] == "cooldown")
    process.terminate()
    process.communicate(timeout=30)
    assert [p["interrupted"] for p in pauses(queue)] == [True, False]


def test_a_pause_waits_for_the_end_of_a_line_that_cannot_go_on(rig, queue, answers):
    process = rig.popen(*queue.args(["p1 a " + answers.line(3), "p1 b true"]))
    wait_for(lambda: announced(queue))
    (queue.logs / "PAUSE").write_text("part\n")
    time.sleep(1.5)
    answers.allow(1)
    wait_for(lambda: answers.written() == ["1"])
    time.sleep(2.5)
    assert not paused(queue)
    answers.allow(2, 3)
    wait_for(lambda: paused(queue))
    assert queue.done() == {"p1-a": "0"}
    (queue.logs / "PAUSE").unlink()
    finish(process)


def test_a_pause_does_not_interrupt_a_line_after_its_last_answer(rig, queue, answers):
    """Else the model loads again only to write the summary."""
    process = rig.popen(*queue.args(["p1 a " + answers.line(1, 3, resumes=True, total=1), "p1 b true"]))
    wait_for(lambda: announced(queue))
    (queue.logs / "PAUSE").write_text("part\n")
    time.sleep(1.5)
    answers.allow(1)
    wait_for(lambda: paused(queue))
    assert queue.done() == {"p1-a": "0"}
    (queue.logs / "PAUSE").unlink()
    finish(process)


@pytest.mark.parametrize("parts, total", [
    ({"a": {"done": 2, "resumes": True}}, {"a": 2}),
    ({"a": {"done": 2, "resumes": True}, "b": {"done": 1}}, {}),        # the part that cannot go on would run again
    ({"a": {"done": 2, "resumes": True, "total": 2}, "b": {"done": 1, "resumes": True}}, {"b": 1}),
    ({"a": {"done": None, "resumes": True}, "b": {"done": 1, "resumes": True}}, {"b": 1}), ("broken", {}),  # an index that another tool wrote
    ({}, {}), ({"a": None}, {})])
def test_the_answers_that_an_interruption_keeps(parts, total):
    assert state.kept_answers({"id": "s", "parts": parts}) == total


def test_the_index_says_that_this_queue_can_pause(queue):
    queue.run(["p1 a true"])
    assert queue.index()["runner"]["can_pause"] is True and queue.index()["runner"]["pauses_at_part"] is True


def server_line(rig, port, command, *extra):
    return shlex.join(map(str, [sys.executable, TOOLS / "with_server.py", "--campaign", rig.campaign, "--name", "run-a", "--port",
                                port, "--run", command, *extra, "--", *rig.server(port, "child")]))


def test_with_server_fills_the_step_of_the_queue(rig, queue, port):
    queue.run(["#: p1 a | First", "p1 a " + server_line(rig, port, 'cp "$BENCH_STATE" during.json', "--parts", 2)])
    during, now = json.loads((rig.campaign / "during.json").read_text()), queue.index()
    assert during["runner"]["kind"] == "queue" and (during["steps"][0]["stage"], during["steps"][0]["status"]) == ("measure", "running")
    (step,) = now["steps"]
    assert (step["id"], step["title"], step["run"], step["parts_total"], step["status"]) == ("p1-a", "First", "run-a", 2, "ok")
    assert step["files"]["line_log"] == "logs/lines/p1-a.log" and step["files"]["records"] == "results/run-a.jsonl"
    assert now["runner"]["kind"] == "queue" and now["activity"]["kind"] == "done"


def test_a_signal_to_with_server_only_fails_its_step(rig, queue, port):
    line = server_line(rig, port, f'touch "{rig.tmp}/started"; sleep 60')
    process = rig.popen(*queue.args(["p1 a exec " + line, "p1 b true"]))
    wait_for((rig.tmp / "started").exists)
    found = subprocess.run(["ps", "-axo", "pid=,ppid=,command="], capture_output=True, text=True).stdout.splitlines()
    (pid,) = [int(x.split()[0]) for x in found if int(x.split()[1]) == process.pid and "with_server.py" in x]
    os.kill(pid, signal.SIGTERM)
    out, _ = process.communicate(timeout=60)
    assert out.splitlines()[-1] == "QUEUE: done" and process.returncode == 1
    a, b = queue.index()["steps"]
    assert (a["status"], a["exit_code"], b["status"]) == ("failed", 143, "ok")


def test_no_stage_is_left_when_the_command_goes_on_after_its_server(rig, queue, port):
    queue.run(["p1 a " + server_line(rig, port, "true") + '; cp "$BENCH_STATE" after.json'])
    (step,) = json.loads((rig.campaign / "after.json").read_text())["steps"]
    assert (step["status"], step["stage"], step["run"]) == ("running", None, "run-a")


def test_a_broken_index_and_a_broken_stderr_do_not_change_the_queue(rig, queue):
    (queue.logs / "state.json").mkdir(parents=True)
    assert rig.run_with_no_stderr(*queue.args(["p1 a true", "p1 b true"], "--at-end", "touch ended")) == 0
    assert queue.done() == {"p1-a": "0", "p1-b": "0"} and (rig.campaign / "ended").exists()


def signal_after(monkeypatch, rig, method):
    """main() in this process, with a signal that arrives at the end of this write of the index."""
    for key, value in rig.env().items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(signal, "signal", lambda *a: None)
    write = getattr(run_queue.State, method)

    def write_then_signal(self, *a, **k):
        write(self, *a, **k)
        raise SystemExit(143)
    monkeypatch.setattr(run_queue.State, method, write_then_signal)


def test_a_signal_during_the_start_of_a_step_interrupts_the_step(rig, queue, monkeypatch):
    signal_after(monkeypatch, rig, "begin_step")
    assert run_queue.main(list(map(str, queue.args(["p1 a true"])))[1:]) == 75
    assert queue.done() == {} and queue.index()["steps"][0]["status"] == "interrupted"
    assert queue.index()["activity"]["reason"] == "signal"


def test_a_second_signal_does_not_skip_the_end_command(rig, queue, monkeypatch):
    signal_after(monkeypatch, rig, "end_runner")
    with pytest.raises(SystemExit):
        run_queue.main(list(map(str, queue.args(["p1 a true"], "--at-end", "touch ended")))[1:])
    assert (rig.campaign / "ended").exists()
