"""The arms, the queue and the rules of the decision. No model and no rig."""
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

HARD = json.loads(decide.HARD_SET.read_text())["ids"]


def plan(version, part, **env):
    done = subprocess.run(["bash", str(SCRIPTS / "run-arm.sh"), version, part, "--print"], capture_output=True, text=True,
                          env={**os.environ, **env})
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_only_the_binary_differs_between_the_versions():
    old, new = plan("1.8.2", "lcb-a"), plan("1.9.2", "lcb-a", FLASHNEXT_CONTEXT="512k")
    assert "splash-v1.8.2" in old["server"][0] and "splash-v1.9.2" in new["server"][0]
    assert old["server"][1:] == new["server"][1:] and old["run"] == new["run"]
    assert "--language-only" in new["server"] and new["server"][new["server"].index("--port") + 1] == "8591"


@pytest.mark.parametrize("args", [(), ("1.8.2",), ("1.7.8", "gpqa"), ("1.9.2", "humaneval")])
def test_a_bad_argument_starts_nothing(args):
    assert subprocess.run(["bash", str(SCRIPTS / "run-arm.sh"), *args], capture_output=True).returncode == 64


def test_the_queue_has_each_part_once_per_version_and_changes_the_first_one():
    lines = [line.split() for line in (SCRIPTS / "queue.txt").read_text().splitlines() if not line.startswith("#")]
    runs = [(line[-2], line[-1]) for line in lines]
    assert sorted(runs) == sorted((v, p) for v in ("1.8.2", "1.9.2") for p in decide.PARTS)
    assert [v for v, _ in runs[::2]] == ["1.8.2", "1.9.2", "1.8.2"]


def run_the_command(tmp_path, runner_code):
    """Run the --run command of the arm with a runner that needs no model."""
    runner = tmp_path / "bench2.py"
    runner.write_text(runner_code)
    env = {**os.environ, "BASE_URL": "http://x/v1", "MODEL_ID": "m", "NAME": "s192-lcb-a", "LOGS": str(tmp_path),
           "OUT": str(tmp_path / "out.jsonl"), "RUNNER": str(runner), "BENCH_PYTHON": sys.executable, "SUITE": "gpqa --examples 50"}
    done = subprocess.run(["bash", "-c", plan("1.9.2", "gpqa")["run"]], env=env, capture_output=True, text=True)
    return done.returncode, (tmp_path / "out.jsonl").read_text()


WRITE = "import pathlib,sys\na=sys.argv\npathlib.Path(a[a.index('--out-dir')+1],'run.jsonl').write_text('{}\\n')\n"


def test_the_answers_go_to_out_and_a_failed_runner_fails_the_line(tmp_path):
    assert run_the_command(tmp_path, WRITE) == (0, "{}\n")
    assert run_the_command(tmp_path, WRITE + "sys.exit(3)\n") == (3, "{}\n")
    assert run_the_command(tmp_path, "") == (1, "")


def test_the_standard_set_has_100_different_problems():
    assert len(HARD) == len(set(HARD)) == 100


def answers(wrong=(), tokens=1000, cut=0, **extra):
    """150 answers; wrong has the positions of the wrong ones: 0 to 99 are LiveCodeBench, 100 to 149 are GPQA."""
    rows = []
    for i in range(150):
        row = {"benchmark": "livecodebench", "lcb_question_id": HARD[i]} if i < 100 else {"benchmark": "gpqa", "dataset_idx": i}
        rows.append({**row, "question_num": i, "correct": i not in wrong, "completion_tokens": tokens + i, "error": None,
                     "finish_reason": "length" if i < cut else "stop", "reasoning_effort": "xhigh", **extra})
    return rows


@pytest.mark.parametrize("old,new,verdict", [
    ((), (), "PASS"),
    (range(0, 20), range(13, 40), "PASS"),       # loses 20, wins 13: net 7, p = 0.30
    (range(0, 20), range(12, 40), "INCONCLUSIVE"),  # net 8, p = 0.24
    ((), range(0, 6), "FAIL"),                   # net 6, but 6 to 0 is p = 0.03
    (range(0, 30), (), "PASS"),                  # better is not a failure
])
def test_the_rule_of_the_right_answers(old, new, verdict):
    assert decide.decide(answers(old), answers(new))["verdict"] == verdict


def test_more_tokens_or_more_cut_answers_fail():
    assert decide.decide(answers(), answers(tokens=1300))["rules"]["Output tokens"] == "FAIL"
    assert decide.decide(answers(), answers(tokens=1100))["rules"]["Output tokens"] == "PASS"
    assert decide.decide(answers(), answers(cut=3))["rules"]["Cut answers"] == "FAIL"
    assert decide.decide(answers(cut=1), answers(cut=3))["rules"]["Cut answers"] == "PASS"


def test_answers_that_are_not_valid_are_found():
    ids = set(HARD)
    assert decide.problems(answers(), "s192", ids) == []
    assert "49 of 50" in decide.problems(answers()[:-1], "s192", ids)[0]
    assert len(decide.problems(answers(error="timeout"), "s192", ids)) == 150
    assert "xhigh" in decide.problems(answers(reasoning_effort="high"), "s192", ids)[0]
    assert "swap" in decide.problems(answers(swap_delta_gb=2.5), "s192", ids)[0]
    other = answers()
    other[0]["lcb_question_id"] = "other"
    assert "not those of" in decide.problems(other, "s192", ids)[0]


def test_the_command_writes_the_decision_and_refuses_missing_answers(tmp_path):
    assert decide.main(["--results", str(tmp_path)]) == 66
    for arm in ("s182", "s192"):
        rows = answers(range(3))
        for part, chunk in zip(decide.PARTS, (rows[:50], rows[50:100], rows[100:])):
            (tmp_path / f"{arm}-{part}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in chunk))
    assert decide.main(["--results", str(tmp_path)]) == 0
    text = (tmp_path / "decision.md").read_text()
    assert "**PASS**" in text and "147 of 150" in text and HARD[0] in text
