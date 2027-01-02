"""The rules of decide.py at their limits, the settings check of ready.py, and the commands of run-arm.sh."""
import importlib.util
import json
import os
import subprocess
from pathlib import Path

import pytest

CAMPAIGN = Path(__file__).resolve().parents[1]
SCRIPTS = CAMPAIGN / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(f"deepseek_{name}", SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


decide, ready = load("decide"), load("ready")


def run(name="x", swap=0.0, wired=110.0):
    return {"name": name, "swap_delta_gb": swap, "ram_peak_gb": wired}


def start(cold=300.0, first=2.0, tps=30.0):
    row = {"finish_reason": "stop", "error": None, "decode_tps": tps}
    return [{**row, "scenario": "cold", "ttft_ms": cold * 1000}, {**row, "scenario": "append", "ttft_ms": 1000},
            {**row, "scenario": "identical", "ttft_ms": 1000}, {**row, "scenario": "tool_turn", "ttft_ms": first * 1000}]


def speed(exact, bias, **memory):
    return decide.speed({"exact": [exact, exact], "bias": [bias, bias]}, {"exact": [run(**memory)], "bias": [run()]})


@pytest.mark.parametrize("swap,wired,problems", [(0.5, 118, 0), (0.51, 118, 1), (0.5, 118.1, 1), (None, None, 2)])
def test_memory_limits(swap, wired, problems):
    assert len(decide.memory(run(swap=swap, wired=wired))) == problems


def test_smoke():
    right, wrong = {"scenario": "cold", "correct": True}, {"scenario": "cold", "correct": False}
    assert decide.smoke([right], run())["exit"] == 0
    assert decide.smoke([wrong], run())["exit"] == decide.smoke([], run())["exit"] == decide.smoke([right], run(swap=1))["exit"] == 1


@pytest.mark.parametrize("values,passes", [
    ({}, True), ({"cold": 600}, True), ({"cold": 601}, False), ({"tps": 20, "first": 4}, True), ({"tps": 19.9, "first": 1}, False),
    ({"first": 20}, False), ({"tps": None}, False)])
def test_speed_limits(values, passes):
    assert (not decide.slow(decide.speed_of([start(**values)]))) is passes


@pytest.mark.parametrize("exact,bias,arm", [(30, 34.4, "exact"), (30, 34.6, "bias"), (19, 25, "bias"), (19, 20, None), (30, 19, "exact")])
def test_the_bias_needs_15_percent(exact, bias, arm):
    result = speed(start(tps=exact), start(tps=bias))
    assert (result["arm"], result["exit"]) == (arm, 1 if arm is None else 0)


def test_an_arm_that_swaps_does_not_go_on():
    assert speed(start(), start(), swap=2)["arm"] is None


@pytest.mark.parametrize("verdict,right,code", [("PASS", 19, 0), ("PASS", 18, 1), ("AGAIN", 20, 3), ("AGAIN", 18, 1), ("FAIL", 20, 1)])
def test_tools(monkeypatch, verdict, right, code):
    monkeypatch.setattr(decide.tool_eval_compare, "compare", lambda base, cand: {"verdict": getattr(decide.tool_eval_compare, verdict)})
    sessions = [{"record_type": "verdict", "correct": n < right} for n in range(20)]
    assert decide.tools([], [], sessions, [run()])["exit"] == code


def test_tools_need_20_sessions():
    with pytest.raises(decide.Missing):
        decide.tools([], [], [{"record_type": "verdict", "correct": True}] * 19, [run()])


@pytest.mark.parametrize("text,loop", [
    ("A plan. " + "Wait, let me check the sum again.\n" * 8, True), ("Words. " + "ab" * 200, True), ("x" * 199, False),
    ("".join(f"Step {n}: add {n * 7}.\n" for n in range(300)), False), ("Wait, let me check the sum again.\n" * 3 + "It is 7.", False), ("", False)])
def test_loops(text, loop):
    assert decide.looped(text) is loop


def test_the_live_text_keeps_the_last_try():
    rows = [{"question": 1, "kind": kind, "value": value} for kind, value in
            (("start", None), ("think", "old"), ("start", None), ("read", [1, 2, 0]), ("think", "ne"), ("think", "w"), ("answer", "7"))]
    assert decide.texts(rows) == {(1, "think"): "new", (1, "answer"): "7"}


def test_the_loops_that_sushi_cut(tmp_path):
    log = tmp_path / "server.log"
    assert decide.cuts(log) is None
    log.write_text("ready\n[loop-recover] repetition loop inside the thought at 900 generated tokens; closing it req=7\n"
                   "  [loop-stop] degenerate tail loop cut after 950 generated tokens req=7\n<- 10+950 tokens [stop]\n")
    assert [line.split()[0] for line in decide.cuts(log)] == ["[loop-recover]", "[loop-stop]"]


def answers(hours=20.0, size=5):
    return [{"question_num": n, "elapsed_s": hours * 3600 / 25, "correct": True, "finish_reason": "stop"} for n in range(1, size + 1)]


def test_first5():
    written = {(n, "think"): f"thinking {n}" for n in range(1, 6)}
    assert decide.first5(answers(24), written, run())["exit"] == 0
    assert decide.first5(answers(24.1), written, run())["exit"] == 1
    assert decide.first5(answers(), {**written, (3, "think"): "again and again " * 40}, run())["exit"] == 1
    assert decide.first5(answers(), {(1, "think"): "x"}, run())["exit"] == 1  # a text that is missing is not a pass
    with pytest.raises(decide.Missing):
        decide.first5(answers(size=4), written, run())


@pytest.mark.parametrize("right,step", [(22, "propose"), (21, "the user"), (20, "the user"), (19, "close")])
def test_final(right, step):
    rows = [{"benchmark": "livecodebench", "lcb_question_id": str(n), "correct": n < right} for n in range(25)]
    result = decide.final(rows, {"driver": rows}, {})
    assert result["next step"].startswith(step) and result["against"]["driver"]["lost"] == 0


def test_final_reads_the_two_parts(monkeypatch, tmp_path):
    monkeypatch.setattr(decide, "RESULTS", tmp_path)
    monkeypatch.setattr(decide, "LOGS", tmp_path)
    monkeypatch.setattr(decide, "chosen", lambda: "bias")
    ids = [row["lcb_question_id"] for row in decide.read(decide.STRESS / "flashnext-lcb-25-r1.jsonl")]
    for name, numbers in (("lcb-first5", range(1, 6)), ("lcb-last20", range(6, 26))):
        rows = [{"benchmark": "livecodebench", "question_num": n, "lcb_question_id": ids[n - 1], "correct": n != 7} for n in numbers]
        (tmp_path / f"bias-{name}.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
        text = [{"question": n, "kind": "think", "value": "again and again " * 40 if n == 9 else "short"} for n in numbers]
        (tmp_path / f"bias-{name}-text.jsonl").write_text("".join(json.dumps(row) + "\n" for row in text))
    result = decide.stage_final()
    assert (result["right"], result["loops"]) == (24, [9])


def test_the_stored_baselines_are_complete():
    for name, right in (("nemochonk", 22), ("flashnext", 20), ("qwen4", 11)):
        rows = decide.read(decide.STRESS / f"{name}-lcb-25-r1.jsonl")
        assert (len(rows), sum(row["correct"] for row in rows)) == (25, right)


def test_ready_checks_the_settings_of_the_server():
    assert ready.problems({"context_length": 262144, "memory_budget_gb": 96.0}, 262144, 96.0) == []
    assert len(ready.problems({"context_length": 1000000}, 262144, 96.0)) == 2


def plan(arm, test):
    env = {**os.environ, "SUSHI_PREFIX_CACHE_DIR": "/wrong"}
    done = subprocess.run(["bash", str(SCRIPTS / "run-arm.sh"), arm, test, "--print"], capture_output=True, text=True, env=env)
    assert done.returncode == 0, done.stderr
    return done.stdout


@pytest.mark.parametrize("test", ["smoke", "speed-131072-1", "tool-eval-2", "tool-loop", "lcb-first5", "lcb-last20", "lcb-100", "tbench-5"])
def test_the_arms_differ_only_in_the_bias(test):
    exact, bias = plan("exact", test), plan("bias", test)
    assert json.loads(exact) and "0.35" not in exact
    assert exact.replace("exact-", "bias-").replace('"off"', '"0.35"').replace("--expert-cache-bias off", "--expert-cache-bias 0.35") == bias


def test_the_two_parts_of_the_hard_problems_do_not_share_a_folder():
    """bench2.py --resume refuses a folder that has another set of questions (exit 64)."""
    first, last = (json.dumps(json.loads(plan("bias", test))) for test in ("lcb-first5", "lcb-last20"))
    assert "--only 1,2,3,4,5 " in first and f"--only {','.join(map(str, range(6, 26)))} " in last
    assert "-lcb-answers" in first and "-lcb-answers" not in last and "-lcb-last20-answers" in last


@pytest.mark.parametrize("args", [("exact",), ("other", "smoke"), ("exact", "speed-64000-1"), ("exact", "other")])
def test_usage(args):
    assert subprocess.run(["bash", str(SCRIPTS / "run-arm.sh"), *args], capture_output=True).returncode == 64


def test_each_line_of_the_queues_is_a_command():
    lines = [line.split(" ", 2)[2] for path in SCRIPTS.glob("queue-*.txt") for line in path.read_text().splitlines() if not line.startswith("#")]
    assert len(lines) == 21
    for line in lines:
        plan(*line.split()[2:])
