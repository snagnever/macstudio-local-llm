#!/usr/bin/env python3
"""Share of answers that contain Han, Hangul, Kana or Cyrillic characters (the leak count of yi-sudo/qwen4-langfix).

A text is a leak when it has at least one such character. Brazilian Portuguese letters (ç, ã, é, ...) never count.
rate() returns {"texts", "leaks", "rate", "by_script", "chars"}: by_script is the number of texts with each script,
chars the number of characters of each script.

usage: script_mix.py --jsonl F [--jsonl F ...] --field K    texts from one field of JSONL rows (non-strings skipped)
       script_mix.py --text-glob G                         one text per file
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from pathlib import Path
from typing import Optional

SCRIPTS = {
    "han": re.compile("[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002ebef]"),
    "hangul": re.compile("[\u1100-\u11ff\u3130-\u318f\ua960-\ua97f\uac00-\ud7af\ud7b0-\ud7ff]"),
    "kana": re.compile("[\u3040-\u309f\u30a0-\u30ff\u31f0-\u31ff\uff65-\uff9f]"),
    "cyrillic": re.compile("[\u0400-\u052f\u1c80-\u1c8f\u2de0-\u2dff\ua640-\ua69f]"),
}


def scripts_in(text: str) -> dict:
    return {name: len(rx.findall(text)) for name, rx in SCRIPTS.items() if rx.search(text)}


def rate(texts: list[str]) -> dict:
    by_script = {name: 0 for name in SCRIPTS}
    chars = {name: 0 for name in SCRIPTS}
    leaks = 0
    for text in texts:
        found = scripts_in(text)
        leaks += bool(found)
        for name, n in found.items():
            by_script[name] += 1
            chars[name] += n
    return {"texts": len(texts), "leaks": leaks, "rate": round(leaks / len(texts), 4) if texts else 0.0,
            "by_script": by_script, "chars": chars}


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--jsonl", type=Path, action="append", default=[])
    ap.add_argument("--field")
    ap.add_argument("--text-glob")
    a = ap.parse_args(argv)
    if bool(a.jsonl) == bool(a.text_glob) or (a.jsonl and not a.field):
        ap.error("give --jsonl with --field, or --text-glob")
    if a.jsonl:
        rows = [json.loads(line) for p in a.jsonl for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
        texts = [r[a.field] for r in rows if isinstance(r.get(a.field), str)]
    else:
        texts = [Path(p).read_text(encoding="utf-8", errors="replace") for p in sorted(glob.glob(a.text_glob))]
    print(json.dumps(rate(texts)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
