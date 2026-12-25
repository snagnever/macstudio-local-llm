"""Stage O: k2k and q6h served with the vision projector (run-arm.sh ARM_VISION, splash-vision.sh), the image-read
smoke gate (vision_smoke.py) and queue-o.txt."""
import sys

import pytest
from qf_helpers import SCRIPTS, run_script

sys.path.insert(0, str(SCRIPTS))
import vision_smoke  # noqa: E402

Q6_SERVE = ["serve", "--model", "unsloth/Qwen4-35B-A3B-GGUF:UD-Q6_K_XL", "--host", "0.0.0.0", "--port", "8585",
            "--revision", "3260a77d6f04ad2a5b227b1915b6a1d148140fad", "--idle-release", "off", "--language-only",
            "--no-webui", "--offline", "--verify-rows", "auto", "--draft-model", "RadixArk/Qwen4-35B-A3B-Dflash2",
            "--draft-revision", "cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7", "--reasoning-effort", "high"]


@pytest.mark.parametrize("arm,model", [("q6h", "unsloth/Qwen4-35B-A3B-GGUF:UD-Q6_K_XL"),
                                       ("k2k", "ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS")])
def test_arm_with_vision_runs_the_wrapper(arm, model):
    r = run_script("run-arm.sh", arm, "262144", "--tag", "x", "--print", extra_env={"ARM_VISION": "1"})
    assert r.returncode == 0, r.stderr
    assert "scripts/splash-vision.sh serve --model " + model in r.stdout
    assert "v1.7.8-vis-verify-auto" in r.stdout


def test_arm_without_vision_keeps_the_binary():
    r = run_script("run-arm.sh", "q6h", "262144", "--tag", "x", "--print")
    assert r.returncode == 0, r.stderr
    assert "splash-v1.7.8/bin/splash serve" in r.stdout and "splash-vision" not in r.stdout and "-vis-" not in r.stdout


@pytest.mark.parametrize("arm,env", [
    ("q8h", {"ARM_VISION": "1"}),                             # only k2k and q6h
    ("q6h", {"ARM_VISION": "2"}),                             # 0 or 1
    ("q6h", {"ARM_VISION": "1", "ARM_SPLASH_TAG": "1.8.1"}),  # vision runs on 1.7.8
])
def test_arm_vision_refusals(arm, env):
    assert run_script("run-arm.sh", arm, "262144", "--print", extra_env=env).returncode == 64


def test_wrapper_rewrites_the_serve_arguments(tmp_path):
    r = run_script("splash-vision.sh", *Q6_SERVE,
                   extra_env={"QF_SPLASH_REAL_BIN": "/bin/echo", "QF_SPLASH_VISION_PRINT": "1",
                              "HF_HUB_CACHE": str(tmp_path)})
    assert r.returncode == 0, r.stderr
    out = r.stdout.split()
    snap = f"{tmp_path}/models--unsloth--Qwen4-35B-A3B-GGUF/snapshots/3260a77d6f04ad2a5b227b1915b6a1d148140fad"
    assert out[:8] == ["/bin/echo", "serve", "--model", "unsloth/Qwen4-35B-A3B-GGUF:UD-Q6_K_XL",
                       "--model-dir", f"{snap}/UD-Q6_K_XL", "--mmproj", f"{snap}/mmproj-F16.gguf"]
    assert ("--draft-model " + f"{tmp_path}/models--RadixArk--Qwen4-35B-A3B-Dflash2/snapshots/"
            "cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7") in r.stdout
    for gone in ("--language-only", "--revision", "--draft-revision"):
        assert gone not in out
    for kept in ("--offline", "--no-webui", "--reasoning-effort", "8585"):
        assert kept in out


@pytest.mark.mac
def test_wrapper_passes_other_subcommands_through():
    r = run_script("splash-vision.sh", "--version", extra_env={"QF_SPLASH_REAL_BIN": "/bin/echo"})
    assert r.returncode == 0 and r.stdout.strip() == "--version"


@pytest.mark.parametrize("args,code", [
    (["serve", "--model", "unsloth/Qwen4-35B-A3B-GGUF:UD-Q6_K_XL"], 64),          # no --revision
    (["serve", "--model", "other/Repo-GGUF:Q4", "--revision", "abc"], 64),       # no projector known
    (["serve", "--model", "unsloth/Qwen4-35B-A3B-GGUF:UD-Q6_K_XL", "--revision", "abc"], 66),  # not in the cache
])
def test_wrapper_refusals(tmp_path, args, code):
    r = run_script("splash-vision.sh", *args,
                   extra_env={"QF_SPLASH_REAL_BIN": "/bin/echo", "HF_HUB_CACHE": str(tmp_path)})
    assert r.returncode == code


@pytest.mark.parametrize("log,record,fails", [
    ("→ Read /tmp/x/shape.png\nA red circle.", {"file_ok": True}, []),
    ("→ Read shape.png\nError: image input is not supported: this model is serving without vision",
     {"file_ok": True}, ["image refusal"]),
    ("wrote result.txt", {"file_ok": True}, ["no png read"]),
    ("→ Read shape.png", {"file_ok": False}, ["no file"]),
])
def test_vision_smoke_checks(log, record, fails):
    assert vision_smoke.check(log, record) == fails


def test_queue_o_gates_the_tasks_on_both_smokes():
    lines = [ln for ln in (SCRIPTS / "queue-o.txt").read_text().splitlines() if ln and not ln.startswith("#")]
    ids = [ln.split()[1] for ln in lines]
    assert ids == ["smoke-k2", "smoke-q6", "smoke-gate", "gear-city-k2", "gear-city-q6", "horse-k2", "horse-q6",
                   "rubik-k2", "rubik-q6"]
    gate = lines[2]
    assert "logs/done/o-smoke-k2" in gate and "logs/done/o-smoke-q6" in gate and "touch logs/STOP" in gate
    for ln in lines[3:]:
        assert "ARM_VISION=1" in ln and "--limit-s 2400" in ln and "-vis --arm" in ln
