#!/usr/bin/env python3
"""Apply the rules of plan.md: is tool-eval-bench or LiveCodeBench hard a standard benchmark of this repository?

usage: decide.py [--results DIR]            write DIR/decision.md and DIR/decision.json
       decide.py --first-round FILE         the score and the hours of one round, against the ceiling, the floor and the cost
       decide.py --to-read [--results DIR]  the items that no arm gets right: read them by hand before you look at the scores
       decide.py --regraded DIR2 [--to-read]  LiveCodeBench again, with the results that lcb_regrade.py wrote to DIR2 for the same
                                            answers. The reading and the decision are in DIR2 too: the first decision stays

The rules are from before the run: do not change them after a run. DIR/invalid-items.json has the result of the reading:
  {"tool-eval-bench": {"read": ["TC-70", ...], "invalid": {"TC-70": "why the test is wrong"}}, "lcb-hard": {...}}
An invalid item leaves the list for all arms.

Exit 0 a decision, or a first round inside the limits; 1 a first round outside of them; 66 records or the reading are missing.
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

HARD = REPO / "tools/local-llm-bench-m4-32gb/benchmarks/lcb-hard-100.json"


def drawn() -> list[str]:
    """The 100 problems of the runs of this campaign: the list as it was before a problem was replaced on 2026-12-29."""
    chosen = json.loads(HARD.read_text(encoding="utf-8"))
    before = {r["in"]: r["out"] for r in chosen["replaced"]}
    return [before.get(i, i) for i in chosen["ids"]]


ARMS = {"flashnext": ("Flash-Next Swift 1.5 (the driver), effort `xhigh`", "xhigh"),
        "qwen4": ("Qwen4-35B-A3B base Q8, effort `high`", "high")}
# The rounds that each comparison uses. Round 2 of LiveCodeBench has one arm only, so it measures the repetition and no more.
BENCHMARKS = {
    "tool-eval-bench": {"title": "tool-eval-bench, 112 scenarios", "file": "tool-eval", "size": 112,
                        "rounds": {"flashnext": 2, "qwen4": 2}, "scored": (1, 2)},
    "lcb-hard": {"title": "LiveCodeBench v6, 100 hard problems", "file": "lcb-hard", "size": 100,
                 "rounds": {"flashnext": 2, "qwen4": 1}, "scored": (1,)},
}
CEILING, FLOOR = 0.90, 0.10
MAX_CHANGED = 0.15
MAX_HOURS = 8.0
MAX_INVALID = 0.05
MAX_SWAP_GB = 2.0


def item(row: dict) -> str:
    return str(row.get("lcb_question_id") or row.get("case_id"))


def score(row: dict) -> float:
    """0 to 1. A partial result of tool-eval-bench is a half."""
    return row["points"] / 2 if "points" in row else float(bool(row["correct"]))


def hours(rows: list[dict]) -> float:
    return sum(r["wall_end"] - r["wall_start"] for r in rows) / 3600


def problems(name: str, arm: str, rows: list[dict], label: str) -> list[str]:
    """What makes a round not valid."""
    size, ids = BENCHMARKS[name]["size"], [item(r) for r in rows]
    found = []
    if len(ids) != size or len(set(ids)) != size:
        found.append(f"{label}: {len(set(ids))} of {size} items, {len(ids)} records")
    elif name == "lcb-hard" and set(ids) != set(drawn()):
        found.append(f"{label}: the problems are not those of {HARD.name}")
    found += [f"{label}: {item(r)}: {r['error']}" for r in rows if r.get("error") and r["error"] != "finish_reason:length"]
    if any(r.get("reasoning_effort") != ARMS[arm][1] for r in rows):
        found.append(f"{label}: a record has another effort than {ARMS[arm][1]}")
    if any(r.get("max_tokens_sent") != 131072 for r in rows):
        found.append(f"{label}: a record has another limit than 131072 tokens")
    if any(not r.get("wall_start") or not r.get("wall_end") for r in rows):
        found.append(f"{label}: a record has no time")
    swap = max((r.get("swap_delta_gb") or 0 for r in rows), default=0)
    if swap > MAX_SWAP_GB:
        found.append(f"{label}: the swap grew {swap:.1f} GB")
    return found


def load(results: Path, name: str) -> tuple[dict, list[str]]:
    """{arm: [rows of round 1, rows of round 2]} and the problems."""
    spec, sides, found = BENCHMARKS[name], {}, []
    for arm, rounds in spec["rounds"].items():
        sides[arm] = []
        for number in range(1, rounds + 1):
            path = results / f"{arm}-{spec['file']}-r{number}.jsonl"
            rows = stats.read([path]) if path.exists() else []
            found += problems(name, arm, rows, path.name) if rows else [f"{path.name}: no records"]
            sides[arm].append(rows)
    return sides, found


def with_regrade(sides: dict, folder: Path) -> list[str]:
    """Put the new results of the same answers in the rounds of LiveCodeBench. The times and the settings stay. Returns the problems."""
    found = []
    for arm, rounds in sides.items():
        for number, rows in enumerate(rounds, 1):
            path = folder / f"{arm}-{BENCHMARKS['lcb-hard']['file']}-r{number}.jsonl"
            new = {item(r): r for r in (stats.read([path]) if path.exists() else [])}
            if {i: r["original_correct"] for i, r in new.items()} != {item(r): r["correct"] for r in rows}:
                found.append(f"{path}: not a regrade of the stored answers")
                continue
            rounds[number - 1] = [{**r, "correct": new[item(r)]["correct"]} for r in rows]
    return found


def by_item(rows: list[dict]) -> dict[str, float]:
    return {item(r): score(r) for r in rows}


def to_read(sides: dict) -> list[str]:
    """The items that every scored round of both arms gets wrong."""
    rounds = [by_item(rows) for arm in sides.values() for rows in arm]
    return sorted(i for i in rounds[0] if all(r.get(i, 0) < 1 for r in rounds))


def reading_problems(name: str, sides: dict, reading: dict | None) -> list[str]:
    if reading is None:
        return [f"{name}: invalid-items.json has no reading. decide.py --to-read lists the items"]
    known = {item(r) for arm in sides.values() for rows in arm for r in rows}
    left = sorted(set(to_read(sides)) - set(reading.get("read", [])))
    strange = sorted(set(reading.get("invalid", {})) - known)
    return ([f"{name}: not read yet: {', '.join(left)}"] if left else []) + \
           ([f"{name}: invalid items that are not in the benchmark: {', '.join(strange)}"] if strange else [])


def decide(name: str, sides: dict, invalid: dict) -> dict:
    spec = BENCHMARKS[name]
    items = sorted(i for i in by_item(sides["flashnext"][0]) if i not in invalid)
    mean = {}
    for arm, rounds in sides.items():
        scored = [by_item(rounds[n - 1]) for n in spec["scored"]]
        mean[arm] = [sum(r[i] for r in scored) / len(scored) for i in items]
    scores = {arm: sum(values) / len(values) for arm, values in mean.items()}
    difference = stats.difference_paired(mean["qwen4"], mean["flashnext"])
    changed = {}
    for arm, rounds in sides.items():
        if len(rounds) == 2:
            first, second = map(by_item, rounds)
            changed[arm] = sum(first[i] != second[i] for i in items) / len(items)
    cost = {arm: max(hours(rows) for rows in rounds) for arm, rounds in sides.items()}
    rules = {
        "Ceiling and floor": all(FLOOR <= s <= CEILING for s in scores.values()),
        "Separation": difference[1] > 0 or difference[2] < 0,
        "Repetition": max(changed.values()) <= MAX_CHANGED,
        "Cost": max(cost.values()) <= MAX_HOURS,
        "Grader": len(invalid) / spec["size"] <= MAX_INVALID,
    }
    if not rules["Repetition"] or not rules["Grader"]:
        place = "not used"
    elif not rules["Cost"]:
        place = "on demand"
    elif not all(rules.values()):
        place = "regression"
    else:
        place = "standard"
    out = {"benchmark": name, "place": place, "rules": rules, "items": len(items), "scores": scores, "difference": difference,
           "changed": changed, "hours": cost, "invalid": invalid}
    if name == "lcb-hard":
        first = {arm: [r for r in rounds[0] if item(r) not in invalid] for arm, rounds in sides.items()}
        out["mcnemar"] = {k: v for k, v in stats.compare_answers(first["qwen4"], first["flashnext"]).items() if k in ("lost", "won", "p", "answers")}
    return out


def near_limits(rounds: list[list[dict]], invalid: dict) -> str:
    """How far both rounds of Flash-Next are from the ceiling and from the cost. The rule of the ceiling reads round 1 only."""
    valid = [[score(r) for r in rows if item(r) not in invalid] for rows in rounds]
    shares = [sum(scores) / len(scores) for scores in valid]
    points = " and ".join(f"{sum(scores):g} of {len(scores)} ({share:.1%})" for scores, share in zip(valid, shares))
    return (f"Flash-Next, the valid items: {points}, mean {sum(shares) / len(shares):.1%} (ceiling {CEILING:.0%}; "
            f"the rule reads round 1). Time: {' and '.join(f'{hours(rows):.2f} h' for rows in rounds)} (limit {MAX_HOURS:g} h).")


def report(decisions: list[dict], notes: tuple[str, ...] = ()) -> str:
    out = ["Splash 1.9.2. " + "; ".join(title for title, _ in ARMS.values()) + ".", ""]
    for note in notes:
        out += [note, ""]
    for d in decisions:
        s, (diff, low, high), h = d["scores"], d["difference"], d["hours"]
        values = {
            "Ceiling and floor": f"{s['flashnext']:.0%} and {s['qwen4']:.0%} (limits {FLOOR:.0%} and {CEILING:.0%})",
            "Separation": f"{diff * 100:+.1f} points for Flash-Next (95% {low * 100:+.1f} to {high * 100:+.1f})",
            "Repetition": ", ".join(f"{arm} {v:.0%}" for arm, v in d["changed"].items()) + f" of the items change (limit {MAX_CHANGED:.0%})",
            "Cost": f"{h['flashnext']:.1f} h and {h['qwen4']:.1f} h for one round (limit {MAX_HOURS:g} h)",
            "Grader": f"{len(d['invalid'])} invalid items (limit {MAX_INVALID:.0%})",
        }
        out += [f"## {BENCHMARKS[d['benchmark']]['title']}: {d['place']}", "",
                "| Rule | Flash-Next Swift 1.5 and Qwen4 Q8 | Result |", "|---|---|---|"]
        out += [f"| {rule} | {values[rule]} | {'pass' if ok else 'FAIL'} |" for rule, ok in d["rules"].items()]
        if "mcnemar" in d:
            m = d["mcnemar"]
            out += ["", f"Only Qwen4 solves {m['lost']} problems, only Flash-Next solves {m['won']}: McNemar p = {m['p']:.3f}, {m['answers']}."]
        out += [""] + [f"- Invalid: `{i}`: {why}" for i, why in d["invalid"].items()]
    return "\n".join(out).rstrip() + "\n"


def first_round(path: Path) -> int:
    rows = stats.read([path])
    share, spent = sum(map(score, rows)) / len(rows), hours(rows)
    outside = [text for bad, text in ((share > CEILING, f"above the ceiling of {CEILING:.0%}"), (share < FLOOR, f"below the floor of {FLOOR:.0%}"),
                                      (spent > MAX_HOURS, f"above the cost of {MAX_HOURS:g} h")) if bad]
    print(f"{path.name}: {share:.0%} of {len(rows)} items, {spent:.1f} h: " + (", ".join(outside) if outside else "inside the limits"))
    return 1 if outside else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", type=Path, default=HERE.parent / "results")
    parser.add_argument("--first-round", type=Path)
    parser.add_argument("--to-read", action="store_true")
    parser.add_argument("--regraded", type=Path)
    a = parser.parse_args(argv)
    if a.first_round:
        return first_round(a.first_round)
    out = a.regraded or a.results
    items = out / "invalid-items.json"
    reading = json.loads(items.read_text(encoding="utf-8")) if items.exists() else {}
    decisions, found, notes = [], [], ()
    for name in ["lcb-hard"] if a.regraded else BENCHMARKS:
        sides, bad = load(a.results, name)
        if a.regraded and not bad:
            bad = with_regrade(sides, a.regraded)
            notes = ("**This decision was made after the results were known.** The rules and the limits are the same as in the first "
                     "decision, and so are the answers. The grader and the reading of the items are new.",
                     near_limits(sides["flashnext"], reading.get(name, {}).get("invalid", {})))
        if a.to_read and not bad:
            print(f"{name}: {', '.join(to_read(sides)) or 'none'}")
            continue
        bad = bad or reading_problems(name, sides, reading.get(name))
        if bad:
            found += bad
        elif not a.to_read:
            decisions.append(decide(name, sides, reading[name].get("invalid", {})))
    if found:
        print("decide: no decision for a part:\n  " + "\n  ".join(found), file=sys.stderr)
    if decisions:
        (out / "decision.md").write_text(report(decisions, notes), encoding="utf-8")
        (out / "decision.json").write_text(json.dumps(decisions, indent=1) + "\n", encoding="utf-8")
        print(report(decisions, notes), end="")
    return 66 if found else 0


if __name__ == "__main__":
    sys.exit(main())
