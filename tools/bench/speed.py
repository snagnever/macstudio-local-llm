#!/usr/bin/env python3
"""Check and compare the records of the two speed probes, start by start. Python 3.9 (the rig's) and no dependency.

It is a module: the rule of a campaign imports it. stats.py has the statistics.

problems(path)        what makes a start of cache_probe.py not valid: a missing or failed scenario, wrong keys, a cold cache, a warm "cold"
compare_texts(...)    speed ratio of two arms over the types of text of decode_probe.py: the geometric mean and its 95% interval. The
                      interval has the spread between the texts. It does not have the spread between two starts of one server
compare_starts(...)   the same ratio over several contexts, with a second interval, between the starts. For a decision, both must be above 1
splash_cycles(path)   tokens per cycle and time per cycle of a Splash server, from logs/<name>-status.jsonl. A better draft changes the
                      first number, and a faster kernel or format changes the second. The page comes every 5 s, so the end of the last
                      reply is missing
"""
from __future__ import annotations

import json
import math
import statistics
from pathlib import Path
from typing import Iterable, Optional

import stats

CACHE_MIN = 0.90  # tokens from the cache, over the prompt, in a warm scenario
COLD_MAX = 0.05
MIN_TOKENS = 256  # a shorter reply does not measure a speed


def problems(path: Path) -> list[str]:
    records = stats.read([path])
    seen = {r.get("scenario") for r in records if stats.served(r)}
    found = [f"{path.stem}: no answer in {name}" for name in ("cold", *stats.WARM) if name not in seen]
    for r in records:
        where, hit = f"{path.stem} {r.get('scenario')}", r.get("cache_hit_ratio") or 0
        if not stats.served(r):
            found.append(f"{where}: {r.get('error')}")
        elif not r.get("correct"):
            found.append(f"{where}: wrong keys")
        elif r["scenario"] in stats.WARM and hit < CACHE_MIN:
            found.append(f"{where}: cache hit {hit:.2f}")
        elif r["scenario"] == "cold" and hit > COLD_MAX:
            found.append(f"{where}: the cache was not empty")
    return found


def by_text(paths: Iterable[Path], context: int) -> dict[str, float]:
    """{type of text: tok/s} over the replies that are long enough. A text with fewer than half of its replies is left out."""
    asked: dict[str, int] = {}
    totals: dict[str, list] = {}
    for r in stats.read(paths):
        if r["record_type"] != "decode" or r["context"] != context:
            continue
        asked[r["task"]] = asked.get(r["task"], 0) + 1
        if not r["error"] and r["completion_tokens"] >= MIN_TOKENS:
            totals.setdefault(r["task"], []).append((r["completion_tokens"] - 1, r["decode_s"]))
    return {task: sum(t for t, _ in v) / sum(s for _, s in v) for task, v in totals.items() if len(v) >= asked[task] / 2}


def compare_texts(base: Iterable[Path], cand: Iterable[Path], context: int, texts: int = 8) -> Optional[dict]:
    """None when a side does not have every text."""
    sides = [by_text(paths, context) for paths in (base, cand)]
    if sides[0].keys() != sides[1].keys() or len(sides[0]) < texts:
        return None
    names = sorted(sides[0])
    logs = stats.difference_paired(*[[math.log(side[t]) for t in names] for side in sides])
    ratio = [math.exp(v) for v in logs]
    means = [math.exp(sum(math.log(side[t]) for t in names) / len(names)) for side in sides]
    return {"base": means[0], "cand": means[1], "ratio": ratio, "word": stats.word(interval=ratio),
            "texts": {t: [sides[0][t], sides[1][t], sides[1][t] / sides[0][t]] for t in names}}


def compare_starts(base: list[Path], cand: list[Path], contexts: Iterable[int]) -> dict:
    """Writing speed of cand over base. ratio: over the pairs of text and context. Each path is one start of the server."""
    mean = lambda values: math.exp(statistics.mean(map(math.log, values)))  # noqa: E731
    contexts = list(contexts)
    starts = [[{(c, t): tps for c in contexts for t, tps in by_text([path], c).items()} for path in side] for side in (base, cand)]
    keys = sorted(starts[0][0])
    if not keys or any(sorted(start) != keys for side in starts for start in side):
        raise ValueError("a start does not have every text")
    sides = [{k: mean(start[k] for start in side) for k in keys} for side in starts]
    texts = [math.exp(v) for v in stats.difference_paired(*[[math.log(side[k]) for k in keys] for side in sides])]
    speeds = [[mean(start.values()) for start in side] for side in starts]
    return {"base": mean(sides[0].values()), "cand": mean(sides[1].values()), "ratio": texts[0], "texts_interval": texts[1:],
            "starts_interval": list(stats.ratio_runs(*speeds)[1:]), "start_tps": speeds,
            "pairs": {f"{t} {c}": [sides[0][c, t], sides[1][c, t]] for c, t in keys}}


def splash_cycles(path: Path) -> Optional[dict]:
    """None when the file has no page with a decode cycle."""
    if not path.exists():
        return None
    for line in reversed(path.read_text(encoding="utf-8").splitlines()):
        try:
            metrics = json.loads(line)["status"]["metrics"]
            tokens, accepted = metrics["decode_output_tokens"], metrics["accepted_draft_tokens"]
            cycles = tokens - accepted
            if cycles > 0:
                return {"tokens_per_cycle": tokens / cycles, "ms_per_cycle": metrics["decode_wall_ms"] / cycles, "accepted": accepted}
        except (ValueError, KeyError, TypeError):
            continue
    return None
