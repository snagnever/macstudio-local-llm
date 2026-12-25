#!/usr/bin/env python3
"""Grade the saved HumanEval and LiveCodeBench answers of the battery again, with the fixed graders of bench2.py.

The graders and the rule of what runs again are the ones of bench/battery-regrade-2026-12 (origin/main): every HumanEval
answer, and the LiveCodeBench answers to the problems of bench2.LCB_INVALID_TESTS. A truncated answer stays wrong.
Writes <out>/<arm>.json, one row per answer. The JSONL files of the battery stay as they are. No model runs.

usage: <python with datasets> run_sandboxed.py $PWD/scripts/regrade_fixed.py --main DIR --out DIR <arm>=<battery folder>...
       <python with datasets> scripts/regrade_fixed.py --own-sandbox --main DIR --out DIR <arm>=<battery folder>...
--main is a copy of origin/main with bench/lcb-regrade-2026-10 and the grader submodule at the commit that main names.
The first form runs each answer in sandbox-grade.sb. --own-sandbox uses the sandbox of the fixed bench2.py instead.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SUITES = ("livecodebench", "humaneval")


def run_in_sandbox_grade(path, stdin=None, timeout=12):
    """In place of bench2.run_isolated: sys.executable is sandbox-grade.sh, which takes the file alone."""
    return subprocess.run([sys.executable, path], input=stdin, capture_output=True, text=True, timeout=timeout)


def choose_sandbox(bench2, own: bool) -> str:
    """Name of the sandbox that isolates the answers. Exit 70 when there is none."""
    sandboxed = Path(sys.executable).name == "sandbox-grade.sh"
    if own and not sandboxed:
        bench2.SANDBOX_ENABLED = True
        return "bench2.run_isolated"
    if sandboxed and not own:
        bench2.run_isolated = run_in_sandbox_grade
        return "sandbox-grade.sb"
    print("no sandbox: start this script with run_sandboxed.py, or pass --own-sandbox without it", file=sys.stderr)
    sys.exit(70)


def regrade(bench2, humaneval: dict, lcb: dict, rows: list, jobs: int) -> list:
    """rows: [(suite, row)]. The answer runs again when its question is in humaneval or lcb."""
    def one(job):
        suite, row = job
        out = {"suite": suite, "dataset_idx": row["dataset_idx"], "old": bool(row["correct"])}
        if suite == "livecodebench" and row["lcb_question_id"] not in lcb:
            return dict(out, new=out["old"], ran=False)
        question = humaneval[row["dataset_idx"]] if suite == "humaneval" else lcb[row["lcb_question_id"]]
        ok, name, reason = bench2.grade(suite, question, row.get("raw_response") or "", row.get("finish_reason"))
        return dict(out, new=bool(ok), ran=True, question=name, reason=reason)
    with ThreadPoolExecutor(jobs) as pool:
        return list(pool.map(one, rows))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("arms", nargs="+", metavar="arm=folder")
    ap.add_argument("--main", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--own-sandbox", action="store_true")
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    tool = a.main / "tools" / "local-llm-bench-m4-32gb"
    sys.path[:0] = [str(tool / "scripts"), str(a.main / "bench" / "lcb-regrade-2026-10" / "scripts")]
    import bench2
    import regrade_all
    sandbox = choose_sandbox(bench2, a.own_sandbox)
    commit = subprocess.run(["git", "-C", str(tool), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    humaneval = {q["dataset_idx"]: q for q in bench2.load_humaneval_questions(164)}
    lcb = regrade_all.load_questions_by_id(set(bench2.LCB_INVALID_TESTS), "release_v6")
    a.out.mkdir(parents=True, exist_ok=True)
    print("| arm | suite | old | fixed | to pass | to fail |\n|---|---|---:|---:|---:|---:|")
    for spec in a.arms:
        arm, folder = spec.split("=", 1)
        start = time.time()
        rows = [(s, json.loads(line)) for s in SUITES
                for line in (Path(folder) / f"{s}.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        got = regrade(bench2, humaneval, lcb, rows, a.jobs)
        out = {"arm": arm, "grader_commit": commit, "sandbox": sandbox, "wall_start": start, "wall_end": time.time(), "rows": got}
        (a.out / f"{arm}.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
        for s in SUITES:
            r = [x for x in got if x["suite"] == s]
            print(f"| {arm} | {s} | {sum(x['old'] for x in r)} | {sum(x['new'] for x in r)} "
                  f"| {sum(x['new'] and not x['old'] for x in r)} | {sum(x['old'] and not x['new'] for x in r)} |", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
