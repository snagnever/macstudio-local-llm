"""Apply the decision rule of plan.md to results/. usage: summarize.py [--base nomic@llama] [results folder]

Each difference has a 95% interval of a paired bootstrap over the questions (10,000 draws, seed 0). The score of a group
is the mean of its parts: Quati and NanoBEIR-pt weigh the same in Portuguese. The last record of an arm and a set counts.
"""
import argparse
import itertools
import json
import statistics
from pathlib import Path

import numpy as np

PARTS = {"pt": [["Quati"], ["NanoMSMARCO-pt", "NanoNQ-pt", "NanoSciFact-pt"]],
         "en": [["NanoMSMARCO-en", "NanoNQ-en", "NanoSciFact-en"]], "code": [["CosQA"]]}
parser = argparse.ArgumentParser()
parser.add_argument("folder", nargs="?", default=str(Path(__file__).resolve().parents[1] / "results"))
parser.add_argument("--base", default="nomic@llama")
args = parser.parse_args()
rng = np.random.default_rng(0)


def load(name):
    path = Path(args.folder) / f"{name}.jsonl"
    return [json.loads(line) for line in open(path, encoding="utf-8")] if path.exists() else []


scores = {}
for r in load("quality"):
    scores.setdefault(r["arm"], {})[r["set"]] = r["per_query"]
scores = {a: s for a, s in scores.items() if len(s) == 8}


def group_values(arm, group):
    """One array per part of the group, in a fixed order of questions."""
    return [np.concatenate([[scores[arm][s][q] for q in sorted(scores[arm][s])] for s in part]) for part in PARTS[group]]


def group_score(arm, group):
    return float(np.mean([v.mean() for v in group_values(arm, group)]))


def difference(a, b, groups):
    """Mean difference a - b over the groups, and its 95% interval."""
    point, draws = 0.0, np.zeros(10000)
    for g in groups:
        for va, vb in zip(group_values(a, g), group_values(b, g)):
            d, weight = va - vb, 1 / len(PARTS[g]) / len(groups)
            point += weight * d.mean()
            draws += weight * d[rng.integers(0, len(d), (10000, len(d)))].mean(axis=1)
    return point, *np.percentile(draws, [2.5, 97.5])


print("nDCG@10\narm | pt | en | code | mean")
for arm in sorted(scores, key=lambda a: -sum(group_score(a, g) for g in PARTS)):
    row = [group_score(arm, g) for g in PARTS]
    print(arm, "|", " | ".join(f"{x:.3f}" for x in row), f"| {np.mean(row):.3f}")
print(f"\nDifference from {args.base} (95% interval)")
for arm in scores:
    if arm != args.base and args.base in scores:
        print(arm, "|", " | ".join("{}: {:+.3f} ({:+.3f} to {:+.3f})".format(g, *difference(arm, args.base, [g])) for g in PARTS))
print("\nDifference of the mean of the three groups")
for a, b in itertools.combinations(sorted(scores, key=lambda a: -sum(group_score(a, g) for g in PARTS)), 2):
    print(f"{a} - {b}:", "{:+.3f} ({:+.3f} to {:+.3f})".format(*difference(a, b, list(PARTS))))
print("\nSpeed and memory")
for r in load("speed"):
    print({k: r.get(k) for k in ("arm", "batch", "p50_ms", "p95_ms", "texts_s", "tokens_s", "memory_load_mb", "memory_peak_mb",
                                 "load_s")})  # a record with no batch size used 32 texts
print("\nGrowth of wired memory at load, GB (median)")
growth = {}
for r in load("loaded"):
    growth.setdefault(r["arm"], []).append(r["wired_growth_gb"])
for arm, values in growth.items():
    print(f"{arm}: {statistics.median(values):.2f} (n={len(values)}, {min(values):.2f} to {max(values):.2f})")
runs = {}
for r in load("driver"):
    runs.setdefault(r["arm"], {}).setdefault(r["condition"], {})[r["rep"]] = r
print("\nDriver: median, and median of the ratio to A in the same repetition (95% interval)")
for arm, by in runs.items():
    for c in sorted(by):
        out = [f"{arm} {c}: n={len(by[c])}"]
        for key in ("decode_tok_s", "first_token_ms"):
            ratio = np.array([by[c][i][key] / by["A"][i][key] for i in by[c] if i in by["A"]])
            boot = np.median(ratio[rng.integers(0, len(ratio), (10000, len(ratio)))], axis=1)
            low, high = np.percentile(boot, [2.5, 97.5])
            out.append(f"{key} {statistics.median(r[key] for r in by[c].values()):.1f}, x{np.median(ratio):.3f} ({low:.3f} to {high:.3f})")
        ms = [x for r in by[c].values() for x in r.get("embed_ms", [])]
        if ms:
            out.append(f"questions p50 {np.percentile(ms, 50):.0f} ms, p95 {np.percentile(ms, 95):.0f} ms")
        texts = [r["embed_texts_s"] for r in by[c].values() if "embed_texts_s" in r]
        if texts:
            tokens = [r["embed_tokens_s"] for r in by[c].values() if "embed_tokens_s" in r]
            out.append(f"batch {statistics.median(texts):.1f} texts/s" + (f", {statistics.median(tokens):.0f} tokens/s" if tokens else ""))
        print(" | ".join(out))
