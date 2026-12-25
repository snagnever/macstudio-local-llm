#!/usr/bin/env python3
"""Regrade the saved battery answers of December 2026 with the fixed graders of bench2.py.

HumanEval: every answer runs again. LiveCodeBench: only the answers to the problems of
bench2.LCB_INVALID_TESTS run again, because the fix changes no other verdict.
A truncated answer (finish_reason "length") stays wrong, as in bench2.

usage: uv run --python 3.12 --with datasets regrade_battery.py --json results/regrade.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tools" / "local-llm-bench-m4-32gb" / "scripts"))
sys.path.insert(0, str(REPO / "bench" / "lcb-regrade-2026-10" / "scripts"))
import bench2  # noqa: E402
import regrade_all  # noqa: E402


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open() if line.strip()]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", type=Path, required=True)
    ap.add_argument("--jobs", type=int, default=6)
    args = ap.parse_args()
    start = time.time()
    humaneval = {q["dataset_idx"]: q for q in bench2.load_humaneval_questions(164)}
    lcb = regrade_all.load_questions_by_id(set(bench2.LCB_INVALID_TESTS), "release_v6")

    def verdict(job):
        suite, row = job
        if suite == "livecodebench" and row["lcb_question_id"] not in lcb:
            return bool(row["correct"])
        question = humaneval[row["dataset_idx"]] if suite == "humaneval" else lcb[row["lcb_question_id"]]
        return bench2.grade(suite, question, row.get("raw_response") or "", row.get("finish_reason"))[0]

    runs = []
    with ThreadPoolExecutor(args.jobs) as pool:
        for path in sorted(REPO.glob("bench/*-2026-12/results/battery/t1/*/*.jsonl")):
            suite = path.stem
            if suite not in ("humaneval", "livecodebench"):
                continue
            rows = read(path)
            new = list(pool.map(verdict, [(suite, r) for r in rows]))
            key = "dataset_idx" if suite == "humaneval" else "lcb_question_id"
            runs.append({
                "campaign": path.relative_to(REPO).parts[1], "arm": path.parent.name, "suite": suite,
                "n": len(rows), "original": sum(bool(r["correct"]) for r in rows), "regraded": sum(new),
                "to_pass": [r[key] for r, ok in zip(rows, new) if ok and not r["correct"]],
                "to_fail": [r[key] for r, ok in zip(rows, new) if not ok and r["correct"]],
            })
    out = {"python": sys.version.split()[0], "wall_start": start, "wall_end": time.time(), "runs": runs}
    args.json.write_text(json.dumps(out, indent=1) + "\n")
    print("| campaign | arm | suite | original | regraded | to fail |\n|---|---|---|---:|---:|---:|")
    for r in runs:
        print(f"| {r['campaign']} | `{r['arm']}` | {r['suite']} | {r['original']} | {r['regraded']} | {len(r['to_fail'])} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
