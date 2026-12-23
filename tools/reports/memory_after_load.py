"""How much memory a model takes after loading, before the first prompt.

usage: python3 tools/reports/memory_after_load.py <repo or worktree folder>... [--starts]

It reads the memory samples that run-candidate.sh writes in bench/<campaign>/logs/<run>-mem.jsonl (one every 5 s) and
the first request of the same run in results/<run>.jsonl. The number is wired memory in the last sample before that
request, minus wired memory in the first sample, before the server start. It includes the draft and the buffers of the
engine. It does not include the conversation, or an n-gram table that the engine reads from the SSD.
A run is left out when another model was loaded at the start (first sample above 8 GB) or when it grew less than 10 GB:
mlx-serve wires the weights only while a request runs, so an idle sample shows nothing.
Output: one line per pack and engine version, with the median, the range and the number of server starts.
--starts prints each start instead. The values go to `memory` in stacks.yaml.
"""
from __future__ import annotations

import argparse
import collections
import json
import statistics
from pathlib import Path


def rows(path: Path) -> list[dict]:
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def growth(samples: list[dict], first_request: float) -> float | None:
    """GB of wired memory gained between the first sample and the last one before the request, or None."""
    samples = [s for s in samples if "t" in s and "wired_gb" in s]
    before = [s for s in samples if s["t"] <= first_request]
    if len(before) < 2 or before[0]["wired_gb"] > 8:
        return None
    gb = round(before[-1]["wired_gb"] - before[0]["wired_gb"], 1)
    return gb if gb >= 10 else None


def collect(roots: list[Path]) -> dict[tuple, dict[str, float]]:
    """{(model, revision, engine): {run: GB}}. The same run in two worktrees counts once."""
    logs, results = {}, {}
    for root in roots:
        for campaign in sorted((root / "bench").glob("*/")):
            for path in campaign.glob("logs/*-mem.jsonl"):
                logs.setdefault((campaign.name, path.name.removesuffix("-mem.jsonl")), path)
            for path in campaign.glob("results/*.jsonl"):
                results.setdefault((campaign.name, path.stem), path)
    out: dict[tuple, dict[str, float]] = collections.defaultdict(dict)
    for key in sorted(logs.keys() & results.keys()):
        first = next((r for r in rows(results[key]) if r.get("wall_start")), None)
        gb = growth(rows(logs[key]), first["wall_start"]) if first else None
        if gb is not None:
            pack = (first.get("model_id") or "?", (first.get("model_revision") or "")[:7],
                    f"{first.get('runtime')} {first.get('runtime_revision')}")
            out[pack]["/".join(key)] = gb
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("roots", type=Path, nargs="+")
    ap.add_argument("--starts", action="store_true")
    a = ap.parse_args()
    for (model, rev, engine), starts in sorted(collect(a.roots).items()):
        if a.starts:
            for run, gb in starts.items():
                print(f"{gb:6.1f}  {model} @ {rev}  {engine}  {run}")
        else:
            v = list(starts.values())
            print(f"{statistics.median(v):6.1f}  [{min(v)}, {max(v)}] n={len(v)}  {model} @ {rev}  {engine}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
