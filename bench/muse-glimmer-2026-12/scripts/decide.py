#!/usr/bin/env python3
"""Apply the rules of the screening in plan.md. The limits are from before the run: do not change them after a run.

usage: decide.py smoke       check the first start of Muse Glimmer. Exit 1 when the campaign must stop
       decide.py screening   writes results/screening.md and results/screening.json
Add --results DIR for another folder. The outcome is one of:
  driver        every rule passes with the limits of a driver
  second model  every rule passes with the limits of a second model
  stop          a rule fails with the limits of a second model
  incomplete    data is missing, tool-eval-bench needs round 2, or the starts are on both sides of a limit
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tools/bench"))
import stats  # noqa: E402
import tool_eval_compare  # noqa: E402

PASS, FAIL, UNSURE, NO_DATA = "PASS", "FAIL", "INCONCLUSIVE", "NO DATA"
K32, K128, K256 = 32768, 131072, 262144
# The highest ratio of Muse Glimmer over the driver, at 128K.
LIMITS = {"driver": {"t_turno_s": 1.05, "cold_ttft_s": 1.05}, "second model": {"t_turno_s": 1.5, "cold_ttft_s": 3.0}}
DRIVER_TOOLS = [HERE.parents[1] / f"benchmark-standard-2026-12/results/flashnext-tool-eval-r{n}.jsonl" for n in (1, 2)]
NAMES = {"t_turno_s": "Turn time at 128K", "cold_ttft_s": "Cold first token at 128K"}


def boots(results: Path, arm: str, context: int) -> list[list[dict]]:
    """The records of each start. Start 0 is the smoke: it does not count."""
    return [stats.read([p]) for p in sorted(results.glob(f"{arm}-speed-{context}-b[1-9]*.jsonl"))]


def invalid(records: list[dict]) -> list[str]:
    seen = {r.get("scenario") for r in records if stats.served(r)}
    found = [f"no answer in {name}" for name in ("cold", *stats.WARM) if name not in seen]
    for r in records:
        where = f"{r.get('arm')} {r.get('context_target')} {r.get('scenario')}"
        if not stats.served(r):
            found.append(f"{where}: {r.get('error')}")
        elif not r.get("correct"):
            found.append(f"{where}: wrong keys")
        elif r["scenario"] in stats.WARM and (r.get("cache_hit_ratio") or 0) < 0.90:
            found.append(f"{where}: cache hit {r.get('cache_hit_ratio') or 0:.2f}")
    return found


def smoke(results: Path) -> list[str]:
    path = results / f"glimmer-speed-{K32}-b0.jsonl"
    if not path.exists():
        return ["no smoke record"]
    records = stats.read([path])
    problems = invalid(records)
    for r in records:  # the token counts must keep their meaning, else the speeds are wrong
        if r.get("scenario") == "identical" and stats.served(r):
            if r["prompt_tokens"] < 0.75 * r["context_target"]:
                problems.append(f"identical: prompt_tokens is {r['prompt_tokens']}, far below the context")
    return problems


def rule_ratio(base: list[list[dict]], cand: list[list[dict]], field: str, limit: float) -> tuple[str, str]:
    sides = [[v for v in (stats.turn(boot)[field] for boot in side) if v is not None] for side in (base, cand)]
    if min(map(len, sides)) < 3:
        return NO_DATA, f"{len(sides[0])} and {len(sides[1])} starts, 3 each are necessary"
    ratio = statistics.median(sides[1]) / statistics.median(sides[0])
    _, low, high = stats.ratio_runs(*sides)
    text = (f"{statistics.median(sides[0]):.4g} s -> {statistics.median(sides[1]):.4g} s, {ratio:.2f}x "
            f"(95% {low:.2f} to {high:.2f}), limit {limit}x")
    if min(sides[1]) / max(sides[0]) <= limit < max(sides[1]) / min(sides[0]):
        return UNSURE, f"{text}; the starts are on both sides of the limit"
    return (PASS if ratio <= limit else FAIL), text


def rule_valid(groups: list[list[list[dict]]]) -> tuple[str, str]:
    if any(len(group) < 3 for group in groups):
        return NO_DATA, "3 starts of each model at 128K are necessary"
    found = [problem for group in groups for boot in group for problem in invalid(boot)]
    return (FAIL, "; ".join(found)) if found else (PASS, "no error, all keys right, cache hit 0.90 or more")


def rule_memory(base: list[list[dict]], cand: list[list[dict]]) -> tuple[str, str]:
    peaks = [[r["ram_peak_gb"] for boot in side for r in boot if r.get("ram_peak_gb") is not None] for side in (base, cand)]
    swaps = [r["swap_delta_gb"] for boot in cand for r in boot if r.get("swap_delta_gb") is not None]
    if not all(peaks) or not swaps:
        return NO_DATA, "no memory samples"
    good = max(peaks[1]) <= max(peaks[0]) and max(swaps) <= 0.5
    return (PASS if good else FAIL), f"wired peak {max(peaks[0])} -> {max(peaks[1])} GB, swap growth up to {max(swaps)} GB"


def rule_tools(results: Path) -> tuple[str, str]:
    """The standard rule of tool-eval-bench: docs/standard-benchmarks.md. The base has the two rounds of the driver."""
    rounds = [path for n in (1, 2) if (path := results / f"glimmer-tool-eval-{K256}-b{n}.jsonl").exists()]
    if not rounds:
        return NO_DATA, "no round of tool-eval-bench"
    try:
        found = tool_eval_compare.compare([tool_eval_compare.read(p) for p in DRIVER_TOOLS], [tool_eval_compare.read(p) for p in rounds])
    except tool_eval_compare.Stop as stop:
        return NO_DATA, str(stop)
    score = found["scores"]["tool calls"]
    sides = " -> ".join(" and ".join(map(str, side)) for side in score["points"])
    text = f"{sides} of {score['max']} points, " + ", ".join(f"{mean:+.1f} (95% {low:+.1f} to {high:+.1f})" for mean, low, high in found["differences"])
    text += f"; to read: {', '.join(found['to_read']) or 'none'}"
    if found["verdict"] == tool_eval_compare.AGAIN:
        return UNSURE, f"{text}; run round 2"
    return (PASS if found["verdict"] == tool_eval_compare.PASS else FAIL), text


def screening(results: Path) -> dict:
    base, cand = boots(results, "flashnext", K128), boots(results, "glimmer", K128)
    common = {"Validity": rule_valid([base, cand]), "Memory": rule_memory(base, cand), "Tool calls": rule_tools(results)}
    roles, words = {}, {}
    for role, limits in LIMITS.items():
        rules = {**{NAMES[field]: rule_ratio(base, cand, field, limit) for field, limit in limits.items()}, **common}
        roles[role] = {name: {"result": word, "detail": text} for name, (word, text) in rules.items()}
        words[role] = {word for word, _ in rules.values()}
    if words["driver"] == {PASS}:
        outcome = "driver"
    elif FAIL in words["second model"]:
        outcome = "stop"
    elif words["second model"] == {PASS}:
        outcome = "second model"
    else:
        outcome = "incomplete"
    speeds = {f"{arm} {context // 1024}K": {field: statistics.median(values) if (values := [
        v for v in (stats.turn(boot)[field] for boot in side) if v is not None]) else None
        for field in ("t_turno_s", "warm_decode_tps", "cold_ttft_s")}
        for arm in ("flashnext", "glimmer") for context in (K32, K128) if (side := boots(results, arm, context))}
    return {"outcome": outcome, "rules": roles, "speeds": speeds}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("smoke", "screening"))
    parser.add_argument("--results", type=Path, default=HERE.parent / "results")
    args = parser.parse_args(argv)
    if args.step == "smoke":
        problems = smoke(args.results)
        print("\n".join(problems) or "SMOKE: PASS")
        return 1 if problems else 0
    result = screening(args.results)
    (args.results / "screening.json").write_text(json.dumps(result, indent=2) + "\n")
    text = f"OUTCOME: {result['outcome']}\n"
    for role, rules in result["rules"].items():
        text += f"\nLimits of a {role}:\n\n| Rule | Result | Driver -> Muse Glimmer |\n|---|---|---|\n"
        text += "".join(f"| {name} | {r['result']} | {r['detail']} |\n" for name, r in rules.items())
    text += "\n| Median of the starts | `T_turno` | Warm decode | Cold first token |\n|---|---:|---:|---:|\n"
    for name, s in result["speeds"].items():
        cells = [f"{v:.4g} {unit}" if v is not None else "no data" for v, unit in
                 ((s["t_turno_s"], "s"), (s["warm_decode_tps"], "tok/s"), (s["cold_ttft_s"], "s"))]
        text += f"| {name} | {' | '.join(cells)} |\n"
    (args.results / "screening.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
