import pytest
from qf_helpers import FIXTURES, rig_server, run_arm, run_rc, run_script, show_arm

K2 = ("ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS", "0142554c963a8653912c0c8283f05f13f63653f3")
Q4 = ("unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_M", "85a51187d937d87d799be9a10fa30732ee31432c")
Q8 = ("unsloth/Qwen4-35B-A3B-GGUF:UD-Q8_K_XL", "3260a77d6f04ad2a5b227b1915b6a1d148140fad")
Q6 = ("unsloth/Qwen4-35B-A3B-GGUF:UD-Q6_K_XL", "3260a77d6f04ad2a5b227b1915b6a1d148140fad")
SP = ("Egzakta/Kvark-Sparkle-2.1-35B-A3B-GGUF:Q8_0", "306a27333500b073e61e6a057afaf05f07017118")
LQ = ("headroomlabs/LeanQwen-35B-A3B-GGUF:LeanQwen-35B-A3B-Q8_0", "ac887ef4e3ca7b025d3c6b527aa85628023d6ad1")
K_ARMS = [("k2k", K2), ("q4k", Q4), ("q8k", Q8), ("q6k", Q6), ("spk", SP), ("lqk", LQ)]
DRAFT = "--draft-model RadixArk/Qwen4-35B-A3B-Dflash2 --draft-revision cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7"
TAG_178 = {"FLASHNEXT_SPLASH_TAG": "1.7.8"}
# campaign arm -> (RC arm, server effort)
CAMPAIGN = {"k2k": ("k2k", "xhigh"), "q8h": ("q8k", "high"), "q8x": ("q8k", "xhigh"), "q6h": ("q6k", "high"),
            "sph": ("spk", "high"), "lqh": ("lqk", "high"), "q4h": ("q4k", "high")}


def rc_print(arm, ctx="32768", extra_env=None):
    r = run_rc(arm, ctx, extra_env)
    assert r.returncode == 0, r.stderr
    return r.stdout


@pytest.mark.parametrize("arm,pack", K_ARMS)
def test_k_arms_run_on_178(arm, pack):
    out = rc_print(arm)
    assert "splash-v1.7.8/bin/splash" in out and f"--model {pack[0]} " in out
    assert f"--revision {pack[1]}" in out and "--verify-rows auto" in out
    assert "--runtime-revision v1.7.8-verify-auto" in out


@pytest.mark.parametrize("arm", ["q8k", "q6k", "spk", "lqk"])
def test_qwen4_packs_pin_draft(arm):
    assert f"--verify-rows auto {DRAFT}" in rc_print(arm)


def test_k2k_gets_no_draft_flag():
    assert "--draft-model" not in rc_print("k2k")


def test_effort_high_accepted():
    r = run_rc("k2k", extra_env={"FLASHNEXT_EFFORT": "high"})
    assert r.returncode == 0 and "effort: high" in r.stdout
    assert run_rc("k2k", extra_env={"FLASHNEXT_EFFORT": "max"}).returncode == 64


def test_rig_server_178_packs():
    for pack in ("q8", "q6", "sp", "lq"):
        r = rig_server("start", pack, "--print", extra_env={"RIG_SPLASH_TAG": "1.7.8"})
        assert r.returncode == 0, r.stderr
        assert "FLASHNEXT_SPLASH_TAG=1.7.8" in r.stdout and f"FLASHNEXT_SPLASH_PACK={pack} " in r.stdout
        assert "rc2 131072" in r.stdout
        # the new packs are refused on the older Splash releases
        assert rig_server("start", pack, "--print", extra_env={"RIG_SPLASH_TAG": "1.7.7"}).returncode == 64
        assert rig_server("start", pack, "--print").returncode == 64
    assert rig_server("start", "q4", "--print", extra_env={"RIG_SPLASH_TAG": "1.7.8"}).returncode == 0


