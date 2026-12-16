"""Tests of the measurement tools: splash_usage, script_mix, the probes, matrix_usage and swap_cost.sh."""
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

from qf_helpers import FIXTURES, HERE, SCRIPTS, FakeChat, clean_env, run_script

import ferry_probe
import matrix_usage
import ptbr_probe
import repo_qa
import script_mix
import splash_usage

REPO = HERE.parents[1]
LOG = FIXTURES / "splash-178-requests.log"
SAMPLING_KEYS = ("temperature", "top_p", "top_k", "min_p", "presence_penalty", "frequency_penalty",
                 "repetition_penalty", "reasoning_effort")


def test_usage_reads_effort():
    u = splash_usage.window(LOG, datetime(2026, 12, 9, 13, 30, 0), datetime(2026, 12, 9, 13, 32, 0))
    assert u["calls"] == 7
    assert u["efforts"] == {"absent": 3, "unknown": 2, "xhigh": 2}  # requests 87 and 55 have no Started line
    assert u["input_tokens"] == 772118 and u["output_tokens"] == 2555 and u["cached_tokens"] == 513888


def test_usage_numbers_with_commas():
    u = splash_usage.window(LOG, datetime(2026, 12, 9, 13, 31, 20), datetime(2026, 12, 9, 13, 31, 30))
    assert u == {"calls": 1, "input_tokens": 257727, "cached_tokens": 256640, "output_tokens": 1620,
                 "efforts": {"xhigh": 1}, "started": 0}


def test_usage_window_crosses_midnight(tmp_path):
    log = tmp_path / "s.log"
    log.write_text("\n".join([
        "23:58:00 Started · request 1 · input 10 · cached 0 · effort high · thinking on",
        "23:58:30 Done · request 1 · input 10 · cached 0 · output 5 · TTFT 0.1s",
        "00:00:10 Started · request 2 · input 20 · cached 0 · effort xhigh · thinking on",
        "00:01:00 Done · request 2 · input 20 · cached 4 · output 7 · TTFT 0.1s",
        "00:09:00 Done · request 3 · input 99 · cached 0 · output 99 · TTFT 0.1s", ""]))
    u = splash_usage.window(log, datetime(2026, 12, 9, 23, 57, 0), datetime(2026, 12, 10, 0, 5, 0))
    assert u["calls"] == 2 and u["input_tokens"] == 30 and u["output_tokens"] == 12
    assert u["cached_tokens"] == 4 and u["efforts"] == {"high": 1, "xhigh": 1}


def test_usage_cli():
    r = run_script("splash_usage.py", "--log", str(LOG), "--from", "2026-12-09T13:30:00", "--to", "2026-12-09T13:30:10")
    assert r.returncode == 0 and json.loads(r.stdout)["calls"] == 1


def test_script_mix_counts_cyrillic():
    r = script_mix.rate(["привет", "ação e coração", "日本語", "かな", "한국어", "ok"])
    assert r["texts"] == 6 and r["leaks"] == 4 and r["rate"] == round(4 / 6, 4)
    assert r["by_script"] == {"han": 1, "hangul": 1, "kana": 1, "cyrillic": 1}
    assert script_mix.rate(["ação", "é"])["leaks"] == 0
    assert script_mix.rate([])["rate"] == 0.0


