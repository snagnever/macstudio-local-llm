#!/usr/bin/env python3
"""The seconds for each token of the ways of ab.py, on the same prompts. usage: compare.py results/<engine>.jsonl..."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools/bench"))
from stats import ratio_paired, word  # noqa: E402

for name in sys.argv[1:]:
    rows = [json.loads(line) for line in Path(name).read_text().splitlines()]
    bad = {row["block"] for row in rows if row["error"] or not row["completion_tokens"]}
    cost = {way: {row["block"]: row["elapsed_s"] / row["completion_tokens"] for row in rows if row["way"] == way and row["block"] not in bad}
            for way in ("whole", "live", "page")}
    blocks = sorted(set.intersection(*(set(one) for one in cost.values())))
    same = sum(len({row["completion_tokens"] for row in rows if row["block"] == block}) == 1 for block in blocks)
    print(f"{Path(name).stem}: {len(blocks)} blocks, {len(bad)} left out, {same} with the same number of tokens in the three ways")
    for way, one in cost.items():
        print(f"  {way:<5} {len(blocks) / sum(one[b] for b in blocks):7.2f} tok/s")
    for base, way in (("whole", "live"), ("whole", "page"), ("live", "page")):
        ratio, low, high = ratio_paired([cost[base][b] for b in blocks], [cost[way][b] for b in blocks])
        print(f"  time of {way} over {base}: {ratio:.4f} (95% {low:.4f} to {high:.4f}), {word(interval=(low, high))}")
