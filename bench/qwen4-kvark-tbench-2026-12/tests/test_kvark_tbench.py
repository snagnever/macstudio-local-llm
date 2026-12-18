"""Tests of the qwen4-kvark-tbench-2026-12 campaign: the harbor command of each arm, the queue and the comparison."""
import importlib.util
import os
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
SCRIPTS = HERE / "scripts"
KVARK_ARM = HERE.parent / "qwen4-kvark-uncensored-2026-12" / "scripts" / "run-arm.sh"
ARMS = ["hvh", "sph", "q8h"]


def bash(path, *args, **extra):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("QWEN38_", "FLASHNEXT_", "SPLASH_", "QF_", "CLAUDE", "LORA_", "TB_", "ARM_"))}
    return subprocess.run(["bash", str(path), *args], capture_output=True, text=True, env=dict(env, **extra))


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("arm", ARMS)
def test_smoke_command_is_the_december_protocol(arm):
    r = bash(SCRIPTS / "run-tbench.sh", arm, "--smoke", "--print")
    assert r.returncode == 0, r.stderr
    for part in ("--dataset terminal-bench/terminal-bench-2-1", "--agent terminus-2", "--env docker", "-n 1",
                 "--agent-timeout-multiplier 1.0", "--environment-build-timeout-multiplier 3.0",
                 "--ak reasoning_effort=high", "--ak temperature=1.0", "--ak interleaved_thinking=true",
                 '"top_p":0.95', '"top_k":20', '"presence_penalty":0', f"--job-name tb21-{arm}-smoke",
                 "-i terminal-bench/vulnerable-secret", "-i terminal-bench/log-summary-date-ranges"):
        assert part in r.stdout, part
    assert r.stdout.count(" -i ") == 5


def test_full_command_has_no_task_filter():
    r = bash(SCRIPTS / "run-tbench.sh", "sph", "--print")
    assert r.returncode == 0, r.stderr
    assert "--job-name tb21-sph " in r.stdout + " " and " -i " not in r.stdout


@pytest.mark.parametrize("args", [("qkh",), ("",), ("hvh", "--bogus")])
def test_bad_usage(args):
    assert bash(SCRIPTS / "run-tbench.sh", *args).returncode == 64


def test_base_arm_has_no_adapter_and_writes_to_this_campaign(tmp_path):
    r = bash(KVARK_ARM, "q8h", "262144", "--tag", "x", "--print", ARM_OUT_DIR=str(tmp_path))
    assert r.returncode == 0, r.stderr
    assert "unsloth/Qwen4-35B-A3B-GGUF:UD-Q8_K_XL" in r.stdout and "--lora" not in r.stdout
    assert "--reasoning-effort high" in r.stdout and str(tmp_path / "results") in r.stdout


def test_candidate_arm_keeps_the_adapter_in_another_out_dir(tmp_path):
    d = tmp_path / "adapter"
    d.mkdir()
    for f in ("adapter_config.json", "adapter_model.safetensors"):
        (d / f).write_text("x")
    r = bash(KVARK_ARM, "hvh", "262144", "--tag", "x", "--print", ARM_OUT_DIR=str(tmp_path), LORA_DIR=str(d))
    assert r.returncode == 0, r.stderr
    assert f"--lora {d}" in r.stdout and "Heretic-v3-GGUF:UD-Q8_K_XL" in r.stdout
    assert str(tmp_path / "results") in r.stdout


def test_queue_runs_each_full_arm_only_after_its_smoke():
    lines = [x for x in (SCRIPTS / "queue.txt").read_text().splitlines() if x.strip() and not x.startswith("#")]
    assert [x.split()[1] for x in lines] == ["smoke-hvh", "smoke-sph", "smoke-q8h", "tb-hvh", "tb-sph", "tb-q8h", "compare"]
    for arm, x in zip(ARMS, lines[3:6]):
        assert f"scripts/smoke_ok.py {arm}" in x and f"run-tbench.sh {arm}" in x and "--smoke" not in x
    assert 'quit app "Docker"' not in "\n".join(lines)  # Docker on the rig also serves the user's own containers


def test_smoke_gate(tmp_path):
    (tmp_path / "results" / "tbench").mkdir(parents=True)
    f = tmp_path / "results" / "tbench" / "tb21-hvh-smoke.json"
    run = lambda: subprocess.run(["python3", str(SCRIPTS / "smoke_ok.py"), "hvh"], cwd=tmp_path).returncode
    assert run() == 66  # no file
    f.write_text('{"n": 5, "passed": 2, "errors": {"AgentTimeoutError": 3}}')
    assert run() == 0
    f.write_text('{"n": 5, "passed": 0, "errors": {}}')
    assert run() == 1
    f.write_text('{"n": 5, "passed": 5, "errors": {"RuntimeError": 1}}')
    assert run() == 1
    f.write_text('{"n": 4, "passed": 4, "errors": {}}')
    assert run() == 1


def test_mcnemar_exact():
    c = load("compare")
    assert c.mcnemar(0, 0) == 1.0
    assert c.mcnemar(9, 10) == 1.0                      # the December pair of q6h and the Flash-Next
    assert round(c.mcnemar(16, 6), 3) == 0.052
    assert round(c.mcnemar(10, 0), 4) == 0.002


def csv_of(path, passed, total=6):
    rows = ["task,reward,timeout,error,total_min,env_min,agent_min,verifier_min,input_tokens,cache_tokens,output_tokens,episodes,requests,median_request_s"]
    for i in range(total):
        rows.append(f"t{i},{1.0 if i in passed else 0.0},0,,10.0,1.0,8.0,1.0,1000,0,{100 * (i + 1)},3,3,2.0")
    path.write_text("\n".join(rows) + "\n")


def test_compare_pairs_the_arms_task_by_task(tmp_path):
    c = load("compare")
    d = tmp_path / "tbench"
    d.mkdir()
    csv_of(d / "tbench21-hvh-tasks.csv", {0, 1})
    csv_of(d / "tbench21-sph-tasks.csv", {0, 1, 2, 3})
    text = c.render(d, expected=6)
    assert "| `hvh` | 2/6 |" in text and "| `sph` | 4/6 |" in text
    assert "| `sph` contra `hvh` | 2 | 0 |" in text
    assert "`q8h`" in text and "sem resultado" in text  # the missing arm is named, not hidden


def test_compare_flags_an_incomplete_arm(tmp_path):
    c = load("compare")
    d = tmp_path / "tbench"
    d.mkdir()
    csv_of(d / "tbench21-hvh-tasks.csv", {0}, total=4)
    assert "incompleto (4 de 6)" in c.render(d, expected=6)
