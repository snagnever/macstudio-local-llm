#!/usr/bin/env python3
"""Apply the rules of plan.md: does Splash 1.9.2 answer as well as 1.8.2 with the Flash-Next driver (Swift 1.5)?

usage: decide.py [--results DIR]
Writes DIR/decision.md and DIR/decision.json. The limits are from before the run: do not change them after a run.
Exit 0 = pass, 1 = fail, 2 = inconclusive (a second round is necessary), 66 = answers are missing or not valid.
Python 3.9 (the rig's) and no dependency.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "tools/bench"))
import stats  # noqa: E402

OLD, NEW = "s182", "s192"
PARTS = ("lcb-a", "lcb-b", "gpqa")
SUITES = {"livecodebench": ("LiveCodeBench v6, hard", 100), "gpqa": ("GPQA Diamond", 50)}
HARD_SET = REPO / "tools/local-llm-bench-m4-32gb/benchmarks/lcb-hard-100.json"
MAX_NET_LOSS = 7      # of 150 questions
MAX_MORE_CUT = 2      # answers that reach the limit of 131072 tokens
MAX_TOKEN_RATIO = 1.15
MAX_SWAP_GB = 2.0
PASS, FAIL, UNSURE = "PASS", "FAIL", "INCONCLUSIVE"


def load(results: Path, arm: str) -> list[dict]:
    return stats.read([p for p in (results / f"{arm}-{part}.jsonl" for part in PARTS) if p.exists()])


def problems(rows: list[dict], arm: str, hard_ids: set[str]) -> list[str]:
    """What makes the answers of one version not valid."""
    found = []
    for suite, (_, size) in SUITES.items():
        count = sum(r.get("benchmark") == suite for r in rows)
        if count != size:
            found.append(f"{arm}: {count} of {size} answers of {suite}")
    ids = {r.get("lcb_question_id") for r in rows if r.get("benchmark") == "livecodebench"}
    if len(ids) == len(hard_ids) and ids != hard_ids:
        found.append(f"{arm}: the problems are not those of {HARD_SET.name}")
    found += [f"{arm}: {r.get('benchmark')} {r.get('question_num')}: {r['error']}" for r in rows if r.get("error")]
    if any(r.get("reasoning_effort") != "xhigh" for r in rows):
        found.append(f"{arm}: an answer did not run at effort xhigh")
    swap = max((r.get("swap_delta_gb") or 0 for r in rows), default=0)
    if swap > MAX_SWAP_GB:
        found.append(f"{arm}: the swap grew {swap:.1f} GB")
    return found


def decide(old: list[dict], new: list[dict]) -> dict:
    total = stats.compare_answers(old, new)
    loss = total["right_base"] - total["right_cand"]
    if loss > 0 and total["p"] < 0.05:
        quality = FAIL
    else:
        quality = PASS if loss <= MAX_NET_LOSS else UNSURE
    cut = [sum(r.get("finish_reason") == "length" for r in rows) for rows in (old, new)]
    ratio = total["completion_tokens"]["ratio"]
    rules = {"Right answers": quality,
             "Cut answers": PASS if cut[1] <= cut[0] + MAX_MORE_CUT else FAIL,
             "Output tokens": FAIL if ratio[0] > MAX_TOKEN_RATIO and ratio[1] > 1 else PASS}
    verdict = FAIL if FAIL in rules.values() else UNSURE if UNSURE in rules.values() else PASS
    by_suite = {suite: stats.compare_answers(*([r for r in rows if r["benchmark"] == suite] for rows in (old, new)))
                for suite in SUITES}
    both_wrong = sorted(str(key[1]) for key, row in stats.by_question(old).items()
                        if key[0] == "livecodebench" and not stats.is_right(row) and not stats.is_right(stats.by_question(new)[key]))
    return {"verdict": verdict, "rules": rules, "total": total, "suites": by_suite, "cut": cut, "both_wrong_lcb": both_wrong}


def report(d: dict) -> str:
    def line(name: str, c: dict) -> str:
        return (f"| {name} | {c['right_base']} of {c['questions']} | {c['right_cand']} of {c['questions']} | {c['lost']} | {c['won']} "
                f"| {c['p']:.2f} | {c['answers']} |")

    ratio = d["total"]["completion_tokens"]
    out = [f"**{d['verdict']}**: Splash 1.9.2 against 1.8.2, Flash-Next Swift 1.5 `IQ4_XS` (slot 1/c), effort `xhigh`.", "",
           "| Suite | Splash 1.8.2 | Splash 1.9.2 | Lost | Won | p (McNemar) | Reading |", "|---|---:|---:|---:|---:|---:|---|"]
    out += [line(SUITES[s][0], c) for s, c in d["suites"].items()] + [line("**Total**", d["total"])]
    out += ["", "| Rule | Result |", "|---|---|"] + [f"| {name} | {result} |" for name, result in d["rules"].items()]
    out += ["", f"Output tokens: {ratio['base']} to {ratio['cand']}, ratio {ratio['ratio'][0]:.2f} (95% {ratio['ratio'][1]:.2f} to "
                f"{ratio['ratio'][2]:.2f}), {ratio['word']}. Answers cut at the token limit: {d['cut'][0]} and {d['cut'][1]}.",
            "", f"Hard problems that both versions fail ({len(d['both_wrong_lcb'])}): {', '.join(d['both_wrong_lcb']) or 'none'}."]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", type=Path, default=HERE.parent / "results")
    results = parser.parse_args(argv).results
    hard_ids = set(json.loads(HARD_SET.read_text(encoding="utf-8"))["ids"])
    old, new = load(results, OLD), load(results, NEW)
    found = problems(old, OLD, hard_ids) + problems(new, NEW, hard_ids)
    if found:
        print("decide: no decision:\n  " + "\n  ".join(found), file=sys.stderr)
        return 66
    decision = decide(old, new)
    (results / "decision.md").write_text(report(decision), encoding="utf-8")
    (results / "decision.json").write_text(json.dumps(decision, indent=1) + "\n", encoding="utf-8")
    print(report(decision), end="")
    return {PASS: 0, FAIL: 1, UNSURE: 2}[decision["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
