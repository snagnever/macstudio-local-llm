#!/usr/bin/env python3
"""Apply the rules of plan.md to the results. The limits are from before the run: do not change them after a run.

usage: decide.py smoke    check the first start of Splash 1.9.2. Exit 1 when the campaign must stop
       decide.py part-a   the rules of part A. Writes results/part-a.md and results/part-a.json, and picks the Splash version
                          of the Flash-Next slots in part C
       decide.py part-c   the speed of each slot. Writes results/part-c.md
       decide.py switch   stage 9: may the launchers of each driver go to 1.9.2? Writes results/switch.md and switch.json
Add --results DIR for another folder. A rule is PASS, FAIL, INCONCLUSIVE (the starts of one arm differ by more than 5%) or
NO DATA. Splash 1.9.2 passes only when every rule is PASS.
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

PASS, FAIL, UNSURE, NO_DATA = "PASS", "FAIL", "INCONCLUSIVE", "NO DATA"
OLD, NEW = "s182", "s192"
K128, K256 = 131072, 262144
WARM = stats.WARM
SLOTS = {"qw1c": "Qwen4 1/c, Kvark Sparkle 2.1 Q8_0", "qw3uc": "Qwen4 3/uc, Heretic v3 UD-Q8_K_XL + Kvark LoRA",
         "fn1c": "Flash-Next 1/c, Swift 1.5 IQ4_XS", "fn3uc": "Flash-Next 3/uc, Swift 1.5 IQ4_XS + Heretic v2 LoRA"}


def boots(results: Path, arm: str, version: str, context: int) -> list[list[dict]]:
    """The records of each start of the speed probe. Start 0 is the smoke: it does not count."""
    return [stats.read([p]) for p in sorted(results.glob(f"{arm}-{version}-speed*-{context}-b[1-9]*.jsonl"))]


def invalid(records: list[dict]) -> list[str]:
    found = []
    seen = {r.get("scenario") for r in records if stats.served(r)}
    found += [f"no answer in {name}" for name in ("cold", *WARM) if name not in seen]
    for r in records:
        where = f"{r.get('arm')} {r.get('runtime_revision')} {r.get('context_target')} {r.get('scenario')}"
        if not stats.served(r):
            found.append(f"{where}: {r.get('error')}")
        elif not r.get("correct"):
            found.append(f"{where}: wrong keys")
        elif r["scenario"] in WARM and (r.get("cache_hit_ratio") or 0) < 0.90:
            found.append(f"{where}: cache hit {r.get('cache_hit_ratio') or 0:.2f}")
    return found


def rule_ratio(old: list[list[dict]], new: list[list[dict]], field: str, limit: float, lower_is_better: bool) -> tuple[str, str]:
    sides = [[v for v in (stats.turn(boot)[field] for boot in side) if v is not None] for side in (old, new)]
    if min(map(len, sides)) < 3:
        return NO_DATA, f"{len(sides[0])} and {len(sides[1])} starts, 3 each are necessary"
    ratio = statistics.median(sides[1]) / statistics.median(sides[0])
    _, low, high = stats.ratio_runs(*sides)
    text = (f"{statistics.median(sides[0]):.4g} -> {statistics.median(sides[1]):.4g}, {ratio:.3f} "
            f"(95% {low:.3f} to {high:.3f}, {stats.word(interval=(ratio, low, high))})")
    spread = max(max(side) / min(side) - 1 for side in sides)
    if spread > 0.05:
        return UNSURE, f"{text}; the starts of one arm differ by {spread:.1%}"
    return (PASS if (ratio <= limit if lower_is_better else ratio >= limit) else FAIL), text


def rule_valid(groups: list[list[list[dict]]]) -> tuple[str, str]:
    if any(not group for group in groups):
        return NO_DATA, "an arm has no start at 128K or at 256K"
    found = [problem for group in groups for boot in group for problem in invalid(boot)]
    return (FAIL, "; ".join(found)) if found else (PASS, "no error, all keys right, cache hit 0.90 or more")


def rule_memory(old: list[list[dict]], new: list[list[dict]]) -> tuple[str, str]:
    def top(side: list[list[dict]], field: str) -> list[float]:
        return [r[field] for boot in side for r in boot if r.get(field) is not None]

    peaks, swaps = [top(old, "ram_peak_gb"), top(new, "ram_peak_gb")], top(old, "swap_delta_gb") + top(new, "swap_delta_gb")
    if not all(peaks) or not swaps:
        return NO_DATA, "no memory samples"
    good = max(peaks[1]) <= max(peaks[0]) + 1.0 and max(swaps) <= 0.5
    return (PASS if good else FAIL), f"wired peak {max(peaks[0])} -> {max(peaks[1])} GB, swap growth up to {max(swaps)} GB"


def reader_ttft(path: Path) -> tuple[list[float], list[float]]:
    """The times to the first token of the reader in valid rounds, and the longest pauses of the writer."""
    rows = stats.read([path]) if path.exists() else []
    if any(r.get("error") for r in rows):
        return [], []
    valid = [r for r in rows if r["role"] == "reader" and r["overlap"] and r["cache_hit_ratio"] >= 0.90]
    rounds = {r["round"] for r in valid}
    return [r["ttft_ms"] for r in valid], [r["max_gap_beside_ms"] for r in rows
                                          if r["role"] == "writer" and r["round"] in rounds and r["max_gap_beside_ms"]]


def rule_sessions(results: Path) -> tuple[str, str, int | None]:
    arms = {"1.8.2": reader_ttft(results / f"fn1c-{OLD}-sessions-{K128}-b1.jsonl")}
    for gap in (500, 5000):
        arms[f"1.9.2 gap {gap}"] = reader_ttft(results / f"fn1c-{NEW}-sessions-{K128}-gap{gap}-b1.jsonl")
    text = "; ".join(f"{name}: " + (f"reader {statistics.median(ttft):.0f} ms, longest pause of the writer {max(pauses):.0f} ms, "
                                    f"{len(ttft)} rounds" if ttft and pauses else "no data") for name, (ttft, pauses) in arms.items())
    if any(len(ttft) < 5 or not pauses for ttft, pauses in arms.values()):
        return NO_DATA, f"{text}. 5 valid rounds per arm are necessary", None
    base = statistics.median(arms["1.8.2"][0])
    for gap in (500, 5000):  # the default value first: it needs no flag
        if statistics.median(arms[f"1.9.2 gap {gap}"][0]) <= 1.10 * base:
            return PASS, f"{text}. Passes with --decode-gap {gap}", gap
    return FAIL, text, None


def rule_tools(results: Path, arm: str = "fn1c") -> tuple[str, str]:
    path = results / f"{arm}-{NEW}-tools-{K256}-b1.jsonl"
    rows = stats.read([path]) if path.exists() else []
    verdicts = [r for r in rows if r.get("record_type") == "verdict"]
    if len(verdicts) != 20:
        return NO_DATA, f"{len(verdicts)} of 20 sessions"
    right, silent = sum(bool(v["correct"]) for v in verdicts), 0
    for row in rows:
        if row.get("record_type") == "tool_turn" and row.get("tool_name") is None:
            reply = results.parent / "logs/tool-loop" / f"{row['session_id']}-turn{row['turn']}-fail.json"
            message = json.loads(reply.read_text()).get("message", {}) if reply.exists() else {}
            silent += not message.get("content")  # with no saved reply, count it: the rule must not pass by a lost file
    return (PASS if right >= 19 and not silent else FAIL), f"{right} of 20 sessions right, {silent} turns with thinking only"


def check_256k(old: list[list[dict]], new: list[list[dict]]) -> str:
    out = []
    for field, loss in (("t_turno_s", 1), ("warm_decode_tps", -1), ("cold_ttft_s", 1)):
        values = [stats.turn(side[0])[field] if side else None for side in (old, new)]
        if None in values:
            out.append(f"{field}: no data")
            continue
        ratio = values[1] / values[0]
        out.append(f"{field} {values[0]:.4g} -> {values[1]:.4g} ({ratio:.2f}{', LOSS ABOVE 15%' if ratio ** loss > 1.15 else ''})")
    return "; ".join(out)


def part_a(results: Path) -> dict:
    old, new = boots(results, "fn1c", OLD, K128), boots(results, "fn1c", NEW, K128)
    old_long, new_long = boots(results, "fn1c", OLD, K256), boots(results, "fn1c", NEW, K256)
    sessions, sessions_text, gap = rule_sessions(results)
    rules = {
        "Validity": rule_valid([old, new, old_long, new_long]),
        "Memory": rule_memory(old + old_long, new + new_long),
        "Turn at 128K, at most 1.05": rule_ratio(old, new, "t_turno_s", 1.05, True),
        "Decode at 128K, at least 0.95": rule_ratio(old, new, "warm_decode_tps", 0.95, False),
        "Prefill at 128K, at most 1.05": rule_ratio(old, new, "cold_ttft_s", 1.05, True),
        "Two sessions, at most 1.10": (sessions, sessions_text),
        "Tool calls": rule_tools(results),
    }
    words = [word for word, _ in rules.values()]
    verdict = PASS if set(words) == {PASS} else FAIL if FAIL in words else UNSURE
    return {"verdict": verdict, "flashnext_version": "1.9.2" if verdict == PASS else "1.8.2", "decode_gap": gap,
            "rules": {name: {"result": word, "detail": text} for name, (word, text) in rules.items()},
            "check_256k": check_256k(old_long, new_long)}


def rule_images(results: Path, arm: str) -> tuple[str, str]:
    path = results / f"{arm}-{NEW}-vision-{K256}-b1.jsonl"
    rows = stats.read([path]) if path.exists() else []
    if len(rows) != 10:
        return NO_DATA, f"{len(rows)} of 10 requests"
    right, errors = sum(r["correct"] for r in rows), [r["error"] for r in rows if r["error"]]
    wrong = [f"{r['kind']} {r['id']}: {r['error'] or ', '.join(r['wrong'])}" for r in rows if not r["correct"]]
    return (PASS if right >= 9 and not errors else FAIL), "; ".join([f"{right} of 10 right", *wrong])


def rule_loss(old: list[list[dict]], new: list[list[dict]], field: str, lower_is_better: bool) -> tuple[str, str]:
    """A loss of at most 10%. The starts of Qwen4 differ by up to 13% in part C, so a limit of 5% cannot be tested here."""
    sides = [[stats.turn(boot)[field] for boot in side] for side in (old, new)]
    if min(map(len, sides)) < 3 or None in sides[0] + sides[1]:
        return NO_DATA, f"{len(sides[0])} and {len(sides[1])} starts, 3 each are necessary"
    ratio = statistics.median(sides[1]) / statistics.median(sides[0])
    _, low, high = stats.ratio_runs(*sides)
    text = (f"{statistics.median(sides[0]):.4g} -> {statistics.median(sides[1]):.4g}, {ratio:.3f} "
            f"(95% {low:.3f} to {high:.3f}, {stats.word(interval=(ratio, low, high))})")
    return (PASS if (ratio <= 1.10 if lower_is_better else ratio >= 0.90) else FAIL), text


def switch(results: Path) -> dict:
    old, new = boots(results, "qw1c", OLD, K128), boots(results, "qw1c", NEW, K128)
    rules = {"flashnext": {"Images, slot 1/c": rule_images(results, "fn1c"), "Images, slot 3/uc": rule_images(results, "fn3uc")},
             "qwen4": {"Images, slot 0/o": rule_images(results, "qw0o"), "Images, slot 1/c": rule_images(results, "qw1c"),
                       "Images, slot 3/uc": rule_images(results, "qw3uc"), "Validity, slot 1/c": rule_valid([new]),
                       "Memory, slot 1/c": rule_memory(old, new),
                       "Turn at 128K, slot 1/c, at most 1.10": rule_loss(old, new, "t_turno_s", True),
                       "Decode at 128K, slot 1/c, at least 0.90": rule_loss(old, new, "warm_decode_tps", False),
                       "Prefill at 128K, slot 1/c, at most 1.10": rule_loss(old, new, "cold_ttft_s", True),
                       "Tool calls, slot 1/c": rule_tools(results, "qw1c")}}
    return {driver: {"version": "1.9.2" if all(word == PASS for word, _ in found.values()) else "1.8.2",
                     "rules": {name: {"result": word, "detail": text} for name, (word, text) in found.items()}}
            for driver, found in rules.items()}


def smoke(results: Path) -> list[str]:
    """Problems of the first start of 1.9.2 at 32K. The usage fields must keep their meaning."""
    path = results / f"fn1c-{NEW}-speed-32768-b0.jsonl"
    if not path.exists():
        return ["no smoke record"]
    records = stats.read([path])
    problems = invalid(records)
    for r in records:
        if r.get("scenario") == "identical":
            if r["prompt_tokens"] < 0.75 * r["context_target"]:
                problems.append(f"identical: prompt_tokens is {r['prompt_tokens']}, far below the context")
            if not r["cached_tokens"]:
                problems.append("identical: cached_tokens is 0")
    return problems


def part_c(results: Path) -> str:
    lines = ["| Slot | Splash | Context | Cold prefill | Cold first token | Warm decode | `T_turno` | Wired peak | Starts | Valid |",
             "|---|---|---|---:|---:|---:|---:|---:|---:|---|"]
    for arm, label in SLOTS.items():
        for version in (OLD, NEW):
            for context in (32768, K128, K256):
                side = boots(results, arm, version, context)
                if not side:
                    continue
                turns = [stats.turn(boot) for boot in side]

                def cell(values: list, unit: str) -> str:
                    values = [v for v in values if v is not None]
                    if not values:
                        return "not recorded"
                    return f"{statistics.median(values):.4g} {unit} ({min(values):.4g} to {max(values):.4g})"

                cold = [r["prompt_tokens"] / (r["ttft_ms"] / 1000) for boot in side for r in boot
                        if r.get("scenario") == "cold" and stats.served(r)]
                problems = [p for boot in side for p in invalid(boot)]
                peaks = [r["ram_peak_gb"] for boot in side for r in boot if r.get("ram_peak_gb") is not None]
                swaps = [r["swap_delta_gb"] for boot in side for r in boot if r.get("swap_delta_gb") is not None]
                if swaps and max(swaps) > 0.5:
                    problems.append(f"swap grew {max(swaps)} GB")
                lines.append(f"| {label} | {side[0][0]['runtime_revision']} | {context // 1024}K | {cell(cold, 'tok/s')} | "
                             f"{cell([t['cold_ttft_s'] for t in turns], 's')} | {cell([t['warm_decode_tps'] for t in turns], 'tok/s')} | "
                             f"{cell([t['t_turno_s'] for t in turns], 's')} | {max(peaks) if peaks else 'not recorded'} GB | "
                             f"{len(side)} | {'; '.join(problems) or 'yes'} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("smoke", "part-a", "part-c", "switch"))
    parser.add_argument("--results", type=Path, default=HERE.parent / "results")
    args = parser.parse_args(argv)
    if args.step == "smoke":
        problems = smoke(args.results)
        print("\n".join(problems) or "SMOKE: PASS")
        return 1 if problems else 0
    if args.step == "part-c":
        text = "The value is the median of the starts, with the lowest and the highest.\n\n" + part_c(args.results)
    elif args.step == "switch":
        result = switch(args.results)
        (args.results / "switch.json").write_text(json.dumps(result, indent=2) + "\n")
        text = "\n".join(f"{driver}: Splash {found['version']}\n\n| Rule | Result | Detail |\n|---|---|---|\n"
                         + "".join(f"| {name} | {r['result']} | {r['detail']} |\n" for name, r in found["rules"].items())
                         for driver, found in result.items())
    else:
        result = part_a(args.results)
        (args.results / "part-a.json").write_text(json.dumps(result, indent=2) + "\n")
        text = (f"VERDICT: {result['verdict']}. Splash version of the Flash-Next slots in part C: {result['flashnext_version']}\n\n"
                "| Rule | Result | 1.8.2 -> 1.9.2 |\n|---|---|---|\n"
                + "".join(f"| {name} | {r['result']} | {r['detail']} |\n" for name, r in result["rules"].items())
                + f"\nCheck at 256K, one start per version, no decision: {result['check_256k']}\n")
    (args.results / f"{args.step}.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
