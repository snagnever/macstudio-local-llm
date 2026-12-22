import os
import subprocess
from pathlib import Path

import pytest

CAMP = Path(__file__).resolve().parents[1]
RC = CAMP.parent / "qwen38-flashnext-daily-driver-2026-09" / "scripts" / "run-candidate.sh"
PACK_T8 = "rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS"
PACK_Z8 = "rig-local/Swift-1.5-Flash-Next-Heretic-V2-IQ4_XS-plus-bf16idx-ngramQ8:IQ4_XS"


def clean_env(extra):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("QWEN38_", "FLASHNEXT_", "SPLASH_", "QF_", "LORA_", "HERETIC_", "RIG_LOCK"))}
    env.update({k: str(v) for k, v in extra.items()})
    return env


@pytest.fixture
def loras(tmp_path):
    """Two adapter folders with placeholder files, so that the tests need nothing from logs/."""
    out = {}
    for var, name in (("LORA_DIR", "lucid"), ("HERETIC_LORA_DIR", "heretic")):
        d = tmp_path / name
        d.mkdir()
        for f in ("adapter_config.json", "adapter_model.safetensors"):
            (d / f).write_text("x")
        out[var] = d
    return out


def run_arm(arm, env):
    return subprocess.run(["bash", str(CAMP / "scripts" / "run-arm.sh"), arm, "262144", "--tag", "x", "--print"],
                          capture_output=True, text=True, env=clean_env(env))


def printed(arm, env):
    r = run_arm(arm, env)
    assert r.returncode == 0, r.stderr
    return r.stdout


def server(out):
    return next(x for x in out.splitlines() if "/bin/splash serve" in x)


def model_select(out):
    return next(x.split(": ", 1)[1] for x in out.splitlines() if x.startswith("model_select:"))


@pytest.mark.parametrize("arm, var", [("l8k", "LORA_DIR"), ("h8k", "HERETIC_LORA_DIR")])
def test_lora_arm_is_t8k_plus_lora(loras, arm, var):
    base, cand = printed("t8k", loras), printed(arm, loras)
    assert model_select(cand) == model_select(base) == PACK_T8
    assert server(cand) == f"{server(base)} --lora {loras[var]}"
    assert "splash-v1.8.2/bin/splash" in server(cand)


def test_t8k_never_gets_lora(loras):
    assert "--lora" not in printed("t8k", dict(loras, FLASHNEXT_SPLASH_XARGS="--lora /tmp/x"))


def test_z8k_never_gets_lora(loras):
    out = printed("z8k", dict(loras, FLASHNEXT_SPLASH_XARGS="--lora /tmp/x"))
    assert "--lora" not in out and model_select(out) == PACK_Z8


@pytest.mark.parametrize("arm, var", [("l8k", "LORA_DIR"), ("h8k", "HERETIC_LORA_DIR")])
@pytest.mark.parametrize("missing", ["adapter_config.json", "adapter_model.safetensors"])
def test_lora_arm_refuses_to_run_without_lora(loras, arm, var, missing):
    (loras[var] / missing).unlink()
    r = run_arm(arm, loras)
    assert r.returncode == 66 and missing in r.stderr


@pytest.mark.parametrize("arm", ["h8k", "l8k"])
def test_h8k_and_l8k_never_share_a_folder(loras, arm):
    r = run_arm(arm, dict(loras, LORA_DIR=loras["HERETIC_LORA_DIR"]))
    assert r.returncode == 64 and "same folder" in r.stderr


def test_revisions_name_the_adapter(loras):
    want = {"t8k": "auto-exhigh ", "z8k": "auto-exhigh ", "l8k": "auto-exhigh-lucid16 ", "h8k": "auto-exhigh-hereticv2 "}
    for arm, rev in want.items():
        assert f"--runtime-revision v1.8.2-verify-{rev}" in printed(arm, loras)


