#!/usr/bin/env python3
"""Count the turns of a tool-call probe JSONL that end with reasoning only.

usage: reasoning_only.py <jsonl> [<jsonl> ...]   prints "reasoning_only N rows M"
A reasoning-only turn is a row that is not correct, stopped with finish_reason "stop" and called no tool: the
model closed the turn inside its thinking (incoai/splash#978 on Qwen4 emits <|endoftext|> there).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def count(rows: list[dict]) -> int:
    return sum(1 for r in rows if not r.get("correct") and r.get("finish_reason") == "stop" and r.get("tool_name") is None)


def read_rows(paths: list[Path]) -> list[dict]:
    return [json.loads(line) for p in paths for line in Path(p).read_text().splitlines() if line.strip()]


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__.splitlines()[2].strip(), file=sys.stderr)
        return 64
    rows = read_rows([Path(a) for a in argv])
    print(f"reasoning_only {count(rows)} rows {len(rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
