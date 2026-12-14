# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Measure the run time that each campaign recorded in its result files.

The measure is the union of the time intervals in bench/<campaign>/results/, plus the
durations that have no timestamp. It is a lower bound of the time spent: setup, model
loads and runs with no result file are not counted. Sessions with no timestamp that ran
in parallel count once each.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DAY_S = 86400.0
# Durations with no timestamp, in the order of preference: (key, seconds per unit).
LOOSE_KEYS = (("wall_s", 1.0), ("duration_ms", 0.001), ("elapsed_s", 1.0), ("elapsed_ms", 0.001),
              ("total_s", 1.0), ("durationSeconds", 1.0))


def _number(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _epoch(value) -> float | None:
    """Seconds since 1970 for an ISO timestamp. A timestamp with no zone counts as UTC."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.timestamp()


def _loose(rec: dict) -> float | None:
    for key, scale in LOOSE_KEYS:
        value = _number(rec.get(key))
        if value is not None:
            seconds = value * scale
            return seconds if 0 < seconds <= DAY_S else None
    return None


def record_span(rec: dict) -> tuple[float, float] | float | None:
    """Return (start, end) in epoch seconds, a duration in seconds, or None.

    An interval longer than one day or with the end before the start is bad data.
    """
    start, end = _number(rec.get("wall_start")), _number(rec.get("wall_end"))
    if start is None or end is None:
        start, end = _epoch(rec.get("timestamp_start")), _epoch(rec.get("timestamp_end"))
    if start is None or end is None:
        duration = _loose(rec)
        stamp = _epoch(rec.get("timestamp"))
        if stamp is None:
            stamp = _number(rec.get("ts"))
        if stamp is None or duration is None:
            return duration
        start, end = stamp - duration, stamp
    return (start, end) if 0 <= end - start <= DAY_S else None


def union_seconds(intervals: list[tuple[float, float]]) -> float:
    total, edge = 0.0, None
    for start, end in sorted(intervals):
        if edge is None or start > edge:
            total += end - start
            edge = end
        elif end > edge:
            total += end - edge
            edge = end
    return total


def _records(path: Path):
    text = path.read_text(encoding="utf-8", errors="ignore")
    chunks = text.splitlines() if path.suffix == ".jsonl" else [text]
    for chunk in chunks:
        if not chunk.strip():
            continue
        try:
            data = json.loads(chunk)
        except ValueError:
            continue
        for rec in data if isinstance(data, list) else [data]:
            if isinstance(rec, dict):
                yield rec


def campaign_seconds(campaign_dir: Path) -> dict:
    """Sum the recorded run time of the JSON and JSONL files in <campaign_dir>/results/."""
    intervals, loose, records = [], 0.0, 0
    files = sorted(p for p in (campaign_dir / "results").rglob("*") if p.suffix in (".json", ".jsonl"))
    for path in files:
        for rec in _records(path):
            span = record_span(rec)
            if span is None:
                continue
            records += 1
            if isinstance(span, tuple):
                intervals.append(span)
            else:
                loose += span
    interval_s = union_seconds(intervals)
    return {"records": records, "interval_s": round(interval_s, 1), "loose_s": round(loose, 1),
            "total_s": round(interval_s + loose, 1)}


def set_compute_hours(text: str, hours: float) -> str:
    """Set compute_hours in the text of a manifest. The other lines stay as they are."""
    line = f"compute_hours: {hours}\n"
    if re.search(r"^compute_hours:.*\n", text, re.M):
        return re.sub(r"^compute_hours:.*\n", line, text, count=1, flags=re.M)
    for anchor in ("finished", "started", "created"):
        match = re.search(rf"^{anchor}:.*\n", text, re.M)
        if match:
            return text[:match.end()] + line + text[match.end():]
    return text + line


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true",
                        help="set compute_hours in each campaign.yaml that has recorded run time")
    parser.add_argument("--repo-root", type=Path, default=HERE.parents[1])
    args = parser.parse_args(argv)

    print(f"{'campaign':44} {'records':>7} {'intervals h':>11} {'loose h':>8} {'total h':>8}")
    for manifest in sorted((args.repo_root / "bench").glob("*/campaign.yaml")):
        out = campaign_seconds(manifest.parent)
        if not out["records"]:
            continue
        hours = round(out["total_s"] / 3600, 2)
        print(f"{manifest.parent.name:44} {out['records']:7d} {out['interval_s'] / 3600:11.2f} "
              f"{out['loose_s'] / 3600:8.2f} {hours:8.2f}")
        if args.write:
            text = manifest.read_text(encoding="utf-8")
            manifest.write_text(set_compute_hours(text, hours), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
