#!/usr/bin/env python3
"""Compare the ways of ab.py on the same prompts. usage: compare.py results/<engine>.jsonl...

token    the time of the request for each generated token, as the client sees it. The rule of plan.md uses it
cycle    the time of one decode cycle of the engine (Splash only). The text changes it less
outside  the time of the request that is not decoding, for each generated token (Splash only)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools/bench"))
from stats import ratio_paired, word  # noqa: E402

for name in sys.argv[1:]:
    rows = [json.loads(line) for line in Path(name).read_text().splitlines()]
    bad = {row["block"] for row in rows if row["error"] or not row["completion_tokens"]}
    good = [row for row in rows if row["block"] not in bad]
    blocks = sorted(set.intersection(*({row["block"] for row in good if row["way"] == way} for way in ("whole", "live", "page"))))
    same = sum(len({row["completion_tokens"] for row in rows if row["block"] == block}) == 1 for block in blocks)
    print(f"{Path(name).stem}: {len(blocks)} blocks, {len(bad)} left out, {same} with the same number of tokens in the three ways")
    measures = {"token": ("ms", lambda row: 1000 * row["elapsed_s"] / row["completion_tokens"])}
    if all("cycles" in row for row in good):
        measures["cycle"] = ("ms", lambda row: row["cycles_ms"] / row["cycles"])
        measures["outside"] = ("ms", lambda row: (1000 * row["elapsed_s"] - row["cycles_ms"]) / row["completion_tokens"])
    for measure, (unit, value) in measures.items():
        cost = {way: {row["block"]: value(row) for row in good if row["way"] == way} for way in ("whole", "live", "page")}
        print(f"  {measure}: " + ", ".join(f"{way} {sum(one[b] for b in blocks) / len(blocks):.3f} {unit}" for way, one in cost.items()))
        for base, way in (("whole", "live"), ("whole", "page"), ("live", "page")):
            ratio, low, high = ratio_paired([cost[base][b] for b in blocks], [cost[way][b] for b in blocks])
            print(f"    {way} over {base}: {ratio:.4f} (95% {low:.4f} to {high:.4f}), {word(interval=(low, high))}")
