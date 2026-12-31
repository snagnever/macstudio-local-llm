#!/usr/bin/env python3
"""Does the model stay in Portuguese? 30 prompts, and the letters of other alphabets in each answer. Python 3.9 and no dependency.

usage: portuguese_probe.py --base-url URL/v1 --model ID --arm A --output F.jsonl
                           [--reasoning-effort E] [--temperature T] [--top-p P] [--top-k K] [--min-p M]

The prompts (prompts/ptbr-30.jsonl) are 10 free texts, 10 explanations of code and 10 summaries, in Brazilian Portuguese.
An answer is wrong when it has one Chinese, Korean, Japanese or Cyrillic letter. The rule of the slot campaigns is at most 1 of 30.
Arabic letters are in `foreign_letters` too, but they do not make an answer wrong: the older counts did not see them. The
last line shows their number apart. The thinking is not read. Foreign words in Latin letters are not found.

One JSONL record per prompt, with the whole answer. "correct" is null when there is no answer. `stats.py answers` compares two files.
Exit 3 when a request failed.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from chat_client import add_options, append, ask, settings

PROMPTS = Path(__file__).resolve().parent / "prompts" / "ptbr-30.jsonl"
ALPHABETS = {
    "han": re.compile("[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002ebef]"),
    "hangul": re.compile("[\u1100-\u11ff\u3130-\u318f\ua960-\ua97f\uac00-\ud7af\ud7b0-\ud7ff]"),
    "kana": re.compile("[\u3040-\u309f\u30a0-\u30ff\u31f0-\u31ff\uff65-\uff9f]"),
    "cyrillic": re.compile("[\u0400-\u052f\u1c80-\u1c8f\u2de0-\u2dff\ua640-\ua69f]"),
    "arabic": re.compile("[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufefc]"),
}
NOT_IN_THE_RULE = {"arabic"}


def foreign_letters(text: str) -> dict[str, int]:
    """The number of letters of each other alphabet in the text."""
    found = {name: len(letters.findall(text)) for name, letters in ALPHABETS.items()}
    return {name: n for name, n in found.items() if n}


def prompts() -> list[dict]:
    return [json.loads(line) for line in PROMPTS.read_text(encoding="utf-8").splitlines()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_options(parser, max_tokens=131072, timeout=3600)
    args = parser.parse_args(argv)
    rows = []
    for prompt in prompts():
        got = ask(args.base_url, prompt["prompt"], settings(args), args.timeout)
        found = foreign_letters(got["content"])
        rows.append({"record_type": "portuguese", "benchmark": "portuguese-leak", "case_id": prompt["id"], "kind": prompt["kind"],
                     "arm": args.arm, "model_id": args.model, "effort": args.reasoning_effort,
                     "correct": not found.keys() - NOT_IN_THE_RULE if got["content"].strip() else None,
                     "foreign_letters": found, "content": got["content"], **got["record"]})
        append(args.output, rows[-1])
    answers = [r for r in rows if r["correct"] is not None]
    wrong = sum(not r["correct"] for r in answers)
    arabic = sum(r["correct"] and bool(r["foreign_letters"]) for r in answers)
    print(f"portuguese-leak: {wrong} of {len(answers)} answers with foreign letters (rule: at most 1 of 30)"
          + f", {arabic} more with Arabic only" * bool(arabic) + f", {len(rows) - len(answers)} without an answer" * (len(answers) < len(rows)))
    return 3 if any(r["error"] for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