def test_rig_server_passes_xargs():
    env = {"RIG_SPLASH_TAG": "1.7.8", "RIG_SPLASH_XARGS": "--reasoning-effort high", "RIG_SPLASH_REVX": "-ehigh"}
    out = rig_server("start", "q8", "--print", extra_env=env).stdout
    assert "FLASHNEXT_SPLASH_XARGS='--reasoning-effort high'" in out and "FLASHNEXT_SPLASH_REVX='-ehigh'" in out
    assert "XARGS" not in rig_server("start", "q8", "--print", extra_env={"RIG_SPLASH_TAG": "1.7.8"}).stdout


def test_rc_pack_guard_on_tags():
    for pack in ("q8", "q6", "sp", "lq"):
        assert run_rc("rc2", "131072", {"FLASHNEXT_SPLASH_PACK": pack, "FLASHNEXT_SPLASH_TAG": "1.7.7"}).returncode == 64
        assert run_rc("rc2", "131072", {"FLASHNEXT_SPLASH_PACK": pack, **TAG_178}).returncode == 0
    for pack in ("q4", "i2s"):
        assert run_rc("rc2", "131072", {"FLASHNEXT_SPLASH_PACK": pack, **TAG_178}).returncode == 0


# --- run-arm.sh ---

@pytest.mark.parametrize("arm", list(CAMPAIGN))
def test_arm_maps_to_rc(arm):
    rc_arm, effort = CAMPAIGN[arm]
    want = run_rc(rc_arm, extra_env={"FLASHNEXT_EFFORT": effort}).stdout
    out = show_arm(arm)
    assert f"effort: {effort}" in out
    for line in want.splitlines():
        if line.startswith("/") and "splash serve" in line:  # the Splash command, up to the added effort flag
            assert line in out


def test_arm_effort_flag():
    assert "--reasoning-effort high" in show_arm("q8h") and "--reasoning-effort xhigh" not in show_arm("q8h")
    assert "--reasoning-effort xhigh" in show_arm("q8x")
    assert "--reasoning-effort xhigh" in show_arm("k2k") and "--reasoning-effort high" in show_arm("lqh")
    assert "-exhigh" in show_arm("q8x") and "-ehigh" in show_arm("q8h")


def test_arm_runs_on_178():
    for arm in CAMPAIGN:
        assert "splash-v1.7.8/bin/splash" in show_arm(arm)


def test_arm_exports_claude_max_output(tmp_path):
    stub = tmp_path / "rc.sh"
    stub.write_text('echo "arg=$*"; for v in CLAUDE_CODE_MAX_OUTPUT_TOKENS CLAUDE_BIN ANTHROPIC_API_KEY CLAUDE_FOO '
                    'FLASHNEXT_SPLASH_PACK FLASHNEXT_SPLASH_TAG FLASHNEXT_SPLASH_XARGS FLASHNEXT_EFFORT '
                    'FLASHNEXT_SPLASH_REVX QWEN38_X FLASHNEXT_RESULTS_DIR; do eval "echo $v=\\${$v-UNSET}"; done\n')
    env = {"QF_RC": str(stub), "CLAUDE_CODE_MAX_OUTPUT_TOKENS": "1", "ANTHROPIC_API_KEY": "x", "CLAUDE_FOO": "1",
           "FLASHNEXT_SPLASH_PACK": "i2s", "QWEN38_X": "1", "FLASHNEXT_EFFORT": "low"}
    out = run_script("run-arm.sh", "q8h", "65536", "--print", extra_env=env).stdout
    assert "arg=q8k 65536 --print" in out
    assert "CLAUDE_CODE_MAX_OUTPUT_TOKENS=131072" in out and "CLAUDE_BIN=" in out and "claude-2.1.337/claude" in out
    assert "ANTHROPIC_API_KEY=UNSET" in out and "CLAUDE_FOO=UNSET" in out and "QWEN38_X=UNSET" in out
    assert "FLASHNEXT_SPLASH_PACK=UNSET" in out and "FLASHNEXT_SPLASH_TAG=1.7.8" in out
    assert "FLASHNEXT_SPLASH_XARGS=--reasoning-effort high --sampling-default temperature=1.0" in out and "FLASHNEXT_EFFORT=high" in out
    assert "FLASHNEXT_RESULTS_DIR=" in out and "qwen4-vs-flashnext-2026-12/results" in out


