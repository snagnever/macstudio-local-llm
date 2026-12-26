import json
import shlex
import signal
import subprocess
import time
import urllib.request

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
    for _ in range(200):
        if (rig.tmp / "started").exists():
            break
        time.sleep(0.05)
    assert is_up(port)
    process.send_signal(signal.SIGTERM)
    process.communicate(timeout=30)
    assert process.returncode == 143 and not is_up(port)
    assert rows(rig.campaign / "results/runs.jsonl")[0]["exit_code"] == 143


def test_another_model_is_refused_and_not_stopped(rig, port):
    rig.set(ports=[8586])
    r = rig.run(*args(rig, port, "true"))
    assert r.returncode == 69 and "8586" in r.stderr
    assert not (rig.campaign / "results").exists()


def test_a_server_that_does_not_start(rig, port):
    r = rig.run(*args(rig, port, "true", mode="dies"))
    assert r.returncode == 69 and "exit 3" in r.stderr
    assert "no memory" in (rig.campaign / "logs/a-server.log").read_text()


def test_a_server_that_ends_during_the_run_is_a_failure(rig, port):
    r = rig.run(*args(rig, port, f'pkill -f "server.py {port} ok"; sleep 1'))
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
