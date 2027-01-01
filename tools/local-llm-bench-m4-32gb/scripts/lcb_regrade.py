#!/usr/bin/env python3
"""Grade stored LiveCodeBench and HumanEval answers again with the present grader of bench2.py. No model runs.

usage: lcb_regrade.py --out DIR [--jobs N] FILE.jsonl...

Use the Python that graded the answers the first time: the answers run with it. For each FILE, a JSONL file of bench2.py with
raw_response, it writes DIR/<same name> with one line per answer: the new result, the original result and the commit of the grader.
It has no tokens, because the stored record has them. The stored files stay as they are. The items whose result changes go to stdout.

Exit 0 all the answers have a result; 64 DIR/<name> is the stored file; 66 the dataset does not have a question.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench2  # noqa: E402


def load_questions(ids: set[str], version: str) -> dict[str, dict]:
    """The fields that the grader reads, for each id. A stored answer can come from any sample, so this does not sample."""
    from huggingface_hub import hf_hub_download
    out = {}
    for name in bench2.LCB_VERSION_FILES[version]:
        path = hf_hub_download(repo_id="livecodebench/code_generation_lite", filename=name, repo_type="dataset", revision=bench2.LCB_REVISION)
        with open(path) as lines:
            for row in map(json.loads, filter(str.strip, lines)):
                if row["question_id"] not in ids:
                    continue
                tests = json.loads(row.get("public_test_cases") or "[]") + bench2._decode_lcb_private_tests(row.get("private_test_cases"))
                out[row["question_id"]] = {
                    "question_id": row["question_id"], "test_cases": tests, "testtype": tests[0].get("testtype", "stdin") if tests else "stdin",
                    "starter_code": row.get("starter_code") or "", "fn_name": json.loads(row.get("metadata") or "{}").get("func_name")}
    return out


def load_humaneval() -> dict[int, dict]:
    return {q["dataset_idx"]: q for q in bench2.load_humaneval_questions(164)}


def key(row: dict) -> tuple:
    """The dataset and the question of a stored answer. A record with no benchmark is from LiveCodeBench."""
    if row.get("benchmark") == "humaneval":
        return "humaneval", row["dataset_idx"]
    return row.get("lcb_version") or "release_v6", row["lcb_question_id"]


def commit() -> str:
    """The commit of the grader. "+changes" when bench2.py is not the committed file."""
    def git(*args):
        return subprocess.run(["git", "-C", str(HERE), *args], capture_output=True, text=True).stdout.strip()
    return (git("log", "-1", "--format=%H", "--", "bench2.py") or "not recorded") + ("+changes" if git("status", "--porcelain", "--", "bench2.py") else "")


def regrade(row: dict, question: dict, grader: str) -> dict:
    start = time.time()
    name = row.get("benchmark") or "livecodebench"
    ok, _, reason = bench2.grade(name, question, row.get("raw_response") or "", row.get("finish_reason"))
    field = "dataset_idx" if name == "humaneval" else "lcb_question_id"
    return {"benchmark": name, "question_num": row.get("question_num"), field: row[field], "correct": bool(ok), "grade_reason": reason,
            "original_correct": bool(row["correct"]), "original_reason": row.get("grade_reason"), "grader": grader,
            "wall_start": start, "wall_end": time.time()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=4)
    a = parser.parse_args(argv)
    same = [str(f) for f in a.files if (a.out / f.name).resolve() == f.resolve()]
    if same:
        print(f"lcb_regrade: --out would replace {', '.join(same)}", file=sys.stderr)
        return 64
    stored = {f: [json.loads(line) for line in f.read_text(encoding="utf-8").split("\n") if line.strip()] for f in a.files}
    wanted: dict[str, set] = {}
    for dataset, i in (key(r) for rows in stored.values() for r in rows):
        wanted.setdefault(dataset, set()).add(i)
    questions = {(dataset, i): q for dataset, ids in wanted.items()
                 for i, q in (load_humaneval() if dataset == "humaneval" else load_questions(ids, dataset)).items()}
    missing = sorted(str(i) for dataset, ids in wanted.items() for i in ids if (dataset, i) not in questions)
    if missing:
        print(f"lcb_regrade: the dataset does not have {', '.join(missing)}", file=sys.stderr)
        return 66
    a.out.mkdir(parents=True, exist_ok=True)
    grader = commit()
    with ThreadPoolExecutor(a.jobs) as pool:
        for path, rows in stored.items():
            new = list(pool.map(lambda r: regrade(r, questions[key(r)], grader), rows))
            (a.out / path.name).write_text("".join(json.dumps(r) + "\n" for r in new), encoding="utf-8")
            print(f"{path.name}: {sum(r['original_correct'] for r in new)} of {len(new)} before, {sum(r['correct'] for r in new)} of {len(new)} now")
            for r in new:
                if r["correct"] != r["original_correct"]:
                    names = {True: "right", False: "wrong"}
                    print(f"  {key(r)[1]}: {names[r['original_correct']]} to {names[r['correct']]} ({r['original_reason']} -> {r['grade_reason']})",
                          flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
