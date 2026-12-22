"""Tests of the nemochonk-omlx-2026-12 campaign: oMLX 0.8 state, arm commands, guard, decision rules and queues."""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[1]
SCRIPTS = HERE / "scripts"
HARNESS = REPO / "bench" / "qwen3.8-prefix-cache"
SCHEMA_08 = 4  # SETTINGS_VERSION of omlx/model_settings.py at v0.8.8 (results/etapa0-omlx-08-schema.md)
DROP = ("QWEN38_", "FLASHNEXT_", "SPLASH_", "QF_", "CLAUDE", "OMLX_", "GUARD_", "ANTHROPIC")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


OC = load("nemochonk_omlx_config", HARNESS / "scripts" / "omlx_config.py")
SSE = load("nemochonk_sse_client", HARNESS / "scripts" / "sse_client.py")
ARMS_FILE = HARNESS / "config" / "omlx-arms.json"
ARMS = json.loads(ARMS_FILE.read_text())


def clean_env(**extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith(DROP)}
    return dict(env, **extra)


def sh(name, *args, **extra):
    return subprocess.run(["bash", str(SCRIPTS / name), *args], capture_output=True, text=True, env=clean_env(**extra))


def sh_omlx(*args, **extra):
    env = clean_env(OMLX_MODEL_ROOT="/models", QWEN38_OMLX_RUN_ID="golden", **extra)
    return subprocess.run(["bash", str(HARNESS / "scripts" / "run-omlx.sh"), *args], capture_output=True, text=True, env=env)


def arm_settings(arm):
    return OC.load_arm(ARMS_FILE, arm)["model_settings"]


def sse_lines(*deltas):
    lines = [b"data: " + json.dumps({"choices": [{"delta": d, "finish_reason": None}]}).encode() for d in deltas]
    return lines + [b"data: [DONE]"]


def parse_stream(lines):
    fields = SSE.stream_delta_fields(SSE.iter_sse_json(lines))
    return SimpleNamespace(text=fields["content"], reasoning_text=fields["reasoning"])


# --- Task 1: oMLX 0.8.8 and the arms ---

def test_omlx_08_line_is_known():
    assert OC.model_settings_version_for("0.8.8") == SCHEMA_08
    assert OC.model_settings_version_for("0.7.2") == 1


@pytest.mark.parametrize("arm,mtp", [("NX", True), ("NH", True), ("NN", False)])
def test_arm_settings_force_mistral_sampling(arm, mtp):
    s = arm_settings(arm)
    assert s["mtp_enabled"] is mtp and s["skip_vision_encoder"] is True
    assert (s["temperature"], s["top_p"], s["min_p"], s["force_sampling"]) == (1.0, 1.0, 0.005, True)
    assert "top_k" not in s  # the global default (0) must apply, not the probes' top_k 20


def test_model_is_the_pinned_pack():
    m = ARMS["models"]["nemochonk-nano-oq4e"]
    assert m == {"repository": "mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp",
                 "revision": "764746fac552478b10594a3bd6989e3b6e26b608"}


