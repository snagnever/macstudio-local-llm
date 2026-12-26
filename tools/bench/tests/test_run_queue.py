import signal
import time

import pytest


@pytest.fixture
def queue(rig):
    class Queue:
        file, logs = rig.tmp / "queue.txt", rig.campaign / "logs"

        def args(self, lines, *extra):
            self.file.write_text("\n".join(lines) + "\n")
            return ["run_queue.py", "--campaign", rig.campaign, self.file, "--idle-min", 0, "--gap-s", 0, "--disk-min", 0,
                    *extra]

        def run(self, lines, *extra):
            return rig.run(*self.args(lines, *extra))

        def done(self):
            return {p.name: p.read_text().strip() for p in (self.logs / "done").iterdir()}

    return Queue()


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
    (queue.logs / "STOP").unlink()
    assert last(queue.run(lines)) == "QUEUE: done"


def test_a_line_stays_pending_when_another_model_runs(rig, queue):
    rig.set(ports=[8588])
    r = queue.run(["p1 a true"])
    assert r.returncode == 75 and queue.done() == {} and "8588" in r.stderr


def test_the_guard_stops_the_queue(rig, queue):
    rig.set(wired_gb=119)
    assert queue.run(["p1 a true"]).returncode == 75 and queue.done() == {}


def test_a_hot_gpu_stops_the_queue(rig, queue, monkeypatch):
    import run_queue
    calls = []
    monkeypatch.setattr(run_queue.rig_state, "check", lambda port: 0)
    monkeypatch.setattr(run_queue.rig_state, "idle", lambda *a: calls.append(a) or 75)
    options = type("Args", (), {"idle_min": 10, "disk_min": 0, "swap_max": 2, "wired_max": 118})
    assert not run_queue.may_start(options, queue.logs, new_phase=True)
    assert calls == [(10, 50, 82, 30)]
    monkeypatch.setattr(run_queue.rig_state, "guard", lambda *a: 0)
    assert run_queue.may_start(options, queue.logs, new_phase=False) and len(calls) == 1


def test_a_signal_ends_the_line_and_runs_the_end_command(rig, queue):
    process = rig.popen(*queue.args([f'p1 long touch "{rig.tmp}/started"; sleep 300; touch late'], "--at-end", "touch ended"))
    for _ in range(200):
        if (rig.tmp / "started").exists():
            break
        time.sleep(0.05)
    process.send_signal(signal.SIGTERM)
    out, _ = process.communicate(timeout=30)
    assert out.splitlines()[-1] == "QUEUE: stopped" and process.returncode == 75
    assert queue.done() == {} and (rig.campaign / "ended").exists() and not (rig.campaign / "late").exists()


def test_with_server_in_a_queue(rig, queue, port):
    """The two tools together: a signal to the queue also ends the model server of the line."""
    from test_with_server import is_up
    import shlex, sys
    from conftest import TOOLS
    words = [sys.executable, TOOLS / "with_server.py", "--campaign", rig.campaign, "--name", "a", "--port", port,
             "--run", f"touch {rig.tmp}/started; sleep 300", "--", *rig.server(port, "child")]
    process = rig.popen(*queue.args(["p1 a " + shlex.join(map(str, words))]))
    for _ in range(200):
        if (rig.tmp / "started").exists():
            break
        time.sleep(0.05)
    assert is_up(port)
    process.send_signal(signal.SIGTERM)
    process.communicate(timeout=60)
    assert not is_up(port) and '"exit_code": 143' in (rig.campaign / "results/runs.jsonl").read_text()
