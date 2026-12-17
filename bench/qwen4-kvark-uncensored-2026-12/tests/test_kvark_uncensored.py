"""Tests of the qwen4-kvark-uncensored-2026-12 campaign: arm commands, refusal probe, decision rules and queues."""
import importlib.util
import json
import os
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
SCRIPTS = HERE / "scripts"
RC = HERE.parent / "qwen38-flashnext-daily-driver-2026-09" / "scripts" / "run-candidate.sh"
DRAFT = "--draft-model RadixArk/Qwen4-35B-A3B-Dflash2 --draft-revision cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7"
CANDIDATES = ["hvh", "hch", "qkh"]


def bash(path, *args, **extra):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("QWEN38_", "FLASHNEXT_", "SPLASH_", "QF_", "CLAUDE", "LORA_"))}
    return subprocess.run(["bash", str(path), *args], capture_output=True, text=True, env=dict(env, **extra))


def sh(name, *args, **extra):
    return bash(SCRIPTS / name, *args, **extra)


@pytest.fixture
def lora(tmp_path):
    d = tmp_path / "adapter"
    d.mkdir()
    for f in ("adapter_config.json", "adapter_model.safetensors"):
        (d / f).write_text("x")
    return d


# Task 1: arms

@pytest.mark.parametrize("arm,model,rev", [
    ("hvh", "OS-Software/Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF:UD-Q8_K_XL", "a31d2884"),
    ("hch", "HauhauCS/Qwen4-35B-A3B-Uncensored-HauhauCS-Balanced:Q8_K_P", "07504065"),
    ("qkh", "unsloth/Qwen4-35B-A3B-GGUF:UD-Q8_K_XL", "3260a77d"),
])
def test_candidate_command(arm, model, rev, lora):
    r = sh("run-arm.sh", arm, "32768", "--print", LORA_DIR=str(lora))
    assert r.returncode == 0, r.stderr
    for want in ("splash-v1.8.2/bin/splash", model, rev, DRAFT, f"--lora {lora}", "--reasoning-effort high ",
                 "--sampling-default temperature=1.0", "--sampling-default top_p=0.95", "--sampling-default top_k=20"):
        assert want in r.stdout, want
    assert r.stdout.count("--lora ") == 1


def test_control_never_gets_the_lora(lora):
    r = sh("run-arm.sh", "sph", "32768", "--print", LORA_DIR=str(lora), FLASHNEXT_SPLASH_XARGS=f"--lora {lora}")
    assert r.returncode == 0, r.stderr
    assert "Egzakta/Kvark-Sparkle-2.1-35B-A3B-GGUF:Q8_0" in r.stdout and "--lora" not in r.stdout


@pytest.mark.parametrize("arm", CANDIDATES)
@pytest.mark.parametrize("missing", ["adapter_config.json", "adapter_model.safetensors"])
def test_candidates_need_the_lora(arm, missing, lora):
    (lora / missing).unlink()
    r = sh("run-arm.sh", arm, "32768", "--print", LORA_DIR=str(lora))
    assert r.returncode == 66 and missing in r.stderr


@pytest.mark.parametrize("arm", ["hvk", "hck"])
def test_run_candidate_refuses_without_the_flag(arm):
    r = bash(RC, arm, "32768", "--print", QF_SPLASH_TAG="1.8.2")
    assert r.returncode == 64 and "--lora" in r.stderr


def test_unknown_arm_exits_64():
    assert sh("run-arm.sh", "nope", "32768", "--print").returncode == 64


@pytest.mark.parametrize("script", ["battery.sh", "toolcall.sh"])
@pytest.mark.parametrize("arm", CANDIDATES)
def test_probe_commands_print(script, arm, lora):
    r = sh(script, arm, "--print", LORA_DIR=str(lora))
    assert r.returncode == 0, r.stderr
    assert "splash-v1.8.2/bin/splash" in r.stdout and "262144" in r.stdout and f"--lora {lora}" in r.stdout
    assert str(HERE) in r.stdout
