#!/usr/bin/env python3
"""The rules of plan.md. Python 3.9 (the rig's) and no dependency.

usage: decide.py gate    after stage 2: does `paired` go to the texts? Exit 0 yes, 3 no, 65 data is missing or not valid
       decide.py texts   after stage 3: the verdict of each engine, and results/comparison.{md,json}. Exit 0 or 65
       decide.py extra   after stage 4, which the user asked for after the gate: the same rule for `paired` and `both`, and
                         results/comparison-extra.{md,json}. Exit 0 or 65
"""
from __future__ import annotations

import json
import math
import statistics
import sys
from pathlib import Path

CAMPAIGN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CAMPAIGN.parents[1] / "tools/bench"))
import speed  # noqa: E402
import stats  # noqa: E402

RESULTS, LOGS = CAMPAIGN / "results", CAMPAIGN / "logs"
GATE, LIMIT, ROWS, REPEATS, STARTS = 0.98, 1.03, (4, 8), 4, range(1, 4)
EXTRA_ARMS, EXTRA_STARTS = ("base", "paired", "both"), range(4, 9)
CONTEXTS = (32768, 131072)
RECORDED, RECORDED_BAND = 98.0, 0.02  # tok/s of the released 1.9.3 with this pack, nemochonk-speed-2026-12
TIE = 1.01
NAMES = {"base": "Splash 1.9.3, no change", "paired": "experts beside the attention", "floor": "fewer verified rows (PR 1465)",
         "both": "the two changes"}


def gm(values) -> float:
    return math.exp(statistics.mean(map(math.log, values)))


def gate(records: list[dict]) -> dict:
    """Stage 2. ratio: time of a cycle, paired over base."""
    good = {(r["arm"], r["rows"], r["repeat"]): r for r in records if not r["error"]}
    missing = [f"{arm} rows {rows} run {n}" for arm in ("base", "paired") for rows in ROWS for n in range(1, REPEATS + 1)
               if (arm, rows, n) not in good]
    if missing:
        return {"verdict": "incomplete", "problems": missing}
    digests = {rows: sorted({good[arm, rows, n]["digest"] for arm in ("base", "paired") for n in range(1, REPEATS + 1)}) for rows in ROWS}
    out = {"same_output": all(len(d) == 1 for d in digests.values()), "digests": digests}
    for field in ("wall_ms", "gpu_ms"):
        sides = [[gm(good[arm, rows, n][field] for rows in ROWS) for n in range(1, REPEATS + 1)] for arm in ("base", "paired")]
        out[field] = {"base": gm(sides[0]), "paired": gm(sides[1]), "ratio": stats.ratio_runs(*sides)}
    ratio = out["wall_ms"]["ratio"]
    out["verdict"] = "pass" if out["same_output"] and ratio[0] <= GATE and ratio[2] < 1 else "out"
    return out


def start_problems(path: Path) -> list[str]:
    if not path.exists():
        return [f"{path.stem}: no file"]
    rows = [r for r in stats.read([path]) if r["record_type"] == "decode"]
    found = [f"{path.stem} {r['task']} {r['context']}: {r['error']}" for r in rows if r["error"]]
    found += [f"{path.stem} {r['task']} {r['context']}: {r['completion_tokens']} tokens" for r in rows
              if not r["error"] and r["completion_tokens"] < speed.MIN_TOKENS]
    return found + ([] if len(rows) == 32 else [f"{path.stem}: {len(rows)} of 32 replies"])


def of_start(path: Path) -> dict[tuple, float]:
    return {(context, task): tps for context in CONTEXTS for task, tps in speed.by_text([path], context).items()}


def compare(base: list[dict], cand: list[dict]) -> dict:
    """ratio: writing speed over the 16 pairs of text and context. Two intervals: between the pairs, and between the starts."""
    sides = [{key: gm(start[key] for start in side) for key in side[0]} for side in (base, cand)]
    keys = sorted(sides[0])
    texts = [math.exp(v) for v in stats.difference_paired(*[[math.log(side[k]) for k in keys] for side in sides])]
    starts = list(stats.ratio_runs(*[[gm(start.values()) for start in side] for side in (base, cand)]))
    real = texts[1] > 1 and starts[1] > 1
    return {"base": gm(sides[0].values()), "cand": gm(sides[1].values()), "ratio": texts[0], "texts_interval": texts[1:], "starts_interval": starts[1:],
            "verdict": "propose the build" if real and texts[0] >= LIMIT else "small gain" if real else "no gain",
            "pairs": {f"{t} {c}": [sides[0][c, t], sides[1][c, t]] for c, t in keys}}


