#!/usr/bin/env python3
"""Prompt tokens each turn prefills without cache, in tool-call probe JSONLs (turns 2 and later).

usage: turn_prefill.py <jsonl> [<jsonl> ...] [--out-md P]
One table row per file (named by the file stem): turns, and p50 and p90 of prompt_tokens - cached_tokens.
incoai/splash#947: Splash before 1.7.7 prefills the whole reply again on each Flash-Next turn.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _pct(values: list[float], q: float) -> float:
    """Linear-interpolated percentile of sorted values (the 'inclusive' method)."""
    v = sorted(values)
    pos = (len(v) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def summarize(rows: list[dict]) -> dict:
    uncached = [r["prompt_tokens"] - (r.get("cached_tokens") or 0) for r in rows
                if (r.get("turn") or 0) >= 2 and r.get("prompt_tokens") is not None]
    if not uncached:
        return {"turns": 0, "uncached_p50": None, "uncached_p90": None}
    return {"turns": len(uncached), "uncached_p50": _pct(uncached, 0.5), "uncached_p90": _pct(uncached, 0.9)}


def _fmt(v) -> str:
    if v is None:
        return "–"
    return str(int(v)) if float(v).is_integer() else f"{v:.1f}"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("jsonl", type=Path, nargs="+")
    ap.add_argument("--out-md", type=Path)
    a = ap.parse_args(argv)
    lines = ["| arquivo | turnos | sem cache p50 | sem cache p90 |", "|---|---:|---:|---:|"]
    for p in a.jsonl:
        rows = [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
        s = summarize(rows)
        lines.append(f"| {p.stem} | {s['turns']} | {_fmt(s['uncached_p50'])} | {_fmt(s['uncached_p90'])} |")
    md = "\n".join(lines) + "\n"
    (a.out_md.write_text(md) if a.out_md else print(md, end=""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
