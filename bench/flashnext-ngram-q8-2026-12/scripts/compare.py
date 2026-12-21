#!/usr/bin/env python3
"""Compare the two arms of a speed queue of chain-ngram.sh.

  --stage table  k2k (IQ4_NL table, boots c<N>) and t8k (Q8_0 table, boots t<N>) at 262144 tokens, queue speed
  --stage q5     t8k (boots b<N>) and t5k (Q5_K_L, boots q<N>) at 131072 and 262144 tokens, queue q5-speed
  --smoke        only check the 262144 smoke boot of t5k: right needles, no HTTP error, swap growth <= 0.5 GB

Reads results/<arm>-<ctx>-t1.0-<boot>.jsonl. Writes results/compare.md or compare-q5.md (table and verdict) and
results/status.json (the PLE table, memory and SSD fields of the last /status of each boot).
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

REPS = 3
MAX_SWAP_GB = 0.5
# base and cand: (arm, boot prefix). max_ratio: T_turno and cold TTFT; min_decode: decode tok/s; both cand against base.
# q5 min_decode was 0.90 until 2026-12-17: the user set 0.85 after the q5-speed result (plan.md).
# max_extra_gb: wired peak, cand minus base. Q5_K_L has a 27.5 GB larger body by design: only the swap gate limits it.
STAGES = {
    "table": {"base": ("k2k", "c"), "cand": ("t8k", "t"), "ctxs": (262144,), "max_ratio": 1.05, "min_decode": 0.95,
              "max_extra_gb": 1.0, "out": "compare.md"},
    "q5": {"base": ("t8k", "b"), "cand": ("t5k", "q"), "ctxs": (131072, 262144), "max_ratio": 1.10, "min_decode": 0.85,
           "max_extra_gb": None, "out": "compare-q5.md"},
}
STATUS_KEYS = ("memory_governor", "streamed_table", "streamed_experts", "disk", "metrics")


def read_rows(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def load(results: Path, stage: dict) -> tuple[list[dict], dict[tuple[str, int], int]]:
    """Records of the stage, and the number of boots of each (arm, context)."""
    records = []
    boots = {(arm, ctx): 0 for arm, _ in (stage["base"], stage["cand"]) for ctx in stage["ctxs"]}
    for arm, prefix in (stage["base"], stage["cand"]):
        for ctx in stage["ctxs"]:
            for f in sorted(results.glob(f"{arm}-{ctx}-t1.0-*.jsonl")):
                if not re.search(rf"-{prefix}\d+$", f.stem):
                    continue
                rows = read_rows(f)
                if not rows:
                    continue
                boots[(arm, ctx)] += 1
                for r in rows:
                    if r.get("arm") not in (None, arm):
                        raise SystemExit(f"{f.name}: arm {r.get('arm')} does not match the file name")
                    records.append(dict(r, arm=arm))
    return records, boots


def verdict(summary: dict, boots: dict[tuple[str, int], int], stage: dict) -> list[str]:
    """Reasons to fail; an empty list is a pass."""
    reasons = [f"{arm} @ {ctx // 1024}K: {n} of {REPS} boots" for (arm, ctx), n in boots.items() if n < REPS]
    (base_arm, _), (cand_arm, _) = stage["base"], stage["cand"]
    for ctx in stage["ctxs"]:
        at = f"@ {ctx // 1024}K"
        base, cand = summary.get((base_arm, ctx)), summary.get((cand_arm, ctx))
        if not base or not cand:
            reasons.append(f"no summary for {base_arm} or {cand_arm} {at}")
            continue
        for key, label in (("t_turno_s", "T_turno"), ("cold_ttft_s", "cold TTFT")):
            if not base[key] or not cand[key]:
                reasons.append(f"no {label} {at}")
            elif cand[key] / base[key] > stage["max_ratio"]:
                reasons.append(f"{label} ratio {cand[key] / base[key]:.3f} > {stage['max_ratio']} {at}")
        if not base["decode_tps"] or not cand["decode_tps"]:
            reasons.append(f"no decode {at}")
        elif cand["decode_tps"] / base["decode_tps"] < stage["min_decode"]:
            reasons.append(f"decode ratio {cand['decode_tps'] / base['decode_tps']:.3f} < {stage['min_decode']} {at}")
        if base["wired_peak_gb"] is None or cand["wired_peak_gb"] is None:
            reasons.append(f"no wired peak {at}")
        elif stage["max_extra_gb"] is not None and cand["wired_peak_gb"] - base["wired_peak_gb"] > stage["max_extra_gb"]:
            reasons.append(f"uses {cand['wired_peak_gb'] - base['wired_peak_gb']:.1f} GB more > {stage['max_extra_gb']} {at}")
        for arm, s in ((base_arm, base), (cand_arm, cand)):
            if s["gates_failed"]:
                reasons.append(f"gates {arm} {at}: {', '.join(s['gates_failed'])}")
    return reasons


def smoke(results: Path) -> int:
    """0 = the 262144 smoke boot of t5k is clean, 1 = it is not, 66 = it did not run."""
    path = results / "t5k-262144-t1.0-smoke.jsonl"
    rows = read_rows(path) if path.exists() else []
    if not rows:
        print(f"compare: no smoke of t5k in {results}", file=sys.stderr)
        return 66
    swap = [r.get("swap_delta_gb") for r in rows if r.get("swap_delta_gb") is not None]
    reasons = []
    if not swap:
        reasons.append("no swap sample")
    elif max(swap) > MAX_SWAP_GB:
        reasons.append(f"swap grew {max(swap):.2f} GB > {MAX_SWAP_GB}")
    if not all(r.get("correct") for r in rows):
        reasons.append("wrong needle or failed request")
    print(f"SMOKE t5k: {'fail (' + '; '.join(reasons) + ')' if reasons else 'pass'}")
    return 1 if reasons else 0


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
    ap.add_argument("--stage", choices=sorted(STAGES), default="table")
    ap.add_argument("--smoke", action="store_true")
    a = ap.parse_args(argv)
    if a.smoke:
        return smoke(a.results_dir)
    stage = STAGES[a.stage]
    records, boots = load(a.results_dir, stage)
    if not records:
        print(f"compare: no records in {a.results_dir}", file=sys.stderr)
        return 66
    text, data = table(records, {})
    reasons = verdict(data["summary"], boots, stage)
    doc = f"{text}\n\nVERDICT: {'fail (' + '; '.join(reasons) + ')' if reasons else 'pass'}\n"
    (a.results_dir / stage["out"]).write_text(doc, encoding="utf-8")
    (a.results_dir / "status.json").write_text(json.dumps(last_status(a.logs_dir), indent=1) + "\n", encoding="utf-8")
    print(doc, end="")
    return 1 if reasons else 0


if __name__ == "__main__":
    raise SystemExit(main())
