"""The arm, the queue, the recorded base and the rules of the decision. No model and no rig."""
import copy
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

BASE = decide.load_base()


def plan(part, **env):
    done = subprocess.run(["bash", str(SCRIPTS / "run-arm.sh"), part, "--print"], capture_output=True, text=True,
                          env={**os.environ, **env})
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_arm_is_splash_192_with_the_settings_of_the_base():
    p = plan("gpqa", FLASHNEXT_CONTEXT="512k")
    server = p["server"]
    assert "splash-v1.9.2" in server[0] and "--language-only" in server
    for option, value in (("--port", "8591"), ("--max-context", "262144"), ("--revision", "0142554c963a8653912c0c8283f05f13f63653f3")):
        assert server[server.index(option) + 1] == value
    recorded = BASE[0]
    assert f"--max-tokens {recorded['max_tokens_sent']} --reasoning-effort {recorded['reasoning_effort']}" in p["run"]
    assert "--temperature 1.0 --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0 --repetition-penalty 1.0" in p["run"]


@pytest.mark.parametrize("args", [(), ("1.8.2",), ("lcb-a",)])
def test_a_bad_argument_starts_nothing(args):
    assert subprocess.run(["bash", str(SCRIPTS / "run-arm.sh"), *args], capture_output=True).returncode == 64


def test_the_queue_has_each_suite_once_and_no_other_version():
    lines = [line.split() for line in (SCRIPTS / "queue.txt").read_text().splitlines() if not line.startswith("#")]
    assert sorted(line[-1] for line in lines) == sorted(decide.SUITES)
    assert {line[1] for line in lines} == {"s192"}


def run_the_command(tmp_path, runner_code):
    """Run the --run command of the arm with a runner that needs no model."""
    runner = tmp_path / "bench2.py"
    runner.write_text(runner_code)
    env = {**os.environ, "BASE_URL": "http://x/v1", "MODEL_ID": "m", "NAME": "s192-gpqa", "LOGS": str(tmp_path),
           "OUT": str(tmp_path / "out.jsonl"), "RUNNER": str(runner), "BENCH_PYTHON": sys.executable, "SUITE": "gpqa --examples 50"}
    done = subprocess.run(["bash", "-c", plan("gpqa")["run"]], env=env, capture_output=True, text=True)
    return done.returncode, (tmp_path / "out.jsonl").read_text()


WRITE = "import pathlib,sys\na=sys.argv\npathlib.Path(a[a.index('--out-dir')+1],'run.jsonl').write_text('{}\\n')\n"


def test_the_answers_go_to_out_and_a_failed_runner_fails_the_line(tmp_path):
    assert run_the_command(tmp_path, WRITE) == (0, "{}\n")
    assert run_the_command(tmp_path, WRITE + "sys.exit(3)\n") == (3, "{}\n")


def test_a_runner_with_no_answer_fails_the_line(tmp_path):
    assert run_the_command(tmp_path, "") == (1, "")


def test_an_interrupted_suite_goes_on_in_the_same_folder(tmp_path):
    folder = tmp_path / "s192-gpqa-answers"
    folder.mkdir()
    (folder / "earlier.jsonl").write_text('{"first": 1}\n')
    code, out = run_the_command(tmp_path, "import sys\nsys.exit('--resume' not in sys.argv)\n")
    assert (code, out) == (0, '{"first": 1}\n')


def test_the_base_has_the_scores_of_the_fixed_graders():
    right = {suite: sum(r["correct"] for r in BASE if r["benchmark"] == suite) for suite in decide.SUITES}
    assert right == {"humaneval": 162, "gpqa": 43, "livecodebench": 50}


def answers(lose=None, win=0, **extra):
    """The answers of the base, with the first right answers of a suite lost and the first wrong ones of GPQA won."""
    rows = copy.deepcopy(BASE)
    for suite, count in (lose or {}).items():
        for row in [r for r in rows if r["benchmark"] == suite and r["correct"]][:count]:
            row["correct"] = False
    lost = set()
    for new, old in zip(rows, BASE):
        if old["benchmark"] == "gpqa" and not old["correct"] and len(lost) < win:
            new["correct"] = True
            lost.add(old["dataset_idx"])
    return [{**row, **extra} for row in rows]


@pytest.mark.parametrize("lose,win,verdict", [
    ({}, 0, "PASS"),
    ({"gpqa": 3, "humaneval": 2}, 0, "PASS"),            # net 5, 5 to 0 is p = 0.06
    ({"gpqa": 9}, 6, "PASS"),                            # net 3
    ({"gpqa": 9}, 5, "INCONCLUSIVE"),                    # net 4 in one suite
    ({"gpqa": 6, "humaneval": 3, "livecodebench": 1}, 4, "INCONCLUSIVE"),  # net 6, p = 0.18
    ({"gpqa": 6}, 0, "FAIL"),                            # 6 to 0 is p = 0.03
    ({}, 7, "PASS"),                                     # better is not a failure
])
def test_the_rule_of_the_right_answers(lose, win, verdict):
    assert decide.decide(BASE, answers(lose, win))["verdict"] == verdict


def test_more_tokens_or_more_cut_answers_fail():
    def rules(factor=1.0, cut=0):
        rows = answers()
        for i, row in enumerate(rows):
            row["completion_tokens"] *= factor
            row["finish_reason"] = "length" if i < cut else "stop"
        return decide.decide(BASE, rows)["rules"]
    assert rules(1.3)["Output tokens"] == "FAIL" and rules(1.1)["Output tokens"] == "PASS"
    assert rules(cut=3)["Cut answers"] == "FAIL" and rules(cut=2)["Cut answers"] == "PASS"


def test_answers_that_are_not_valid_are_found():
    assert decide.problems(BASE, answers()) == []
    assert "49 of 50" in decide.problems(BASE, answers()[:-1])[0]
    assert len(decide.problems(BASE, answers(error="timeout"))) == 264
    assert "xhigh" in decide.problems(BASE, answers(reasoning_effort="high"))[0]
    assert "131072" in decide.problems(BASE, answers(max_tokens_sent=32768))[0]
    assert "swap" in decide.problems(BASE, answers(swap_delta_gb=2.5))[0]
    other = answers()
    other[-1]["lcb_question_id"] = "other"
    assert "not those of the base" in decide.problems(BASE, other)[0]


def test_the_command_writes_the_decision_and_refuses_missing_answers(tmp_path):
    assert decide.main(["--results", str(tmp_path)]) == 66
    for suite in decide.SUITES:
        rows = [r for r in answers({"gpqa": 1}) if r["benchmark"] == suite]
        (tmp_path / f"s192-{suite}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    assert decide.main(["--results", str(tmp_path)]) == 0
    text = (tmp_path / "decision.md").read_text()
    assert "**PASS**" in text and "255 of 264" in text and "254 of 264" in text and "Questions lost: gpqa " in text
