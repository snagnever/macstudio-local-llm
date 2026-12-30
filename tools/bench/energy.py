"""The energy of the whole Mac in an interval, from the rows of the sensors. Python 3.9 (the rig's) and no dependency.

macmon gives the mean power since its row before, so a row covers the time from the earlier row to its own. The energy includes the
Mac with no work: it is what the test took from the wall, as the sensor of the Mac sees it. with_server.py writes it in each record.
"""
from __future__ import annotations

import json
import math
from bisect import bisect_left
from pathlib import Path
from typing import Optional

MAX_GAP_S = 15.0  # two rows farther apart: nobody knows the power between them
HOLD_S = 10.0  # the last row is also valid for this time after it, because a test ends between two rows
COVERAGE = 0.9  # the part of the interval that needs rows. The energy of the rest is the same mean power


def number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def row_of(row: dict) -> Optional[list]:
    """[t, watts], or None with no time. The watts are None when the sensor does not measure the whole Mac: some versions of macmon
    repeat the power of the chip there on some Macs."""
    whole, chip = row.get("sys_power_w"), row.get("chip_power_w")
    if not number(row.get("t")):
        return None
    return [row["t"], whole if number(whole) and number(chip) and whole > chip else None]


def read_rows(path: Path) -> list[list]:
    """The rows of a file in the order of their time. A cut line is left out. When the clock goes back, the earlier rows of the same time go
    away: the records that come next have the new clock."""
    rows: list[list] = []
    try:
        lines = path.open(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return rows
    with lines:
        for line in lines:
            try:
                found = json.loads(line)
            except ValueError:
                continue
            row = row_of(found) if isinstance(found, dict) else None
            if row:
                while rows and rows[-1][0] >= row[0]:
                    rows.pop()
                rows.append(row)
    return rows


def energy(rows: list[list], start: float, end: Optional[float] = None) -> Optional[float]:
    """Wh from start to end, or None when the rows cover less than COVERAGE of it. With no end, up to the last row."""
    if not rows:
        return None
    last, watts = rows[-1]
    if end is None:
        if start >= last:
            return 0.0
        end = last
    elif end <= start:
        return None
    covered = joules = 0.0

    def add(since: float, until: float, power: Optional[float]) -> None:
        nonlocal covered, joules
        seconds = min(until, end) - max(since, start)
        if power is not None and seconds > 0:
            covered += seconds
            joules += power * seconds

    for i in range(max(1, bisect_left(rows, [start])), len(rows)):
        before, (t, power) = rows[i - 1][0], rows[i]
        if before >= end:
            break
        if t - before <= MAX_GAP_S:
            add(before, t, power)
    add(last, last + HOLD_S, watts)
    share = covered / (end - start)
    return joules / share / 3600 if share >= COVERAGE else None


def of_records(records: list[dict], rows: list[list]) -> list[Optional[float]]:
    """The energy of each record, in their order. Two records that ran at the same time have none: one sensor measures both."""
    found: list[Optional[float]] = [None] * len(records)
    spans = sorted((r["wall_start"], r["wall_end"], i) for i, r in enumerate(records)
                   if isinstance(r, dict) and number(r.get("wall_start")) and number(r.get("wall_end")))
    latest = -math.inf  # the end of every record before this one
    for at, (start, end, i) in enumerate(spans):
        following = spans[at + 1][0] if at + 1 < len(spans) else math.inf
        if latest <= start and end <= following:
            found[i] = energy(rows, start, end)
        latest = max(latest, end)
    return found
