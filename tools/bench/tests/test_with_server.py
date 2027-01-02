import json
import os
import shlex
import signal
import subprocess
import sys
import time
import urllib.request
from datetime import datetime

import pytest

import cache_probe
import with_server

WRITE = 'echo "{\\"model\\": \\"$MODEL_ID\\", \\"url\\": \\"$BASE_URL\\"}" >> "$OUT"'


def args(rig, port, command, *extra, mode="ok"):
    return ["with_server.py", "--campaign", rig.campaign, "--name", "a", "--port", port, "--run", command, *extra, "--",
            *rig.server(port, mode)]


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def is_up(port):
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/models", timeout=1).close()
        return True
    except OSError:
        return False


@pytest.mark.parametrize("mode", ["ok", "child"])
def test_a_run_records_everything_and_stops_the_server(rig, port, mode):
    r = rig.run(*args(rig, port, WRITE, mode=mode))
    assert r.returncode == 0, r.stdout + r.stderr
    (record,) = rows(rig.campaign / "results/a.jsonl")
    assert record["model"] == "one" and record["url"] == f"http://127.0.0.1:{port}/v1"
    assert record["ram_peak_gb"] == 4.0 and record["swap_delta_gb"] == 0
    (run,) = rows(rig.campaign / "results/runs.jsonl")
    assert run["exit_code"] == 0 and run["model_id"] == "one" and len(run["tools_commit"]) == 40
    assert run["wall_start"] < run["wall_end"] and run["server_command"][-1] == mode
    assert rows(rig.campaign / "logs/a-mem.jsonl")[0]["server_rss_gb"] == 0  # the first sample is before the server
    assert not is_up(port)


def test_the_exit_code_of_the_command_comes_back_and_the_server_ends(rig, port):
    assert rig.run(*args(rig, port, "exit 7")).returncode == 7
    assert not is_up(port)
    assert rows(rig.campaign / "results/runs.jsonl")[0]["exit_code"] == 7


def test_a_signal_stops_the_server_and_keeps_the_record(rig, port):
    process = rig.popen(*args(rig, port, f'touch "{rig.tmp}/started"; sleep 300', mode="child"))
    rig.wait_for_file("started", process)
    assert is_up(port)
    process.send_signal(signal.SIGTERM)
    process.communicate(timeout=30)
    assert process.returncode == 143 and not is_up(port)
    assert rows(rig.campaign / "results/runs.jsonl")[0]["exit_code"] == 143
    now = rig.index()
    assert (now["steps"][0]["status"], now["steps"][0]["stage"]) == ("interrupted", None)
    assert (now["activity"]["kind"], now["activity"]["reason"]) == ("stopped", "signal")


SIGNAL_AT_LINE = """
import os, signal, sys
sys.path.insert(0, sys.argv.pop(1))
import with_server
left, shell = int(sys.argv.pop(1)), with_server.shell

def trace(frame, event, arg):
    global left
    if event == "line":
        left -= 1
        if left == 0:
            sys.settrace(None)
            os.kill(os.getpid(), signal.SIGTERM)
    return trace

def shell_then_trace(*args):
    code = shell(*args)
    sys._getframe(1).f_trace = trace
    sys.settrace(lambda *args: None)
    return code

with_server.shell = shell_then_trace
sys.exit(with_server.main(sys.argv[1:]))
"""


@pytest.mark.parametrize("line", range(1, 7))
def test_a_signal_just_after_the_command_keeps_the_record(rig, port, line):
    """The signal arrives at the n-th line that measure() runs after the command, also at the first lines of the cleanup."""
    r = subprocess.run([sys.executable, "-c", SIGNAL_AT_LINE, str(with_server.REPO / "tools/bench"), str(line),
                        *map(str, args(rig, port, "exit 7")[1:])], env=rig.env(), capture_output=True, text=True, timeout=60)
    (run,) = rows(rig.campaign / "results/runs.jsonl")
    assert run["exit_code"] == r.returncode and r.returncode in (7, 143), r.stderr
    assert not is_up(port)


