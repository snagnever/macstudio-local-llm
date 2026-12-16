#!/usr/bin/env python3
"""Compare the battery and the tool calls of two arms, question by question.

usage: compare_quality.py [--stage table|q5] [--results DIR]
  table  t8k (Q8_0 table) against k2k (IQ4_NL table)      writes DIR/quality.md and DIR/quality.json
  q5     t5k (Q5_K_L) against t8k, whose answers come from stage table      writes DIR/quality-q5.md and .json
Exit 0 = pass, 1 = fail, 66 = a probe is missing or incomplete. Python 3.9 stdlib (the rig's).
The rules are in plan.md: at most 5 fewer right answers of 264 and 3 per suite, and tool calls >= base - 1.
HumanEval uses the grader's strict score here; regrade_humaneval.py gives the score with the prompt's imports.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

CAMP = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "less_thinking_summarize", CAMP.parent / "qwen4-less-thinking-2026-12" / "scripts" / "summarize.py")
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)
STAGES = {"table": ("k2k", "t8k", "quality"), "q5": ("t8k", "t5k", "quality-q5")}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", type=Path, default=CAMP / "results")
    ap.add_argument("--stage", choices=sorted(STAGES), default="table")
    a = ap.parse_args(argv)
    results = a.results
    base, cand, out_name = STAGES[a.stage]
    rows = {a: S.load_battery(results, a) for a in (base, cand)}
    tools = {a: S.toolcall(results, a) for a in (base, cand)}
    if not all(rows.values()):
        print(f"compare_quality: no battery for {base} or {cand} in {results}", file=sys.stderr)
        return 66
    c = S.compare(rows[base], rows[cand])
    v = S.verdict(c, tools[cand], tools[base])
    checks = {"quality": v["quality"], "toolcall": v["toolcall"]}
    out = ["| arm | GPQA | LiveCodeBench | HumanEval | output tokens | minutes | cut | tool calls |",
           "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for a in (base, cand):
        s, t = S.arm_stats(rows[a]), tools[a]
        score = " | ".join(f"{s['right'][x]}/{s['answered'][x]}" for x in ("gpqa", "livecodebench", "humaneval"))
        calls = f"{t['right']}/{t['sessions']}" if t else "—"
        out.append(f"| `{a}` | {score} | {s['out_total']} | {s['minutes']:.0f} | {s['truncated']} | {calls} |")
    word = {True: "pass", False: "fail", None: "incomplete"}
    out += ["", f"Pairs: {c['pairs']}. {cand} lost {c['lost']} and won {c['won']} (McNemar p = {c['p']:.2f}). "
                f"Output tokens {cand}/{base}: {c['out'][0]:.2f} ({c['out'][1]:.2f}-{c['out'][2]:.2f}).",
            "", "VERDICT: " + ", ".join(f"{k} {word[x]}" for k, x in checks.items())]
    doc = "\n".join(out) + "\n"
    (results / f"{out_name}.md").write_text(doc, encoding="utf-8")
    (results / f"{out_name}.json").write_text(json.dumps(dict(c, checks=checks), indent=1) + "\n", encoding="utf-8")
    print(doc, end="")
    if None in checks.values():
        return 66
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
