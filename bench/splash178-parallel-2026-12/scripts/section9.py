#!/usr/bin/env python3
"""Join the summaries of the splash178-parallel-2026-12 campaign into the numbers of section 9 of the rig card.

    python3 section9.py --results results --logs logs --out results/section9.json [--traffic]

results/<cell>/ holds the files of one cell (see run-arm.sh). The arithmetic is that of summarize_claude.py,
summarize_parallel.py and summarize_claims.py; this script only picks the files and renames the fields.
--traffic prints, for each rc* boot, the Done lines of the server log and the model requests the proxies saw: a
difference means that another client used the server (Review Focus 3 of plan.md). Python 3.9 stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import statistics
import sys
import tempfile
from pathlib import Path
from typing import Any, Optional, Sequence

BENCH = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BENCH / "flashnext-concurrency-2026-10" / "scripts"))
sys.path.insert(0, str(BENCH / "splash161-2026-11" / "scripts"))
import summarize_claims  # noqa: E402
import summarize_parallel  # noqa: E402
from claude_requests import is_model_turn, read_requests  # noqa: E402
from summarize_claude import summarize_claude  # noqa: E402

CELLS = ("v178", "v178c8", "v177", "v150", "mlx")
TASKS = ("c", "d")
STREAM_ARMS = {"1": "k2c1", "2": "k2c2a", "3": "k2c3a", "4": "k2c4a"}


def _block(requests: Optional[dict[str, Any]], cc_files: Sequence[Path]) -> Optional[dict[str, Any]]:
    if requests is None:
        return None
    warm = requests["warm"] or {}
    done = [bool(json.loads(p.read_text(encoding="utf-8")).get("task_done")) for p in cc_files]
    return {"tps_p50": warm.get("tps_p50"), "tps_min": warm.get("tps_min"), "ttft_p50": warm.get("ttft_p50"),
            "ttft_p90": warm.get("ttft_p90"), "first_ttft": requests["first_prompt_ttft_s"],
            "max_concurrent": requests["max_concurrent"], "requests": requests["n"], "http_errors": requests["errors"],
            "tasks_done": sum(done), "tasks": len(done)}


def claude_cell(cell_dir: Path, prefix: str) -> Optional[dict[str, Any]]:
    """Tasks c and d only: summarize_claude pools every task it finds, so it reads a copy without a and b."""
    with tempfile.TemporaryDirectory() as tmp:
        only = Path(tmp)
        for t in TASKS:
            for p in list(cell_dir.glob(f"cc-{prefix}*-{t}.json")) + list(cell_dir.glob(f"req-{prefix}*-{t}.jsonl")):
                shutil.copy(p, only)
        s = summarize_claude(only, prefix, {"s": "subagents"})
        profile, sub = s["profiles"].get("realistic"), s.get("subagents")
        if profile is None and sub is None:
            return None
        files = lambda kind: sorted(only.glob(f"cc-{prefix}{kind}r*.json"))  # noqa: E731
        profile = profile or {}
        return {"alone": _block(s["requests"]["alone"], files("1")), "pair": _block(s["requests"]["pair"], files("2")),
                "subagents": _block(sub["requests"], files("2s")) if sub else None,
                "serial_sum_s": profile.get("serial_sum_s"), "pair_wall_s": profile.get("pair_wall_s"),
                "sub_wall_s": sub["profile"]["pair_wall_s"] if sub else None, "time_saved": profile.get("time_saved")}


def _worst(summary: dict[str, Any], key: str) -> Optional[float]:
    values = [s[key] for s in summary["streams"]]
    return max(values) if values and None not in values else None


def stream_cell(cell_dir: Path, logs_dir: Path, tag: str = "p1") -> dict[str, Any]:
    out: dict[str, Any] = {}
    for ctx in ("32768", "131072"):
        for n, arm in STREAM_ARMS.items():
            if not list(cell_dir.glob(f"{arm}-{ctx}-{tag}-s*.jsonl")):
                continue
            s = summarize_parallel.summarize(cell_dir, arm, ctx, tag, logs_dir=logs_dir, ref_arm="k2c1")
            pairs = [tuple(map(int, st["needles"].split("/"))) for st in s["streams"]]
            out.setdefault(ctx, {})[n] = {
                "worst_s": _worst(s, "t_turno_s"), "ratio": _worst(s, "ratio"), "aux_p95": (s["aux"] or {}).get("p95"),
                "needles_ok": sum(a for a, _ in pairs), "needles": sum(b for _, b in pairs)}
    return out


def long_cell(cell_dir: Path, logs_dir: Path) -> Optional[dict[str, Any]]:
    arm, ctx = "k2c2LL", "262144"
    tags = sorted({m.group(1) for p in cell_dir.glob(f"{arm}-{ctx}-*-s1.jsonl")
                   for m in [re.match(rf"{arm}-{ctx}-(.+)-s1\.jsonl$", p.name)] if m})
    sums = [summarize_parallel.summarize(cell_dir, arm, ctx, t, logs_dir=logs_dir) for t in tags]
    reps = [w for w in (_worst(s, "t_turno_s") for s in sums) if w is not None]
    if not reps:
        return None
    wired = [s["memory"]["wired_peak_gb"] for s in sums if s["memory"]]
    status = [p for p in (logs_dir / f"{arm}-{ctx}-{t}-status.jsonl" for t in tags) if p.exists()]
    waits = [r["claim_wait_max_s"] for r in summarize_claims.summarize(status) if r["claim_wait_max_s"] is not None]
    return {"worst_s": statistics.mean(reps), "reps": reps, "wired_gb": max(wired) if wired else None,
            "claim_wait_max_s": max(waits) if waits else None}


def build(results: Path, logs: Path) -> dict[str, Any]:
    out: dict[str, Any] = {"claude": {}, "streams": {}, "long256": {}}
    for cell in CELLS:
        if not (results / cell).is_dir():
            continue
        for key, value in (("claude", claude_cell(results / cell, "rm" if cell == "mlx" else "rc")),
                           ("streams", stream_cell(results / cell, logs / cell)),
                           ("long256", long_cell(results / cell, logs / cell))):
            if value:
                out[key][cell] = value
    return out


def traffic(boot_log: Path, req_files: Sequence[Path]) -> tuple[int, int]:
    """(Done lines of the server log, model requests of the proxies) of one boot."""
    done = len(re.findall(r"\bDone · ", boot_log.read_text(encoding="utf-8", errors="replace")))
    return done, sum(1 for p in req_files for r in read_requests(p) if is_model_turn(r))


def traffic_rows(results: Path, logs: Path) -> list[tuple[str, int, int]]:
    rows = []
    for log in sorted(logs.glob("v*/**/rc*-boot.log")):
        m = re.match(r"(rc\w+)-\d+-t[\d.]+-(\w+)-boot\.log$", log.name)
        if not m:
            continue
        cell = log.relative_to(logs).parts[0]
        task = log.parent.name[len("task-"):] if log.parent.name.startswith("task-") else "*"
        done, seen = traffic(log, sorted((results / cell).glob(f"req-{m.group(1)}{m.group(2)}-{task}.jsonl")))
        rows.append((f"{cell} {m.group(1)} {m.group(2)} {task}", done, seen))
    return rows


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--results", type=Path, required=True)
    p.add_argument("--logs", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--traffic", action="store_true")
    a = p.parse_args(argv)
    a.out.write_text(json.dumps(build(a.results, a.logs), indent=2) + "\n", encoding="utf-8")
    if a.traffic:
        for name, done, seen in traffic_rows(a.results, a.logs):
            print(f"{name}: server {done}, proxy {seen}{'' if done == seen else '  DIFFERENT'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