@pytest.mark.parametrize("number, name", [(1, "server"), (2, "command")])
def test_a_signal_during_the_start_of_a_process_ends_it(rig, port, number, name):
    assert rig.signal_in_start(number, *args(rig, port, "sleep 300")) == (143, False), name
    assert not is_up(port) and rows(rig.campaign / "results/runs.jsonl")[0]["exit_code"] == 143


def test_a_second_signal_does_not_leave_the_command_behind(rig, port):
    command = f'cd "{rig.tmp}"; trap "touch stopping; sleep 2; touch stopped; exit" TERM; touch started; while :; do sleep 0.1; done'
    process = rig.popen(*args(rig, port, command))
    for name in ("started", "stopping"):
        rig.wait_for_file(name, process)
        process.send_signal(signal.SIGTERM)
    process.wait(timeout=30)  # not communicate(): the command has the same stdout, so that would wait for it
    assert (rig.tmp / "stopped").exists() and process.returncode == 143 and not is_up(port)
    assert rows(rig.campaign / "results/runs.jsonl")[0]["exit_code"] == 143


def test_a_parent_gets_its_signal_before_its_children(monkeypatch):
    """with_server.py must not see the end of its command or its server before its own signal."""
    # pid, parent, group: 100 is the root, 64 and 32 are below it, 16 lost its parent and is in the group of the root
    tables = ["32 64 32 1 S\n64 100 64 1 S\n16 1 100 1 S\n100 1 100 1 S\n", ""]
    monkeypatch.setattr(with_server.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, tables.pop(0), ""))
    sent = []
    monkeypatch.setattr(with_server.os, "kill", lambda pid, sig: sent.append(pid))
    with_server.stop_tree(type("Process", (), {"pid": 100, "poll": lambda self: None})(), 1)
    assert sorted(sent) == [16, 32, 64, 100]
    assert sent.index(100) < sent.index(64) < sent.index(32)


def test_another_model_is_refused_and_not_stopped(rig, port):
    rig.set(ports=[8586])
    r = rig.run(*args(rig, port, "true"))
    assert r.returncode == 69 and "8586" in r.stderr
    assert not list(rig.campaign.iterdir())  # and no index


def test_a_server_that_does_not_start(rig, port):
    r = rig.run(*args(rig, port, "true", mode="dies"))
    assert r.returncode == 69 and "exit 3" in r.stderr
    assert "no memory" in (rig.campaign / "logs/a-server.log").read_text()


def test_a_server_that_ends_during_the_run_is_a_failure(rig, port):
    r = rig.run(*args(rig, port, 'curl -s "$SERVER_URL/end"; sleep 1'))
    assert r.returncode == 69 and "ENDED DURING THE RUN" in r.stdout


def test_ready_check(rig, port):
    r = rig.run(*args(rig, port, WRITE, "--ready-check", 'test "$MODEL_ID" = other'))
    assert r.returncode == 70 and not (rig.campaign / "results/a.jsonl").exists() and not is_up(port)


def test_two_models_need_a_choice(rig, port):
    assert rig.run(*args(rig, port, WRITE, mode="two")).returncode == 69
    assert rig.run(*args(rig, port, WRITE, "--model-id", "two", mode="two")).returncode == 0
    assert rows(rig.campaign / "results/a.jsonl")[0]["model"] == "two"


def test_an_older_result_moves_to_the_logs(rig, port):
    (rig.campaign / "results").mkdir()
    (rig.campaign / "results/a.jsonl").write_text('{"old": 1}\n')
    rig.run(*args(rig, port, WRITE))
    assert len(rows(rig.campaign / "results/a.jsonl")) == 1
    (old,) = (rig.campaign / "logs").glob("a.before-*.jsonl")
    assert rows(old) == [{"old": 1}]