def best(found: dict[str, dict]) -> str | None:
    """The fastest engine that passed. One change wins over two when they are less than 1% apart."""
    passed = {arm: r["ratio"] for arm, r in found.items() if r["verdict"] == "propose the build"}
    if not passed:
        return None
    top = max(passed, key=passed.get)
    single = {arm: v for arm, v in passed.items() if arm != "both"}
    if top == "both" and single and passed["both"] / max(single.values()) < TIE:
        return max(single, key=single.get)
    return top


def texts(results: Path = RESULTS, logs: Path = LOGS) -> dict:
    gate_file = results / "gate.json"
    if not gate_file.exists():
        return {"verdict": "incomplete", "problems": ["results/gate.json: run decide.py gate first"]}
    return judge(("base", "paired", "floor", "both") if json.loads(gate_file.read_text())["verdict"] == "pass" else ("base", "floor"), STARTS, results, logs)


def judge(arms, numbers, results: Path = RESULTS, logs: Path = LOGS) -> dict:
    files = {arm: [results / f"{arm}-decode-{n}.jsonl" for n in numbers] for arm in arms}
    problems = [p for paths in files.values() for path in paths for p in start_problems(path)]
    if problems:
        return {"verdict": "incomplete", "problems": problems}
    starts = {arm: [of_start(path) for path in paths] for arm, paths in files.items()}
    found = {arm: compare(starts["base"], starts[arm]) for arm in arms[1:]}
    base = gm(gm(start.values()) for start in starts["base"])
    cycles = {arm: [speed.splash_cycles(logs / f"{path.stem}-status.jsonl") for path in paths] for arm, paths in files.items()}
    return {"verdict": best(found) or "keep the release", "arms": found, "base_tps": base, "base_near_the_record": abs(base / RECORDED - 1) <= RECORDED_BAND,
            "start_tps": {arm: [gm(start.values()) for start in side] for arm, side in starts.items()}, "cycles": cycles}


def page(result: dict) -> str:
    lines = ["# Comparison", "", f"OUTCOME: {NAMES.get(result['verdict'], result['verdict'])}", "",
             f"Base: {result['base_tps']:.1f} tok/s. The released 1.9.3 has {RECORDED} in the record: {'the same within 2%' if result['base_near_the_record'] else 'DIFFERENT by more than 2%'}.", "",
             "| Engine | Writing speed | Ratio | 95% between texts | 95% between starts | Result |", "|---|---:|---:|---|---|---|"]
    for arm, r in result["arms"].items():
        t, s = r["texts_interval"], r["starts_interval"]
        lines.append(f"| {NAMES[arm]} (`{arm}`) | {r['cand']:.1f} tok/s | {r['ratio']:.3f} | {t[0]:.3f} to {t[1]:.3f} | {s[0]:.3f} to {s[1]:.3f} | {r['verdict']} |")
    lines += ["", "| Engine | Starts, tok/s | Tokens per cycle | ms per cycle |", "|---|---|---|---|"]
    for arm, values in result["start_tps"].items():
        seen = [c for c in result["cycles"][arm] if c]
        show = lambda key: " / ".join(f"{c[key]:.2f}" for c in seen) or "not recorded"  # noqa: E731
        lines.append(f"| {NAMES[arm]} | {' / '.join(f'{v:.1f}' for v in values)} | {show('tokens_per_cycle')} | {show('ms_per_cycle')} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    if argv not in (["gate"], ["texts"], ["extra"]):
        print(__doc__, file=sys.stderr)
        return 64
    if argv == ["gate"]:
        path = RESULTS / "profile.jsonl"
        result = gate(stats.read([path]) if path.exists() else [])
        print(json.dumps(result, indent=2))
        if result["verdict"] == "incomplete":
            return 65
        (RESULTS / "gate.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        return 0 if result["verdict"] == "pass" else 3
    result, name = (texts(), "comparison") if argv == ["texts"] else (judge(EXTRA_ARMS, EXTRA_STARTS), "comparison-extra")
    if result["verdict"] == "incomplete":
        print(json.dumps(result, indent=2))
        return 65
    (RESULTS / f"{name}.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    (RESULTS / f"{name}.md").write_text(page(result), encoding="utf-8")
    print(page(result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
