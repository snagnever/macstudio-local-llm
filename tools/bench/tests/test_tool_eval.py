"""tool_eval.py with a fake tool-eval-bench. No model, no network and no installation."""
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

import tool_eval

SCRIPT = Path(tool_eval.__file__)
# It does what the real one does at the pinned commit: a line per event on stderr, a row per run in data/benchmarks.sqlite,
# a checkpoint per scenario, and the JSON file only at the end.
FAKE = '''#!{python}
import json, os, sqlite3, sys, time
args = sys.argv[1:]
if args == ["--version"]:
    print("tool-eval-bench 3.3.1.dev71+g{commit}"); sys.exit()
with open("calls.jsonl", "a") as f:
    f.write(json.dumps({{"args": args, "env": sorted(k for k in os.environ if k.startswith("TOOL_EVAL_"))}}) + "\\n")
os.makedirs("data", exist_ok=True)
db = sqlite3.connect("data/benchmarks.sqlite")
db.execute("create table if not exists scenario_runs (run_id text, created_at text, status text)")
db.execute("create table if not exists run_checkpoints (run_id text, scenario_id text, created_at text, result_json text)")
if args[0] == "resume":
    run = args[1]
else:
    run = "run-%d" % len(open("calls.jsonl").readlines())
    db.execute("insert into scenario_runs values (?, ?, 'running')", (run, run))
db.commit()
done = {{r[0] for r in db.execute("select scenario_id from run_checkpoints where run_id=?", (run,))}}
def say(**event): print(json.dumps(event), file=sys.stderr, flush=True)
say(event="log", message="hello")
for i in range(4):
    name = "TC-%02d" % (i + 1)
    if name in done: continue
    say(event="scenario_start", scenario_id=name, title="t", category="A", index=i, total=4)
    if i == 2 and os.path.exists("hang"): time.sleep(60)
    saved = dict(scenario_id=name, summary="s", note=None, raw_log="r\u2028x", expected_behavior="e", turn_latencies_ms=[5.5], turn_count=2, prompt_tokens=100, completion_tokens=7)
    if not os.path.exists("no-checkpoint"): db.execute("insert into run_checkpoints values (?, ?, ?, ?)", (run, name, str(i), json.dumps(saved))); db.commit()
    say(event="scenario_result", scenario_id=name, status="pass", points=2, index=i, total=4)
status = ["pass", "partial", "fail", "fail"]
result = [dict(scenario_id="TC-%02d" % (i + 1), status=status[i], points=2 - min(i, 2), summary="s", note=None, raw_log="r\\u2028x",
               duration_seconds=0.1, turn_count=2, expected_behavior="e", turn_latencies_ms=[5.5], failure_kind="timeout" if i == 3 else None, prompt_tokens=100, completion_tokens=7,
               diagnostics={{}}) for i in range(4)]
db.execute("update scenario_runs set status='completed'"); db.commit()
json.dump(dict(run_id=run, status="completed", scores=dict(final_score=38, scenario_results=result, excluded_scenarios=["TC-04"]),
               metadata=dict(eval_rubric_version=24, tool_version="3.3.1")), open(args[args.index("--json-file") + 1], "w"))
sys.exit(int(open("code").read()) if os.path.exists("code") else 0)
'''


class Bench:
    def __init__(self, tmp: Path, commit: str = tool_eval.COMMIT[:9]):
        self.folder, self.out, self.program = tmp / "answers", tmp / "out.jsonl", tmp / "tool-eval-bench"
        self.folder.mkdir()
        self.program.write_text(FAKE.format(python=sys.executable, commit=commit))
        self.program.chmod(0o755)

    def args(self, *more) -> list:
        return [sys.executable, str(SCRIPT), "--base-url", "http://127.0.0.1:1/v1", "--model", "m", "--effort", "xhigh", "--seed", "42",
                "--dir", str(self.folder), "--out", str(self.out), "--program", str(self.program), *more]

    def run(self, *more) -> subprocess.CompletedProcess:
        env = {**os.environ, "TOOL_EVAL_REVIEWER_BASE_URL": "http://elsewhere"}
        return subprocess.run(self.args(*more), capture_output=True, text=True, timeout=60, env=env)

    def rows(self) -> list[dict]:
        return [json.loads(line) for line in self.out.read_text(encoding="utf-8").split("\n") if line]

    def calls(self) -> list[dict]:
        return [json.loads(line) for line in (self.folder / "calls.jsonl").read_text().splitlines()]


@pytest.fixture
def bench(tmp_path):
    return Bench(tmp_path)


def test_one_record_per_scenario_with_its_time_and_tokens(bench):
    before = time.time()
    done = bench.run("--", "--hardmode")
    assert done.returncode == 70, done.stderr  # TC-04 has no answer: the server timed out
    rows = bench.rows()
    assert [(r["case_id"], r["points"], r["correct"]) for r in rows] == [("TC-01", 2, True), ("TC-02", 1, False), ("TC-03", 0, False), ("TC-04", 0, False)]
    assert [r["error"] for r in rows] == [None, None, None, "timeout"]
    for r in rows:
        assert before <= r["wall_start"] <= r["wall_end"] <= time.time()
        assert (r["benchmark"], r["prompt_tokens"], r["completion_tokens"], r["reasoning_effort"], r["seed"]) == ("tool-eval-bench", 100, 7, "xhigh", 42)
        assert (r["category"], r["eval_rubric_version"], r["max_tokens_sent"]) == ("A", 24, 131072)
    assert (rows[0]["raw_response"], rows[0]["expected"], rows[0]["turn_ms"]) == ("r\u2028x", "e", [5.5])


