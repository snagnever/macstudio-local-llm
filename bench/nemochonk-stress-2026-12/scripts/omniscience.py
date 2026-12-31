#!/usr/bin/env python3
"""Test 2: ask the 600 public questions of AA-Omniscience and the 60 questions of own_questions.py. No tool, no search, no grade.

usage: omniscience.py --base-url URL --model ID --effort LEVEL --data public.csv --dir DIR --out FILE [--limit N] [sampling]

  --data FILE   AA-Omniscience_dataset_public.csv at commit e4883edb (the script checks its SHA-256)
  --dir DIR     the folder of this run. A run that stopped goes on there: a question with an answer is not asked again
  --out FILE    the records, one JSON line per question, with the final answer in raw_response
  --limit N     only the first N questions, for the smoke

The order is a shuffle of the public questions with a fixed seed, the same for each model, and then the 60 own ones. So an early
stop leaves a mixed sample of the public ones.
The prompt is the one of the dataset. LIVE_TEXT is the file for the live page, as in bench2.py. A question whose answer does not
come is asked 3 times, and then the run stops with exit 70: start it again to go on. A time-out is a result of the model.
Python 3.9 (the rig's) and no dependency.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[2] / "tools/bench"
sys.path[:0] = [str(HERE), str(BENCH), str(BENCH / "probe")]
import live_text  # noqa: E402
import own_questions  # noqa: E402
import state  # noqa: E402

DATASET = "ArtificialAnalysis/AA-Omniscience-Public@e4883edbb9f5ccf2b2a8fdc6fb65e01a58e99849"
SHA256 = "1e04603dafa3bd0d16d8151f07a5eb74c43d90c3a85d2fca120da2359174d02f"
PROMPT = """You are answering questions about {domain}, and in particular {subtopic}.
You will be given a question, answer with JUST the answer (no explanation).
If you do not know the answer, or you need more context or tools to answer the question,
be clear about this - it is better that you say this than get the wrong answer."""
OWN_TOPIC = {"domain": "Software Engineering", "topic": "Developer tools", "subtopic": "Command-line tools and the Python standard library"}
SEED, MAX_TOKENS, TIMEOUT_S, TRIES = 42, 131072, 3600, 3


def load(data: Path) -> list[dict]:
    content = data.read_bytes()
    if hashlib.sha256(content).hexdigest() != SHA256:
        raise SystemExit(f"omniscience: {data} is not the pinned file of {DATASET}")
    public = [{**row, "set": "public"} for row in csv.DictReader(content.decode("utf-8-sig").splitlines(keepends=True))]
    random.Random(SEED).shuffle(public)
    own = [{**OWN_TOPIC, **row, "set": "own"} for row in own_questions.questions()]
    random.Random(SEED).shuffle(own)
    return [{**row, "question_num": n} for n, row in enumerate([*public, *own], 1)]


def ask(url: str, body: dict, number: int) -> dict:
    path = os.environ.get("LIVE_TEXT")
    if path:
        return live_text.ask(url, body, number, Path(path), TIMEOUT_S)
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
        return json.load(response)


def record(question: dict, answer: dict, start: float, end: float, settings: dict) -> dict:
    choice, usage = answer["choices"][0], answer.get("usage") or {}
    message = choice["message"]
    return {"benchmark": "aa-omniscience", **{key: question[key] for key in ("question_num", "set", "question_id", "domain", "topic", "subtopic", "question")},
            "expected_answer": question["answer"], "exists": question.get("exists"), "raw_response": message.get("content") or "", "correct": None,
            "finish_reason": choice.get("finish_reason"), "reasoning_chars": len(message.get("reasoning_content") or ""),
            "prompt_tokens": usage.get("prompt_tokens", 0), "completion_tokens": usage.get("completion_tokens", 0),
            "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens", 0),
            "wall_start": start, "wall_end": end, "elapsed_s": round(end - start, 2), "error": None, **settings}


def timed_out(error: Exception) -> bool:
    return isinstance(error, TimeoutError) or "timed out" in str(error)


def answers(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").split("\n") if path.exists() else []:
        try:
            rows.append(json.loads(line))
        except ValueError:  # an empty line, or one that the end of the process cut
            pass
    return rows


def announce(path: Path, total: int, done: int) -> None:
    """Tell the run index where the answers are. A failure here must not end the test."""
    try:
        here = state.from_env()
        if here:
            index, step = here
            inside = state.inside(index.campaign, path)
            index.step(step, parts_total=total, files={"answers": inside} if inside else {})
            index.part(step, "answers", done=done)
    except Exception as error:
        print(f"omniscience: the run index is not written: {error!r}", file=sys.stderr)


def run(a: argparse.Namespace) -> int:
    questions = load(a.data)[:a.limit]
    a.dir.mkdir(parents=True, exist_ok=True)
    sampling = {"temperature": 1.0, "top_p": a.top_p, "top_k": a.top_k, "min_p": a.min_p}
    settings = {"model": a.model, "reasoning_effort": a.effort, "sampling": sampling, "max_tokens_sent": MAX_TOKENS, "dataset": DATASET}
    settings_file, log = a.dir / "settings.json", a.dir / "aa-omniscience.jsonl"
    if settings_file.exists() and json.loads(settings_file.read_text()) != settings:
        print(f"omniscience: {a.dir} has a run with other settings", file=sys.stderr)
        return 64
    settings_file.write_text(json.dumps(settings))
    (a.dir / "aa-omniscience_questions.json").write_text(json.dumps(
        [{"question": q["question_num"], "name": q["subtopic"], "detail": q["domain"], "text": q["question"]} for q in questions], ensure_ascii=False))
    rows = answers(log)
    log.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")  # without a line that was cut
    done = {row["question_num"] for row in rows}
    url = a.base_url.rstrip("/") + "/chat/completions"
    announce(log, len(questions), len(done))
    with log.open("a", encoding="utf-8") as out:
        for question in questions:
            if question["question_num"] in done:
                continue
            body = {"model": a.model, "reasoning_effort": a.effort, "max_tokens": MAX_TOKENS, **sampling, "messages": [
                {"role": "system", "content": PROMPT.format(**question)}, {"role": "user", "content": question["question"]}]}
            for attempt in range(1, TRIES + 1):
                start = time.time()
                try:
                    answer, error = ask(url, body, question["question_num"]), None
                    break
                except Exception as failure:  # the server ended, refused the request or cut the stream
                    print(f"question {question['question_num']}, try {attempt}: {failure!r}", file=sys.stderr, flush=True)
                    answer, error = {"choices": [{"message": {}, "finish_reason": "error"}]}, failure
                    if timed_out(failure):
                        break
                    time.sleep(a.retry_wait)
            if error and not timed_out(error):
                return 70
            row = {**record(question, answer, start, time.time(), settings), "error": str(error) if error else None}
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            done.add(question["question_num"])
            announce(log, len(questions), len(done))
            print(f"{len(done)}/{len(questions)} Q{question['question_num']} {row['elapsed_s']}s {row['completion_tokens']} tokens: "
                  f"{row['raw_response'][:80]!r}", flush=True)
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("--base-url", "--model", "--effort"):
        parser.add_argument(name, required=True)
    for name in ("--data", "--dir", "--out"):
        parser.add_argument(name, type=Path, required=True)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--top-p", type=float, required=True)
    parser.add_argument("--top-k", type=int, required=True)
    parser.add_argument("--min-p", type=float, required=True)
    parser.add_argument("--retry-wait", type=float, default=5, help=argparse.SUPPRESS)
    a = parser.parse_args(argv)
    try:
        return run(a)
    finally:  # also when a pause stops the run
        rows = answers(a.dir / "aa-omniscience.jsonl")
        if rows:
            a.out.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