def test_state_files_carry_schema_4_context_and_no_auth(tmp_path):
    root = tmp_path / "models"
    (root / "mlx-community-NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp-764746fac552478b10594a3bd6989e3b6e26b608").mkdir(parents=True)
    r = subprocess.run([sys.executable, str(HARNESS / "scripts" / "omlx_config.py"), "--config", str(ARMS_FILE),
                        "--arm", "NX", "--base-path", str(tmp_path / "base"), "--model-root", str(root),
                        "--skip-auth", "--max-context-window", "262144", "--omlx-version", "0.8.8"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    per_model = json.loads((tmp_path / "base" / "model_settings.json").read_text())
    assert per_model["version"] == SCHEMA_08
    (settings,) = per_model["models"].values()
    assert settings["max_context_window"] == 262144 and settings["force_sampling"] is True
    glob = json.loads((tmp_path / "base" / "settings.json").read_text())
    assert glob["auth"]["skip_api_key_verification"] is True


def test_print_shows_context_pin():
    r = sh("run-arm.sh", "ncx", "262144", "--print")
    assert r.returncode == 0, r.stderr
    for want in ("omlx-v0.8.8/bin/omlx", "--host 127.0.0.1", "--port 8000", "--headless", "--no-hf-cache",
                 "--max-concurrent-requests 1", "--memory-guard balanced",
                 "--paged-ssd-cache-max-size 100GB", "max_context_window=262144", "--base-path "):
        assert want in r.stdout, want
    assert "--memory-guard-gb" not in r.stdout and "--hot-cache-max-size" not in r.stdout


def test_new_arm_needs_a_context():
    r = sh_omlx("NX", "--print", QWEN38_OMLX_EXPECTED_VERSION="0.8.8")
    assert r.returncode == 64 and "QWEN38_CTX_SIZE" in r.stderr


def test_new_arm_ignores_a_memory_guard_from_the_environment():
    r = sh_omlx("NX", "--print", QWEN38_OMLX_EXPECTED_VERSION="0.8.8", QWEN38_CTX_SIZE="32768",
                QWEN38_OMLX_MEMORY_GUARD="aggressive")
    assert r.returncode == 0, r.stderr
    assert r.stdout.count("--memory-guard ") == 1 and "aggressive" not in r.stdout


@pytest.mark.parametrize("arm,effort", [("ncx", "xhigh"), ("ncn", "xhigh"), ("nch", "high")])
def test_effort_per_arm(arm, effort):
    r = sh("run-arm.sh", arm, "32768", "--print")
    assert r.returncode == 0, r.stderr
    assert f"FLASHNEXT_EFFORT={effort}" in r.stdout and f"effort: {effort}" in r.stdout
    assert "QWEN38_PROBE_TIMEOUT_S=3600" in r.stdout


@pytest.mark.parametrize("arm,launcher", [("ncx", "NX"), ("nch", "NH"), ("ncn", "NN")])
def test_arm_maps_to_its_launcher_arm(arm, launcher):
    out = sh("run-arm.sh", arm, "32768", "--print").stdout
    assert f"run-omlx.sh {launcher}\n" in out and f'"arm": "{launcher}"' in out


def test_unknown_arm_exits_64():
    assert sh("run-arm.sh", "zzz", "32768", "--print").returncode == 64


def test_old_arms_keep_their_command():
    golden = (HERE / "tests" / "fg-0.7.2.golden").read_text().replace("@ROOT@", str(REPO))
    assert sh_omlx("FG", "--print", QWEN38_OMLX_EXPECTED_VERSION="0.7.2").stdout == golden


def test_stream_reads_both_reasoning_fields():
    for key in ("reasoning_content", "reasoning"):
        r = parse_stream(sse_lines({key: "think"}, {"content": "ok"}))
        assert r.reasoning_text == "think" and r.text == "ok"


def test_reasoning_sent_in_both_fields_counts_once():
    r = parse_stream(sse_lines({"reasoning_content": "think", "reasoning": "think"}, {"content": "ok"}))
    assert r.reasoning_text == "think"


def test_first_token_time_sees_the_reasoning_field():
    assert SSE.delta_piece({"reasoning": "t"}) == "t" and SSE.delta_piece({"content": "c"}) == "c"
    assert SSE.delta_piece({}) == ""


def test_timeout_comes_from_env(monkeypatch):
    monkeypatch.setenv("QWEN38_PROBE_TIMEOUT_S", "3600")
    assert SSE.resolve_timeout(None) == 3600 and SSE.resolve_timeout(120) == 120
    monkeypatch.delenv("QWEN38_PROBE_TIMEOUT_S")
    assert SSE.resolve_timeout(None) == 900


@pytest.mark.parametrize("bad", ["", "abc", "0", "-5"])
def test_bad_timeout_falls_back_to_900(monkeypatch, bad):
    monkeypatch.setenv("QWEN38_PROBE_TIMEOUT_S", bad)
    assert SSE.resolve_timeout(None) == 900