def test_the_effort_the_sampling_and_the_limit_are_sent(bench):
    bench.run("--", "--hardmode")
    call = bench.calls()[0]
    text = " ".join(call["args"])
    assert text.startswith("run --base-url http://127.0.0.1:1 --model m ")  # the program adds /v1
    for part in ("--effort xhigh", "--seed 42", "--temperature 1.0", "--top-p 0.95", "--top-k 20", "--min-p 0", "--max-tokens 131072",
                 "--timeout 3600", "--hardmode"):
        assert part in text
    assert call["env"] == []  # a TOOL_EVAL_ variable of the shell can change the test


def test_a_model_of_another_maker_has_its_own_sampling(bench):
    bench.run("--top-p", "1.0", "--top-k", "0", "--min-p", "0.005")
    text = " ".join(bench.calls()[0]["args"])
    assert "--temperature 1.0 --top-p 1.0 --top-k 0 --min-p 0.005 --repeat-penalty 1.0" in text
    row = bench.rows()[0]
    assert (row["top_p"], row["top_k"], row["min_p"]) == (1.0, 0, 0.005)
    bad = subprocess.run(bench.args("--top-k", "many"), capture_output=True, text=True, timeout=60)
    assert bad.returncode == 64


def test_an_interrupted_run_goes_on(bench):
    (bench.folder / "hang").touch()
    process = subprocess.Popen(bench.args(), stderr=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    end = time.monotonic() + 60
    times = bench.folder / "times.jsonl"
    while time.monotonic() < end and (not times.exists() or len(times.read_text().splitlines()) < 2):
        time.sleep(0.05)
    process.send_signal(signal.SIGTERM)
    process.communicate(timeout=20)
    assert process.returncode == 143 and not bench.out.exists()
    (bench.folder / "hang").unlink()
    assert bench.run().returncode == 70
    assert [c["args"][:2] for c in bench.calls()] == [["run", "--base-url"], ["resume", "run-1"]]
    rows = bench.rows()
    assert len(rows) == 4 and all(r["wall_start"] and r["wall_end"] for r in rows)
    assert rows[1]["wall_end"] < rows[2]["wall_start"]


def test_the_log_has_the_texts_of_each_scenario(bench):
    """The live page reads them there, with the names of the records."""
    found = results(bench.run().stderr)
    assert len(found) == 4 and found[0]["trace"] == {"summary": "s", "note": None, "raw_response": "r\u2028x", "expected": "e", "turn_ms": [5.5],
                                                     "turns": 2, "prompt_tokens": 100, "completion_tokens": 7}


def test_a_scenario_that_the_benchmark_did_not_save_has_no_texts(bench):
    (bench.folder / "no-checkpoint").touch()
    done = bench.run()
    assert done.returncode == 70 and [row["trace"] for row in results(done.stderr)] == [None] * 4


def results(text: str) -> list[dict]:
    return [json.loads(line) for line in text.splitlines() if '"scenario_result"' in line]


def test_the_log_has_the_result_and_the_time_of_each_scenario(bench):
    before = time.time()
    rows = results(bench.run().stderr)
    assert [(r["scenario_id"], r["status"], r["category"]) for r in rows] == [(f"TC-0{n}", "pass", "A") for n in (1, 2, 3, 4)]
    assert all(before <= r["wall_start"] <= r["wall_end"] <= time.time() for r in rows)


def test_the_log_after_an_interruption_has_the_earlier_scenarios_too(bench):
    """run_queue.py empties the log of a line that runs again, and the live page reads the results there."""
    times = bench.folder / "times.jsonl"
    old = {"event": "scenario_result", "scenario_id": "TC-90", "status": "fail", "category": "A", "wall_start": 1.0, "wall_end": 2.0}
    times.write_text(json.dumps({"scenario_id": "TC-80", "category": "A", "wall_start": 0.5, "wall_end": 0.9}) + "\n" + json.dumps(old) + "\n")
    rows = results(bench.run().stderr)
    assert rows[0] == old and [r["scenario_id"] for r in rows[1:]] == ["TC-01", "TC-02", "TC-03", "TC-04"]


def test_the_run_index_says_that_an_interruption_keeps_the_scenarios(bench, tmp_path, monkeypatch):
    """rig pause then waits for one scenario and not for the whole run."""
    index = tmp_path / "campaign/logs/state.json"
    monkeypatch.setenv("BENCH_STATE", str(index))
    monkeypatch.setenv("BENCH_STEP", "p-a")
    bench.run()
    (step,) = json.loads(index.read_text())["steps"]
    assert step["parts"]["scenarios"] == {"plan": [], "done": 4, "current": None, "total": 4, "resumes": True}


def test_a_finished_run_is_not_repeated(bench):
    bench.run()
    bench.out.unlink()
    assert bench.run().returncode == 70 and len(bench.rows()) == 4
    assert len(bench.calls()) == 1


def test_a_finished_folder_with_other_settings_is_refused(bench):
    bench.run()
    done = subprocess.run(bench.args("--", "--short"), capture_output=True, text=True, timeout=60)
    assert done.returncode == 64 and "other settings" in done.stderr
    assert len(bench.calls()) == 1


def test_a_failure_of_the_program_has_no_records(bench):
    (bench.folder / "code").write_text("1")
    assert bench.run().returncode == 1
    assert not bench.out.exists()


def test_another_commit_is_refused(tmp_path):
    bench = Bench(tmp_path, commit="aaaaaaaaa")
    done = bench.run()
    assert done.returncode == 65 and "6092b2e53" in done.stderr and not (bench.folder / "calls.jsonl").exists()


def test_a_missing_program_says_how_to_install_it(bench):
    bench.program.unlink()
    done = bench.run()
    assert done.returncode == 66 and tool_eval.COMMIT in done.stderr
