#!/usr/bin/env python3
"""Compare Splash with oMLX, and Splash with the recorded driver. The rule is in plan.md: do not change it after a run.

usage: compare.py smoke   check the first start of each engine. Exit 1 when the campaign must stop
       compare.py final   writes results/comparison.json and results/comparison.md
The outcome of `final` is one of:
  test the quality   Splash is faster by the rule: propose a quality test of slot 0/o on Splash
  keep oMLX          it is not
  incomplete         data is missing or not valid
Python 3.9 stdlib (the rig's).
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "tools/bench"))
import stats  # noqa: E402

K32, K128, K256 = 32768, 131072, 262144
STARTS = {K32: 3, K128: 3, K256: 1}
DECODE_STARTS, TASKS, REPS, MIN_TOKENS = 2, 8, 2, 256
TURN_MAX_128K, TURN_MAX_32K, CACHE_MIN = 0.90, 1.05, 0.90
# Flash-Next Swift 1.5 (slot 1/c) on Splash 1.9.2, effort xhigh. Start 1 at 128K ran more scenarios; stats.turn reads the same four.
DRIVER = REPO / "bench/splash192-quick-2026-12/results"
DRIVER_FILES = {K32: [f"fn1c-s192-speed-{K32}-b{n}.jsonl" for n in (1, 2, 3)],
                K128: [f"fn1c-s192-speedall-{K128}-b1.jsonl", f"fn1c-s192-speed-{K128}-b2.jsonl", f"fn1c-s192-speed-{K128}-b3.jsonl"],
                K256: [f"fn1c-s192-speed-{K256}-b1.jsonl"]}
FIELDS = {"t_turno_s": ("`T_turno`", "s"), "warm_decode_tps": ("Warm decode", "tok/s"), "cold_ttft_s": ("Cold first token", "s")}


def files(results: Path, arm: str, probe: str, context: int) -> list[Path]:
    """The files of the starts. Start 0 is the smoke: it does not count."""
    return sorted(results.glob(f"{arm}-{probe}-{context}-b[1-9].jsonl"))


def invalid(path: Path) -> list[str]:
    records = stats.read([path])
    seen = {r.get("scenario") for r in records if stats.served(r)}
    found = [f"{path.stem}: no answer in {name}" for name in ("cold", *stats.WARM) if name not in seen]
    for r in records:
        where = f"{path.stem} {r.get('scenario')}"
        if not stats.served(r):
            found.append(f"{where}: {r.get('error')}")
        elif not r.get("correct"):
            found.append(f"{where}: wrong keys")
        elif r["scenario"] in stats.WARM and (r.get("cache_hit_ratio") or 0) < CACHE_MIN:
            found.append(f"{where}: cache hit {r.get('cache_hit_ratio') or 0:.2f}")
        elif r["scenario"] == "cold" and (r.get("cache_hit_ratio") or 0) > 0.05:
            found.append(f"{where}: the cache was not empty")
    return found


def smoke(results: Path) -> list[str]:
    found = []
    for arm in ("splash", "omlx"):
        path = results / f"{arm}-speed-{K32}-b0.jsonl"
        if not path.exists():
            found.append(f"{arm}: no smoke record")
            continue
        found += invalid(path)
        for r in stats.read([path]):  # the token counts must keep their meaning, else the speeds are wrong
            if r.get("scenario") == "identical" and stats.served(r) and r["prompt_tokens"] < 0.75 * K32:
                found.append(f"{arm} identical: prompt_tokens is {r['prompt_tokens']}, far below the context")
    return found


def decode_by_task(paths: list[Path], context: int) -> dict[str, float]:
    """{task: tok/s} over the replies long enough to measure. A task with fewer than half of its replies is left out."""
    totals: dict[str, list] = {}
    for r in stats.read(paths):
        if r["record_type"] == "decode" and r["context"] == context and not r["error"] and r["completion_tokens"] >= MIN_TOKENS:
            totals.setdefault(r["task"], []).append((r["completion_tokens"] - 1, r["decode_s"]))
    return {task: sum(t for t, _ in v) / sum(s for _, s in v) for task, v in totals.items() if len(v) >= DECODE_STARTS * REPS / 2}


def decode(results: Path, context: int) -> dict | None:
    """Speed ratio Splash / oMLX over the tasks: the geometric mean, with an interval from the spread of the tasks."""
    sides = [files(results, arm, "decode", K128) for arm in ("omlx", "splash")]
    if min(map(len, sides)) < DECODE_STARTS:
        return None
    base, cand = (decode_by_task(paths, context) for paths in sides)
    if min(len(base), len(cand)) < TASKS:
        return None
    tasks = sorted(base)
    logs = stats.difference_paired([math.log(base[t]) for t in tasks], [math.log(cand[t]) for t in tasks])
    ratio = [math.exp(v) for v in logs]
    return {"ratio": ratio, "word": stats.word(interval=ratio), "tasks": {t: [base[t], cand[t], cand[t] / base[t]] for t in tasks}}


def memory(results: Path) -> dict:
    out = {}
    for arm in ("omlx", "splash"):
        rows = [r for p in results.glob(f"{arm}-*-b[1-9].jsonl") for r in stats.read([p])]
        out[arm] = {"wired_peak_gb": max((r["ram_peak_gb"] for r in rows if r.get("ram_peak_gb") is not None), default=None),
                    "swap_growth_gb": max((r["swap_delta_gb"] for r in rows if r.get("swap_delta_gb") is not None), default=None)}
    return out


def final(results: Path) -> dict:
    problems, speed, driver = [], {}, {}
    for context, starts in STARTS.items():
        sides = {arm: files(results, arm, "speed", context) for arm in ("omlx", "splash")}
        for arm, paths in sides.items():
            if len(paths) < starts:
                problems.append(f"{arm} at {context}: {len(paths)} of {starts} starts")
            problems += [text for path in paths for text in invalid(path)]
        speed[context] = stats.compare_boots(sides["omlx"], sides["splash"])
        driver[context] = stats.compare_boots([DRIVER / name for name in DRIVER_FILES[context]], sides["splash"])
    texts = {context: decode(results, context) for context in (K32, K128)}
    problems += [f"decode by type of text at {context}: data is missing" for context, value in texts.items() if value is None]
    outcome = "incomplete"
    if not problems:
        (at128, _, high128), (at32, _, _) = (speed[c]["t_turno_s"]["ratio"] for c in (K128, K32))
        outcome = "test the quality" if at128 <= TURN_MAX_128K and high128 < 1 and at32 <= TURN_MAX_32K else "keep oMLX"
    return {"outcome": outcome, "problems": problems, "speed": speed, "driver": driver, "decode": texts, "memory": memory(results)}


def table(title: str, names: tuple[str, str], groups: dict) -> str:
    text = f"\n## {title}\n\n| Context | Measure | {names[0]} | {names[1]} | Ratio (95% interval) | Reading |\n|---|---|---:|---:|---|---|\n"
    for context, group in groups.items():
        for field, (name, unit) in FIELDS.items():
            g = group[field]
            cells = [f"{statistics.median(g[side]):.4g} {unit}" if g[side] else "no data" for side in ("base", "cand")]
            if g["ratio"]:
                ratio, word = "{:.3f} ({:.3f} to {:.3f})".format(*g["ratio"]), g["word"]
            elif g["base"] and g["cand"]:
                ratio, word = f"{statistics.median(g['cand']) / statistics.median(g['base']):.3f}", "noise not measured"
            else:
                ratio, word = "", "no data"
            text += f"| {context // 1024}K | {name} | {cells[0]} | {cells[1]} | {ratio} | {word} |\n"
    return text


def markdown(result: dict) -> str:
    splash, omlx = "NemoChonk base, Splash 1.9.3", "NemoChonk base, oMLX 0.8.9"
    text = f"# Comparison\n\nOUTCOME: {result['outcome']}\n" + "".join(f"\n- {p}" for p in result["problems"]) + "\n"
    text += table("Splash against oMLX, effort high on both", (omlx, splash), result["speed"])
    text += table("NemoChonk against the driver, both on Splash", ("Flash-Next Swift 1.5, 1.9.2, effort xhigh", f"{splash}, effort high"), result["driver"])
    for context, d in result["decode"].items():
        if d:
            text += f"\n## Decode by type of text, {context // 1024}K\n\nRatio " + "{:.3f} ({:.3f} to {:.3f})".format(*d["ratio"])
            text += f", {d['word']}\n\n| Text | {omlx} | {splash} | Ratio |\n|---|---:|---:|---:|\n"
            text += "".join(f"| {t} | {b:.1f} tok/s | {c:.1f} tok/s | {r:.2f} |\n" for t, (b, c, r) in d["tasks"].items())
    text += "\n## Memory\n\n| Engine | Peak wired memory | Swap growth |\n|---|---:|---:|\n"
    return text + "".join(f"| {a} | {m['wired_peak_gb']} GB | {m['swap_growth_gb']} GB |\n" for a, m in result["memory"].items())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("smoke", "final"))
    parser.add_argument("--results", type=Path, default=HERE.parent / "results")
    args = parser.parse_args(argv)
    if args.step == "smoke":
        found = smoke(args.results)
        print("\n".join(found) or "SMOKE: PASS")
        return 1 if found else 0
    result = final(args.results)
    (args.results / "comparison.json").write_text(json.dumps(result, indent=2) + "\n")
    (args.results / "comparison.md").write_text(markdown(result))
    print(markdown(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
