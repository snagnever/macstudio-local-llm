#!/usr/bin/env python3
"""The statistics of a comparison between two arms. Python 3.9 (the rig's) and no dependency.

usage: stats.py answers --base FILE... --cand FILE...   right answers and tokens on the same questions
       stats.py turn FILE...                            turn time and speed of the records of cache_probe.py
       stats.py boots --base FILE... --cand FILE...     ratio of the turn time and the speed, one file per server start
Add --json for a program. The functions can be imported too.

answers  counts the questions that only one side gets right, with the p-value of the exact McNemar test, and gives the ratio
         of the tokens with a 95% interval (a bootstrap over the questions). It reads the files of bench2.py and
         tool_call_bench.py. Questions that only one side has are left out, and their number is shown.
turn     T_turno: the median time to the first token of tool_turn, plus 512 tokens at the median warm decode speed.
boots    the ratio of the geometric means with a 95% interval (Welch, on the logarithms). It needs 2 starts per arm; with 3,
         the interval is wide.

Words of the last column (AGENTS.md, "Comparisons"): "likely real" is p < 0.05 or an interval without 1. "not enough data" is
a McNemar test with fewer than 6 differing questions, which can never reach p < 0.05. The rest is "within noise", and that
does not prove that the two sides are equal. With many comparisons, one "likely real" can be chance.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from pathlib import Path
from typing import Iterable, Optional

ANSWER_TOKENS = 512
WARM = ("identical", "append", "tool_turn")
# 97.5% quantile of Student's t for 1 to 30 degrees of freedom.
T_975 = (12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131,
         2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042)


def mcnemar(only_base: int, only_cand: int) -> float:
    """p-value of the exact two-sided McNemar test, from the questions that only one side gets right."""
    n = only_base + only_cand
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(only_base, only_cand) + 1)) / 2 ** n)


def ratio_paired(base: list[float], cand: list[float], draws: int = 5000, seed: int = 42) -> tuple[float, float, float]:
    """Ratio of the totals cand / base over the same questions, and its 95% interval."""
    if len(base) != len(cand):
        raise ValueError("the two lists must have the same questions")
    if not sum(base):
        raise ValueError("the total of the base is zero")
    rng, size, ratios = random.Random(seed), len(base), []
    for _ in range(draws):
        pick = [rng.randrange(size) for _ in range(size)]
        total = sum(base[i] for i in pick)
        if total:
            ratios.append(sum(cand[i] for i in pick) / total)
    ratios.sort()
    return sum(cand) / sum(base), ratios[int(0.025 * len(ratios))], ratios[int(0.975 * len(ratios)) - 1]


def ratios_paired(base: dict[str, list], cand: dict[str, list], rates: dict[str, tuple[str, Optional[str]]],
                  draws: int = 2000, seed: int = 42) -> dict[str, Optional[tuple[float, float, float]]]:
    """Several ratios cand / base over the same questions, and their 95% intervals, from one set of samples.

    `base` and `cand` have the columns: a number for each question. A rate is (top, bottom): the total of one column, divided by
    the total of another one, such as the tokens for each right answer. With no bottom, it is the total. None: a total is zero."""
    def ratio(total: dict) -> dict[str, Optional[float]]:
        found = {}
        for name, (top, bottom) in rates.items():
            sides = [(total[side, top], total[side, bottom] if bottom else 1) for side in (0, 1)]
            found[name] = None if not (sides[0][0] and sides[0][1] and sides[1][1]) else (sides[1][0] / sides[1][1]) / (sides[0][0] / sides[0][1])
        return found

    names = {name for rate in rates.values() for name in rate if name}
    columns = {(side, name): values[name] for side, values in enumerate((base, cand)) for name in names}
    if len({len(values) for values in columns.values()}) != 1:
        raise ValueError("the columns must have the same questions")
    rng, size = random.Random(seed), len(next(iter(columns.values())))
    whole, seen = ratio({key: sum(values) for key, values in columns.items()}), {name: [] for name in rates}
    for _ in range(draws):
        pick = rng.choices(range(size), k=size)
        for name, value in ratio({key: sum([values[i] for i in pick]) for key, values in columns.items()}).items():
            if value is not None:
                seen[name].append(value)
    for values in seen.values():
        values.sort()
    return {name: None if value is None else (value, seen[name][int(0.025 * len(seen[name]))], seen[name][int(0.975 * len(seen[name])) - 1])
            for name, value in whole.items()}


def difference_paired(base: list[float], cand: list[float], draws: int = 5000, seed: int = 42) -> tuple[float, float, float]:
    """Mean of cand - base over the same questions, and its 95% interval. For scores, where a total can be zero."""
    if len(base) != len(cand) or not base:
        raise ValueError("the two lists must have the same questions")
    rng, size, diffs = random.Random(seed), len(base), [c - b for b, c in zip(base, cand)]
    means = sorted(sum(diffs[rng.randrange(size)] for _ in range(size)) / size for _ in range(draws))
    return sum(diffs) / size, means[int(0.025 * draws)], means[int(0.975 * draws) - 1]


def ratio_runs(base: list[float], cand: list[float]) -> tuple[float, float, float]:
    """Ratio of the geometric means cand / base of independent runs, and its 95% interval."""
    if min(len(base), len(cand)) < 2:
        raise ValueError("2 runs per side are necessary for an interval")
    logs = [[math.log(v) for v in side] for side in (base, cand)]
    diff = statistics.mean(logs[1]) - statistics.mean(logs[0])
    parts = [statistics.variance(side) / len(side) for side in logs]
    spread = sum(parts)
    if spread == 0:
        return math.exp(diff), math.exp(diff), math.exp(diff)
    freedom = spread ** 2 / sum(p ** 2 / (len(side) - 1) for p, side in zip(parts, logs))
    margin = T_975[min(max(int(freedom), 1), len(T_975)) - 1] * math.sqrt(spread)
    return math.exp(diff), math.exp(diff - margin), math.exp(diff + margin)


def word(p: Optional[float] = None, differing: int = 0, interval: Optional[tuple] = None) -> str:
    if interval:
        return "within noise" if interval[-2] <= 1 <= interval[-1] else "likely real"
    if differing < 6:
        return "not enough data"
    return "likely real" if p < 0.05 else "within noise"


def read(paths: Iterable[Path]) -> list[dict]:
    return [json.loads(line) for path in paths for line in Path(path).read_text(encoding="utf-8").split("\n") if line.strip()]


def by_question(rows: list[dict]) -> dict[tuple, dict]:
    """{(test, question): row}. Two rows for one question are an error: they are two rounds, so compare them apart."""
    out: dict[tuple, dict] = {}
    for row in rows:
        ids = [row.get(k) for k in ("lcb_question_id", "dataset_idx", "case_id", "question_num") if row.get(k) is not None]
        if not ids:
            raise ValueError("a row has no question id")
        key = (row.get("benchmark") or row.get("suite"), ids[0])
        if key in out:
            raise ValueError(f"question {key} is there twice. Give one round per side")
        out[key] = row
    return out


def is_right(row: dict) -> bool:
    return bool(row["correct"] if "correct" in row else row["score_pass"])


def compare_answers(base_rows: list[dict], cand_rows: list[dict]) -> dict:
    base, cand = by_question(base_rows), by_question(cand_rows)
    common = sorted(base.keys() & cand.keys(), key=str)
    if not common:
        raise ValueError("the two sides have no question in common")
    right = [(is_right(base[k]), is_right(cand[k])) for k in common]
    lost, won = right.count((True, False)), right.count((False, True))
    p = mcnemar(lost, won)
    out = {"questions": len(common), "left_out": len(base.keys() ^ cand.keys()),
           "right_base": sum(b for b, _ in right), "right_cand": sum(c for _, c in right),
           "lost": lost, "won": won, "p": p, "answers": word(p=p, differing=lost + won)}
    for field in ("reasoning_tokens", "completion_tokens"):
        values = [[side[k].get(field) or 0 for k in common] for side in (base, cand)]
        if sum(values[0]):
            ratio = ratio_paired(*values)
            out[field] = {"base": sum(values[0]), "cand": sum(values[1]), "ratio": ratio, "word": word(interval=ratio)}
    return out


def served(record: dict) -> bool:
    """The request ended. A refused or broken request has a time to failure, not a speed."""
    return record.get("finish_reason") in ("stop", "length") and (record.get("error") or "finish_reason:length") == "finish_reason:length"


def turn(records: list[dict]) -> dict[str, Optional[float]]:
    def median(field: str, scenarios: tuple[str, ...]) -> Optional[float]:
        values = [r[field] for r in records if served(r) and r.get("scenario") in scenarios and r.get(field) is not None]
        return statistics.median(values) if values else None

    first, decode, cold = median("ttft_ms", ("tool_turn",)), median("decode_tps", WARM), median("ttft_ms", ("cold",))
    return {"t_turno_s": first / 1000 + ANSWER_TOKENS / decode if first is not None and decode else None,
            "warm_decode_tps": decode, "cold_ttft_s": cold / 1000 if cold is not None else None}


def compare_boots(base: list[Path], cand: list[Path]) -> dict:
    sides = [[turn(read([path])) for path in side] for side in (base, cand)]
    out = {}
    for field in ("t_turno_s", "warm_decode_tps", "cold_ttft_s"):
        values = [[boot[field] for boot in side if boot[field] is not None] for side in sides]
        if min(map(len, values)) < 2:
            out[field] = {"base": values[0], "cand": values[1], "ratio": None, "word": "not enough data"}
        else:
            ratio = ratio_runs(*values)
            out[field] = {"base": values[0], "cand": values[1], "ratio": ratio, "word": word(interval=ratio)}
    return out


def show(result: dict) -> None:
    for name, value in result.items():
        if isinstance(value, dict):
            sides = ["/".join(f"{v:.4g}" for v in value[s]) if isinstance(value[s], list) else str(value[s]) for s in ("base", "cand")]
            ratio = value["ratio"]
            shown = f"{ratio[0]:.2f} (95% {ratio[1]:.2f} to {ratio[2]:.2f})" if ratio else "no ratio"
            print(f"{name}: {sides[0]} -> {sides[1]}, {shown}, {value['word']}")
        else:
            print(f"{name}: {value:.4g}" if isinstance(value, float) else f"{name}: {value}")


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("answers", "boots", "turn"):
        p = commands.add_parser(name)
        if name == "turn":
            p.add_argument("files", type=Path, nargs="+")
        else:
            p.add_argument("--base", type=Path, nargs="+", required=True)
            p.add_argument("--cand", type=Path, nargs="+", required=True)
        p.add_argument("--json", action="store_true")
    a = parser.parse_args(argv)
    try:
        if a.command == "answers":
            result = compare_answers(read(a.base), read(a.cand))
        elif a.command == "boots":
            result = compare_boots(a.base, a.cand)
        else:
            result = turn(read(a.files))
    except (ValueError, OSError, KeyError) as error:
        print(f"stats: {error}", file=sys.stderr)
        return 65
    if a.json:
        print(json.dumps(result, indent=2))
    else:
        show(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