@pytest.mark.parametrize("pack,effort,eff_default", [("q8", "high", "high"), ("k2", "xhigh", "xhigh"),
                                                      ("q6", "xhigh", "high"), ("lq", None, "high"),
                                                      ("k2", None, "xhigh")])
def test_rc_arm_takes_pack_and_effort(pack, effort, eff_default):
    env = {"PACK": pack, **({"EFFORT": effort} if effort else {})}
    out = show_arm("rc2", "131072", extra_env=env)
    assert "splash-v1.7.8/bin/splash" in out
    assert f"--reasoning-effort {effort or eff_default}" in out
    want = {"k2": K2, "q8": Q8, "q6": Q6, "lq": LQ}[pack]
    assert f"--model {want[0]} " in out and f"--revision {want[1]}" in out


def test_rc_arm_rejects_a_bad_pack_or_effort():
    assert run_arm("rc2", "131072", {"PACK": "z2"}).returncode == 64
    assert run_arm("rc2", "131072", {"PACK": "q8", "EFFORT": "low"}).returncode == 64


def test_unknown_arm_exits_64():
    assert run_arm("nope").returncode == 64
    assert run_arm("q8m").returncode == 64
    assert run_arm("q4k").returncode == 64  # renamed q4h; q4k is only the RC arm behind it


def test_toolcall_probe_accepts_campaign_arms():
    # toolcall-probe.sh ends in `$TOOLCALL_CAMPAIGN_DIR/scripts/run-arm.sh <arm> 65536 --tag ... --exec ...`
    r = run_script("run-arm.sh", "q8h", "65536", "--tag", "toolcall", "--exec", "true", "--print")
    assert r.returncode == 0, r.stderr
    assert "exec: true" in r.stdout and "--max-context 65536" in r.stdout


# --- serve-vision.sh ---

def _serve(pack):
    r = run_script("serve-vision.sh", pack, "--print")
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_vision_drops_language_only():
    for pack in ("k2", "q8", "q6"):
        out = _serve(pack)
        assert "--language-only" not in out and "--verify-rows auto" in out and "--port 8585" in out
        assert "splash-v1.7.8/bin/splash" in out and "--no-webui" in out and "--offline" in out


def test_vision_flags_exist_in_the_help():
    help_text = (FIXTURES / "splash-178-help.txt").read_text()
    for flag in ("--model-dir", "--mmproj", "--model", "--reasoning-effort", "--verify-rows"):
        assert flag in help_text and flag in _serve("q8")


@pytest.mark.parametrize("pack,repo,rev,variant,mmproj,effort", [
    ("k2", "ukisai--Swift-1.5-Qwen3.8-Flash-Next-GGUF", K2[1], "IQ4_XS", "mmproj-Swift-1.5-Qwen3.8-Flash-Next-BF16.gguf", "xhigh"),
    ("q8", "unsloth--Qwen4-35B-A3B-GGUF", Q8[1], "UD-Q8_K_XL", "mmproj-F16.gguf", "high"),
    ("q6", "unsloth--Qwen4-35B-A3B-GGUF", Q6[1], "UD-Q6_K_XL", "mmproj-F16.gguf", "high")])
def test_vision_paths_and_effort(pack, repo, rev, variant, mmproj, effort):
    out = _serve(pack)
    snap = f".cache/huggingface/hub/models--{repo}/snapshots/{rev}"
    assert f"--model-dir " in out and f"{snap}/{variant} " in out and f"--mmproj " in out and f"{snap}/{mmproj} " in out
    assert f" --reasoning-effort {effort} --sampling-default temperature=1.0 " in out
    assert out.strip().endswith("--sampling-default repetition_penalty=1.0")


def test_vision_rejects_an_unknown_pack():
    assert run_script("serve-vision.sh", "sp", "--print").returncode == 64