def test_status_page_is_saved(rig, port):
    r = rig.run(*args(rig, port, "sleep 6", "--status-path", "/status"))
    assert r.returncode == 0
    assert rows(rig.campaign / "logs/a-status.jsonl")[0]["status"] == {"schema_version": 9, "metrics": {}}


def test_version(rig, tmp_path):
    engine = tmp_path / "engine"
    engine.write_text("#!/bin/sh\necho engine v1.9.2\n")
    engine.chmod(0o755)
    with_server.check_version([str(engine)], "1.9.2")
    with pytest.raises(with_server.Stop) as stop:
        with_server.check_version([str(engine)], "1.9")
    assert stop.value.code == 65


def test_usage_and_print(rig, port):
    assert rig.run("with_server.py", "--name", "a").returncode == 64
    assert rig.run(*args(rig, port, "true")[:-5]).returncode == 64  # no server command
    assert rig.run(*args(rig, port, "true", "--parts", 0)).returncode == 64
    plan = json.loads(rig.run(*args(rig, port, "true", "--print")).stdout)
    assert plan["port"] == port and plan["server"][-1] == "ok"
    assert not list(rig.campaign.iterdir())


def test_attach_keeps_lines_that_are_not_records(tmp_path):
    out = tmp_path / "a.jsonl"
    out.write_text('{"a": 1}\ncut li\n[1]\n')
    with_server.attach(out, {"ram_peak_gb": 5})
    assert out.read_text() == '{"a": 1, "ram_peak_gb": 5}\ncut li\n[1]\n'


