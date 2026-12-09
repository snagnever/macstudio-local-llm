#!/usr/bin/env python3
"""Compare k2j (IQ4_NL n-gram table) and t8j (Q8_0 n-gram table) at 262144 tokens, queue chain-ngram.sh speed.

Reads results/k2j-262144-t1.0-c<N>.jsonl and results/t8j-262144-t1.0-t<N>.jsonl. Writes results/compare.md (table and
verdict) and results/status.json (the PLE table, memory and SSD fields of the last /status of each boot).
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
MAX_RATIO = 1.05        # T_turno and cold TTFT, t8j against k2j
MIN_DECODE_RATIO = 0.95  # decode tok/s, t8j against k2j
MAX_EXTRA_GB = 1.0       # wired peak, t8j minus k2j
ARMS = {"k2j": "c", "t8j": "t"}
STATUS_KEYS = ("memory_governor", "streamed_table", "streamed_experts", "disk", "metrics")


def load(results: Path) -> tuple[list[dict], dict[str, int]]:
    records, boots = [], {arm: 0 for arm in ARMS}
    for arm, prefix in ARMS.items():
        for f in sorted(results.glob(f"{arm}-{CTX}-t1.0-*.jsonl")):
            if not re.search(rf"-{prefix}\d+$", f.stem):
                continue
            rows = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
            if not rows:
                continue
            boots[arm] += 1
            for r in rows:
                if r.get("arm") not in (None, arm):
                    raise SystemExit(f"{f.name}: arm {r.get('arm')} does not match the file name")
                records.append(dict(r, arm=arm))
    return records, boots


def verdict(summary: dict, boots: dict[str, int]) -> list[str]:
    """Reasons to fail; an empty list is a pass."""
    reasons = [f"{arm}: {n} of {REPS} boots" for arm, n in boots.items() if n < REPS]
    base, cand = summary.get(("k2j", CTX)), summary.get(("t8j", CTX))
    if not base or not cand:
        return reasons or ["no summary for k2j or t8j"]
    for key, label in (("t_turno_s", "T_turno"), ("cold_ttft_s", "cold TTFT")):
        if not base[key] or not cand[key]:
            reasons.append(f"no {label}")
        elif cand[key] / base[key] > MAX_RATIO:
            reasons.append(f"{label} ratio {cand[key] / base[key]:.3f} > {MAX_RATIO}")
    if not base["decode_tps"] or not cand["decode_tps"]:
        reasons.append("no decode")
    elif cand["decode_tps"] / base["decode_tps"] < MIN_DECODE_RATIO:
        reasons.append(f"decode ratio {cand['decode_tps'] / base['decode_tps']:.3f} < {MIN_DECODE_RATIO}")
    if base["wired_peak_gb"] is None or cand["wired_peak_gb"] is None:
        reasons.append("no wired peak")
    elif cand["wired_peak_gb"] - base["wired_peak_gb"] > MAX_EXTRA_GB:
        reasons.append(f"uses {cand['wired_peak_gb'] - base['wired_peak_gb']:.1f} GB more > {MAX_EXTRA_GB}")
    for arm, s in (("k2j", base), ("t8j", cand)):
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
