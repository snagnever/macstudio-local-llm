#!/usr/bin/env python3
"""Write results/draft-stats.json: how many tokens each engine proposed and accepted, from the logs, which git ignores.

usage: draft_stats.py [--campaign DIR]. The smoke (start 0) is left out. Python 3.9 stdlib (the rig's).
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

NOTE = ("One row per server start, all its requests together, the short first ones too. A decode start has replies at 32K and at 128K. "
        "omlx: the sum of the MTP lines of the server log with cycles above 0; decode_ms is backbone + mtp + sample + cache; "
        "copied tokens are not in proposed and accepted. splash: the last /status page, which comes every 5 s, so the end of the "
        "last reply is missing; cycles is tokens minus accepted.")
RUN = re.compile(r"(omlx|splash)-(speed|decode)-(\d+)-b([1-9]\d*)-(?:server\.log|status\.jsonl)$")
LINE = re.compile(r"MTP\[\d+\].*? tokens=(\d+) cycles=(\d+) .*?accept=(\d+)/(\d+) .*?timing\[([^\]]*)\]")


def omlx(text: str) -> dict:
    total = dict.fromkeys(("tokens", "cycles", "proposed", "accepted", "decode_ms"), 0)
    for tokens, cycles, accepted, proposed, timing in LINE.findall(text):
        if int(cycles):
            ms = sum(float(v) for v in re.findall(r"=([\d.]+)ms", timing))
            for key, value in zip(total, (int(tokens), int(cycles), int(proposed), int(accepted), ms)):
                total[key] += value
    return total


def splash(text: str) -> dict:
    metrics = json.loads(text.splitlines()[-1])["status"]["metrics"]
    tokens, accepted = metrics["decode_output_tokens"], metrics["accepted_draft_tokens"]
    return {"tokens": tokens, "cycles": tokens - accepted, "proposed": metrics["drafted_tokens"], "accepted": accepted,
            "decode_ms": metrics["decode_wall_ms"]}


def collect(logs: Path) -> list[dict]:
    rows = []
    for path in sorted(logs.iterdir()):
        match = RUN.match(path.name)
        if not match or path.name.endswith("server.log") != (match[1] == "omlx"):
            continue
        row = {"engine": match[1], "probe": match[2], "context": int(match[3]), "start": int(match[4])}
        row.update((omlx if match[1] == "omlx" else splash)(path.read_text(encoding="utf-8", errors="replace")))
        row["decode_ms"] = round(row["decode_ms"], 1)
        rows.append(row)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--campaign", type=Path, default=Path(__file__).resolve().parents[1])
    campaign = parser.parse_args().campaign
    found = collect(campaign / "logs")
    lines = ",\n".join("  " + json.dumps(row) for row in found)
    (campaign / "results/draft-stats.json").write_text(f'{{"note": {json.dumps(NOTE)},\n "starts": [\n{lines}\n]}}\n')
    for r in found:
        print(r["engine"], r["probe"], r["context"], r["start"], f"{r['tokens'] / r['cycles']:.2f} tokens per cycle, "
              f"{r['decode_ms'] / r['cycles']:.1f} ms per cycle, {r['accepted'] / r['proposed']:.0%} accepted")
