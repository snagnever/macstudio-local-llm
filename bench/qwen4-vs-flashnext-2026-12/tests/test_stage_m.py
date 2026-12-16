"""Stage M: Splash 1.8.1 with --lora for the Qwen4 arms (run-arm.sh, run-candidate.sh) and run-tbench.sh."""
import pytest
from qf_helpers import SCRIPTS, run_script


def adapter(tmp_path):
    d = tmp_path / "peft"
    d.mkdir()
    (d / "adapter_config.json").write_text("{}")
    return d


def test_arm_on_splash_181_with_lora(tmp_path):
    d = adapter(tmp_path)
    r = run_script("run-arm.sh", "q6h", "65536", "--tag", "x", "--print",
                   extra_env={"ARM_SPLASH_TAG": "1.8.1", "ARM_LORA": str(d)})
    assert r.returncode == 0, r.stderr
    assert "splash-v1.8.1/bin/splash serve" in r.stdout and f"--lora {d}" in r.stdout
    assert "v1.8.1-verify-auto-ehigh-s181-lora" in r.stdout


def test_arm_default_stays_on_178():
    r = run_script("run-arm.sh", "q6h", "65536", "--tag", "x", "--print")
    assert r.returncode == 0, r.stderr
    assert "splash-v1.7.8/bin/splash serve" in r.stdout and "--lora" not in r.stdout


@pytest.mark.parametrize("arm,env,code", [
    ("k2k", {"ARM_SPLASH_TAG": "1.8.1"}, 64),          # the Flash-Next stays on 1.7.8
    ("q6h", {"ARM_SPLASH_TAG": "1.9.0"}, 64),          # unknown tag
    ("q6h", {"ARM_LORA": "/nonexistent"}, 64),         # --lora needs 1.8.1
    ("q6h", {"ARM_SPLASH_TAG": "1.8.1", "ARM_LORA": "/nonexistent"}, 66),  # no adapter there
])
def test_arm_stage_m_refusals(arm, env, code):
    assert run_script("run-arm.sh", arm, "65536", "--print", extra_env=env).returncode == code


def test_tbench_smoke_print_q6h():
    r = run_script("run-tbench.sh", "q6h", "--smoke", "--print")
    assert r.returncode == 0, r.stderr
    out = r.stdout
    for part in ("--dataset terminal-bench/terminal-bench-2-1", "--agent terminus-2", "--env docker", "-n 1",
                 "--agent-timeout-multiplier 1.0", "--environment-build-timeout-multiplier 3.0",
                 "--ak reasoning_effort=high", "--ak temperature=1.0", "--job-name tb21-q6h-smoke",
                 "-i terminal-bench/vulnerable-secret", "-i terminal-bench/log-summary-date-ranges"):
        assert part in out, part
    assert out.count(" -i ") == 5


def test_tbench_full_lqh_uses_its_temperature_and_no_task_filter():
    r = run_script("run-tbench.sh", "lqh", "--print")
    assert r.returncode == 0, r.stderr
    assert "--ak temperature=0.6" in r.stdout and "--job-name tb21-lqh" in r.stdout and " -i " not in r.stdout


@pytest.mark.parametrize("args", [("k2k",), ("",), ("q6h", "--bogus")])
def test_tbench_bad_usage(args):
    assert run_script("run-tbench.sh", *args).returncode == 64


def test_queue_m_gates_full_runs_on_the_smoke():
    text = (SCRIPTS / "queue-m.txt").read_text()
    lines = [x for x in text.splitlines() if x.strip() and not x.startswith("#")]
    ids = [x.split()[1] for x in lines]
    assert ids[:2] == ["download", "lora-smoke"]
    assert ids[2:8] == ["lora-off-r1", "lora-on-r1", "lora-on-r2", "lora-off-r2", "lora-off-r3", "lora-on-r3"]
    assert ids[8:] == ["tb-smoke-q6h", "tb-smoke-lqh", "tb-q6h", "tb-lqh", "docker-quit"]
    for x in lines[2:8]:
        assert "logs/done/m-lora-smoke" in x and "ARM_SPLASH_TAG=1.8.1" in x
        assert ("ARM_LORA=" in x) == (" lora-on-" in x)
    for arm, x in (("q6h", lines[10]), ("lqh", lines[11])):
        assert f"results/tbench/tb21-{arm}-smoke.json" in x and "k2k" not in x
