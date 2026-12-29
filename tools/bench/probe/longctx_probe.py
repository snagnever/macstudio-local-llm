#!/usr/bin/env python3
"""Does the model find facts in a full context? 8 questions for each size, with exact answers. Python 3.9 and no dependency.

usage: longctx_probe.py --base-url URL/v1 --model ID --arm A --output F.jsonl --context 131072 262144
                        [--reasoning-effort E] [--temperature T] [--top-p P] [--top-k K] [--min-p M]

The text is a service log that fills 97% of the context, less the room for the answer. It hides 16 ledger records at even
depths from 5% to 95%. The questions are 3 lookups, 3 sums of two records and 2 questions in two steps. All the questions of
a size have the same start, so only the first one pays the cold read.
The text and the questions are the ones of bench/splash-longctx-2026-10, so the results compare with the older campaigns.

First, one request of about 16K tokens measures the characters per token of the model. If the server refuses the first question of a size
with HTTP 400, the probe makes the text 10% smaller, at most two times: read `fill` and `prompt_tokens` in the records.
One JSONL record per question, with "correct" (null when the request failed). `stats.py answers` compares two files.
Exit 3 when a request failed. A wrong answer is not an error.
"""
from __future__ import annotations

import argparse
import random
import re
import sys

from chat_client import add_options, append, ask, settings

ANSWER_ROOM = 8192
FILL = 0.97
ACCOUNTS = ("ORION", "VEGA", "LYRA", "ALTAIR", "DENEB", "RIGEL", "SIRIUS", "CAPELLA", "POLLUX", "CASTOR",
            "SPICA", "ANTARES", "ARCTURUS", "BETELGEUSE", "ALDEBARAN", "REGULUS", "FOMALHAUT", "MIRA",
            "ACHERNAR", "CANOPUS", "PROCYON", "HADAR", "MIMOSA", "ATRIA", "SHAULA", "ELNATH", "MIRFAK",
            "ALNITAK", "BELLATRIX", "SAIPH", "MINTAKA", "ALHENA")
INSTRUCTION = "\n\nAnswer from the ledger records in the log above. End your reply with one line of the form 'ANSWER: <value>'."


def records_and_questions(rng: random.Random) -> tuple[list[tuple[str, int, str]], list[dict]]:
    """The order of the random calls gives the text of the older campaigns. Do not change it."""
    names = rng.sample(ACCOUNTS, 22)
    records, questions = [], []

    def amount() -> int:
        return rng.randint(100, 9999)

    for i in range(3):  # one record each
        a, b, n = names[2 * i], names[2 * i + 1], amount()
        records.append((a, n, b))
        questions.append({"kind": "lookup", "answer": n, "question": f"How many units did account {a} move to account {b}?"})
    for i in range(3):  # two records of the same source
        a, first, second = names[6 + i], amount(), amount()
        records += [(a, first, names[9 + i]), (a, second, names[12 + i])]
        questions.append({"kind": "sum", "answer": first + second,
                          "question": f"What is the total number of units account {a} moved, over all its records?"})
    for i in range(2):  # x sends once to y, and y sends once onward
        x, y, z = names[15 + 3 * i:18 + 3 * i]
        onward = amount()
        records += [(x, amount(), y), (y, onward, z)]
        questions.append({"kind": "hop", "answer": onward, "question": f"Account {x} moved units to exactly one account. "
                                                                       f"How many units did that account move onward?"})
    for _ in range(3):  # extra records between accounts that no question asks about
        a, b = rng.sample(names[9:15], 2)
        records.append((a, amount(), b))
    rng.shuffle(records)
    return records, [{"id": f"q{i:02d}", **q} for i, q in enumerate(questions, 1)]


def build_case(context: int, seed: int = 0, fill: float = FILL, chars_per_token: float = 3.6,
               max_tokens: int = 0) -> tuple[str, list[dict]]:
    """The text of a size and its questions."""
    rng = random.Random(seed)
    records, questions = records_and_questions(rng)
    target = int(int(fill * (context - max(ANSWER_ROOM, max_tokens) - 512)) * chars_per_token)
    lines = ["Service log of the billing cluster. Ledger records are mixed with routine lines.\n\n"]
    size, placed, t = len(lines[0]), 0, 0
    while size < target or placed < len(records):  # a very small context can end before the last record
        if size >= target or placed < len(records) and size >= (0.05 + 0.9 * placed / (len(records) - 1)) * target:
            a, n, b = records[placed]
            line = f"[t+{t:07d}] ledger: {a} moved {n} units to {b}\n"
            placed += 1
        else:
            line = (f"[t+{t:07d}] svc-{rng.randint(1, 64):02d} heartbeat ok latency={rng.randint(2, 900)}ms "
                    f"queue={rng.randint(0, 4000)} region={rng.choice(('eu', 'us', 'ap', 'sa'))}\n")
        lines.append(line)
        size += len(line)
        t += 1
    return "".join(lines), questions


def is_right(text: str, answer: int) -> bool:
    """The last number after "ANSWER:", or of the whole text when the model did not write that word."""
    numbers = re.findall(r"\d[\d,]*", text.rsplit("ANSWER:", 1)[-1])
    return bool(numbers) and int(numbers[-1].replace(",", "")) == answer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_options(parser, max_tokens=4096, timeout=7200)
    parser.add_argument("--context", type=int, nargs="+", required=True, help="the sizes in tokens, the smallest first")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    fields = settings(args)
    common = {"record_type": "longctx", "arm": args.arm, "model_id": args.model, "effort": args.reasoning_effort, "seed": args.seed}

    sample = build_case(16384, seed=99, fill=1.0, chars_per_token=4.0)[0]
    measured = ask(args.base_url, sample, {"model": args.model, "max_tokens": 1}, args.timeout)["record"]
    if not measured["prompt_tokens"]:
        error = measured["error"] or "the server does not tell the tokens of the prompt"
        append(args.output, {**common, "record_type": "calibration", **measured, "error": error})
        print(f"longctx: the first request failed: {error}", file=sys.stderr)
        return 3
    chars_per_token, failed = len(sample) / measured["prompt_tokens"], 0

    for context in args.context:
        fill, rows = FILL, []
        text, questions = build_case(context, args.seed, fill, chars_per_token, args.max_tokens)
        for q in questions:
            got = ask(args.base_url, text + q["question"] + INSTRUCTION, fields, args.timeout)
            started = got["record"]["wall_start"]
            for _ in range(2):
                if rows or got["record"]["http_status"] != 400:
                    break
                fill *= 0.9
                text = build_case(context, args.seed, fill, chars_per_token, args.max_tokens)[0]
                got = ask(args.base_url, text + q["question"] + INSTRUCTION, fields, args.timeout)
            right = None if got["record"]["error"] else is_right(got["content"], q["answer"])
            rows.append({**common, "benchmark": f"longctx-{context}", "case_id": q["id"], "kind": q["kind"], "context": context,
                         "fill": round(fill, 4), "chars_per_token": round(chars_per_token, 3), "answer": q["answer"], "correct": right,
                         "content_tail": got["content"][-300:], **got["record"], "wall_start": started})
            append(args.output, rows[-1])
        wrong = [r["case_id"] for r in rows if r["correct"] is False]
        errors = sum(r["correct"] is None for r in rows)
        failed += errors
        print(f"longctx-{context}: {sum(r['correct'] is True for r in rows)} of {len(rows)} right, prompt {rows[0]['prompt_tokens']} tokens"
              + f", wrong: {', '.join(wrong)}" * bool(wrong) + f", {errors} failed requests" * bool(errors), flush=True)
    return 3 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