def test_the_arm_script_of_the_readme(tmp_path):
    """The example must stay a script that works: its plan has the probe and the server command."""
    text = (with_server.REPO / "tools/bench/README.md").read_text()
    script = next(b.split("```")[0] for b in text.split("```bash\n") if b.startswith("#!/usr/bin/env bash"))
    scripts = tmp_path / "bench/x/scripts"
    scripts.mkdir(parents=True)
    (tmp_path / "tools").symlink_to(with_server.REPO / "tools")
    (scripts / "run-arm.sh").write_text(script)
    r = subprocess.run(["bash", str(scripts / "run-arm.sh"), "s192", "131072", "1", "--print"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    plan = json.loads(r.stdout)
    assert plan["name"] == "s192-131072-b1" and "splash-v1.9.2" in plan["server"][0] and plan["expect_version"] == "1.9.2"
    words = shlex.split(plan["run"].replace("\\\n", ""))
    known = cache_probe.build_parser().parse_args([w.replace("$CTX", "1") for w in words[2:]])
    assert known.model == "$MODEL_ID" and known.reasoning_effort == "xhigh"


def test_a_run_without_a_queue_is_its_own_runner(rig, port):
    r = rig.run(*args(rig, port, 'cp "$BENCH_STATE" during.json; echo "$BENCH_STEP" > step',
                      "--parts", 5, "--status-path", "/status", "--ready-check", 'cp "$BENCH_STATE" check.json'))
    assert r.returncode == 0, r.stdout + r.stderr
    during, after = json.loads((rig.campaign / "during.json").read_text()), rig.index()
    (step,) = during["steps"]
    assert (step["id"], step["phase"], step["status"], step["stage"]) == ("a", None, "running", "measure")
    assert (step["run"], step["model_id"], step["parts_total"]) == ("a", "one", 5)
    assert step["files"] == {"records": "results/a.jsonl", "memory": "logs/a-mem.jsonl", "server_log": "logs/a-server.log",
                             "engine_status": "logs/a-status.jsonl"}
    assert during["runner"]["kind"] == "server" and during["runner"]["file"] is None
    assert during["activity"]["kind"] == "step" and during["current"] == "a"
    assert json.loads((rig.campaign / "check.json").read_text())["steps"][0]["stage"] == "ready_check"
    assert (rig.campaign / "step").read_text() == "a\n"
    (done,) = after["steps"]
    assert (done["status"], done["exit_code"], done["stage"]) == ("ok", 0, None) and after["activity"]["kind"] == "done"


def test_each_stage_is_written(rig, port, monkeypatch):
    stages = []
    monkeypatch.setenv("BENCH_REGISTRY", str(rig.tmp / "registry"))
    for name in ("BENCH_STATE", "BENCH_STEP"):
        monkeypatch.delenv(name, raising=False)
    for key, value in rig.env().items():
        monkeypatch.setenv(key, value)
    write = with_server.State.step
    monkeypatch.setattr(with_server.State, "step", lambda self, step, **f: (stages.append(f.get("stage")), write(self, step, **f)))
    monkeypatch.setattr(with_server.signal, "signal", lambda *a: None)
    words = list(map(str, args(rig, port, "true")))[1:]
    assert with_server.main(words) == 0
    assert stages == ["wait_memory", "load", "measure", "stop_server"]


def test_a_failed_run_without_a_queue(rig, port):
    rig.run(*args(rig, port, "exit 7"))
    now = rig.index()
    assert (now["steps"][0]["status"], now["steps"][0]["exit_code"], now["activity"]["kind"]) == ("failed", 7, "done")


def test_too_little_memory_ends_the_step(rig, port, monkeypatch):
    for key, value in rig.env().items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(with_server, "MEMORY_WAIT_S", 0)
    monkeypatch.setattr(with_server.signal, "signal", lambda *a: None)
    rig.set(anonymous_gb=90)
    assert with_server.main(list(map(str, args(rig, port, "true")))[1:]) == 75
    assert (rig.index()["steps"][0]["status"], rig.index()["steps"][0]["exit_code"]) == ("failed", 75)


def test_the_index_of_another_campaign_is_ignored(rig, port, monkeypatch):
    other = rig.tmp / "other/logs/state.json"
    env = {**rig.env(), "BENCH_STATE": str(other), "BENCH_STEP": "x"}
    monkeypatch.setattr(rig, "env", lambda: env)
    assert rig.run(*args(rig, port, 'echo "$BENCH_STATE" > path')).returncode == 0
    assert not other.exists() and rig.index()["steps"][0]["id"] == "a"
    assert (rig.campaign / "path").read_text().strip() == str((rig.campaign / "logs/state.json").resolve())


def test_a_broken_index_does_not_change_the_run(rig, port):
    (rig.campaign / "logs/state.json").mkdir(parents=True)
    r = rig.run(*args(rig, port, WRITE))
    assert r.returncode == 0 and not is_up(port)
    assert rows(rig.campaign / "results/runs.jsonl")[0]["exit_code"] == 0
    assert r.stderr.count("the run index is not written") == 1


def test_beside_a_live_queue_it_adds_only_its_step(rig, port, monkeypatch):
    monkeypatch.setenv("BENCH_REGISTRY", str(rig.tmp / "registry"))
    queue = with_server.State(rig.campaign)
    queue.start_runner("queue", "q.txt")
    queue.activity("gap")
    assert rig.run(*args(rig, port, "true")).returncode == 0
    now = rig.index()
    assert (now["runner"]["kind"], now["activity"]["kind"]) == ("queue", "gap") and now["runner"]["ended"] is None
    assert (now["steps"][0]["id"], now["steps"][0]["status"]) == ("a", "ok")


def test_sensors(rig, port):
    rig.command("macmon", f"""echo $$ "$@" > "{rig.tmp}/macmon-call"
echo '{{"temp": {{"gpu_temp_avg": 41.5}}, "gpu_power": 12.25, "gpu_usage": [900, 0.5], "cpu_usage_pct": 0.07, "sys_power": 61.5, "all_power": 48.25}}'; echo 'not json'
exec sleep 30""")
    sample = rig.campaign / "logs/a-sensors.jsonl"
    until_sample = f'for i in $(seq 300); do [ ! -s "{sample}" ] || exit 0; sleep 0.1; done; exit 1'
    assert rig.run(*args(rig, port, until_sample, "--sensors")).returncode == 0
    (row,) = rows(sample)
    assert (row["gpu_temp_c"], row["gpu_power_w"], row["gpu_use"]) == (41.5, 12.25, 0.5) and row["t"] > 1e9
    assert (row["chip_temp_c"], row["cpu_use"]) == (41.5, 0.07)
    assert (row["sys_power_w"], row["chip_power_w"]) == (61.5, 48.25) and (row["ssd_read_mb_s"], row["ssd_write_mb_s"]) == (0, 0)
    assert rig.index()["steps"][0]["files"]["sensors"] == "logs/a-sensors.jsonl"
    pid, *call = (rig.tmp / "macmon-call").read_text().split()
    assert call == ["pipe", "--interval", "5000"]
    with pytest.raises(ProcessLookupError):
        os.kill(int(pid), 0)


@pytest.mark.parametrize("more, want", [('"sys_power": 61.5, "chip_power": 40.0, "all_power": 48.25', (61.5, 40.0)), ('"other": 1', (None, None))])
def test_the_power_of_the_whole_mac(rig, monkeypatch, more, want):
    rig.command("macmon", f"""echo '{{"temp": {{"gpu_temp_avg": 41.5}}, "gpu_power": 12.25, "gpu_usage": [900, 0.5], {more}}}'""")
    monkeypatch.setenv("MACMON_BIN", str(rig.bin / "macmon"))
    sensors = with_server.Sensors(rig.tmp / "s.jsonl")
    sensors.run()
    (row,) = rows(rig.tmp / "s.jsonl")
    assert (row["sys_power_w"], row["chip_power_w"]) == want and row["gpu_power_w"] == 12.25


def test_a_mac_with_no_counters_of_the_ssd_keeps_the_other_sensors(rig, monkeypatch):
    rig.command("ioreg", "exit 1")
    monkeypatch.setenv("PATH", f"{rig.bin}:{os.environ['PATH']}")
    rig.command("macmon", """echo '{"temp": {"gpu_temp_avg": 41.5}, "gpu_power": 12.25, "gpu_usage": [900, 0.5]}'""")
    monkeypatch.setenv("MACMON_BIN", str(rig.bin / "macmon"))
    with_server.Sensors(rig.tmp / "s.jsonl").run()
    (row,) = rows(rig.tmp / "s.jsonl")
    assert (row["ssd_read_mb_s"], row["ssd_write_mb_s"], row["chip_temp_c"]) == (None, None, 41.5)


def test_the_live_text_is_off_until_the_campaign_asks_for_it(rig, port, monkeypatch):
    monkeypatch.setenv("LIVE_TEXT", "/of/another/run")
    show = 'echo "{\\"file\\": \\"$LIVE_TEXT\\"}" >> "$OUT"'
    path = rig.campaign / "logs/a-text.jsonl"
    for extra, wanted in ((), ""), (("--live-text",), str(path)):
        assert rig.run(*args(rig, port, show, *extra)).returncode == 0
        assert rows(rig.campaign / "results/a.jsonl")[0]["file"] == wanted
        assert rows(rig.campaign / "results/runs.jsonl")[-1]["live_text"] is bool(extra)
        assert rig.index()["steps"][-1]["files"].get("text") == ("logs/a-text.jsonl" if extra else None)


@pytest.mark.parametrize("macmon", ["exit 1", None])
def test_no_sensors_do_not_change_the_run(rig, port, macmon):
    if macmon:
        rig.command("macmon", macmon)
    else:
        (rig.bin / "macmon").unlink()
    r = rig.run(*args(rig, port, "sleep 0.5", "--sensors"))
    assert r.returncode == 0 and "sensors" in r.stdout


def test_sensors_that_stop_while_they_start_leave_no_process(rig, monkeypatch):
    rig.command("macmon", "exec sleep 30")
    monkeypatch.setenv("MACMON_BIN", str(rig.bin / "macmon"))
    sensors = with_server.Sensors(rig.tmp / "s.jsonl")
    sensors.stop()
    sensors.start()
    sensors.join(20)
    assert not sensors.is_alive() and sensors.process.poll() is not None


def test_sensors_that_cannot_stop_raise_nothing(rig, monkeypatch, capsys):
    def fail(*_):
        raise OSError("no ps")
    sensors = with_server.Sensors(rig.tmp / "s.jsonl")
    sensors.process = object()
    monkeypatch.setattr(with_server, "stop_tree", fail)
    sensors.stop()
    assert "no ps" in capsys.readouterr().out


def test_a_broken_index_and_a_broken_stderr_do_not_change_the_run(rig, port):
    (rig.campaign / "logs/state.json").mkdir(parents=True)
    assert rig.run_with_no_stderr(*args(rig, port, WRITE)) == 0
    assert not is_up(port) and rows(rig.campaign / "results/runs.jsonl")[0]["exit_code"] == 0


def in_this_process(rig, monkeypatch):
    for key, value in rig.env().items():
        monkeypatch.setenv(key, value)
    for name in ("BENCH_STATE", "BENCH_STEP"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(with_server.signal, "signal", lambda *a: None)


def power(*ranges, watts=72.0):
    return "".join(json.dumps({"t": t, "sys_power_w": watts, "chip_power_w": 50.0}) + "\n" for first in ranges for t in range(int(first), int(first) + 125, 5))


def with_power(rig, port, *extra, watts=72.0, file="queue-sensors.jsonl", earlier=False):
    """A run whose command writes a record of 50 s, with the rows of a queue around it. `earlier` adds a record of a queue one hour before."""
    now, path = time.time(), rig.campaign / "logs" / file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(power(*([now - 3660] if earlier else []), now - 60, watts=watts))
    records = [{"question_num": 1, "wall_start": now - 50, "wall_end": now}, {"note": 1}]
    records += [{"question_num": 2, "wall_start": now - 3600, "wall_end": now - 3575}] if earlier else []
    return args(rig, port, "printf '%s\\n' " + " ".join(shlex.quote(json.dumps(r)) for r in records) + ' > "$OUT"', *extra)


def test_a_record_has_its_energy(rig, port):
    assert rig.run(*with_power(rig, port, earlier=True)).returncode == 0
    first, second, earlier = rows(rig.campaign / "results/a.jsonl")
    assert first["energy_wh"] == pytest.approx(1.0) and "energy_wh" not in second and "ram_peak_gb" in second
    assert earlier["energy_wh"] == pytest.approx(0.5)
    (run,) = rows(rig.campaign / "results/runs.jsonl")
    assert run["power_mean_w"] == pytest.approx(72.0) and run["energy_wh"] == pytest.approx(72 * (run["wall_end"] - run["wall_start"]) / 3600, rel=0.01)


def test_the_sensors_of_the_run_come_before_the_ones_of_the_queue(rig, port):
    rig.command("macmon", "exec sleep 30")
    command = with_power(rig, port, "--sensors", file="a-sensors.jsonl")
    (rig.campaign / "logs/queue-sensors.jsonl").write_text(power(time.time() - 60, watts=144.0))
    assert rig.run(*command).returncode == 0
    assert rows(rig.campaign / "results/a.jsonl")[0]["energy_wh"] == pytest.approx(1.0)


def test_a_sensor_that_repeats_the_chip_gives_no_energy(rig, port):
    assert rig.run(*with_power(rig, port, watts=50.0)).returncode == 0
    (run,) = rows(rig.campaign / "results/runs.jsonl")
    assert rows(rig.campaign / "results/a.jsonl")[0]["energy_wh"] is run["energy_wh"] is run["power_mean_w"] is None


def test_a_run_with_no_sensors_has_no_energy(rig, port):
    command = with_power(rig, port)
    (rig.campaign / "logs/queue-sensors.jsonl").unlink()
    r = rig.run(*command)
    (run,) = rows(rig.campaign / "results/runs.jsonl")
    assert rows(rig.campaign / "results/a.jsonl")[0]["energy_wh"] is run["energy_wh"] is run["power_mean_w"] is None
    assert r.returncode == 0 and "no energy" not in r.stdout + r.stderr


def test_an_error_in_the_energy_changes_nothing_else(rig, port, monkeypatch, capsys):
    command = with_power(rig, port)
    in_this_process(rig, monkeypatch)
    monkeypatch.setattr(with_server.energy, "read_rows", lambda path: 1 / 0)
    assert with_server.main(list(map(str, command))[1:]) == 0
    first, second = rows(rig.campaign / "results/a.jsonl")
    (run,) = rows(rig.campaign / "results/runs.jsonl")
    assert first["energy_wh"] is None and second["note"] == 1 and "no energy: " in capsys.readouterr().out
    assert run["energy_wh"] is None and run["exit_code"] == 0


def test_the_server_ends_when_a_step_before_its_stop_fails(rig, port, monkeypatch):
    def fail(self):
        raise RuntimeError("the sampler")
    in_this_process(rig, monkeypatch)
    monkeypatch.setattr(with_server.Sampler, "stop", fail)
    with pytest.raises(RuntimeError):
        with_server.main(list(map(str, args(rig, port, "true")))[1:])
    assert not is_up(port)


@pytest.mark.parametrize("method", ["start_runner", "begin_step"])
def test_a_signal_during_the_first_write_ends_the_index(rig, port, monkeypatch, method):
    in_this_process(rig, monkeypatch)
    write = getattr(with_server.State, method)

    def write_then_signal(self, *a, **k):
        write(self, *a, **k)
        raise SystemExit(143)
    monkeypatch.setattr(with_server.State, method, write_then_signal)
    with pytest.raises(SystemExit):
        with_server.main(list(map(str, args(rig, port, "true")))[1:])
    now = rig.index()
    assert (now["activity"]["kind"], now["activity"]["reason"]) == ("stopped", "signal") and now["runner"]["ended"]
    assert now["steps"][0]["status"] == "interrupted"


def test_a_second_run_in_one_step_does_not_keep_the_model_of_the_first(rig, port, monkeypatch):
    in_this_process(rig, monkeypatch)
    index = with_server.State(rig.campaign)
    index.step("p1-a", model_id="older", run="older")
    seen = []
    monkeypatch.setattr(with_server, "wait_for_memory", lambda need: seen.append(rig.index()["steps"][0]))
    monkeypatch.setenv("BENCH_STATE", str(index.path))
    monkeypatch.setenv("BENCH_STEP", "p1-a")
    assert with_server.main(list(map(str, args(rig, port, "true")))[1:]) == 0
    assert (seen[0]["run"], seen[0]["model_id"]) == ("a", None) and rig.index()["steps"][0]["model_id"] == "one"


def test_the_index_has_the_server_command_before_the_server_starts(rig, port, monkeypatch):
    """The live page says which model loads. A second run in the same step replaces the command of the first one."""
    in_this_process(rig, monkeypatch)
    seen = []
    monkeypatch.setattr(with_server, "wait_for_memory", lambda need: seen.append(rig.index()["steps"][0]))
    assert with_server.main(list(map(str, args(rig, port, "true")))[1:]) == 0
    assert seen[0]["server_command"] == list(map(str, rig.server(port, "ok"))) and seen[0]["model_id"] is None


def test_the_memory_goes_into_a_record_with_a_unicode_line_separator(tmp_path):
    """bench2.py writes U+2028 as it is, and str.splitlines() would cut the record there."""
    out = tmp_path / "a.jsonl"
    out.write_text(json.dumps({"raw_response": "a\u2028b\u0085c"}, ensure_ascii=False) + "\ncut li\n", encoding="utf-8")
    with_server.attach(out, {"ram_peak_gb": 1.0})
    first, second = out.read_text(encoding="utf-8").rstrip("\n").split("\n")
    assert json.loads(first) == {"raw_response": "a\u2028b\u0085c", "ram_peak_gb": 1.0} and second == "cut li"


def test_a_start_after_an_interruption_keeps_the_memory_of_the_first(rig, port):
    """After a pause, the command writes the answers of both starts to OUT. On 2026-12-30 each one got the memory of the last start."""
    keep = 'echo "{\\"question\\": 1, \\"wall_end\\": $(date +%s)}" > "$RESULTS/kept"'
    rig.set(wired_gb=20.0)
    process = rig.popen(*args(rig, port, f'sleep 1.1; {keep}; sleep 1.1; touch "{rig.tmp}/started"; sleep 300'))
    rig.wait_for_file("started", process)
    process.send_signal(signal.SIGTERM)
    process.communicate(timeout=30)
    rig.set(wired_gb=4.0)
    rig.run(*args(rig, port, 'cat "$RESULTS/kept" > "$OUT"; sleep 1.1; echo "{\\"question\\": 2, \\"wall_end\\": $(date +%s)}" >> "$OUT"'))
    assert [r["ram_peak_gb"] for r in rows(rig.campaign / "results/a.jsonl")] == [20.0, 4.0]
    assert [r["ram_peak_gb"] for r in rows(rig.campaign / "results/runs.jsonl")] == [20.0, 4.0]
    (old,) = (rig.campaign / "logs").glob("a-mem.before-*.jsonl")
    assert rows(old)[0]["wired_gb"] == 20.0 and rows(rig.campaign / "logs/a-mem.jsonl")[0]["wired_gb"] == 4.0


@pytest.mark.parametrize("record, peak", [
    ({"wall_end": 150.0}, 90), ({"wall_end": 250.0}, 5), ({"timestamp": "NOT A TIME"}, 5), ({"wall_end": None}, 5), ({"wall_end": True}, 5),
    ({"timestamp": datetime.fromtimestamp(150).isoformat()}, 90),   # bench2.py: the local time with no zone
])
def test_a_record_gets_the_memory_of_the_start_that_wrote_it(tmp_path, record, peak):
    out = tmp_path / "a.jsonl"
    out.write_text(json.dumps(record) + "\n")
    earlier = [{"wall_start": 100.0, "wall_end": 200.0, "ram_peak_gb": 90, "swap_delta_gb": 1, "exit_code": 143}]
    with_server.attach(out, {"ram_peak_gb": 5, "swap_delta_gb": 0}, earlier=earlier)
    (found,) = rows(out)
    assert found["ram_peak_gb"] == peak and "exit_code" not in found


def test_a_broken_list_of_runs_gives_the_rows_that_it_has(tmp_path):
    path = tmp_path / "runs.jsonl"
    assert with_server.earlier_starts(path, "a") == []
    good = {"name": "a", "wall_start": 1.0, "wall_end": 2.0, "ram_peak_gb": 3}
    path.write_text("".join(json.dumps(row) + "\n" for row in ({**good, "name": "b"}, {"name": "a"}, [1], good)) + '{"cut')
    assert with_server.earlier_starts(path, "a") == [good]


def test_a_record_of_a_start_with_no_row_gets_no_memory(tmp_path):
    """The system killed the first start, so runs.jsonl does not have it. The memory of the last start is not the one of that record."""
    out = tmp_path / "a.jsonl"
    out.write_text('{"wall_end": 150.0}\n{"wall_end": 350.0}\n{"wall_end": null}\n')
    with_server.attach(out, {"ram_peak_gb": 5}, since=300.0)
    assert [r["ram_peak_gb"] for r in rows(out)] == [None, 5, 5]
