#!/usr/bin/env python3
"""Draw the 25 problems of lcb-hard-extra-25 with the rules of plan.md, "Teste 1c". No right or wrong answer of ours is read.

usage: select_extra.py --perf performances_generation.json --audit livecodebench-audit-2026.json [--write]

Use the Python of the runner (BENCH_PYTHON in run-arm.sh) and HF_HUB_OFFLINE=1. The two files are public:
  https://raw.githubusercontent.com/LiveCodeBench/livecodebench.github.io/f186ab50/build/performances_generation.json
  https://simoneresearch.com/evidence/livecodebench-audit-2026.json
--write saves the list in tools/local-llm-bench-m4-32gb/benchmarks/ and the record of the draw in results/.

The draw: the eligible problems of each band, sorted by id and shuffled with the seed 42. They enter in that order until the band is
full. A problem is skipped when its area already has AREA_CAP problems in the band, and rejected when a check failed (REJECTED). The next
one takes its place. The order of the list has 5 blocks of 5 with the two bands in each block, so a stop at the end of a block is fair.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNNER = HERE.parents[2] / "tools/local-llm-bench-m4-32gb"
sys.path.insert(0, str(RUNNER / "scripts"))

NAME, SEED, TOP, MIN_TESTS, AREA_CAP = "lcb-hard-extra-25", 42, 8, 10, 5
WANT = {"0%": 13, "1-24%": 12}
BLOCKS = (3, 2, 3, 2, 3)  # problems of the band 0% in each block of 5; the others are of the band 1-24%

# Known defects that the grader handles, so they do not exclude a problem: the bad test is skipped, or the missing figure only
# illustrates a complete text.
HANDLED = {"3478": "one test has an empty list of circles; LCB_INVALID_TESTS skips it",
           "abc376_f": "the missing figure only shows the initial state, which the text gives"}

SEQ, GRAPH, COUNT = "sequences, sorting and data structures", "graphs and trees", "counting"
DP, NUM = "dynamic programming and optimization", "numbers and geometry"
# One main area for each eligible problem, from a reading of the statements by Claude on 2026-12-30, before the draw.
AREAS = {
    "3478": GRAPH, "3527": SEQ, "abc370_g": COUNT, "abc371_f": SEQ, "abc376_f": DP, "abc378_g": COUNT, "arc181_d": SEQ, "arc182_d": DP,
    "arc183_b": SEQ, "arc184_d": COUNT, "arc185_d": COUNT, "arc186_e": COUNT, "arc188_c": GRAPH, "arc193_b": COUNT, "arc194_c": SEQ,
    "arc196_a": DP,
    "3211": DP, "3674": SEQ, "3688": SEQ, "3762": DP, "3781": NUM, "abc319_e": NUM, "abc367_g": COUNT, "abc368_g": SEQ, "abc370_f": SEQ,
    "abc372_f": COUNT, "abc374_g": GRAPH, "abc375_f": GRAPH, "abc388_f": DP, "abc397_g": GRAPH, "arc182_e": NUM, "arc186_a": DP,
    "arc186_b": COUNT, "arc188_d": COUNT, "arc191_d": GRAPH, "arc192_e": COUNT, "arc193_a": GRAPH, "arc196_d": SEQ,
}
# Problems that a check of the statement, the inputs or the outputs refused after the draw, with the reason.
REJECTED: dict[str, str] = {}


def bands(performances: list[dict], hard: set[str]) -> tuple[list[str], dict[str, float]]:
    """The TOP models by their mean on the hard problems, and the mean pass@1 of those models on each hard problem."""
    scores: dict[str, dict[str, float]] = defaultdict(dict)
    for row in performances:
        if row["question_id"] in hard:
            scores[row["model"]][row["question_id"]] = row["pass@1"]
    best = sorted(scores, key=lambda m: (-statistics.mean(scores[m].values()), m))[:TOP]
    return best, {q: statistics.mean(scores[m][q] for m in best) for q in hard}


def draw(pool: list[str], want: int, areas: dict[str, str], rejected: dict[str, str]) -> tuple[list[str], list[str], list[str]]:
    """(chosen, skipped by the cap of the area, order of the draw)."""
    order = sorted(pool)
    random.Random(SEED).shuffle(order)
    chosen, skipped, count = [], [], Counter()
    for problem in order:
        if len(chosen) == want:
            break
        if problem in rejected:
            continue
        if count[areas[problem]] == AREA_CAP:
            skipped.append(problem)
            continue
        chosen.append(problem)
        count[areas[problem]] += 1
    if len(chosen) != want:
        raise SystemExit(f"only {len(chosen)} of {want} problems are left")
    return chosen, skipped, order


def blocks(zero: list[str], low: list[str]) -> list[str]:
    zero, low, order = list(zero), list(low), []
    for size in BLOCKS:
        for turn in range(5):  # the bands alternate inside a block
            first = turn % 2 == 0 if size == 3 else turn % 2 == 1
            order.append((zero if first else low).pop(0))
    return order


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--perf", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    import bench2

    questions = {q["question_id"]: q for q in bench2.load_livecodebench_questions(10**6)}
    hard = {q for q, row in questions.items() if row["difficulty"] == "hard"}
    best, mean = bands(json.loads(args.perf.read_text())["performances"], hard)
    defects = {row["qid"]: f"{row['severity']}: {', '.join(row['subcategories'])}" for row in json.loads(args.audit.read_text())["items"]}
    standard = set(json.loads((RUNNER / "benchmarks/lcb-hard-100.json").read_text())["ids"])

    record = {"top_models": best, "excluded": {}, "draw": {}, "rejected": REJECTED, "handled": HANDLED}
    chosen = {}
    for band, inside in (("0%", lambda v: v == 0), ("1-24%", lambda v: 0 < v < 25)):
        pool, out = [], {}
        for problem in sorted(q for q in hard if inside(mean[q])):
            known = defects.get(problem) or ("invalid tests in bench2.py" if problem in bench2.LCB_INVALID_TESTS else None)
            tests = len(questions[problem]["test_cases"])
            if problem in standard:
                out[problem] = "in lcb-hard-100"
            elif known and problem not in HANDLED:
                out[problem] = known
            elif tests < MIN_TESTS:
                out[problem] = f"only {tests} tests"
            else:
                pool.append(problem)
        chosen[band], skipped, order = draw(pool, WANT[band], AREAS, REJECTED)
        record["excluded"][band] = out
        record["draw"][band] = {"eligible": len(pool), "order": order, "chosen": chosen[band], "area_cap": skipped}
        print(f"{band}: {len(pool)} eligible, order {order}\n  chosen {chosen[band]}\n  cap {skipped}")
    ids = blocks(chosen["0%"], chosen["1-24%"])
    areas = {a: [p for p in ids if AREAS[p] == a] for a in (SEQ, GRAPH, COUNT, DP, NUM)}
    print({a: len(p) for a, p in areas.items()}, Counter(questions[p]["contest_date"][:4] for p in ids), Counter(questions[p]["platform"] for p in ids))
    if args.write:
        listing = {
            "name": NAME,
            "about": "25 very hard problems of LiveCodeBench v6, beside lcb-hard-100. The 8 best models of the public results solve less than "
                     "25% of them on average. Do not change the ids: scores of other lists do not compare.",
            "dataset": "livecodebench/code_generation_lite", "revision": bench2.LCB_REVISION, "release": "release_v6", "difficulty": "hard",
            "seed": SEED, "source": "bench/nemochonk-stress-2026-12/scripts/select_extra.py", "blocks": 5, "ids": ids,
            "public_mean": {p: round(mean[p], 1) for p in ids},
            "areas_note": "One main area for each problem, from a reading of the statements by Claude on 2026-12-30, before the draw.",
            "areas": areas,
        }
        (RUNNER / f"benchmarks/{NAME}.json").write_text(json.dumps(listing, indent=1) + "\n")
        (HERE.parent / "results/lcb-extra-selection.json").write_text(json.dumps(record, indent=1) + "\n")


if __name__ == "__main__":
    main()
