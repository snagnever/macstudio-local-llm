#!/usr/bin/env python3
"""Calls, tokens and effort of a time window, read from the request log of the Splash server.

The log has one "Started" and one "Done" line per request:

    13:31:04 Started · request 91 · input 257,727 · cached 256,640 · ... · effort xhigh · thinking on
    13:31:22 Done · request 91 · input 257,727 · cached 256,640 · output 1,620 · TTFT 1.6s · ...

Numbers carry thousands commas. The log has no date, so window() maps the clock times onto the dates of the
window. Reading the log in order, a clock that jumps back by more than an hour is a new day (a smaller step back
is thread jitter and stays on the same day). The one day shift that puts the most lines inside the window wins;
on a tie the shift whose last line is nearest to the end of the window wins.

A call is a Done line inside the window. Its effort comes from the latest Started line with the same request
number ("unknown" when the log has none). "started" counts the Started lines inside the window.

usage: splash_usage.py --log F --from 2026-12-09T13:30:00 --to 2026-12-09T13:35:00
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Optional

LINE = re.compile(r"^(\d\d):(\d\d):(\d\d) (Started|Done) · request (\d+)(?: · (.*))?$")
NUM = re.compile(r"^(input|cached|output) ([\d,]+)\b")
BACKWARDS_S = 3600  # a step back of more than this is midnight, not jitter


def parse(log: Path) -> list[dict]:
    """The Started and Done events in file order, each with a day index (k) and a clock time in seconds."""
    events, k, last = [], 0, None
    for raw in Path(log).read_text(encoding="utf-8", errors="replace").splitlines():
        m = LINE.match(raw.strip())
        if not m:
            continue
        h, mi, s, kind, req, rest = m.groups()
        tod = int(h) * 3600 + int(mi) * 60 + int(s)
        if last is not None and tod < last - BACKWARDS_S:
            k += 1
        last = tod
        ev = {"k": k, "tod": tod, "kind": kind, "req": int(req)}
        for part in (rest or "").split(" · "):
            n = NUM.match(part)
            if n:
                ev[n.group(1)] = int(n.group(2).replace(",", ""))
            elif part.startswith("effort "):
                ev["effort"] = part.split(" ", 1)[1].strip()
        events.append(ev)
    return events


def _stamp(base: date, ev: dict) -> datetime:
    return datetime.combine(base + timedelta(days=ev["k"]), time()) + timedelta(seconds=ev["tod"])


def _align(events: list[dict], t0: datetime, t1: datetime) -> date:
    """The date of the first day of the log."""
    kmax = events[-1]["k"]
    best, best_key = t0.date(), None
    for back in range(kmax + 2, -2, -1):
        base = t0.date() - timedelta(days=back)
        inside = sum(1 for e in events if t0 <= _stamp(base, e) <= t1)
        key = (inside, -abs((_stamp(base, events[-1]) - t1).total_seconds()))
        if best_key is None or key > best_key:
            best, best_key = base, key
    return best


def window(log: Path, t0: datetime, t1: datetime) -> dict:
    out = {"calls": 0, "input_tokens": 0, "cached_tokens": 0, "output_tokens": 0, "efforts": {}, "started": 0}
    events = parse(log)
    if not events:
        return out
    base = _align(events, t0, t1)
    effort_of: dict[int, str] = {}
    for ev in events:
        when = _stamp(base, ev)
        if ev["kind"] == "Started":
            effort_of[ev["req"]] = ev.get("effort", "unknown")
            out["started"] += t0 <= when <= t1
        elif t0 <= when <= t1:
            out["calls"] += 1
            out["input_tokens"] += ev.get("input", 0)
            out["cached_tokens"] += ev.get("cached", 0)
            out["output_tokens"] += ev.get("output", 0)
            eff = effort_of.get(ev["req"], "unknown")
            out["efforts"][eff] = out["efforts"].get(eff, 0) + 1
    return out


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--log", type=Path, required=True)
    ap.add_argument("--from", dest="t0", required=True, help="window start, ISO local time")
    ap.add_argument("--to", dest="t1", required=True, help="window end, ISO local time")
    a = ap.parse_args(argv)
    print(json.dumps(window(a.log, datetime.fromisoformat(a.t0), datetime.fromisoformat(a.t1))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
