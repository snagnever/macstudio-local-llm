"""Stage P: Longtail-SWE on q6h and k2k with Splash 1.8.2 (run-arm.sh ARM_SPLASH_TAG=1.8.2, run-longtail.sh),
the sample order (longtail_sample.py), the triage quota moves (longtail_triage.py), McNemar (longtail_report.py)
and queue-p.txt."""
import json
import sys

import pytest
from qf_helpers import SCRIPTS, run_script

sys.path.insert(0, str(SCRIPTS))
import longtail_report  # noqa: E402
import longtail_sample  # noqa: E402

TOML = """[metadata]
split = "{split}"
instance_id = "{iid}"
language = "{lang}"
"""


@pytest.mark.parametrize("arm,model,effort", [("q6h", "unsloth/Qwen4-35B-A3B-GGUF:UD-Q6_K_XL", "high"),
                                              ("k2k", "ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS", "xhigh")])
def test_arm_on_splash_182(arm, model, effort):
    r = run_script("run-arm.sh", arm, "262144", "--tag", "x", "--print", extra_env={"ARM_SPLASH_TAG": "1.8.2"})
    assert r.returncode == 0, r.stderr
    assert "splash-v1.8.2/bin/splash serve --model " + model in r.stdout
    assert f"v1.8.2-verify-auto-e{effort}" in r.stdout and "-s182" in r.stdout
    assert "--lora" not in r.stdout and "nvfp4" not in r.stdout


def test_splash_182_is_for_k2k_and_q6h_only():
    assert run_script("run-arm.sh", "q8h", "262144", "--print", extra_env={"ARM_SPLASH_TAG": "1.8.2"}).returncode == 64


def test_longtail_command(tmp_path):
    ids = tmp_path / "ids.txt"
    ids.write_text("# comment\nserverpod__skills-30\nwidgrensit__asobi-259\n")
    r = run_script("run-longtail.sh", "q6h", "lt-x", str(ids), "--print")
    assert r.returncode == 0, r.stderr
    out = r.stdout
    assert "longtail-swe/longtail-swe@sha256:ae541b836c71a9140dc904ffa5fb0404698c5d39b703d3f77f62e37b1ec72a41" in out
    assert "--agent terminus-2" in out and " -n 1 " in out and "--no-delete" in out
    assert "--agent-timeout-multiplier 1.0" in out and "reasoning_effort=high" in out
    assert "-i longtail-swe/serverpod__skills-30 -i longtail-swe/widgrensit__asobi-259" in out
    assert "comment" not in out


def test_longtail_usage():
    assert run_script("run-longtail.sh", "q8h", "lt-x", "/nonexistent").returncode == 64


def test_sample_order_is_md5_per_language(tmp_path):
    rows = [("a__x-1", "Scala", "hard"), ("b__y-2", "Scala", "hard"), ("c__z-3", "Elixir", "hard"),
            ("d__w-4", "Scala", "easy")]
    for iid, lang, split in rows:
        (tmp_path / iid).mkdir()
        (tmp_path / iid / "task.toml").write_text(TOML.format(iid=iid, lang=lang, split=split))
    res = longtail_sample.build(tmp_path)
    assert res["order"] == {"Scala": sorted(["a__x-1", "b__y-2"], key=longtail_sample.order_key)}
    assert sum(res["quotas"].values()) == 60


def test_mcnemar_exact():
    assert longtail_report.mcnemar_exact(0, 0) == 1.0
    assert longtail_report.mcnemar_exact(3, 3) == 1.0
    assert longtail_report.mcnemar_exact(0, 6) == pytest.approx(0.03125)


def test_queue_p_parses(tmp_path):
    # An empty LOGS_DIR, so the live done markers of a running stage do not hide lines.
    r = run_script("queue.sh", "--dry-run", str(SCRIPTS / "queue-p.txt"), extra_env={"LOGS_DIR": str(tmp_path)})
    assert r.returncode == 0, r.stderr
    ids = [l.split()[2] for l in r.stdout.splitlines() if l.startswith("pending p ")]
    assert ids[:3] == ["smoke-q6", "smoke-k2", "smoke-gate"] and ids[-1] == "docker-restore"
    assert ids.index("q6-b") < ids.index("k2-a")
