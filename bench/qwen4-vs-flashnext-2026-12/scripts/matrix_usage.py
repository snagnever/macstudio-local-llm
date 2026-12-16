#!/usr/bin/env python3
"""Joins the session records of the matrix with the Splash request log: model calls, tokens and effort per session.

For each record <records>/<pack>-<harness>-<task>-r<rep>.json (run_session.py), the transcript log
<sessions-logs>/<same stem>.log ends when the session ends, so the session window is
[mtime(log) - wall_s - 10 s, mtime(log)] in local time, and splash_usage.window() reads it from the Splash log.
A record without a transcript gets "usage": null.

Output: {"boot_log", "sessions": {stem: {pack, harness, task, rep, task_done, wall_s, window, usage}},
         "by_pack": {pack: {sessions, done, calls, input_tokens, cached_tokens, output_tokens, efforts}}}

usage: matrix_usage.py --records D --boot-log F --sessions-logs D --out F [--pack P]
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import splash_usage

GRACE_S = 10


def session_window(log: Path, wall_s: float):
    end = datetime.fromtimestamp(Path(log).stat().st_mtime)
    return end - timedelta(seconds=float(wall_s) + GRACE_S), end


def build(records: Path, boot_log: Path, sessions_logs: Path, pack: Optional[str] = None) -> dict:
    sessions, by_pack = {}, {}
    for f in sorted(Path(records).glob("*.json")):
        rec = json.loads(f.read_text(encoding="utf-8"))
        if pack and rec.get("pack") != pack:
            continue
        log = Path(sessions_logs) / f"{f.stem}.log"
        item = {k: rec.get(k) for k in ("pack", "harness", "task", "rep", "task_done", "wall_s")}
        item["window"], item["usage"] = None, None
        if log.is_file():
            t0, t1 = session_window(log, rec["wall_s"])
            item["window"] = [t0.isoformat(timespec="seconds"), t1.isoformat(timespec="seconds")]
            item["usage"] = splash_usage.window(boot_log, t0, t1)
        sessions[f.stem] = item
        agg = by_pack.setdefault(rec.get("pack"), {"sessions": 0, "done": 0, "calls": 0, "input_tokens": 0,
                                                   "cached_tokens": 0, "output_tokens": 0, "efforts": {}})
        agg["sessions"] += 1
        agg["done"] += bool(rec.get("task_done"))
        for k in ("calls", "input_tokens", "cached_tokens", "output_tokens"):
            agg[k] += (item["usage"] or {}).get(k, 0)
        for eff, n in ((item["usage"] or {}).get("efforts") or {}).items():
            agg["efforts"][eff] = agg["efforts"].get(eff, 0) + n
    return {"boot_log": str(boot_log), "sessions": sessions, "by_pack": by_pack}


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--records", type=Path, required=True)
    ap.add_argument("--boot-log", type=Path, required=True, help="the Splash request log of the matrix run")
    ap.add_argument("--sessions-logs", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--pack")
    a = ap.parse_args(argv)
    data = build(a.records, a.boot_log, a.sessions_logs, a.pack)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    print(f"matrix_usage: {len(data['sessions'])} sessions -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
