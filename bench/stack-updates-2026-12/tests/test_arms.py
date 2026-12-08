import pytest
from su_helpers import print_sections, rig_server, run_arm, show_arm

UKISAI = "ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS"
K2_REV = "0142554c963a8653912c0c8283f05f13f63653f3"
Q4 = ("unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_M", "85a51187d937d87d799be9a10fa30732ee31432c")
I2S = ("ukisai/Swift-Inkling-2-Mini-GGUF:Q4_K_M", "9200a6d7c23bbc6f9c4438788855b07ec7a645eb")
TAG_161 = {"FLASHNEXT_SPLASH_TAG": "1.6.1"}
TAG_177 = {"FLASHNEXT_SPLASH_TAG": "1.7.7"}


def test_k2j_runs_splash_177():
    out = show_arm("k2j")
    assert "splash-v1.7.7/bin/splash" in out and UKISAI in out
    assert f"--revision {K2_REV}" in out and "--verify-rows auto" in out
    assert "--runtime-revision v1.7.7-verify-auto" in out


@pytest.mark.parametrize("arm,pack", [("q4j", Q4), ("i2sj", I2S)])
def test_new_packs_run_on_177(arm, pack):
    out = show_arm(arm)
    assert "splash-v1.7.7/bin/splash" in out
    assert f"--model {pack[0]} " in out and f"--revision {pack[1]}" in out
    assert "--runtime-revision v1.7.7-verify-auto" in out


@pytest.mark.parametrize("name", ["k2h 32768", "k2c2LL 262144 tag 1.6.1", "rc2 131072 tag 1.6.1",
                                  "rig-server start k2"])
def test_old_arm_commands_stay_the_same(name):
    want = print_sections()[name]
    if name.startswith("rig-server"):
        r = rig_server("start", "k2", "--print")
        assert r.returncode == 0 and r.stdout == want
        return
    arm, ctx = name.split()[:2]
    env = TAG_161 if "tag 1.6.1" in name else None
    assert show_arm(arm, ctx, extra_env=env, args=("--tag", "f1")) == want


def test_tag_177_moves_k2c_and_rc():
    for arm, ctx in (("k2c2LL", "262144"), ("rc2", "131072")):
        out = show_arm(arm, ctx, extra_env=TAG_177)
        assert "splash-v1.7.7/bin/splash" in out and "splash-v1.6.1" not in out
    assert "--runtime-revision v1.7.7-verify-auto" in show_arm("k2c2LL", "262144", extra_env=TAG_177)


def test_rc_arm_serves_a_new_pack_on_177():
    out = show_arm("rc2", "131072", extra_env=dict(TAG_177, FLASHNEXT_SPLASH_PACK="q4"))
    assert f"--model {Q4[0]} " in out and f"--revision {Q4[1]}" in out and "splash-v1.7.7/bin/splash" in out


def test_new_pack_refused_on_161():
    for pack in ("q4", "i2s"):
        r = run_arm("rc2", "131072", extra_env=dict(TAG_161, FLASHNEXT_SPLASH_PACK=pack))
        assert r.returncode == 64, r.stdout
        assert rig_server("start", pack, "--print").returncode == 64


def test_rig_server_177_serves_new_packs():
    r = rig_server("start", "q4", "--print", extra_env={"RIG_SPLASH_TAG": "1.7.7"})
    assert r.returncode == 0
    assert "FLASHNEXT_SPLASH_TAG=1.7.7" in r.stdout and "FLASHNEXT_SPLASH_PACK=q4" in r.stdout
    assert "rc2 131072" in r.stdout


def test_rig_server_refuses_an_unknown_tag():
    assert rig_server("start", "k2", "--print", extra_env={"RIG_SPLASH_TAG": "1.7.0"}).returncode == 64


def test_bad_tag_is_refused():
    assert run_arm("k2c2a", "32768", extra_env={"FLASHNEXT_SPLASH_TAG": "1.7.0"}).returncode == 64


def test_xargs_reach_the_j_arms():
    env = {"FLASHNEXT_SPLASH_XARGS": "--cached-states exact", "FLASHNEXT_SPLASH_REVX": "-cx"}
    out = show_arm("k2j", extra_env=env)
    assert "--verify-rows auto --cached-states exact" in out and "--runtime-revision v1.7.7-verify-auto-cx" in out


Q4_DRAFT = "--draft-model RadixArk/Qwen4-35B-A3B-Dflash2 --draft-revision cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7"
I2S_DRAFT = "--draft-model incoai/Inkling-2-Mini-DFlash2 --draft-revision 4f9088ea66c21f2b99ed657d1941c306b03e84d2"


@pytest.mark.parametrize("arm,draft", [("q4j", Q4_DRAFT), ("i2sj", I2S_DRAFT)])
def test_new_packs_pin_their_draft(arm, draft):
    # With --offline, Splash 1.7.7 cannot resolve the draft it picks: the cache has the pinned commit, no refs/main.
    assert f"--verify-rows auto {draft}" in show_arm(arm)


@pytest.mark.parametrize("pack,draft", [("q4", Q4_DRAFT), ("i2s", I2S_DRAFT)])
def test_rc_arm_pins_the_draft_of_a_new_pack(pack, draft):
    out = show_arm("rc2", "131072", extra_env=dict(TAG_177, FLASHNEXT_SPLASH_PACK=pack))
    assert f"--verify-rows auto {draft}" in out


def test_k2_arms_get_no_draft_flag():
    assert "--draft-model" not in show_arm("k2j") + show_arm("rc2", "131072", extra_env=TAG_177)
