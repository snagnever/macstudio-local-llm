# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Measure the run time and the tokens that each campaign recorded in its result files.

The run time is the union of the time intervals in bench/<campaign>/results/, plus the
durations that have no timestamp. It is a lower bound of the time spent: setup, model
loads and runs with no result file are not counted. Sessions with no timestamp that ran
in parallel count once each.

The tokens are the sum of the input and output tokens of every record. They are a lower
bound too: a run with no result file is not counted.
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


def _count(value) -> int:
    return int(value) if _number(value) is not None and value > 0 else 0


def _model_usage_tokens(rec: dict) -> tuple[int, int]:
    """Return the tokens in modelUsage, the counts per model of a Claude Code session."""
    models = rec.get("modelUsage") if isinstance(rec.get("modelUsage"), dict) else {}
    counts = [m for m in models.values() if isinstance(m, dict)]
    tokens_in = sum(_count(m.get(k)) for m in counts
                    for k in ("inputTokens", "cacheReadInputTokens", "cacheCreationInputTokens"))
    return tokens_in, sum(_count(m.get("outputTokens")) for m in counts)


def record_tokens(rec: dict) -> tuple[int, int]:
    """Return (input tokens, output tokens) of one record; 0 for a count it does not have."""
    # The usage field of a Claude Code session can leave out some of its model calls. In 516 recorded sessions,
    # the output in modelUsage is always equal to the sum of the request log.
    session = _model_usage_tokens(rec)
    if any(session):
        return session
    usage = rec.get("usage") if isinstance(rec.get("usage"), dict) else {}
    tokens_in = _count(rec.get("prompt_tokens")) or _count(rec.get("input_tokens"))
    if not tokens_in:
        # A Claude Code session reports the cached input apart from the new input.
        tokens_in = (sum(_count(usage.get(k)) for k in
                         ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
                     or _count(usage.get("prompt_tokens")))
    tokens_out = (_count(rec.get("completion_tokens")) or _count(rec.get("output_tokens"))
                  or _count(usage.get("output_tokens")) or _count(usage.get("completion_tokens")))
    return tokens_in, tokens_out


def _result_files(campaign_dir: Path) -> list[Path]:
    return sorted(p for p in (campaign_dir / "results").rglob("*")
                  if p.suffix in (".json", ".jsonl"))


def _repeats_a_session(path: Path) -> bool:
    """req-<name>.jsonl lists the requests of the session that cc-<name>.json sums."""
    return (path.name.startswith("req-") and path.suffix == ".jsonl"
            and (path.parent / f"cc-{path.stem[4:]}.json").exists())


def campaign_tokens(campaign_dir: Path) -> dict:
    """Sum the input and output tokens of the JSON and JSONL files in <campaign_dir>/results/."""
    tokens_in = tokens_out = 0
    for path in _result_files(campaign_dir):
        if _repeats_a_session(path):
            continue
        for rec in _records(path):
            t_in, t_out = record_tokens(rec)
            tokens_in += t_in
            tokens_out += t_out
    return {"tokens_in": tokens_in, "tokens_out": tokens_out}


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
    for path in _result_files(campaign_dir):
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


def last_result(campaign_dir: Path) -> float | None:
    """Return the latest time, in epoch seconds, that the result files record."""
    ends = []
    for path in _result_files(campaign_dir):
        for rec in _records(path):
            span = record_span(rec)
            ends.append(span[1] if isinstance(span, tuple) else _epoch(rec.get("timestamp")))
    return max((end for end in ends if end is not None), default=None)


# A new measured field goes after the last of these keys that the manifest has.
ANCHORS = ("tokens_out", "compute_hours", "finished", "started", "created")


def set_field(text: str, key: str, value) -> str:
    """Set one measured field in the text of a manifest. The other lines stay as they are."""
    line = f"{key}: {value}\n"
    if re.search(rf"^{key}:.*\n", text, re.M):
        return re.sub(rf"^{key}:.*\n", line, text, count=1, flags=re.M)
    for anchor in ANCHORS:
        match = re.search(rf"^{anchor}:.*\n", text, re.M)
        if match:
            return text[:match.end()] + line + text[match.end():]
    return text + line


def set_compute_hours(text: str, hours: float) -> str:
    return set_field(text, "compute_hours", hours)


def measured(text: str, campaign_dir: Path) -> str:
    """Set the run time and the tokens in the text of a manifest, when results/ has the data."""
    seconds, tokens = campaign_seconds(campaign_dir), campaign_tokens(campaign_dir)
    if seconds["records"]:
        text = set_field(text, "compute_hours", round(seconds["total_s"] / 3600, 2))
    for key in ("tokens_out", "tokens_in"):
        if tokens[key]:
            text = set_field(text, key, tokens[key])
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true",
                        help="set compute_hours, tokens_out and tokens_in in each campaign.yaml "
                             "that has the data")
    parser.add_argument("--repo-root", type=Path, default=HERE.parents[1])
    args = parser.parse_args(argv)

    print(f"{'campaign':44} {'records':>7} {'intervals h':>11} {'loose h':>8} {'total h':>8} "
          f"{'tokens in':>14} {'tokens out':>12}")
    for manifest in sorted((args.repo_root / "bench").glob("*/campaign.yaml")):
        out = campaign_seconds(manifest.parent)
        tokens = campaign_tokens(manifest.parent)
        if not out["records"] and not tokens["tokens_out"] and not tokens["tokens_in"]:
            continue
        hours = round(out["total_s"] / 3600, 2)
        print(f"{manifest.parent.name:44} {out['records']:7d} {out['interval_s'] / 3600:11.2f} "
              f"{out['loose_s'] / 3600:8.2f} {hours:8.2f} {tokens['tokens_in']:14d} "
              f"{tokens['tokens_out']:12d}")
        if args.write:
            text = manifest.read_text(encoding="utf-8")
            manifest.write_text(measured(text, manifest.parent), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
