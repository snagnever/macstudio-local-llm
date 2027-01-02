import json
import socket

import pytest

import rig_state


def test_check_passes_on_an_idle_rig(rig):
    assert rig.run("rig_state.py", "check").returncode == 0


@pytest.mark.parametrize("port", rig_state.MODEL_PORTS)
def test_check_refuses_every_port_of_a_model(rig, port):
    rig.set(ports=[port])
    r = rig.run("rig_state.py", "check")
    assert r.returncode == 69 and str(port) in r.stderr


def test_the_port_of_the_campaigns_is_a_model_port():
    """splash192-quick-2026-12 and later use 8591, so that the router sends them no request of an app."""
    assert 8591 in rig_state.MODEL_PORTS


def test_check_says_how_to_reserve_the_rig(rig):
    rig.set(ports=[8585])
    assert "rig hold <campaign>" in rig.run("rig_state.py", "check").stderr


def test_check_refuses_a_port_that_is_not_in_the_list(rig):
    rig.set(ports=[9999])
    assert rig.run("rig_state.py", "check", "--port", 9999).returncode == 69


def test_check_refuses_a_server_with_no_port_yet(rig):
    rig.command("sleep", ":")  # refuse_second_model waits 15 s for an engine that is ending
    rig.set(processes="77 /opt/splash/bin/splash serve model\n")
    r = rig.run("rig_state.py", "check")
    assert r.returncode == 69 and "77 /opt/splash" in r.stderr


def test_the_embedding_service_does_not_count(rig):
    rig.set(processes="78 llama-server --embedding --port 8589 --alias embeddinggemma-2\n")
    assert rig.run("rig_state.py", "check").returncode == 0


@pytest.mark.mac
def test_check_sees_a_real_listener():
    with socket.create_server(("127.0.0.1", 0)) as s:
        port = s.getsockname()[1]
        assert rig_state.busy_ports((port,)) == [port]
    assert rig_state.busy_ports((port,)) == []


@pytest.mark.mac
def test_memory_reads_the_real_commands():
    now = rig_state.memory()
    assert 0 < now["wired_gb"] < 1000 and now["free_gb"] > 0


@pytest.mark.mac
def test_the_ssd_has_counters():
    read, wrote = rig_state.ssd_bytes()
    assert read > 0 and wrote > 0


def test_the_speed_of_the_ssd_since_the_call_before(rig, monkeypatch):
    monkeypatch.setenv("PATH", str(rig.bin), prepend=":")
    clock = iter([100.0, 105.0, 107.0, 110.0, 111.0, 112.0])
    monkeypatch.setattr(rig_state.time, "monotonic", lambda: next(clock))

    def row(speed):
        return tuple(speed().values())
    rig.ssd(10**12, 5 * 10**9)
    speed = rig_state.SsdSpeed()
    rig.ssd(10**12 + 3 * 10**10, 5 * 10**9 + 10**6)
    assert speed() == {"ssd_read_mb_s": 6000, "ssd_write_mb_s": 0.2}
    rig.ssd(4, 5 * 10**9 + 5 * 10**6)
    assert row(speed) == (None, 2)  # a counter that goes back
    rig.command("ioreg", "exit 1")
    assert row(speed) == (None, None)
    rig.command("ioreg", f'cat "{rig.tmp}/ioreg"')
    assert row(speed) == (None, None)  # the speed needs two looks
    assert row(speed) == (0, 0)


def test_idle(rig):
    ready = rig.run("rig_state.py", "idle", "--minutes", 0)
    assert ready.returncode == 0 and "chip=40.0C free=123.4GB" in ready.stdout, ready.stderr
    for state in ({"gpu": 60.0}, {"anonymous_gb": 90.0}):
        rig.set(**state)
        assert rig.run("rig_state.py", "idle", "--minutes", 0, "--timeout-min", 0).returncode == 75
    rig.set(ports=[8586])
    assert rig.run("rig_state.py", "idle", "--minutes", 0).returncode == 69


@pytest.mark.parametrize("temp, chip", [
    ({"gpu_temp_avg": 48.0, "cpu_temp_avg": 41.0}, 48.0),
    ({"gpu_temp_avg": 3.9, "cpu_temp_avg": 40.8}, 40.8),  # macmon on a GPU that sleeps: some of its sensors read zero
    ({"gpu_temp_avg": 3.9, "cpu_temp_avg": 62.0}, 62.0),
    ({"gpu_temp_avg": 3.9}, None), ({"gpu_temp_avg": None, "cpu_temp_avg": "hot"}, None), ({}, None)])
def test_the_temperature_of_the_chip(temp, chip):
    assert rig_state.chip_temperature(temp) == chip


def test_idle_does_not_accept_a_temperature_that_cannot_be(rig):
    """On 2026-12-29 macmon said 3.9 C for an idle GPU, so the limit of 50 C let every phase start."""
    rig.set(gpu=3.9)
    r = rig.run("rig_state.py", "idle", "--minutes", 0, "--timeout-min", 0)
    assert r.returncode == 75 and "chip=unknown" in r.stderr
    rig.set(gpu=3.9, cpu=62.0)
    assert rig.run("rig_state.py", "idle", "--minutes", 0, "--timeout-min", 0).returncode == 75
    rig.set(gpu=3.9, cpu=40.8)
    assert rig.run("rig_state.py", "idle", "--minutes", 0, "--timeout-min", 0).returncode == 0


def test_guard_stops_on_each_limit(rig, tmp_path):
    state = tmp_path / "logs"
    ok = ["rig_state.py", "guard", "--state", state, "--disk-min", 0]
    rig.set(swap_mb=1000)
    assert rig.run(*ok).returncode == 0  # this swap is the reference
    rig.set(swap_mb=2800)
    assert rig.run(*ok).returncode == 0
    rig.set(swap_mb=3200)
    assert rig.run(*ok).returncode == 75
    rig.set(swap_mb=1000, wired_gb=119)
    assert rig.run(*ok).returncode == 75
    rig.set(swap_mb=1000)
    assert rig.run(*ok[:-1], 10**9).returncode == 75
    (state / "a-mem.jsonl").write_text("cut li\n" + json.dumps({"wired_gb": 119.5}) + "\n")
    peak = rig.run(*ok)
    assert peak.returncode == 75 and "wired memory above 118 GB" in peak.stderr


def test_guard_names_each_reason(rig, tmp_path, monkeypatch):
    for key, value in rig.env().items():
        monkeypatch.setenv(key, value)
    logs = tmp_path / "logs"
    assert rig_state.guard_reasons(logs, 0, 2, 118) == []
    rig.set(swap_mb=3000, wired_gb=119)
    assert rig_state.guard_reasons(logs, 10**9, 2, 118) == ["disk", "swap", "wired"]