@pytest.mark.parametrize("arm, env, word", [
    ("l8k", {"QF_SPLASH_TAG": "1.8.2"}, "--lora"), ("h8k", {"QF_SPLASH_TAG": "1.8.2"}, "--lora"),
    ("l8k", {"FLASHNEXT_SPLASH_XARGS": "--lora /x"}, "1.8.2"), ("h8k", {"FLASHNEXT_SPLASH_XARGS": "--lora /x"}, "1.8.2"),
    ("z8k", {"QF_SPLASH_TAG": "1.8.2", "FLASHNEXT_SPLASH_XARGS": "--lora /x"}, "never takes --lora")])
def test_run_candidate_refuses_a_wrong_lora_setup(arm, env, word):
    r = subprocess.run(["bash", str(RC), arm, "32768", "--print"], capture_output=True, text=True, env=clean_env(env))
    assert r.returncode == 64 and word in r.stderr


# --- queues ---

def chain(loras, *args):
    return subprocess.run(["bash", str(CAMP / "scripts" / "chain-lora.sh"), *args], capture_output=True, text=True,
                          env=clean_env(loras))


def dry_run(loras, mode, cand):
    r = chain(loras, mode, cand, "--dry-run")
    assert r.returncode == 0, r.stderr
    return dict(part.split("\n", 1) for part in r.stdout.split("### ")[1:])


@pytest.mark.parametrize("cand", ["h8k", "l8k", "z8k"])
def test_queues(loras, cand):
    x, lora = cand[0], cand != "z8k"
    boots = dry_run(loras, "speed", cand)
    assert list(boots) == [f"{t}@262144" for t in (f"b{x}1", f"{x}2", f"{x}3", f"b{x}4", f"b{x}5", f"{x}6")]
    for tag, out in boots.items():
        assert ("--lora" in out) == (lora and not tag.startswith("b"))
        assert ("--scenarios cold,identical,append,tool_turn" in out) == (tag[:-7] not in (f"b{x}1", f"{x}2"))
    smoke = dry_run(loras, "smoke", cand)
    assert list(smoke) == ["smoke@32768"] and ("--lora" in smoke["smoke@32768"]) == lora
    refusal = dry_run(loras, "refusal", cand)
    assert list(refusal) == ["refusal-t8k", f"refusal-{cand}"]
    assert "--lora" not in refusal["refusal-t8k"] and ("--lora" in refusal[f"refusal-{cand}"]) == lora
    for out in refusal.values():
        assert "--max-tokens 8192" in out and "--seed 20261113" in out and "--n 100" in out and "for s in advbench jbb" in out
    quality = dry_run(loras, "quality", cand)
    assert list(quality) == [f"{cand}-{p}" for p in ("tools", "longctx", "battery")]
    assert all(("--lora" in out) == lora and "--max-context 262144" in out for out in quality.values())


def test_repeat_runs_the_control_and_the_candidate(loras):
    repeat = dry_run(loras, "repeat", "h8k")
    assert list(repeat) == ["t8k-repeat", "h8k-repeat"]
    assert "--lora" not in repeat["t8k-repeat"] and "--lora" in repeat["h8k-repeat"]
    assert "q-battery-t8k-r2" in repeat["t8k-repeat"] and "q-battery-h8k-r2" in repeat["h8k-repeat"]


def test_a_repeated_suite_keeps_the_first_answers(loras):
    r = subprocess.run(["bash", str(CAMP / "scripts" / "quality.sh"), "l8k", "battery", "--suites", "gpqa", "--print"],
                       capture_output=True, text=True, env=clean_env(loras))
    assert r.returncode == 0, r.stderr
    assert "q-battery-l8k-r2.jsonl" in r.stdout


def test_queue_refuses_a_closed_lock(loras, tmp_path):
    log = tmp_path / "start.log"
    log.write_text("CAMPAIGN: done\nCAMPAIGN: stopped\n")
    r = chain(dict(loras, RIG_LOCK_LOG=log), "smoke", "h8k")
    assert r.returncode == 75 and "rig lock closed" in r.stderr


@pytest.mark.parametrize("args", [("smoke",), ("smoke", "t8k"), ("nope", "h8k"), ("smoke", "h8k", "--wrong")])
def test_queue_refuses_wrong_arguments(loras, args):
    assert chain(loras, *args).returncode == 64
