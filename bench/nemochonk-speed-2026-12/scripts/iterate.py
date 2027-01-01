#!/usr/bin/env python3
"""Choose, queue and judge each iteration, and confirm the winner. The limits and the rules are in plan.md: do not change them after a run.

usage: iterate.py smoke                 check the first start of each configuration: writes results/refused.json
       iterate.py next [--splash V]     the state, and the queue of the next iteration, or the reason to stop. V is a newer Splash
       iterate.py decide                apply the rule to the iteration in progress: adds it to results/iterations.json
       iterate.py drop --reason TEXT    leave the iteration in progress, because its candidate fails twice: the candidate goes to refused.json.
                                        It does not count as an iteration. Its time counts
       iterate.py final-queue           the queue of the confirmation
       iterate.py final                 writes results/comparison.json and results/comparison.md
A new best is a configuration that is faster by the rule. The next iteration changes one thing in the best one.
Exit 0 done, 1 the smoke of the base failed, 3 no more iterations (run final-queue), 65 data is missing or not valid.
Python 3.9 stdlib (the rig's).
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
from pathlib import Path
from typing import Optional

CAMPAIGN = Path(__file__).resolve().parents[1]
REPO = CAMPAIGN.parents[1]
sys.path.insert(0, str(REPO / "tools/bench"))
import speed  # noqa: E402
import stats  # noqa: E402

K32, K128 = 32768, 131072
MAX_ITERATIONS, MAX_HOURS, CONFIRM_HOURS, ITERATION_HOURS, MAX_FAILS = 8, 8.0, 1.5, 0.75, 3
TEXTS_MIN, TURN_MAX = 1.04, 1.05  # an iteration
FINAL_TURN_MAX = 0.95
CHANGES = ("v13", "v12", "gsq", "kv16", "st16")  # the order of the first round
SLOT = {"v13": 1, "v12": 1, "gsq": 2, "kv16": 3, "st16": 4}  # slot 0 is the version of Splash
FINAL_STARTS = {K128: 3, K32: 3}
FINAL_TEXT_STARTS = 2
# Flash-Next Swift 1.5 (slot 1/c) on Splash 1.9.2, effort xhigh. It does not run in this campaign.
DRIVER = REPO / "bench/splash192-quick-2026-12/results"
DRIVER_FILES = {K32: [f"fn1c-s192-speed-{K32}-b{n}.jsonl" for n in (1, 2, 3)],
                K128: [f"fn1c-s192-speedall-{K128}-b1.jsonl", f"fn1c-s192-speed-{K128}-b2.jsonl", f"fn1c-s192-speed-{K128}-b3.jsonl"]}
FIELDS = {"t_turno_s": ("Agent turn (`T_turno`)", "s"), "warm_decode_tps": ("Warm decode in the turn", "tok/s"), "cold_ttft_s": ("Cold first token", "s")}
WORDS = {"v13": "draft v13", "v12": "draft v12", "gsq": "pack GSQ-RCO IQ3_XXS", "kv16": "KV cache in BF16", "st16": "state in BF16"}


class Missing(Exception):
    pass


def slot(change: str) -> int:
    return SLOT.get(change, 0)


def combine(best: str, change: str) -> str:
    """The best configuration with one change, in the order that run-arm.sh needs."""
    parts = {slot(p): p for p in best.split("_") if p != "base"}
    parts[slot(change)] = change
    return "_".join(parts[k] for k in sorted(parts))


def label(config: str) -> str:
    changes = [WORDS.get(p, f"Splash {p[1:]}") for p in config.split("_") if p != "base"]
    return "base configuration" if not changes else ", ".join(changes)


def load(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


def save(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n")


def record(root: Path, config: str, probe: str, context: int, start: str) -> Path:
    return root / "results" / f"{config}-{probe}-{context}-{start}.jsonl"


def cycles(root: Path, config: str, start: str) -> Optional[dict]:
    return speed.splash_cycles(root / "logs" / f"{config}-decode-{K128}-{start}-status.jsonl")


def hours(root: Path, now: Optional[float] = None) -> float:
    """Hours since the first run of the campaign, without the pauses of a person (`rig pause`)."""
    path = root / "results/runs.jsonl"
    if not path.exists():
        return 0.0
    now = now or time.time()
    first = min(r["wall_start"] for r in stats.read([path]))
    paused = sum((p.get("ended") or now) - p["started"] for p in load(root / "logs/state.json", {}).get("pauses", []) if p.get("started"))
    return (now - first - paused) / 3600


def best_of(iterations: list[dict]) -> str:
    return next((i["candidate"] for i in reversed(iterations) if i["new_best"]), "base")


def candidates(iterations: list[dict], refused: list[str], splash: Optional[str]) -> list[str]:
    """The configurations that are left, the next one first. A change is tested once against each best configuration."""
    best = best_of(iterations)
    order = [f"s{splash}"] if splash else []
    order += [c for c in CHANGES if not any(i["change"] == c for i in iterations)]
    # A second round only for the changes that lost before the present best: the closest one first.
    lost = [i for i in iterations if not i["new_best"] and i["change"] not in order]
    order += [i["change"] for i in sorted(lost, key=lambda i: -i["texts"]["ratio"][0])]
    met = {frozenset((i["best"], i["candidate"])) for i in iterations}
    out = []
    for change in order:
        config = combine(best, change)
        if change not in refused and config != best and config not in out and frozenset((best, config)) not in met:
            out.append(config)
    return out


def stop_reason(iterations: list[dict], left: list[str], used: float) -> Optional[str]:
    if len(iterations) >= MAX_ITERATIONS:
        return f"{MAX_ITERATIONS} iterations"
    if len(iterations) >= MAX_FAILS and not any(i["new_best"] for i in iterations[-MAX_FAILS:]):
        return f"{MAX_FAILS} iterations in a row with no gain"
    if used + ITERATION_HOURS + CONFIRM_HOURS > MAX_HOURS:
        return f"{used:.1f} h used: one more iteration and the confirmation do not fit in {MAX_HOURS:.0f} h"
    return None if left else "no candidate is left"


def smoke(root: Path) -> int:
    refused, words = [], []
    for config in ("base", *CHANGES):
        path = record(root, config, "speed", K32, "i0s1")
        found = speed.problems(path) if path.exists() else ["no record: the server or the probe failed"]
        page = speed.splash_cycles(root / "logs" / f"{path.stem}-status.jsonl")
        if not found and not (page and page["accepted"] > 0):
            found = ["the draft gave no token"]
        for r in stats.read([path]) if path.exists() else []:  # the token counts must keep their meaning, else the speeds are wrong
            if r.get("scenario") == "identical" and stats.served(r) and r["prompt_tokens"] < 0.75 * K32:
                found.append(f"prompt_tokens is {r['prompt_tokens']}, far below the context")
        words.append(f"{config}: {'; '.join(found) or 'ok'}")
        if found:
            refused.append(config)
    save(root / "results/refused.json", {"refused": refused, "smoke": words})
    print("\n".join(words))
    print("SMOKE: " + ("FAIL, the base does not run" if "base" in refused else "PASS"))
    return 1 if "base" in refused else 0


def queue(root: Path, name: str, title: str, lines: list[tuple[str, str, int, str]]) -> Path:
    """lines: (configuration, probe, context, start)."""
    text = f"# Written by iterate.py.\n#: {name} | {title}\n"
    for config, probe, context, start in lines:
        step = f"{config}-{probe}-{context}-{start}"
        what = f"agent turn at {context // 1024}K" if probe == "speed" else "8 types of text"
        text += f"#: {name} {step} | {label(config)}: {what}, start {start[-1]}\n{name} {step} bash scripts/run-arm.sh {config} {probe} {context} {start}\n"
    path = root / "scripts" / f"queue-{name}.txt"
    path.write_text(text)
    return path


def next_step(root: Path, splash: Optional[str], now: Optional[float] = None) -> int:
    pending = load(root / "results/pending.json", None)
    if pending:
        print(f"iteration {pending['n']} is in progress: {pending['candidate']} against {pending['best']}. Run its queue, then `decide`")
        return 0
    iterations, refused = load(root / "results/iterations.json", []), load(root / "results/refused.json", None)
    if refused is None:
        raise Missing("run the smoke first")
    left, used, best = candidates(iterations, refused["refused"], splash), hours(root, now), best_of(iterations)
    print(f"{len(iterations)} iterations, {used:.1f} h used, best: {best}, left: {', '.join(left) or 'none'}")
    reason = stop_reason(iterations, left, used)
    if reason:
        print(f"STOP: {reason}")
        return 3
    n, cand = len(iterations) + 1, left[0]
    change = next(p for p in cand.split("_") if p not in best.split("_"))
    lines = [(c, "speed", K128, f"i{n}s{s}") for c, s in ((best, 1), (cand, 1), (cand, 2), (best, 2))]
    lines += [(c, "decode", K128, f"i{n}s1") for c in ((best, cand) if n % 2 else (cand, best))]
    path = queue(root, f"i{n}", f"Iteration {n}: {label(cand)} against {label(best)}", lines)
    save(root / "results/pending.json", {"n": n, "best": best, "candidate": cand, "change": change, "hours_at_start": round(used, 2)})
    print(f"NEXT: iteration {n}, {cand} against {best}: {path.relative_to(root)}")
    return 0


def compared(root: Path, base: str, cand: str, contexts: dict[int, list[str]], text_starts: list[str]) -> dict:
    """The speeds of two configurations. contexts: the starts at each context."""
    bad, out = [], {"turn": {}}
    for context, starts in contexts.items():
        sides = [[record(root, c, "speed", context, s) for s in starts] for c in (base, cand)]
        for path in (p for side in sides for p in side):
            bad += speed.problems(path) if path.exists() else [f"{path.stem}: no record"]
        if not bad:
            out["turn"][context] = stats.compare_boots(*sides)
    sides = [[record(root, c, "decode", K128, s) for s in text_starts] for c in (base, cand)]
    absent = [p.stem for side in sides for p in side if not p.exists()]
    bad += [f"{name}: no record" for name in absent]
    if not absent:
        out["texts"] = speed.compare_texts(*sides, K128)
        out["texts_32k"] = speed.compare_texts(*sides, K32)
        if out["texts"] is None:
            bad.append(f"{base} or {cand}: a type of text has no speed at 128K")
    if bad:
        raise Missing("\n".join(bad))
    out["cycles"] = {side: [cycles(root, c, s) for s in text_starts] for side, c in (("base", base), ("cand", cand))}
    return out


def decide(root: Path, now: Optional[float] = None) -> int:
    pending = load(root / "results/pending.json", None)
    if not pending:
        raise Missing("no iteration is in progress")
    n = pending["n"]
    found = compared(root, pending["best"], pending["candidate"], {K128: [f"i{n}s1", f"i{n}s2"]}, [f"i{n}s1"])
    (texts, low, _), turn = found["texts"]["ratio"], found["turn"][K128]["t_turno_s"]["ratio"][0]
    better = texts >= TEXTS_MIN and low > 1 and turn <= TURN_MAX
    iterations = load(root / "results/iterations.json", [])
    iterations.append({**pending, "new_best": better, "hours_at_end": round(hours(root, now), 2), **found})
    save(root / "results/iterations.json", iterations)
    (root / "results/pending.json").unlink()
    print("iteration {}: {} against {}: 8 texts {:.3f} ({:.3f} to {:.3f}), turn at 128K {:.3f}".format(
        n, pending["candidate"], pending["best"], *found["texts"]["ratio"], turn))
    for side in ("base", "cand"):
        for c in found["cycles"][side]:
            print(f"  {side}: " + (f"{c['tokens_per_cycle']:.2f} tokens per cycle, {c['ms_per_cycle']:.1f} ms per cycle" if c else "no counters"))
    print(f"{'NEW BEST: ' + pending['candidate'] if better else 'NO GAIN: the best is still ' + pending['best']}")
    return 0


def drop(root: Path, reason: Optional[str]) -> int:
    pending = load(root / "results/pending.json", None)
    if not pending or not reason:
        raise Missing("drop needs an iteration in progress and --reason")
    refused = load(root / "results/refused.json", {"refused": []})
    refused["refused"].append(pending["change"])
    refused.setdefault("dropped", []).append({**pending, "reason": reason})
    save(root / "results/refused.json", refused)
    (root / "results/pending.json").unlink()
    print(f"DROPPED: {pending['candidate']}")
    return 0


def final_queue(root: Path) -> int:
    if load(root / "results/pending.json", None):
        raise Missing("an iteration is in progress: run `decide` first")
    best = best_of(load(root / "results/iterations.json", []))
    if best == "base":
        print("no configuration won, so there is nothing to confirm. Run `final`")
        return 0
    order = (("base", 1), (best, 1), (best, 2), ("base", 2), ("base", 3), (best, 3))
    lines = [(c, "speed", K128, f"f{s}") for c, s in order] + [(c, "decode", K128, f"f{s}") for c, s in order[:4]]
    lines += [(c, "speed", K32, f"f{s}") for c, s in order]
    print(f"NEXT: {queue(root, 'final', f'Confirmation: {label(best)} against the base configuration', lines).relative_to(root)}")
    return 0


def final(root: Path) -> int:
    iterations = load(root / "results/iterations.json", [])
    best, result = best_of(iterations), {}
    if best == "base":
        result["outcome"] = "keep the default"
        starts = {K128: [p for p in sorted((root / "results").glob(f"base-speed-{K128}-i[1-9]*.jsonl")) if not speed.problems(p)]}
    else:
        names = {c: [f"f{s}" for s in range(1, n + 1)] for c, n in FINAL_STARTS.items()}
        result = compared(root, "base", best, names, [f"f{s}" for s in range(1, FINAL_TEXT_STARTS + 1)])
        ratio, _, high = result["turn"][K128]["t_turno_s"]["ratio"]
        result["outcome"] = "propose for the slot" if ratio <= FINAL_TURN_MAX and high < 1 else "keep the default"
        starts = {c: [record(root, best, "speed", c, s) for s in names[c]] for c in names}
    result.update(best=best, quality_test=bool({"gsq", "st16"} & set(best.split("_"))),
                  driver={c: stats.compare_boots([DRIVER / f for f in DRIVER_FILES[c]], paths) for c, paths in starts.items()})
    save(root / "results/comparison.json", result)
    text = markdown(iterations, result)
    (root / "results/comparison.md").write_text(text)
    print(text)
    return 0


def speeds(title: str, names: tuple[str, str], groups: dict) -> str:
    text = f"\n## {title}\n\n| Context | Measure | {names[0]} | {names[1]} | Ratio (95% interval) | Reading |\n|---|---|---:|---:|---|---|\n"
    for context, group in groups.items():
        for field, (name, unit) in FIELDS.items():
            g = group[field]
            cells = [f"{statistics.median(g[side]):.4g} {unit}" if g[side] else "no data" for side in ("base", "cand")]
            ratio = "{:.3f} ({:.3f} to {:.3f})".format(*g["ratio"]) if g["ratio"] else ""
            text += f"| {int(context) // 1024}K | {name} | {cells[0]} | {cells[1]} | {ratio} | {g['word']} |\n"
    return text


def markdown(iterations: list[dict], result: dict) -> str:
    text = f"# Comparison\n\nOUTCOME: {result['outcome']}\n\nBest configuration: {label(result['best'])} (`{result['best']}`)\n"
    text += "\n## Iterations\n\n| | Candidate | Against | Writing speed, 8 texts at 128K (95% interval) | Turn at 128K | Tokens per cycle | ms per cycle | Result |\n"
    text += "|---|---|---|---|---:|---:|---:|---|\n"
    for i in iterations:
        pair = [i["cycles"][side][0] for side in ("base", "cand")]
        counters = [" → ".join(f"{c[key]:.{digits}f}" if c else "?" for c in pair) for key, digits in (("tokens_per_cycle", 2), ("ms_per_cycle", 1))]
        turn = next(iter(i["turn"].values()))["t_turno_s"]["ratio"][0]
        text += f"| {i['n']} | {label(i['candidate'])} | {label(i['best'])} | " + "{:.3f} ({:.3f} to {:.3f})".format(*i["texts"]["ratio"])
        text += f" | {turn:.3f} | {counters[0]} | {counters[1]} | {'new best' if i['new_best'] else 'no gain'} |\n"
    if "turn" in result:
        text += speeds("Confirmation, new starts", ("Base configuration", label(result["best"])), result["turn"])
        for name, key in (("128K", "texts"), ("32K", "texts_32k")):
            t = result[key]
            if t:
                text += f"\n## Writing speed by type of text, {name}\n\nRatio " + "{:.3f} ({:.3f} to {:.3f})".format(*t["ratio"]) + f", {t['word']}\n\n"
                text += f"| Text | Base configuration | {label(result['best'])} | Ratio |\n|---|---:|---:|---:|\n"
                text += "".join(f"| {n} | {b:.1f} tok/s | {c:.1f} tok/s | {r:.2f} |\n" for n, (b, c, r) in t["texts"].items())
    return text + speeds("NemoChonk-Nano against Flash-Next Swift 1.5", ("Flash-Next Swift 1.5, Splash 1.9.2, effort xhigh (recorded)",
                         f"NemoChonk-Nano base, {label(result['best'])}, effort high"), result["driver"])


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("smoke", "next", "decide", "drop", "final-queue", "final"))
    parser.add_argument("--splash", help="a newer version of Splash that is installed, for example 1.9.4")
    parser.add_argument("--reason", help="why the candidate fails, for drop")
    parser.add_argument("--campaign", type=Path, default=CAMPAIGN)
    args = parser.parse_args(argv)
    if args.splash and not re.fullmatch(r"\d+\.\d+\.\d+", args.splash):
        parser.error("--splash is not a version")
    try:
        if args.step == "next":
            return next_step(args.campaign, args.splash)
        if args.step == "drop":
            return drop(args.campaign, args.reason)
        return {"smoke": smoke, "decide": decide, "final-queue": final_queue, "final": final}[args.step](args.campaign)
    except Missing as error:
        print(f"iterate: {error}", file=sys.stderr)
        return 65


if __name__ == "__main__":
    sys.exit(main())
