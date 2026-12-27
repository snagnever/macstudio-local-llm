#!/usr/bin/env python3
"""Apply the rules of plan.md: does Splash 1.9.2 answer as well as the recorded battery of the Flash-Next driver (Swift 1.5)?

usage: decide.py [--results DIR]
The base is the battery of the driver on Splash 1.8.2 (arm t8k, 2026-12-17) with the fixed graders of battery-regrade-2026-12.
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

BASE_CAMPAIGN, BASE_ARM = "flashnext-ngram-q8-2026-12", "t8k"
BASE = REPO / "bench" / BASE_CAMPAIGN / "results/battery/t1" / BASE_ARM
REGRADE = REPO / "bench/battery-regrade-2026-12/results/regrade.json"
SUITES = {"humaneval": ("HumanEval", 164), "gpqa": ("GPQA Diamond", 50), "livecodebench": ("LiveCodeBench v6", 50)}
MAX_NET_LOSS = 5        # of 264 questions, the rule of the earlier batteries of the driver
MAX_SUITE_LOSS = 3
MAX_MORE_CUT = 2        # answers that reach the limit of 131072 tokens
MAX_TOKEN_RATIO = 1.15
MAX_SWAP_GB = 2.0
PASS, FAIL, UNSURE = "PASS", "FAIL", "INCONCLUSIVE"


def load_base() -> list[dict]:
    """The recorded answers, with the verdicts of the fixed graders."""
    rows = stats.read([BASE / f"{suite}.jsonl" for suite in SUITES])
    runs = json.loads(REGRADE.read_text(encoding="utf-8"))["runs"]
    for run in (r for r in runs if (r["campaign"], r["arm"]) == (BASE_CAMPAIGN, BASE_ARM)):
        for row in rows:
            question = row["dataset_idx"] if run["suite"] == "humaneval" else row["lcb_question_id"]
            if row["benchmark"] == run["suite"] and question in run["to_pass"] + run["to_fail"]:
                row["correct"] = question in run["to_pass"]
    return rows


def load_new(results: Path) -> list[dict]:
    return stats.read([p for p in (results / f"s192-{suite}.jsonl" for suite in SUITES) if p.exists()])


def problems(base: list[dict], new: list[dict]) -> list[str]:
    """What makes the answers of Splash 1.9.2 not valid."""
    found = []
    for suite, (_, size) in SUITES.items():
        mine, theirs = ([r for r in rows if r.get("benchmark") == suite] for rows in (new, base))
        if len(mine) != size:
            found.append(f"{len(mine)} of {size} answers of {suite}")
        elif stats.by_question(mine).keys() != stats.by_question(theirs).keys():
            found.append(f"the questions of {suite} are not those of the base")
    found += [f"{r.get('benchmark')} {r.get('question_num')}: {r['error']}" for r in new if r.get("error")]
    if any(r.get("reasoning_effort") != "xhigh" for r in new):
        found.append("an answer did not run at effort xhigh")
    if any(r.get("max_tokens_sent") != 131072 for r in new):
        found.append("an answer did not have the limit of 131072 tokens")
    swap = max((r.get("swap_delta_gb") or 0 for r in new), default=0)
    if swap > MAX_SWAP_GB:
        found.append(f"the swap grew {swap:.1f} GB")
    return found


def loss(c: dict) -> int:
    return c["right_base"] - c["right_cand"]


def decide(base: list[dict], new: list[dict]) -> dict:
    total = stats.compare_answers(base, new)
    suites = {suite: stats.compare_answers(*([r for r in rows if r["benchmark"] == suite] for rows in (base, new)))
              for suite in SUITES}
    if any(loss(c) > 0 and c["p"] < 0.05 for c in (total, *suites.values())):
        quality = FAIL
    elif loss(total) <= MAX_NET_LOSS and all(loss(c) <= MAX_SUITE_LOSS for c in suites.values()):
        quality = PASS
    else:
        quality = UNSURE
    cut = [sum(r.get("finish_reason") == "length" for r in rows) for rows in (base, new)]
    ratio = total["completion_tokens"]["ratio"]
    rules = {"Right answers": quality,
             "Cut answers": PASS if cut[1] <= cut[0] + MAX_MORE_CUT else FAIL,
             "Output tokens": FAIL if ratio[0] > MAX_TOKEN_RATIO and ratio[1] > 1 else PASS}
    verdict = FAIL if FAIL in rules.values() else UNSURE if UNSURE in rules.values() else PASS
    old, now = stats.by_question(base), stats.by_question(new)
    differing = {name: [f"{k[0]} {k[1]}" for k in sorted(old, key=str) if (stats.is_right(old[k]), stats.is_right(now[k])) == pair]
                 for name, pair in (("lost", (True, False)), ("won", (False, True)))}
    return {"verdict": verdict, "rules": rules, "total": total, "suites": suites, "cut": cut, "differing": differing}


def report(d: dict) -> str:
    def line(name: str, c: dict) -> str:
        return (f"| {name} | {c['right_base']} of {c['questions']} | {c['right_cand']} of {c['questions']} | {c['lost']} | {c['won']} "
                f"| {c['p']:.2f} | {c['answers']} |")

    tokens = d["total"]["completion_tokens"]
    out = [f"**{d['verdict']}**: Splash 1.9.2 against the recorded battery on 1.8.2 (2026-12-17), Flash-Next Swift 1.5 `IQ4_XS` "
           "(slot 1/c), effort `xhigh`.", "",
           "| Suite | Recorded, Splash 1.8.2 | Splash 1.9.2 | Lost | Won | p (McNemar) | Reading |",
           "|---|---:|---:|---:|---:|---:|---|"]
    out += [line(SUITES[s][0], c) for s, c in d["suites"].items()] + [line("**Total**", d["total"])]
    out += ["", "| Rule | Result |", "|---|---|"] + [f"| {name} | {result} |" for name, result in d["rules"].items()]
    out += ["", f"Output tokens: {tokens['base']} to {tokens['cand']}, ratio {tokens['ratio'][0]:.2f} (95% {tokens['ratio'][1]:.2f} to "
                f"{tokens['ratio'][2]:.2f}), {tokens['word']}. Answers cut at the token limit: {d['cut'][0]} and {d['cut'][1]}.", ""]
    out += [f"Questions {name}: {', '.join(ids) or 'none'}." for name, ids in d["differing"].items()]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", type=Path, default=HERE.parent / "results")
    results = parser.parse_args(argv).results
    base, new = load_base(), load_new(results)
    found = problems(base, new)
    if found:
        print("decide: no decision:\n  " + "\n  ".join(found), file=sys.stderr)
        return 66
    decision = decide(base, new)
    (results / "decision.md").write_text(report(decision), encoding="utf-8")
    (results / "decision.json").write_text(json.dumps(decision, indent=1) + "\n", encoding="utf-8")
    print(report(decision), end="")
    return {PASS: 0, FAIL: 1, UNSURE: 2}[decision["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
