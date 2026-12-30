#!/usr/bin/env python3
"""Test 0, step 2: compare the prompts of the server with those of mistral_common, the tokenizer that Mistral publishes.

usage: uv run --with mistral-common==1.13.1 template_compare.py --rendered FILE --tekken FILE --out REPORT.md

A case passes when the tokens are equal, or when the only difference is white space. Exit 1: a case failed, and the gate of
the plan stops the campaign.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
from template_cases import CASES, OPTIONS  # noqa: E402


def verdict(server: list[int], reference: list[int], text: Callable[[list[int]], str]) -> str:
    if server == reference:
        return "equal"
    bare = [re.sub(r"\s+", "", text(tokens)) for tokens in (server, reference)]
    return "white space" if bare[0] == bare[1] else "different"


def differences(server: list[int], reference: list[int], text: Callable[[list[int]], str], limit: int = 5) -> list[str]:
    changes = [op for op in difflib.SequenceMatcher(None, server, reference, autojunk=False).get_opcodes() if op[0] != "equal"]
    lines = [f"place {i1}: server {text(server[i1:i2])!r}, mistral_common {text(reference[j1:j2])!r}" for _, i1, i2, j1, j2 in changes[:limit]]
    return lines + ([f"and {len(changes) - limit} more"] if len(changes) > limit else [])


def counted(row: dict) -> object:
    count = row["count"]
    return next((count[key] for key in ("input_tokens", "prompt_tokens", "tokens", "count", "total_tokens") if key in count), None)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rendered", type=Path, required=True)
    parser.add_argument("--tekken", required=True)
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args(argv)

    import mistral_common
    from mistral_common.protocol.instruct.request import ChatCompletionRequest
    from mistral_common.tokens.tokenizers.base import SpecialTokenPolicy
    from mistral_common.tokens.tokenizers.mistral import MistralTokenizer

    tokenizer = MistralTokenizer.from_file(a.tekken)
    inner = tokenizer.instruct_tokenizer.tokenizer

    def text(tokens: list[int]) -> str:
        return inner.decode(tokens, special_token_policy=SpecialTokenPolicy.KEEP)

    rows = {row["case"]: row for row in map(json.loads, a.rendered.read_text(encoding="utf-8").splitlines())}
    missing = (CASES.keys() | OPTIONS.keys()) - rows.keys()
    if missing:
        print(f"no prompt of the server for {sorted(missing)}", file=sys.stderr)
        return 65
    table, notes, failed = [], [], []
    for name, request in {**CASES, **OPTIONS}.items():
        wanted = ChatCompletionRequest.from_openai(messages=request["messages"], tools=request.get("tools"), reasoning_effort="high")
        reference, server = tokenizer.encode_chat_completion(wanted).tokens, rows[name]["tokens"]
        found = verdict(server, reference, text)
        if counted(rows[name]) != len(server):
            notes.append(f"- **{name}:** the chat endpoint counts {counted(rows[name])} tokens, and the prompt has {len(server)}.")
            found = "different" if name in CASES else found
        if name in CASES and found == "different":
            failed.append(name)
        table.append(f"| {name} | {len(server)} | {len(reference)} | {found} |{'' if name in CASES else ' (not a part of the gate)'}")
        if found != "equal":
            notes += [f"- **{name}:** {line}" for line in differences(server, reference, text)]
    report = ["# Test 0: the chat template of Splash 1.9.3 against `mistral_common`", "",
              f"**Gate: {'FAILED, ' + ', '.join(failed) if failed else 'passed'}.** NemoChonk-Nano base, effort `high`, "
              f"`mistral_common` {mistral_common.__version__}, `tekken.json` of the model repository.", "",
              "The server makes the prompt of each conversation, and `mistral_common` makes the same one. The table compares the token ids.", "",
              "| conversation | tokens, server | tokens, `mistral_common` | result |", "|---|---:|---:|---|",
              *[line.replace("| (not a part of the gate)", "(not a part of the gate) |") for line in table]]
    if notes:
        report += ["", "**Differences:**", "", *notes]
    a.out.write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
