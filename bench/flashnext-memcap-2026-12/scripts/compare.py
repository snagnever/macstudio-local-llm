#!/usr/bin/env python3
"""Compare k2j without a limit (tags c<N>) and with --max-memory 64G (tags m<N>) at 262144 tokens.

Both run as arm k2j, so the tag of the file gives the arm name: k2j or k2j64. Writes results/compare.md (table and
verdict) and results/status.json (memory, expert store, SSD and gap fields of the last /status of each boot).
Exit 0 = pass, 1 = fail, 66 = no records. Python 3.9 stdlib.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

CAMP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CAMP.parent / "flashnext-next-steps-2026-10" / "scripts"))
from decide import table  # noqa: E402

CTX = 262144
REPS = 3
MAX_RATIO = 1.10      # T_turno and cold TTFT, 64G against control
MIN_SAVED_GB = 8.0    # wired peak, control minus 64G
ARMS = {"c": "k2j", "m": "k2j64"}
STATUS_KEYS = ("memory_governor", "streamed_experts", "streamed_table", "disk", "metrics")


def load(results: Path) -> tuple[list[dict], dict[str, int]]:
    records, boots = [], {name: 0 for name in ARMS.values()}
    for f in sorted(results.glob(f"k2j-{CTX}-t1.0-*.jsonl")):
        m = re.search(r"-([cm])\d+$", f.stem)
        rows = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
        if not m or not rows:
            continue
        arm = ARMS[m.group(1)]
        boots[arm] += 1
        for r in rows:
            if ("mem64g" in r["runtime_revision"]) != (arm == "k2j64"):
                raise SystemExit(f"{f.name}: runtime_revision {r['runtime_revision']} does not match the tag")
            records.append(dict(r, arm=arm))
    return records, boots


def verdict(summary: dict, boots: dict[str, int]) -> list[str]:
    """Reasons to fail; an empty list is a pass."""
    reasons = [f"{arm}: {n} of {REPS} boots" for arm, n in boots.items() if n < REPS]
    base, cand = summary.get(("k2j", CTX)), summary.get(("k2j64", CTX))
    if not base or not cand:
        return reasons
    for key, label in (("t_turno_s", "T_turno"), ("cold_ttft_s", "cold TTFT")):
        if not base[key] or not cand[key]:
            reasons.append(f"no {label}")
        elif cand[key] / base[key] > MAX_RATIO:
            reasons.append(f"{label} ratio {cand[key] / base[key]:.3f} > {MAX_RATIO}")
    if base["wired_peak_gb"] is None or cand["wired_peak_gb"] is None:
        reasons.append("no wired peak")
    elif base["wired_peak_gb"] - cand["wired_peak_gb"] < MIN_SAVED_GB:
        reasons.append(f"saves {base['wired_peak_gb'] - cand['wired_peak_gb']:.1f} GB < {MIN_SAVED_GB}")
    for arm, s in (("k2j", base), ("k2j64", cand)):
        if s["gates_failed"]:
            reasons.append(f"gates {arm}: {', '.join(s['gates_failed'])}")
    return reasons


def last_status(logs: Path) -> dict:
    out = {}
    for f in sorted(logs.glob("status-*.jsonl")):
        lines = [x for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
        if lines:
            status = json.loads(lines[-1])
            out[f.stem[len("status-"):]] = {k: status.get(k) for k in STATUS_KEYS}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results-dir", type=Path, default=CAMP / "results")
    ap.add_argument("--logs-dir", type=Path, default=CAMP / "logs")
    a = ap.parse_args(argv)
    records, boots = load(a.results_dir)
    if not records:
        print(f"compare: no records in {a.results_dir}", file=sys.stderr)
        return 66
    text, data = table(records, {})
    reasons = verdict(data["summary"], boots)
    doc = f"{text}\n\nVERDICT: {'fail (' + '; '.join(reasons) + ')' if reasons else 'pass'}\n"
    (a.results_dir / "compare.md").write_text(doc, encoding="utf-8")
    (a.results_dir / "status.json").write_text(json.dumps(last_status(a.logs_dir), indent=1) + "\n", encoding="utf-8")
    print(doc, end="")
    return 1 if reasons else 0


if __name__ == "__main__":
    raise SystemExit(main())
