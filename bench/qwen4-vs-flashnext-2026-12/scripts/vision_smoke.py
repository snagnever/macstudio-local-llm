#!/usr/bin/env python3
"""Stage O gate: did an OpenCode session read a PNG and go on?

Pass (exit 0) when all hold:
  * the session log has no "image input is not supported" (the refusal of a --language-only server);
  * the log shows a read of a .png file (an OpenCode "Read <path>.png" tool line);
  * record.json says file_ok, so the session went on and wrote its file after the read.
Exit 1 otherwise, with the failing checks on stderr. Exit 66 when a file is missing.

usage: vision_smoke.py --session-log F --record F
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REFUSAL = "image input is not supported"
PNG_READ = re.compile(r"Read\s+\S*\.png\b", re.IGNORECASE)


def check(log_text: str, record: dict) -> list:
    """The names of the failed checks (empty when the smoke passes)."""
    fails = []
    if REFUSAL in log_text:
        fails.append("image refusal")
    if not PNG_READ.search(log_text):
        fails.append("no png read")
    if not record.get("file_ok"):
        fails.append("no file")
    return fails


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--session-log", type=Path, required=True)
    ap.add_argument("--record", type=Path, required=True)
    a = ap.parse_args(argv)
    for p in (a.session_log, a.record):
        if not p.is_file():
            print(f"vision_smoke: missing {p}", file=sys.stderr)
            return 66
    fails = check(a.session_log.read_text(errors="replace"), json.loads(a.record.read_text()))
    print(json.dumps({"pass": not fails, "fails": fails}))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
