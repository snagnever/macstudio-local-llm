"""Tests of the qwen4-less-thinking-2026-12 campaign: arm commands, queue, downloads and the summary rules."""
import importlib.util
import json
import os
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
SCRIPTS = HERE / "scripts"
spec = importlib.util.spec_from_file_location("less_thinking_summarize", SCRIPTS / "summarize.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
DRAFT = "--draft-model RadixArk/Qwen4-35B-A3B-Dflash2 --draft-revision cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7"


def sh(name, *args, **extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("QWEN38_", "FLASHNEXT_", "SPLASH_", "QF_", "CLAUDE"))}
    return subprocess.run(["bash", str(SCRIPTS / name), *args], capture_output=True, text=True, env=dict(env, **extra))


@pytest.mark.parametrize("arm,model,rev,effort", [
    ("q8h", "unsloth/Qwen4-35B-A3B-GGUF:UD-Q8_K_XL", "3260a77d", "high"),
    ("tch", "bottlecapai/ThinkingCap-Qwen4-35B-A3B-GGUF:Q8_0", "1bb8fafb", "high"),
    ("swh", "ukisai/Swift-Qwen4-35B-A3B-GGUF:Q8_K_XL", "660ec6cb", "high"),
    ("sph", "Egzakta/Kvark-Sparkle-2.1-35B-A3B-GGUF:Q8_0", "306a2733", "high"),
    ("swx", "ukisai/Swift-Qwen4-35B-A3B-GGUF:Q8_K_XL", "660ec6cb", "xhigh"),
])
def test_arm_command(arm, model, rev, effort):
    r = sh("run-arm.sh", arm, "32768", "--print")
    assert r.returncode == 0, r.stderr
    for want in ("splash-v1.8.2/bin/splash", model, rev, DRAFT, f"--reasoning-effort {effort} ",
                 "--sampling-default temperature=1.0", "--sampling-default top_p=0.95", "--sampling-default top_k=20",
                 "--sampling-default repetition_penalty=1.0"):
        assert want in r.stdout, want


def test_unknown_arm_exits_64():
    assert sh("run-arm.sh", "nope", "32768", "--print").returncode == 64


@pytest.mark.parametrize("script", ["battery.sh", "toolcall.sh"])
@pytest.mark.parametrize("arm", ["q8h", "tch", "swh", "sph", "swx"])
def test_probe_commands_print(script, arm):
    r = sh(script, arm, "--print")
    assert r.returncode == 0, r.stderr
    assert "splash-v1.8.2/bin/splash" in r.stdout and "262144" in r.stdout


@pytest.mark.parametrize("name,lines", [("queue.txt", 13), ("queue-x.txt", 3)])
def test_queue_is_valid(name, lines):
    q = HERE.parent / "qwen4-vs-flashnext-2026-12" / "scripts" / "queue.sh"
    r = subprocess.run(["bash", str(q), "--dry-run", str(SCRIPTS / name)], capture_output=True, text=True,
                       env=dict(os.environ, QUEUE_CAMPAIGN_DIR=str(HERE), LOGS_DIR="/nonexistent"))
    assert r.returncode == 0, r.stderr
    assert len(r.stdout.splitlines()) == lines


def test_queue_runs_in_the_campaign_folder(tmp_path):
    (tmp_path / "bench" / "camp").mkdir(parents=True)
    camp = tmp_path / "bench" / "camp"
    (camp / "q.txt").write_text("a where pwd; echo $CAMPAIGN\n")
    q = HERE.parent / "qwen4-vs-flashnext-2026-12" / "scripts" / "queue.sh"
    r = subprocess.run(["bash", str(q), str(camp / "q.txt")], capture_output=True, text=True, timeout=60,
                       env=dict(os.environ, QUEUE_CAMPAIGN_DIR=str(camp), GATE="true", STOP_USER="true",
                                START_USER="true", GUARD="true", GAP_S="0", PORTS=""))
    assert r.stdout.strip().endswith("QUEUE: done"), r.stdout + r.stderr
    out = (camp / "logs" / "lines" / "a-where.log").read_text().split()
    assert [Path(p).resolve() for p in out] == [camp.resolve()] * 2


@pytest.mark.parametrize("log,ok", [("Started · effort high", True), ("Started · effort xhigh → high", True),
                                    ("Started · effort absent → high", True), ("Started · effort xhigh", False),
                                    ("no effort line", False)])
def test_effort_gate(tmp_path, log, ok):
    cmd = next(x for x in (SCRIPTS / "queue.txt").read_text().splitlines() if x.startswith("a effort ")).split(" ", 2)[2]
    (tmp_path / "logs").mkdir()
    for a in ("q8k", "tck", "swk", "spk"):
        (tmp_path / "logs" / f"{a}-32768-t1.0-smoke-boot.log").write_text(f"15:24:13 {log} · thinking on\n")
    r = subprocess.run(["bash", "-c", cmd], cwd=tmp_path, capture_output=True, text=True)
    assert (r.returncode == 0) is ok
    assert (tmp_path / "logs" / "STOP").exists() is not ok


def test_download_pins():
    r = sh("download.sh", "--print")
    assert [x.split()[:2] for x in r.stdout.splitlines()] == [
        ["tc", "get"], ["sw", "get"], ["q8", "have"], ["sp", "have"], ["draft", "have"]]


def battery(results, arm, think, wrong=()):
    for suite, n in S.SUITES.items():
        p = results / "battery" / "t1" / arm / f"{suite}.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("".join(json.dumps({"dataset_idx": i, "correct": (suite, i) not in wrong, "reasoning_tokens": think + i,
                                         "completion_tokens": think + i + 10, "elapsed_s": 1, "finish_reason": "stop"}) + "\n"
                             for i in range(n)))


def tools(results, arm, right=20, thinking_only=0):
    p = results / "toolcall" / f"{arm}-fp0.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    rows = [{"record_type": "verdict", "correct": i < right} for i in range(20)]
    rows += [{"record_type": "tool_turn", "correct": False, "finish_reason": "stop", "tool_name": None}] * thinking_only
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))


@pytest.mark.parametrize("think,wrong,tool,want", [
    (500, [], {}, dict(tokens=True, quality=True, toolcall=True, passed=True)),
    (950, [], {}, dict(tokens=False, passed=False)),
    (500, [("gpqa", i) for i in range(4)], {}, dict(quality=False, passed=False)),
    (500, [("gpqa", 0), ("gpqa", 1), ("humaneval", 1), ("humaneval", 2), ("livecodebench", 1)], {}, dict(quality=True)),
    (500, [(s, i) for s in S.SUITES for i in (0, 1)], {}, dict(quality=False)),
    (500, [], dict(right=18), dict(toolcall=False, passed=False)),
    (500, [], dict(thinking_only=1), dict(toolcall=False, passed=False)),
])
def test_rules(tmp_path, think, wrong, tool, want):
    battery(tmp_path, "q8h", 1000)
    battery(tmp_path, "tch", think, set(wrong))
    tools(tmp_path, "q8h")
    tools(tmp_path, "tch", **tool)
    _, rules = S.render(tmp_path)
    assert {k: rules["tch"][k] for k in want} == want


def test_partial_battery_has_no_verdict(tmp_path):
    battery(tmp_path, "q8h", 1000)
    battery(tmp_path, "tch", 500)
    (tmp_path / "battery" / "t1" / "tch" / "gpqa.jsonl").unlink()
    _, rules = S.render(tmp_path)
    assert rules["tch"]["passed"] is None and rules["tch"]["tokens"] is None


def test_empty_results_render(tmp_path):
    assert S.render(tmp_path)[1] == {}
