"""The arms, the queues, the five rules and the DeepSWE pilot. No model, no Docker and no rig."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

CAMPAIGN = Path(__file__).resolve().parents[1]
SCRIPTS = CAMPAIGN / "scripts"
sys.path.insert(0, str(SCRIPTS))
import decide  # noqa: E402
import baseline  # noqa: E402
import deepswe  # noqa: E402

HARD = decide.drawn()


def script(name, *args, **env):
    return subprocess.run(["bash", str(SCRIPTS / name), *args], capture_output=True, text=True, env={**os.environ, **env})


def plan(name, *args, **env):
    done = script(name, *args, "--print", **env)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


# The arms

@pytest.mark.parametrize("arm,model,effort", [("flashnext", "flashnext-concise", "xhigh"), ("qwen4", "qwen4-original", "high")])
def test_an_arm_is_the_official_slot_on_splash_192(arm, model, effort):
    p = plan("run-arm.sh", arm, "lcb", "1", FLASHNEXT_CONTEXT="512k", QWEN4_CONTEXT="1m")
    server = p["server"]
    assert "splash-v1.9.2" in server[0] and p["expect_version"] == "1.9.2" and p["model_id"] == model in server
    for option, value in (("--port", "8591"), ("--host", "127.0.0.1"), ("--max-context", "262144"), ("--default-reasoning-effort", effort)):
        assert server[server.index(option) + 1] == value


def test_both_arms_show_the_live_text_of_the_problems_only(tmp_path):
    seen = tmp_path / "python3"
    seen.write_text('#!/bin/bash\necho "$@"\n')
    seen.chmod(0o755)
    for arm in decide.ARMS:
        for part, live in (("lcb", True), ("tool-eval", False)):
            done = script("run-arm.sh", arm, part, "1", PATH=f"{tmp_path}:{os.environ['PATH']}")
            assert ("--live-text" in done.stdout) is live, done.stderr


def run_the_command(tmp_path, arm, part, number):
    """Run the --run command of an arm with tools that only write their options down."""
    echo = tmp_path / "echo.py"
    echo.write_text("import json,pathlib,sys\na=sys.argv[1:]\npathlib.Path(sys.argv[0]).with_name('args.json').write_text(json.dumps(a))\n"
                    "if '--out-dir' in a: pathlib.Path(a[a.index('--out-dir')+1],'x.jsonl').write_text('{}\\n')\n")
    (tmp_path / "tool_eval.py").write_text(echo.read_text())
    fake = tmp_path / "with_server.py"  # it replaces tools/bench/with_server.py: it runs --run with the environment of the arm
    fake.write_text("import os,subprocess,sys\na=sys.argv\nenv={**os.environ,'BASE_URL':'http://x/v1','MODEL_ID':'m','NAME':a[a.index('--name')+1],"
                    f"'LOGS':{str(tmp_path)!r},'OUT':{str(tmp_path / 'out.jsonl')!r},'TOOLS':{str(tmp_path)!r},'RUNNER':{str(echo)!r},'BENCH_PYTHON':sys.executable}}\n"
                    "sys.exit(subprocess.call(['bash','-c',a[a.index('--run')+1]],env=env))\n")
    wrapper = tmp_path / "python3"
    wrapper.write_text(f'#!/bin/bash\ncase "$1" in */tools/bench/with_server.py) shift; exec {sys.executable} {fake} "$@";; esac\nexec {sys.executable} "$@"\n')
    wrapper.chmod(0o755)
    done = script("run-arm.sh", arm, part, number, PATH=f"{tmp_path}:{os.environ['PATH']}")
    assert done.returncode == 0, done.stderr
    return " ".join(json.loads((tmp_path / "args.json").read_text()))


@pytest.mark.parametrize("arm,effort", [("flashnext", "xhigh"), ("qwen4", "high")])
def test_the_command_of_each_benchmark(tmp_path, arm, effort):
    lcb = run_the_command(tmp_path, arm, "lcb", "1")
    assert "livecodebench --lcb-difficulty hard --examples 100 --model m" in lcb and f"{arm}-lcb-hard-r1-answers" in lcb
    assert f"--resume --max-tokens 131072 --reasoning-effort {effort} --temperature 1.0 --top-p 0.95 --top-k 20 --min-p 0" in lcb
    one = run_the_command(tmp_path, arm, "lcb-3531", "1")
    number = json.loads(decide.HARD.read_text())["ids"].index("3531") + 1
    assert f"livecodebench --lcb-list lcb-hard-100 --only {number} --model m" in one and f"{arm}-lcb-3531-r1-answers" in one
    assert one.split("--resume")[1].split("--reasoning")[0] == lcb.split("--resume")[1].split("--reasoning")[0]  # the same limit
    first, second = (run_the_command(tmp_path, arm, "tool-eval", n) for n in "12")
    assert first.endswith("-- --hardmode") and f"--effort {effort} --seed 42" in first
    assert "--seed 43" in second and f"{arm}-tool-eval-r2-tool-eval" in second  # another seed and another folder
    assert run_the_command(tmp_path, arm, "tool-eval-short", "1").endswith("-- --short")


@pytest.mark.parametrize("args", [(), ("flashnext", "lcb"), ("t8k", "lcb", "1"), ("flashnext", "gpqa", "1"), ("flashnext", "lcb", "0")])
def test_a_bad_argument_starts_nothing(args):
    assert script("run-arm.sh", *args).returncode == 64


def test_the_queues_have_each_round_of_the_rules_once():
    lines = [line.split() for path in sorted(SCRIPTS.glob("queue-*.txt")) for line in path.read_text().splitlines() if not line.startswith("#")]
    assert len({(l[0], l[1]) for l in lines}) == len(lines)
    full = sorted(tuple(l[4:]) for l in lines if l[3].endswith("run-arm.sh") and l[5] in ("tool-eval", "lcb"))
    part = {"tool-eval-bench": "tool-eval", "lcb-hard": "lcb"}
    assert full == sorted((arm, part[name], str(n)) for name, spec in decide.BENCHMARKS.items() for arm, rounds in spec["rounds"].items()
                          for n in range(1, rounds + 1))


# The rules

def lcb(right, arm, seconds=200, **more):
    """100 records. The first problems are right."""
    return [{"benchmark": "livecodebench", "lcb_question_id": q, "correct": i < right, "error": None, "reasoning_effort": decide.ARMS[arm][1],
             "max_tokens_sent": 131072, "wall_start": 1000.0, "wall_end": 1000.0 + seconds, "completion_tokens": 10, **more} for i, q in enumerate(HARD)]


def tool(points, arm, seconds=60):
    return [{"benchmark": "tool-eval-bench", "case_id": f"TC-{i:03}", "points": p, "correct": p == 2, "error": None,
             "reasoning_effort": decide.ARMS[arm][1], "max_tokens_sent": 131072, "wall_start": 1.0, "wall_end": 1.0 + seconds} for i, p in enumerate(points)]


def place(name, flash, qwen, invalid=()):
    return decide.decide(name, {"flashnext": flash, "qwen4": qwen}, {i: "wrong test" for i in invalid})


def failed(d):
    return [rule for rule, ok in d["rules"].items() if not ok]


def test_a_benchmark_that_passes_every_rule_is_the_standard():
    d = place("lcb-hard", [lcb(80, "flashnext"), lcb(75, "flashnext")], [lcb(50, "qwen4")])
    assert (d["place"], failed(d)) == ("standard", [])
    assert d["changed"] == {"flashnext": 0.05} and d["mcnemar"]["won"] == 30
    assert d["difference"][0] == pytest.approx(0.30)


def test_the_ceiling_is_above_90_percent():
    assert place("lcb-hard", [lcb(90, "flashnext")] * 2, [lcb(50, "qwen4")])["place"] == "standard"
    d = place("lcb-hard", [lcb(91, "flashnext")] * 2, [lcb(50, "qwen4")])
    assert (d["place"], failed(d)) == ("regression", ["Ceiling and floor"])


def test_a_small_difference_is_no_separation():
    d = place("lcb-hard", [lcb(52, "flashnext")] * 2, [lcb(50, "qwen4")])
    assert (d["place"], failed(d)) == ("regression", ["Separation"])


def test_the_cost_and_the_repetition_come_before_the_separation():
    slow = lcb(95, "flashnext", seconds=300)  # 8.3 h
    assert place("lcb-hard", [slow, slow], [lcb(50, "qwen4")])["place"] == "on demand"
    d = place("lcb-hard", [slow, lcb(79, "flashnext")], [lcb(50, "qwen4")])
    assert d["place"] == "not used" and "Repetition" in failed(d)


def test_an_invalid_item_leaves_the_list_for_both_arms():
    flash, qwen = [lcb(80, "flashnext")] * 2, [lcb(50, "qwen4")]
    d = place("lcb-hard", flash, qwen, HARD[-5:])
    assert d["items"] == 95 and d["scores"]["flashnext"] == pytest.approx(80 / 95) and d["place"] == "standard"
    assert failed(place("lcb-hard", flash, qwen, HARD[-6:])) == ["Grader"]


def test_tool_eval_uses_the_points_and_both_rounds():
    flash = [tool([2] * 80 + [1] * 10 + [0] * 22, "flashnext"), tool([2] * 80 + [0] * 32, "flashnext")]
    qwen = [tool([2] * 40 + [0] * 72, "qwen4")] * 2
    d = place("tool-eval-bench", flash, qwen)
    assert d["scores"]["flashnext"] == pytest.approx((85 + 80) / 2 / 112)
    assert d["changed"] == {"flashnext": pytest.approx(10 / 112), "qwen4": 0} and d["place"] == "standard"


def write(folder, name, rows):
    (folder / name).write_text("".join(json.dumps(r) + "\n" for r in rows))


@pytest.fixture
def results(tmp_path):
    for n in (1, 2):
        write(tmp_path, f"flashnext-tool-eval-r{n}.jsonl", tool([2] * 90 + [0] * 22, "flashnext"))
        write(tmp_path, f"qwen4-tool-eval-r{n}.jsonl", tool([2] * 60 + [0] * 52, "qwen4"))
        write(tmp_path, f"flashnext-lcb-hard-r{n}.jsonl", lcb(80, "flashnext"))
    write(tmp_path, "qwen4-lcb-hard-r1.jsonl", lcb(50, "qwen4"))
    read = {"tool-eval-bench": {"read": [f"TC-{i:03}" for i in range(90, 112)], "invalid": {}},
            "lcb-hard": {"read": HARD[80:], "invalid": {HARD[99]: "wrong test"}}}
    (tmp_path / "invalid-items.json").write_text(json.dumps(read))
    return tmp_path


def run(results, *args):
    return decide.main(["--results", str(results), *args])


def test_the_decision_is_written(results, capsys):
    assert run(results) == 0
    text = (results / "decision.md").read_text()
    assert text.count(": standard") == 2 and "wrong test" in text and "McNemar" in text
    assert [d["place"] for d in json.loads((results / "decision.json").read_text())] == ["standard", "standard"]


def test_no_decision_before_the_reading(results, capsys):
    (results / "invalid-items.json").unlink()
    assert run(results) == 66 and not (results / "decision.md").exists()
    assert run(results, "--to-read") == 0
    assert HARD[99] in capsys.readouterr().out


def test_a_part_without_its_runs_does_not_stop_the_other(results, capsys):
    (results / "qwen4-lcb-hard-r1.jsonl").unlink()
    assert run(results) == 66
    assert [d["benchmark"] for d in json.loads((results / "decision.json").read_text())] == ["tool-eval-bench"]
    assert "qwen4-lcb-hard-r1.jsonl: no records" in capsys.readouterr().err


@pytest.mark.parametrize("change,text", [
    (lambda rows: rows[:10], "10 of 100 items"),
    (lambda rows: rows[:-1] + [{**rows[-1], "lcb_question_id": "other"}], "not those of"),
    (lambda rows: [{**rows[0], "error": "timeout"}] + rows[1:], "timeout"),
    (lambda rows: [{**r, "reasoning_effort": "low"} for r in rows], "another effort"),
    (lambda rows: [{**r, "swap_delta_gb": 3.0} for r in rows], "swap"),
])
def test_a_round_that_is_not_valid(results, capsys, change, text):
    write(results, "flashnext-lcb-hard-r1.jsonl", change(lcb(80, "flashnext")))
    assert run(results) == 66 and text in capsys.readouterr().err


@pytest.mark.parametrize("right,seconds,code,text", [(88, 200, 0, "inside"), (93, 200, 1, "ceiling"), (88, 300, 1, "cost")])
def test_the_first_round_against_the_limits(tmp_path, capsys, right, seconds, code, text):
    write(tmp_path, "r1.jsonl", lcb(right, "flashnext", seconds))
    assert decide.main(["--first-round", str(tmp_path / "r1.jsonl")]) == code
    assert text in capsys.readouterr().out


# The second decision, with the regraded answers

@pytest.fixture
def regraded(results):
    """Round 1 of Flash-Next gets 6 more right answers, and no item is invalid."""
    folder = results / "regraded"
    folder.mkdir()
    for name, right in (("flashnext-lcb-hard-r1", 86), ("flashnext-lcb-hard-r2", 94), ("qwen4-lcb-hard-r1", 50)):
        old = 50 if name.startswith("qwen4") else 80
        write(folder, f"{name}.jsonl", [{"lcb_question_id": q, "correct": i < right, "original_correct": i < old} for i, q in enumerate(HARD)])
    (folder / "invalid-items.json").write_text(json.dumps({"lcb-hard": {"read": HARD[94:], "invalid": {}}}))
    return folder


def test_the_second_decision_uses_the_regraded_answers_and_keeps_the_first(results, regraded, capsys):
    assert run(results) == 0
    first = {name: (results / name).read_bytes() for name in ("decision.md", "decision.json")}
    assert run(results, "--regraded", str(regraded)) == 0
    assert first == {name: (results / name).read_bytes() for name in first}
    decision, = json.loads((regraded / "decision.json").read_text())
    assert decision["scores"] == {"flashnext": 0.86, "qwen4": 0.50} and decision["place"] == "standard"
    assert decision["hours"]["flashnext"] == pytest.approx(100 * 200 / 3600)  # the times are those of the stored records
    text = (regraded / "decision.md").read_text()
    assert "after the results were known" in text
    assert "86 of 100 (86.0%) and 94 of 100 (94.0%), mean 90.0%" in text and "5.56 h and 5.56 h" in text


def test_an_invalid_item_leaves_the_second_decision(results, regraded):
    reading = {"read": HARD[94:], "invalid": {HARD[0]: "interactive"}}  # item 0 is right in every round
    (regraded / "invalid-items.json").write_text(json.dumps({"lcb-hard": reading}))
    assert run(results, "--regraded", str(regraded)) == 0
    decision, = json.loads((regraded / "decision.json").read_text())
    assert decision["items"] == 99 and decision["scores"]["flashnext"] == pytest.approx(85 / 99)
    text = (regraded / "decision.md").read_text()
    assert "85 of 99 (85.9%) and 93 of 99 (93.9%), mean 89.9%" in text and "- Invalid: `" in text


def test_the_second_decision_needs_its_own_reading(results, regraded, capsys):
    (regraded / "invalid-items.json").unlink()
    assert run(results, "--regraded", str(regraded)) == 66 and not (regraded / "decision.md").exists()
    assert run(results, "--to-read", "--regraded", str(regraded)) == 0
    out = capsys.readouterr().out
    assert HARD[94] in out and HARD[93] not in out and "tool-eval-bench" not in out


@pytest.mark.parametrize("change", [lambda rows: rows[:-1], lambda rows: [{**rows[0], "original_correct": False}] + rows[1:]])
def test_regraded_answers_of_another_run_give_no_decision(results, regraded, capsys, change):
    path = regraded / "flashnext-lcb-hard-r1.jsonl"
    write(regraded, path.name, change([json.loads(line) for line in path.read_text().splitlines()]))
    assert run(results, "--regraded", str(regraded)) == 66
    assert "not a regrade of" in capsys.readouterr().err


# DeepSWE

def test_the_deepswe_arms():
    p = plan("run-deepswe.sh", "flashnext")
    hosts = [p["server"][i + 1] for i, word in enumerate(p["server"]) if word == "--allowed-host"]
    assert p["server"][p["server"].index("--max-memory") + 1] == "88G"  # Docker needs the rest
    assert "host.docker.internal" in hosts and "splash-v1.9.2" in p["server"][0]
    model = " ".join(deepswe.pier_options("flashnext", Path("/d"), Path("/j"), 8591))
    oracle = " ".join(deepswe.pier_options("oracle", Path("/d"), Path("/j"), 8591))
    assert "http://host.docker.internal:8591/v1" in model and "reasoning_effort=xhigh" in model and "--n-concurrent 1" in model
    assert f"config_file={deepswe.CONFIG}" in model and "context_window: 262144" in deepswe.CONFIG.read_text()
    assert "--agent oracle" in oracle and "--model" not in oracle
    assert all(task in model and task in oracle for task in deepswe.TASKS)
    assert script("run-deepswe.sh", "oracle", "--print").returncode == 64 == script("run-deepswe.sh").returncode


def test_the_proxy_opens_the_port_of_the_server():
    class Setup:
        squid_bootstrap_command = staticmethod(lambda: "a\nacl Safe_ports port 80 443\nb")
    deepswe.allow_port(Setup, 8591)
    assert Setup.squid_bootstrap_command() == "a\nacl Safe_ports port 80 443 8591\nb"
    Setup.squid_bootstrap_command = staticmethod(lambda: "another proxy")
    with pytest.raises(SystemExit):
        deepswe.allow_port(Setup, 8591)


def test_a_deepswe_record():
    at = {"started_at": "2026-12-28T01:00:00Z", "finished_at": "2026-12-28T02:00:00.5Z"}
    row = deepswe.record({"task_name": "datacurve/expr", "agent_execution": at, "verifier": at, "verifier_result": {"rewards": {"reward": 1.0}},
                          "agent_result": {"n_input_tokens": 9, "n_output_tokens": 3}}, "flashnext")
    assert row["wall_end"] - row["wall_start"] == 3600.5 == row["test_s"] and row["correct"] is True
    assert (row["case_id"], row["prompt_tokens"], row["completion_tokens"], row["error"]) == ("expr", 9, 3, None)
    lost = deepswe.record({"task_name": "x", "exception_info": {"exception_type": "AgentTimeoutError"}}, "flashnext")
    assert lost["correct"] is False and lost["error"] == "AgentTimeoutError" and lost["wall_start"] is None


# The baseline of the present list

def test_the_stored_baseline_is_the_one_of_the_records():
    assert baseline.main(["--check"]) == 0
    stored = json.loads((baseline.RESULTS / "lcb-hard-100-baseline.json").read_text())
    assert stored["score"] == {"flashnext-r1": 88, "flashnext-r2": 92, "qwen4-r1": 67}
    assert all("abc355_e" not in ids and "3531" in ids for ids in stored["solved"].values())