def test_script_mix_cli(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text('{"content": "oi"}\n{"content": "привет"}\n{"content": null}\n')
    r = run_script("script_mix.py", "--jsonl", str(f), "--field", "content")
    assert json.loads(r.stdout)["rate"] == 0.5


def test_ptbr_prompts_30_three_kinds():
    rows = ptbr_probe.load_prompts()
    assert len(rows) == 30 and len({r["id"] for r in rows}) == 30
    for kind in ("livre", "codigo", "resumo"):
        assert sum(r["kind"] == kind for r in rows) == 10
    assert len(ptbr_probe.load_prompts(n=6)) == 6


def test_ptbr_probe_against_fake_server(tmp_path):
    fake = FakeChat(lambda body: "Olá, tudo bem?")
    try:
        out = tmp_path / "ptbr.jsonl"
        r = run_script("ptbr_probe.py", "--base-url", fake.url, "--model", "m", "--out", str(out), "--n", "4")
        assert r.returncode == 0, r.stderr
    finally:
        fake.close()
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    assert len(rows) == 4
    assert {"id", "kind", "content", "reasoning_tokens", "output_tokens"} <= set(rows[0])
    assert rows[0]["content"] == "Olá, tudo bem?" and rows[0]["reasoning_tokens"] == 25
    assert rows[0]["output_tokens"] == 40
    assert fake.bodies[0]["max_tokens"] == 131072


@pytest.mark.parametrize("script,extra", [("ptbr_probe.py", ["--n", "1"]),
                                          ("ferry_probe.py", ["--context", "20000", "--chars-per-token", "4"]),
                                          ("repo_qa.py", ["--context", "300000", "--chars-per-token", "4"])])
def test_probes_send_no_sampling_or_effort(tmp_path, script, extra):
    fake = FakeChat(lambda body: "ANSWER: não consta")
    try:
        r = run_script(script, "--base-url", fake.url, "--model", "m", "--out", str(tmp_path / "o.jsonl"), *extra)
        assert r.returncode == 0, r.stderr
    finally:
        fake.close()
    assert fake.bodies
    for body in fake.bodies:
        assert not [k for k in SAMPLING_KEYS if k in body]
        assert body["max_tokens"] == 131072


def test_ferry_grades_decoy_and_absent():
    _, qs = ferry_probe.build_case(20000, seed=3)
    q1, q2, q3, q4 = qs
    g = ferry_probe.grade(q1, f"It was berth. ANSWER: {q1['decoy']}")
    assert g["decoy_taken"] and not g["correct"] and g["absent_ok"] is None
    g = ferry_probe.grade(q1, f"ANSWER: Berth {q1['answer']}")
    assert g["correct"] and not g["decoy_taken"]
    g = ferry_probe.grade(q2, f"ANSWER: {q2['decoy'].replace('.', ',')} m")  # the superseded draft
    assert g["decoy_taken"] and not g["correct"]
    assert ferry_probe.grade(q2, f"ANSWER: {q2['answer']} m")["correct"]
    assert ferry_probe.grade(q3, "ANSWER: não consta")["absent_ok"] is True
    assert ferry_probe.grade(q4, "ANSWER: The data is not in the report")["absent_ok"] is True
    g = ferry_probe.grade(q4, "ANSWER: 15000 USD")
    assert g["absent_ok"] is False and g["correct"] is False


def test_ferry_report_contents_and_size():
    context, max_tokens = 131072, 32768
    text, qs = ferry_probe.build_case(context, seed=1, max_tokens=max_tokens)
    assert ferry_probe.estimate_tokens(text) <= context - max_tokens - 1024
    for q in qs[:2]:
        assert q["answer"] in text and q["decoy"] in text
    assert text.count("CORRECTION TO PORT NOTICE") == 1
    assert "pilot" not in text and "revenue" not in text
    assert ferry_probe.build_case(20000, seed=1) == ferry_probe.build_case(20000, seed=1)


def test_ferry_probe_end_to_end(tmp_path):
    _, qs = ferry_probe.build_case(20000, seed=0)

    def reply(body):
        q = body["messages"][0]["content"]
        if "which berth" in q.lower():
            return f"ANSWER: {qs[0]['answer']}"
        if "draft" in q.lower().split("\n\n")[-2]:
            return f"ANSWER: {qs[1]['decoy']}"
        return "ANSWER: não consta"
    fake = FakeChat(reply)
    try:
        out = tmp_path / "f.jsonl"
        r = run_script("ferry_probe.py", "--base-url", fake.url, "--model", "m", "--context", "20000",
                       "--max-tokens", "2000", "--out", str(out))
        assert r.returncode == 0, r.stderr
    finally:
        fake.close()
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    assert [r.get("correct") for r in rows[:4]] == [True, False, True, True]
    assert rows[1]["decoy_taken"] is True
    assert rows[4]["record_type"] == "verdict" and rows[4]["absent_ok"] == 2
    assert fake.bodies[0]["max_tokens"] == 1 and fake.bodies[1]["max_tokens"] == 2000  # calibration, then questions
    assert len(fake.bodies) == 5


def test_repo_qa_fits_context():
    spec = repo_qa.load_spec()
    context, max_tokens = 393216, 131072
    package, included = repo_qa.build_package(spec["files"], context, REPO)
    assert included == spec["files"]
    assert repo_qa.estimate_tokens(package) <= context - max_tokens - 1024
    assert 900_000 <= len(package) <= 1_044_480
    small, inc = repo_qa.build_package(spec["files"], 262144, REPO)
    assert len(inc) < len(spec["files"]) and repo_qa.estimate_tokens(small) <= 262144 - max_tokens - 1024


def test_repo_qa_answers_are_in_sources():
    spec = repo_qa.load_spec()
    assert len(spec["questions"]) == 10 and len({q["id"] for q in spec["questions"]}) == 10
    for q in spec["questions"]:
        assert q["source"] in spec["files"][:7]
        text = (REPO / q["source"]).read_text(encoding="utf-8")
        assert all(a in text for a in q["answer"]), q["id"]


def test_repo_qa_grading():
    q = {"answer": ["1200"]}
    assert repo_qa.grade(q, "so\nANSWER: `1,200`") and not repo_qa.grade(q, "ANSWER: 900")
    assert repo_qa.grade({"answer": ["c*-524288-t1.0-yarn2.jsonl"]}, "ANSWER: 'c*-524288-t1.0-yarn2.jsonl'")


def _record(path, pack, harness, task, rep, wall, done=True):
    path.mkdir(parents=True, exist_ok=True)
    stem = f"{pack}-{harness}-{task}-r{rep}"
    (path / f"{stem}.json").write_text(json.dumps({"pack": pack, "harness": harness, "task": task, "rep": rep,
                                                   "wall_s": wall, "task_done": done}))
    return stem


def test_matrix_usage_windows(tmp_path):
    records, logs = tmp_path / "rec", tmp_path / "logs"
    logs.mkdir()
    stem = _record(records, "q8", "claude", "a", 1, 50.0)
    _record(records, "q8", "claude", "b", 1, 10.0, done=False)  # no transcript
    end = datetime(2026, 12, 9, 13, 31, 20)
    (logs / f"{stem}.log").write_text("x")
    os.utime(logs / f"{stem}.log", (end.timestamp(), end.timestamp()))
    data = matrix_usage.build(records, LOG, logs)
    s = data["sessions"][stem]
    assert s["window"] == ["2026-12-09T13:30:20", "2026-12-09T13:31:20"]
    assert s["usage"]["calls"] == 5 and s["usage"]["efforts"]["xhigh"] >= 1
    assert data["sessions"]["q8-claude-b-r1"]["usage"] is None
    assert data["by_pack"]["q8"]["sessions"] == 2 and data["by_pack"]["q8"]["done"] == 1
    out = tmp_path / "u.json"
    r = run_script("matrix_usage.py", "--records", str(records), "--boot-log", str(LOG), "--sessions-logs", str(logs),
                   "--out", str(out))
    assert r.returncode == 0 and json.loads(out.read_text())["by_pack"]["q8"]["calls"] == 5


def _fake_run_arm(tmp, results):
    script = tmp / "fake-run-arm.sh"
    script.write_text(f"""#!/usr/bin/env bash
arm="$1"; tag="${{@: -1}}"
sleep 0.5
echo ">>> $arm-32768-t1.0-$tag: pronto. model_id=x"
sleep 0.3
mkdir -p "{results}"
echo '{{"scenario": "cold", "ttft_ms": 12345.0}}' > "{results}/${{arm}}-32768-t1.0-$tag.jsonl"
""")
    return script


def test_swap_cost_print():
    r = run_script("swap_cost.sh", "--reps", "2", "--print")
    assert r.returncode == 0
    assert "run-arm.sh q8h 32768 --scenarios cold --tag swap1" in r.stdout
    assert "run-arm.sh k2k 32768 --scenarios cold --tag swapk2" in r.stdout
    assert run_script("swap_cost.sh", "--reps", "0").returncode == 64


def test_swap_cost_writes_json(tmp_path):
    results = tmp_path / "results"
    fake = _fake_run_arm(tmp_path, results)
    r = run_script("swap_cost.sh", "--reps", "2", extra_env={"SWAP_RUN_ARM": str(fake), "SWAP_OUT_DIR": str(results),
                                                             "SWAP_LOGS_DIR": str(tmp_path / "logs")})
    assert r.returncode == 0, r.stderr + r.stdout
    data = json.loads((results / "swap-cost.json").read_text())
    assert len(data["reps"]) == 2
    rep = data["reps"][0]
    assert 0.3 <= rep["to_q8h_s"] <= 3 and 0.3 <= rep["back_k2_s"] <= 3 and rep["cold32k_s"] == 12.3
    assert data["median"]["total_s"] == pytest.approx(rep["total_s"], abs=2)
