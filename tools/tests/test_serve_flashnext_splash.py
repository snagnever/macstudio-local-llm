import os
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LAUNCHER = REPO / "tools" / "scripts" / "serve-flashnext-splash.sh"
SWIFT = "rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS"
UKISAI = "ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS"
SWIFT_REV = "0142554c963a8653912c0c8283f05f13f63653f3"
# Effort and sampling equal the defaults of Splash for this model, so the command is the measured one.
DEFAULTS = ("--default-reasoning-effort xhigh --sampling-default temperature=1.0 --sampling-default top_p=0.95 "
            "--sampling-default top_k=20 --sampling-default min_p=0 --sampling-default presence_penalty=0 "
            "--sampling-default frequency_penalty=0 --sampling-default repetition_penalty=1.0 "
            "--served-model-name flashnext-concise")


def _print(*args, extra=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("FLASHNEXT_")}
    env.update(extra or {})
    return subprocess.run(["bash", str(LAUNCHER), *args, "--print"], capture_output=True, text=True,
                          env=env, check=True).stdout


def test_default_is_t8k_at_256k():
    # bench/flashnext-ngram-q8-2026-12: t8k = Swift 1.5 GGUF IQ4_XS with a Q8_0 n-gram table, KV int8.
    out = _print()
    assert f"serve --model {SWIFT} --host 0.0.0.0 --allowed-host mac-studio --port 8585 --max-context 262144 --revision {SWIFT_REV} " in out
    # The id of the previous pack stays valid for clients configured before 2026-12-17.
    assert out.rstrip().endswith("--idle-release off --language-only --no-webui --offline --verify-rows auto "
                                 f"{DEFAULTS} --served-model-name {UKISAI}")
    assert "--kv-format" not in out


def test_launcher_defaults_to_182():
    # bench/flashnext-ngram-q8-2026-12 measured t8k; bench/splash192-quick-2026-12 moved it to 1.9.2.
    # PLE stays auto (the default since 1.6.1), so the launcher passes no --ple-memory flag.
    for profile in ("256k", "512k", "1m"):
        out = _print(profile)
        assert "splash-v1.9.2/bin/splash serve " in out
        assert "--ple-memory" not in out


def test_rollback_is_178_with_the_ukisai_pack():
    # The exact command of the driver from 2026-12-09 to 2026-12-17.
    out = _print(extra={"FLASHNEXT_SPLASH_BIN": "/opt/splash-v1.7.8/bin/splash", "FLASHNEXT_SPLASH_MODEL": UKISAI})
    assert out.strip() == (f"/opt/splash-v1.7.8/bin/splash serve --model {UKISAI} --host 0.0.0.0 --allowed-host mac-studio --port 8585 "
                           f"--max-context 262144 --revision {SWIFT_REV} --idle-release off --language-only "
                           f"--no-webui --offline --verify-rows auto {DEFAULTS}")


def test_512k_and_1m_profiles_use_the_measured_contexts():
    # Etapa 2 (6.7 s, folga 10.1 GB) and Etapa 3 (9.3 s, folga 16.9 GB), quality in Etapa 4.
    assert "--max-context 524288 " in _print("512k")
    assert "--max-context 1000000 " in _print("1m")


def test_every_profile_keeps_idle_release_off():
    for profile in ("256k", "512k", "1m"):
        assert "--idle-release off" in _print(profile)


def test_unknown_profile_is_refused():
    run = subprocess.run(["bash", str(LAUNCHER), "2m", "--print"], capture_output=True, text=True)
    assert run.returncode == 64


def test_port_override():
    assert "--port 9000 " in _print(extra={"FLASHNEXT_SPLASH_PORT": "9000"})
