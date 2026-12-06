#!/usr/bin/env python3
"""Share of answers that contain Han, Hangul, Hiragana or Katakana characters.

usage: lang_mix.py --jsonl F [--jsonl F ...] --field K   texts from one field of JSONL rows (null fields skipped)
       lang_mix.py --text-glob G                        one text per file
Prints {"texts": N, "cjk": M, "rate": M/N}. incoai/splash#996: Qwen4 mixes CJK characters into its answers.
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from pathlib import Path

CJK = re.compile("[ᄀ-ᇿ぀-ゟ゠-ヿ㄰-㆏㐀-䶿一-鿿가-힯豈-﫿]")


def has_cjk(text: str) -> bool:
    return CJK.search(text) is not None


def rate(texts: list[str]) -> float:
    return sum(map(has_cjk, texts)) / len(texts) if texts else 0.0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--jsonl", type=Path, action="append", default=[])
    ap.add_argument("--field")
    ap.add_argument("--text-glob")
    a = ap.parse_args(argv)
    if bool(a.jsonl) == bool(a.text_glob) or (a.jsonl and not a.field):
        ap.error("give --jsonl with --field, or --text-glob")
    if a.jsonl:
        rows = [json.loads(line) for p in a.jsonl for line in p.read_text().splitlines() if line.strip()]
        texts = [r[a.field] for r in rows if isinstance(r.get(a.field), str)]
    else:
        texts = [Path(p).read_text(errors="replace") for p in sorted(glob.glob(a.text_glob))]
    print(json.dumps({"texts": len(texts), "cjk": sum(map(has_cjk, texts)), "rate": round(rate(texts), 4)}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
