import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tbench  # noqa: E402

RUN = ["run", "--base-url", "http://127.0.0.1:1/v1", "--model", "m", "--job", "j", "--effort", "high", "--print",
       "--sampling", '{"temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0}']


def words(capsys, folder, *more):
    assert tbench.main([*RUN, "--jobs-dir", str(folder), *more]) == 0
    return json.loads(capsys.readouterr().out)


def test_the_command_has_the_protocol_and_the_sampling(capsys, tmp_path):
    line = words(capsys, tmp_path, "--task", "fix-git", "--task", "db-wal-recovery")
    assert line[:2] == ["harbor", "run"] and "openai/m" in line and "reasoning_effort=high" in line and "temperature=1.0" in line
    call = next(word for word in line if word.startswith("llm_call_kwargs="))
    assert json.loads(call.split("=", 1)[1]) == {"top_p": 0.95, "extra_body": {"top_k": 20, "min_p": 0}}
    assert [line[i + 1] for i, word in enumerate(line) if word == "-i"] == ["terminal-bench/fix-git", "terminal-bench/db-wal-recovery"]
    assert "-i" not in words(capsys, tmp_path)


def test_a_job_that_exists_goes_on(capsys, tmp_path):
    (tmp_path / "j").mkdir()
    (tmp_path / "j/config.json").write_text("{}")
    assert words(capsys, tmp_path) == ["harbor", "jobs", "resume", "-p", str(tmp_path / "j")]


def test_export_writes_one_record_per_task(tmp_path):
    def task(name, **fields):
        (tmp_path / "job" / f"{name}__x").mkdir(parents=True)
        (tmp_path / "job" / f"{name}__x/result.json").write_text(json.dumps(
            {"started_at": "2026-12-01T00:00:00Z", "finished_at": "2026-12-01T00:03:00Z", **fields}))
    task("b", exception_info={"exception_type": "AgentTimeoutError"})
    task("a", task_id={"ref": "sha256:1"}, task_checksum="2", verifier_result={"rewards": {"reward": 1.0}},
         agent_result={"n_input_tokens": 10, "n_cache_tokens": 8, "n_output_tokens": 3, "metadata": {"n_episodes": 2, "api_request_times_msec": [1000, 3000]}})
    assert tbench.main(["export", "--job-dir", str(tmp_path / "job"), "--out", str(tmp_path / "out/r.jsonl")]) == 0
    a, b = [json.loads(line) for line in (tmp_path / "out/r.jsonl").read_text().splitlines()]
    assert (a["task"], a["correct"], a["prompt_tokens"], a["completion_tokens"], a["median_request_s"]) == ("a", True, 10, 3, 2.0)
    assert a["wall_end"] - a["wall_start"] == 180 and a["total_min"] == 3.0
    assert (a["task_ref"], a["task_checksum"], b["task_ref"]) == ("sha256:1", "2", None)
    assert (b["correct"], b["timeout"], b["requests"]) == (False, True, 0)


def test_export_with_no_task_fails(tmp_path):
    assert tbench.main(["export", "--job-dir", str(tmp_path), "--out", str(tmp_path / "r.jsonl")]) == 1
