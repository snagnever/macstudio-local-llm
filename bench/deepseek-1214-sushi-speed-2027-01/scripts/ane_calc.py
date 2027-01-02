#!/usr/bin/env python3
"""The calculated time of each Neural Engine hypothesis, by the rule of stage 2 of plan-ane.md. Python 3.9 and no dependency.

usage: ane_calc.py    reads results/ane-profile.json, ane-alone.jsonl, ane-plain-beside-N.jsonl and the reads plain-read-2, plain-read-3 and
                      plain-beside-1, -2. Writes results/decision-ane.json and prints it. Exit 0 one hypothesis or more runs, 1 none, 66 a result is missing

ane-profile.json has the GPU seconds for 16,384 tokens in 20 layers: "attention", "experts", and each projection in "projections".
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

CAMPAIGN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CAMPAIGN.parents[1] / "tools/bench"))
import stats  # noqa: E402

RESULTS = CAMPAIGN / "results"
LAYERS, BLOCKS, TOKENS = 20, 4, 4096
ERROR_MAX = 0.01
# What waits at each delivery beside the time of the Neural Engine: a GPU buffer starts up to 170 us after it could (docs/internals.md of Splash).
DELIVERY_S = 170e-6
INPUT, OUTPUT = ("wq_a", "wq_b"), ("wo_a", "wo_b")


def calculate(gpu: dict, engine: dict[str, float], slow: float) -> dict[str, float]:
    """{hypothesis: time over the time of today}. engine: seconds of each projection for 16,384 tokens. slow: the time of the GPU beside it over alone."""
    moved, attention, experts = gpu["projections"], gpu["attention"], gpu["experts"]

    def overlap(gpu_s: float, names: tuple) -> float:
        engine_s = sum(engine[n] for n in names)
        return max(gpu_s + (slow - 1) * min(engine_s, gpu_s), engine_s) + DELIVERY_S * LAYERS * BLOCKS * len(names)

    entry, exit_ = sum(moved[n] for n in INPUT), sum(moved[n] for n in OUTPUT)
    times = {"ane-shared": attention + overlap(experts - moved["shared"], ("shared",)),
             "ane-input": attention - entry + overlap(experts - moved["shared"], ("shared", *INPUT)),
             # The output of the last block of a layer has no attention of a next block to run beside it.
             "ane-all": overlap(attention + experts - moved["shared"] - entry - exit_, ("shared", *INPUT, *OUTPUT)) + sum(engine[n] for n in OUTPUT) / BLOCKS}
    return {name: value / (attention + experts) for name, value in times.items()}


def seconds(rows: list[dict], kind: str) -> dict[str, float]:
    """{projection: seconds for 16,384 tokens in 20 layers}, from the median round of the calls of TOKENS tokens."""
    out = {}
    for op in ("shared", *INPUT, *OUTPUT):
        mine = [r["ms_queued"] * r["calls"] for r in rows if r["op"] == op and r["kind"] == kind and r["tokens"] == TOKENS and r["round"] > 0]
        if not mine:
            raise KeyError(f"{op} {kind} beside Sushi")
        out[op] = statistics.median(mine) / 1000 * BLOCKS * LAYERS
    return out


def cold(name: str) -> float:
    rows = [r for r in stats.read([RESULTS / f"{name}.jsonl"]) if r.get("scenario") == "cold" and stats.served(r)]
    return rows[-1]["ttft_ms"]


def main() -> int:
    try:
        gpu = json.loads((RESULTS / "ane-profile.json").read_text(encoding="utf-8"))
        alone = stats.read([RESULTS / "ane-alone.jsonl"])
        beside = [r for n in (1, 2) for r in stats.read([RESULTS / f"ane-plain-beside-{n}.jsonl"])]
        reads = [[cold(f"plain-{test}-{n}") for n in numbers] for test, numbers in (("read", (2, 3)), ("beside", (1, 2)))]
        kind = beside[0]["kind"]
        engine = seconds(beside, kind)
    except (OSError, KeyError, IndexError) as error:
        print(f"ane_calc: missing or not valid: {error}", file=sys.stderr)
        return 66
    slow = statistics.mean(reads[1]) / statistics.mean(reads[0])
    errors = {op: max(r["error"] for r in alone if r["op"] == op and r["kind"] == kind) for op in engine}
    times = calculate(gpu, engine, max(slow, 1.0))
    uses = {"ane-shared": ("shared",), "ane-input": ("shared", *INPUT), "ane-all": ("shared", *INPUT, *OUTPUT)}
    go = [name for name, ratio in times.items() if ratio < 1 and all(errors[op] <= ERROR_MAX for op in uses[name])]
    found = {"kind": kind, "time over today": times, "runs": go, "Neural Engine beside Sushi, s": engine, "GPU, s": gpu, "largest error": errors,
             "first read, ms": {"alone": reads[0], "beside": reads[1], "ratio": slow}}
    text = json.dumps(found, indent=2)
    (RESULTS / "decision-ane.json").write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if go else 1


if __name__ == "__main__":
    sys.exit(main())
