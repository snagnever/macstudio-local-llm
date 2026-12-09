"""Shared helpers of the stack-updates-2026-12 tests."""
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
SCRIPTS = HERE / "scripts"
FIXTURES = HERE / "tests" / "fixtures"
BENCH = HERE.parent
RIG_SERVER = BENCH / "harness-delivery-2026-11" / "scripts" / "rig-server.sh"


def clean_env(extra=None):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("QWEN38_", "FLASHNEXT_", "MLX_SERVE_", "OMLX_", "PARALLEL_", "SPLASH_", "RIG_",
                                "http_", "HTTP_"))}
    env.update(extra or {})
    return env


def run_arm(arm, ctx="32768", extra_env=None, args=()):
    return subprocess.run(["bash", str(SCRIPTS / "run-arm.sh"), arm, ctx, *args, "--print"], capture_output=True,
                          text=True, env=clean_env(extra_env))


def show_arm(arm, ctx="32768", extra_env=None, args=()):
    r = run_arm(arm, ctx, extra_env, args)
    assert r.returncode == 0, r.stderr
    return r.stdout


def rig_server(*args, extra_env=None):
    return subprocess.run(["bash", str(RIG_SERVER), *args], capture_output=True, text=True, env=clean_env(extra_env))


def print_sections(path=FIXTURES / "print-before.txt"):
    """The print-before.txt fixture as {header: text}; each section starts with a '### ' line.

    The fixture was recorded in the main clone of the rig; its repository path becomes this checkout's.
    """
    out, name = {}, None
    text = path.read_text().replace("/Users/vitor/LocalProjects/macstudio-local-llm/", f"{BENCH.parent}/")
    for line in text.splitlines(keepends=True):
        if line.startswith("### "):
            name = line[4:].strip()
            out[name] = ""
        else:
            out[name] += line
    return out


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod
