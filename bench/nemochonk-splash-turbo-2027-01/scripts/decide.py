#!/usr/bin/env python3
"""The rules of plan.md. Python 3.9 (the rig's) and no dependency.

usage: decide.py correct   after stage 1: results/correct.json, which changes are right enough to go on, and is the Neural Engine in use
       decide.py cycles    after stage 2: results/cycles.json, which small changes are faster
       decide.py reading   after stage 3: results/reading.json, does Splash-turbo read the prompt faster
       decide.py queue     the final arms of each pack: results/final-arms.json and scripts/queue-final.txt
       decide.py final     after stage 4: results/comparison.{json,md}
Exit 0, 3 when no change passed (queue: there is no stage 4), or 65 when data is missing or not valid.
"""
from __future__ import annotations

import json
import math
import statistics
import sys
from pathlib import Path

import arms
import speed
import stats

KL_LIMIT, CYCLE_LIMIT, READ_LIMIT, WRITE_LIMIT, WRITE_FLOOR = 2.0, 0.99, 0.90, 1.03, 0.98
ROWS, REPEATS, K32, K128 = (1, 2, 4, 8), range(1, 5), 32768, 131072
DECODE_STARTS, TURN_STARTS, READ_STARTS = range(1, 6), range(3, 6), range(1, 3)
SMOKES = ("gsq-paired", "gsq-p1706", "gsq-paired-st16", "gsq-turbo", "gsq-all", "oq-base", "oq-paired", "oq-p1699", "oq-turbo", "oq-all")
CHANGES = {"gsq": ("p1706", "st16", "turbo"), "oq": ("p1699", "turbo")}


class Missing(Exception):
    pass


def gm(values) -> float:
    return math.exp(statistics.mean(map(math.log, values)))


def rows_of(path: Path) -> list[dict]:
    return stats.read([path]) if path.exists() else []


def neural_engine(path: Path) -> dict | None:
    """The part of the Neural Engine in the last status page: {"state": "split", "work": "mixers", ...}."""
    def find(node):
        if isinstance(node, dict):
            if isinstance(node.get("ane_ffn"), dict):
                return node["ane_ffn"]
            return next((f for f in map(find, node.values()) if f), None)
        return None
    found = None
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        try:
            found = find(json.loads(line)) or found
        except ValueError:
            continue
    return found


def correct(results: Path, logs: Path) -> dict:
    problems = [p for arm in SMOKES for p in (speed.problems(results / f"{arm}-smoke-1.jsonl") if (results / f"{arm}-smoke-1.jsonl").exists() else [f"{arm}-smoke-1: no file"])]
    out = {"limit": KL_LIMIT, "smoke_problems": problems, "packs": {}}
    for pack, changes in CHANGES.items():
        found = {r["arm"]: r for r in rows_of(results / "predictions.jsonl") if r["pack"] == pack and not r["error"]}
        if "noise" not in found:
            raise Missing(f"predictions.jsonl: no noise of {pack}")
        noise, verdicts = found["noise"]["kl"], {}
        for change in changes:
            if change not in found:
                verdicts[change] = {"passes": False, "why": "no valid run of teacher-logits"}
                continue
            value = found[change]["kl"]
            verdicts[change] = {"passes": value <= KL_LIMIT * noise, "kl": value, "over_noise": value / noise if noise else None}
        engine = neural_engine(logs / f"{pack}-turbo-smoke-1-status.jsonl")
        out["packs"][pack] = {"noise_kl": noise, "changes": verdicts, "neural_engine": engine, "neural_engine_in_use": bool(engine) and engine.get("state") == "split"}
    return out


def cycles(results: Path) -> dict:
    good = {(r["pack"], r["arm"], r["rows"], r["repeat"]): r for r in rows_of(results / "cycles.jsonl") if not r["error"]}
    missing = [f"{pack} {arm} rows {rows} run {n}" for pack in arms.PACKS for arm in arms.CYCLE_ARMS[pack] for rows in ROWS for n in REPEATS if (pack, arm, rows, n) not in good]
    if missing:
        raise Missing("cycles.jsonl: " + ", ".join(missing))
    out: dict = {"limit": CYCLE_LIMIT, "packs": {}}
    for pack, pairs in arms.CYCLE_PAIRS.items():
        out["packs"][pack] = {}
        for change, cand, base in pairs:
            sides = [[gm(good[pack, arm, rows, n]["wall_ms"] for rows in ROWS) for n in REPEATS] for arm in (base, cand)]
            ratio = stats.ratio_runs(*sides)
            by_rows = {rows: stats.ratio_runs(*[[good[pack, arm, rows, n]["wall_ms"] for n in REPEATS] for arm in (base, cand)]) for rows in ROWS}
            same = all(len({good[pack, arm, rows, n]["digest"] for arm in (base, cand) for n in REPEATS}) == 1 for rows in ROWS)
            # These two changes must not change a bit of the output.
            exact = change not in ("paired", "p1706") or same
            out["packs"][pack][change] = {"candidate": cand, "reference": base, "ratio": ratio, "by_rows": by_rows, "same_output": same,
                                          "passes": exact and ratio[0] <= CYCLE_LIMIT and ratio[2] < 1}
    return out


def first_tokens(results: Path, arm: str, probe: str, starts) -> list[float]:
    paths = [results / f"{arm}-{probe}-{n}.jsonl" for n in starts]
    problems = [p for path in paths for p in (speed.problems(path) if path.exists() else [f"{path.stem}: no file"])]
    if problems:
        raise Missing(", ".join(problems))
    return [stats.turn(stats.read([path]))["cold_ttft_s"] for path in paths]


def reading(results: Path) -> dict:
    out: dict = {"limit": READ_LIMIT, "packs": {}}
    for pack in arms.PACKS:
        found = {}
        for name, probe in (("32K", "turn32"), ("128K", "turn128")):
            sides = [first_tokens(results, f"{pack}-{build}", probe, READ_STARTS) for build in ("paired", "turbo")]
            found[name] = {"paired_s": sides[0], "turbo_s": sides[1], "ratio": stats.ratio_runs(*sides)}
        ratio = found["128K"]["ratio"]
        out["packs"][pack] = {**found, "passes": ratio[0] <= READ_LIMIT and ratio[2] < 1}
    return out


def final_arms(right: dict, faster: dict, read: dict) -> dict:
    out = {}
    for pack in arms.PACKS:
        passed = {c for c, r in faster["packs"][pack].items() if r["passes"]} | ({"turbo"} if read["packs"][pack]["passes"] else set())
        allowed = {c for c, r in right["packs"][pack]["changes"].items() if r["passes"]} | {"paired"}
        changes = sorted(passed & allowed)
        out[pack] = {"changes": changes, "left_out_by_stage_1": sorted(passed - allowed), "reference": arms.REFERENCE[pack], "candidate": arms.candidate(pack, set(changes))}
    return out


def queue(final: dict) -> str:
    lines = ["# Stage 4, written by decide.py queue. The two sides change places, so a slow drift of the chip does not favour one."]
    for pack, side in final.items():
        if not side["candidate"]:
            continue
        ref, cand = (f"{pack}-{side[k]}" for k in ("reference", "candidate"))
        title = {ref: f"{arms.PACK_NAMES[pack]}, {arms.label(side['reference'])}", cand: f"{arms.PACK_NAMES[pack]}, {arms.label(side['candidate'])}"}
        for phase, probe, starts, what in ((f"texts-{pack}", "decode", DECODE_STARTS, "writing speed in 8 types of text"), (f"turn-{pack}", "turn128", TURN_STARTS, "agent turn at 128K")):
            lines.append(f"#: {phase} | NemoChonk-Nano {arms.PACK_NAMES[pack]}: {what}, the best combination against the reference")
            for i, n in enumerate(starts):
                for arm in ((ref, cand) if i % 2 == 0 else (cand, ref)):
                    lines += [f"#: {phase} {arm}-{probe}-{n} | {title[arm]}: {what}, start {n}", f"{phase} {arm}-{probe}-{n} bash scripts/run-arm.sh {arm} {probe} {n}"]
    return "\n".join(lines) + "\n"


def start_problems(path: Path) -> list[str]:
    if not path.exists():
        return [f"{path.stem}: no file"]
    rows = [r for r in stats.read([path]) if r["record_type"] == "decode"]
    found = [f"{path.stem} {r['task']} {r['context']}: {r['error'] or str(r['completion_tokens']) + ' tokens'}" for r in rows
             if r["error"] or r["completion_tokens"] < speed.MIN_TOKENS]
    return found + ([] if len(rows) == 32 else [f"{path.stem}: {len(rows)} of 32 replies"])


def verdict(write: dict, read: tuple) -> str:
    """write: speed.compare_starts. read: ratio of the cold first token at 128K, and its interval."""
    writes = write["ratio"] >= WRITE_LIMIT and min(write["texts_interval"][0], write["starts_interval"][0]) > 1
    reads = read[0] <= READ_LIMIT and read[2] < 1 and write["ratio"] >= WRITE_FLOOR
    return "propose the build" if writes or reads else "keep the reference"


def compare(results: Path, logs: Path) -> dict:
    final, out, problems = json.loads((results / "final-arms.json").read_text()), {}, []
    for pack, side in final.items():
        if not side["candidate"]:
            out[pack] = {"verdict": "no change passed", **side}
            continue
        names = [f"{pack}-{side[k]}" for k in ("reference", "candidate")]
        files = [[results / f"{name}-decode-{n}.jsonl" for n in DECODE_STARTS] for name in names]
        problems += [p for paths in files for path in paths for p in start_problems(path)]
        if problems:
            continue
        write = speed.compare_starts(*files, (K32, K128))
        turns = [[stats.turn(stats.read([results / f"{name}-turn128-{n}.jsonl"])) for n in TURN_STARTS] if first_tokens(results, name, "turn128", TURN_STARTS) else [] for name in names]
        read = {field: stats.ratio_runs(*[[t[field] for t in s] for s in turns]) for field in ("cold_ttft_s", "t_turno_s")}
        values = {field: [gm(t[field] for t in s) for s in turns] for field in read}
        cycle = [[speed.splash_cycles(logs / f"{path.stem}-status.jsonl") for path in paths] for paths in files]
        out[pack] = {**side, "write": write, "read": read, "read_values": values, "cycles": cycle, "verdict": verdict(write, read["cold_ttft_s"])}
    if problems:
        raise Missing(", ".join(problems))
    return out


def page(result: dict) -> str:
    lines = ["# Comparison", "", "Each ratio is the candidate over the reference, with its 95% interval.", "",
             "| Pack | Reference | Candidate | Writing | between texts | between starts | Cold first token, 128K | Agent turn, 128K | Result |", "|---|---|---|---|---|---|---|---|---|"]
    span = lambda v: f"{v[0]:.3f} to {v[1]:.3f}"  # noqa: E731
    for pack, r in result.items():
        if "write" not in r:
            lines.append(f"| {arms.PACK_NAMES[pack]} | {arms.label(r['reference'])} | none | | | | | | {r['verdict']} |")
            continue
        w, cell = r["write"], {}
        for field in ("cold_ttft_s", "t_turno_s"):
            a, b = r["read_values"][field]
            cell[field] = f"{a:.2f} to {b:.2f} s, {r['read'][field][0]:.3f}x ({span(r['read'][field][1:])})"
        lines.append(f"| {arms.PACK_NAMES[pack]} | {arms.label(r['reference'])} | {arms.label(r['candidate'])} | {w['base']:.1f} to {w['cand']:.1f} tok/s, {w['ratio']:.3f}x | "
                     f"{span(w['texts_interval'])} | {span(w['starts_interval'])} | {cell['cold_ttft_s']} | {cell['t_turno_s']} | {r['verdict']} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str], results: Path = arms.RESULTS, logs: Path = arms.LOGS) -> int:
    if len(argv) != 1 or argv[0] not in ("correct", "cycles", "reading", "queue", "final"):
        print(__doc__, file=sys.stderr)
        return 64
    save = lambda name, value: (results / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")  # noqa: E731
    load = lambda name: json.loads((results / name).read_text(encoding="utf-8"))  # noqa: E731
    try:
        if argv[0] == "queue":
            result = final_arms(load("correct.json"), load("cycles.json"), load("reading.json"))
            save("final-arms.json", result)
            (arms.CAMPAIGN / "scripts/queue-final.txt" if results == arms.RESULTS else results / "queue-final.txt").write_text(queue(result), encoding="utf-8")
            print(json.dumps(result, indent=2))
            return 0 if any(side["candidate"] for side in result.values()) else 3
        if argv[0] == "final":
            result = compare(results, logs)
            save("comparison.json", result)
            (results / "comparison.md").write_text(page(result), encoding="utf-8")
            print(page(result))
            return 0
        result = {"correct": lambda: correct(results, logs), "cycles": lambda: cycles(results), "reading": lambda: reading(results)}[argv[0]]()
    except (Missing, FileNotFoundError) as error:
        print(json.dumps({"verdict": "incomplete", "problems": str(error)}, indent=2))
        return 65
    save(f"{argv[0]}.json", result)
    print(json.dumps(result, indent=2))
    return 65 if result.get("smoke_problems") else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
