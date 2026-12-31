#!/usr/bin/env python3
"""Grade the answers of test 2 with GPT-6.1 Terra, through Codex and the ChatGPT login. It does not use the rig.

usage: judge.py --out GRADES.jsonl ANSWERS.jsonl...      the files of omniscience.py, whose names start with the arm

One call per answer, at most 4 at the same time. The judge sees the question, the reference answer and the final answer: not the
model, not the thinking, and no tool. The order is a shuffle of all the arms. The prompt, grader-prompt.txt, is the one of the
dataset with the corrections of Epoch AI (https://epoch.ai/benchmarks/aa-omniscience/review, appendix B).

Two cases need no call: an empty answer is "not attempted", and an answer with the same text to the same question gets the same grade.
A reply with a tool call, or with no grade, is not valid and is asked again. Start the script again to go on: an answer with a
grade is not sent again. The model and the version of Codex never change inside one file.
Exit 0 all graded, 65 another version of Codex, 70 some answers have no grade, 75 the limit of the subscription: go on later.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Optional

HERE = Path(__file__).resolve().parent
CODEX = os.environ.get("CODEX_BIN", "/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex")
MODEL, EFFORT, PARALLEL, TRIES, TIMEOUT_S, SEED = "gpt-6.1-terra", "xhigh", 4, 3, 300, 42
GRADES = {"A": "correct", "B": "wrong", "C": "partial", "D": "not attempted"}
SCHEMA = {"type": "object", "properties": {"grade": {"type": "string", "enum": list(GRADES)}}, "required": ["grade"], "additionalProperties": False}
DISABLE = ("shell_tool", "unified_exec", "plugins", "apps", "hooks", "memories", "browser_use", "browser_use_external", "in_app_browser",
           "computer_use", "multi_agent", "image_generation", "goals", "view_image", "tool_suggest", "skill_mcp_dependency_install")
LIMIT_WORDS = ("usage limit", "rate limit", "quota", "too many requests", "429")


class Limit(Exception):
    """Codex refuses because of the limit of the subscription."""


def command(schema: Path) -> list[str]:
    options = [word for name in DISABLE for word in ("--disable", name)]
    return [CODEX, "exec", "--json", "--ephemeral", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check", "-s", "read-only",
            "-m", MODEL, "-c", f'model_reasoning_effort="{EFFORT}"', "-c", "project_doc_max_bytes=0", "-c", 'web_search="disabled"',
            *options, "--output-schema", str(schema), "-"]


def prompt(row: dict) -> str:
    text = (HERE / "grader-prompt.txt").read_text(encoding="utf-8")
    head, _, tail = text.rpartition("Question: {question}")  # an answer can have braces, so this is not str.format
    fields = f"Question: {row['question']}" + tail.replace("{target}", row["expected_answer"], 1).replace("{predicted_answer}", row["raw_response"].strip(), 1)
    return head + fields


def read_reply(output: str) -> dict:
    """The grade and the tokens of one call. "error" says why the reply is not valid."""
    grade, usage, tools, problems = None, {}, [], []
    for line in output.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        item = event.get("item") or {}
        if event.get("type") == "turn.completed":
            usage = event.get("usage") or {}
        elif event.get("type") in ("error", "turn.failed"):
            problems.append(json.dumps(event.get("error") or event.get("message") or event))
        elif event.get("type") == "item.completed":
            if item.get("type") == "agent_message":
                try:
                    grade = json.loads(item["text"])["grade"]
                except (ValueError, KeyError, TypeError):
                    problems.append("the reply has no grade")
            elif item.get("type") not in ("reasoning", "error"):
                tools.append(item.get("type"))
    if any(word in problem.lower() for problem in problems for word in LIMIT_WORDS):
        raise Limit(problems[0][:300])
    error = f"tool call: {tools}" if tools else None if grade in GRADES else (problems or ["no reply"])[0][:300]
    return {"grade": None if error else GRADES[grade], "error": error, "prompt_tokens": usage.get("input_tokens", 0),
            "completion_tokens": usage.get("output_tokens", 0), "reasoning_tokens": usage.get("reasoning_output_tokens", 0)}


def ask(row: dict, version: str) -> dict:
    start = time.time()
    with tempfile.TemporaryDirectory() as folder:  # an empty one for the call: Codex has no file to read
        with tempfile.NamedTemporaryFile("w", suffix=".json") as schema:
            json.dump(SCHEMA, schema)
            schema.flush()
            try:
                done = subprocess.run(command(Path(schema.name)), input=prompt(row), capture_output=True, text=True, cwd=folder, timeout=TIMEOUT_S)
                reply = read_reply(done.stdout)
                if reply["error"] == "no reply":
                    if any(word in done.stderr.lower() for word in LIMIT_WORDS):
                        raise Limit(done.stderr[-300:])
                    reply["error"] = f"exit {done.returncode}: {done.stderr[-200:]}"
            except subprocess.TimeoutExpired:
                reply = {"grade": None, "error": "timed out", "prompt_tokens": 0, "completion_tokens": 0, "reasoning_tokens": 0}
    return {**reply, "judge": MODEL, "judge_effort": EFFORT, "codex": version, "wall_start": start, "wall_end": time.time()}


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line.strip()] if path.exists() else []


def answers(paths: list[Path]) -> list[dict]:
    return [{**row, "arm": path.name.split("-")[0]} for path in paths for row in read(path)]


def key(row: dict) -> tuple:
    return row["arm"], row["question_num"]


def grade_all(rows: list[dict], out: Path, version: str, parallel: int = PARALLEL) -> int:
    old = read(out)
    others = {row["codex"] for row in old if row.get("codex")} - {version}
    if others:
        print(f"judge: {out} has grades of {sorted(others)}, and this is {version}", file=sys.stderr)
        return 65
    done = {key(row) for row in old}
    same = {(row["question_num"], row["answer"]): row["grade"] for row in old}
    todo = [row for row in rows if key(row) not in done]
    random.Random(SEED).shuffle(todo)
    lock, stop, missing = threading.Lock(), threading.Event(), []

    groups: dict[tuple, list[dict]] = {}
    for row in todo:
        groups.setdefault((row["question_num"], row["raw_response"].strip()), []).append(row)

    def write(row: dict, reply: dict) -> None:
        out_file.write(json.dumps({"arm": row["arm"], "question_num": row["question_num"], "set": row["set"], "question_id": row["question_id"],
                                   "answer": row["raw_response"].strip(), **reply}, ensure_ascii=False) + "\n")
        out_file.flush()

    def one(group: list[dict]) -> None:
        first, text = group[0], group[0]["raw_response"].strip()
        without_call = {"error": None, "prompt_tokens": 0, "completion_tokens": 0, "reasoning_tokens": 0}
        if not text:
            reply = {"grade": "not attempted", "by": "empty answer", **without_call}
        elif (first["question_num"], text) in same:
            reply = {"grade": same[first["question_num"], text], "by": "same answer", **without_call}
        else:
            for _ in range(TRIES):
                if stop.is_set():
                    return
                try:
                    reply = ask(first, version)
                except Limit as limit:
                    if not stop.is_set():
                        print(f"judge: {limit}", file=sys.stderr)
                    stop.set()
                    return
                if not reply["error"]:
                    break
                with lock:
                    print(f"{first['question_num']}: {reply['error']}", file=sys.stderr, flush=True)
            else:
                missing.append(first)
                return
        with lock:
            write(first, reply)
            for row in group[1:]:
                write(row, {"grade": reply["grade"], "by": reply["by"] if not text else "same answer", **without_call})

    with out.open("a", encoding="utf-8") as out_file, ThreadPoolExecutor(parallel) as pool:
        list(pool.map(one, groups.values()))
    if stop.is_set():
        return 75
    return 70 if missing else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("answers", type=Path, nargs="+")
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args(argv)
    version = subprocess.run([CODEX, "--version"], capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL).stdout.strip()
    rows = answers(a.answers)
    code = grade_all(rows, a.out, version)
    print(f"judge: {len(read(a.out))} of {len(rows)} answers have a grade ({version})")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
