#!/usr/bin/env python3
"""Apply the decision rules of plan.md: oMLX 0.8.9 (n89) against 0.8.8 (nch). Writes results/rules.json and
results/tables.md on every call.

usage: decide.py <load|memory|final> [--campaign DIR]
Exit 0 = the rule passes, 1 = it fails, 66 = its data is missing or partial. The verdict is one of:
  adopt       every rule passes
  keep        the decode gain is too small; every other rule passes
  reject      0.8.9 is worse in prefill, tool calls or long context
  stopped     the load or the memory rule fails
  incomplete  data is missing
Python 3.9 stdlib (the rig's).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import random
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("nemochonk_omlx_rules", HERE.parent / "nemochonk-omlx-2026-12" / "scripts" / "decide.py")
D = importlib.util.module_from_spec(_spec)
sys.modules["nemochonk_omlx_rules"] = D
_spec.loader.exec_module(D)
rule = D.rule

OLD, NEW = "nch", "n89"
BLOCKS = {OLD: (1, 4), NEW: (2, 3)}
CONTEXTS, DECIDES = (32768, 131072), 131072
TASKS, REPS, MIN_TOKENS = 8, 2, 256
GAIN_MIN, PREFILL_MAX, WIRED_EXTRA_GB, HIT_MIN = 1.03, 1.05, 3.0, 0.90
LOAD_ITEMS = tuple("effort_applied" if k == "effort_max" else k for k in D.LOAD_ITEMS)
LABELS = {"load": "Carga", "memory": "Memória", "decode": "Decode", "prefill": "Prefill e cache",
          "tool_calls": "Tool calls", "long_context": "Contexto longo"}


def rows_of(camp: Path, arm: str) -> list:
    return [r for b in BLOCKS[arm] for r in D.read_jsonl(camp / "results" / "decode" / f"{arm}-{b}.jsonl")]


def usable(rows: list, ctx: int) -> dict:
    """{task: [(tokens, seconds)]} of the decode requests with at least MIN_TOKENS tokens."""
    out = {}
    for r in rows:
        if r["record_type"] == "decode" and r["context"] == ctx and not r.get("error") \
                and (r.get("completion_tokens") or 0) >= MIN_TOKENS and r.get("decode_s"):
            out.setdefault(r["task"], []).append((r["completion_tokens"] - 1, r["decode_s"]))
    return out


def tps(pairs: list) -> float:
    return sum(t for t, _ in pairs) / sum(s for _, s in pairs)


def ratio(old: dict, new: dict) -> float:
    """Geometric mean over the tasks of new tok/s / old tok/s."""
    return math.exp(statistics.fmean(math.log(tps(new[t]) / tps(old[t])) for t in old))


def bootstrap(old: dict, new: dict, n: int = 4000) -> list:
    rng = random.Random(20261226)
    pick = lambda d: {t: rng.choices(v, k=len(v)) for t, v in d.items()}
    draws = sorted(ratio(pick(old), pick(new)) for _ in range(n))
    return [round(draws[int(n * 0.025)], 3), round(draws[int(n * 0.975) - 1], 3)]


def decode_rule(camp: Path) -> dict:
    bands = {}
    for ctx in CONTEXTS:
        old, new = (usable(rows_of(camp, a), ctx) for a in (OLD, NEW))
        need = REPS * 2 - 1  # one short or failed reply per task and arm is accepted
        if any(len(d) < TASKS or min(map(len, d.values())) < need for d in (old, new)):
            return rule(None, missing=f"decode requests at {ctx}")
        flat = lambda d: [p for v in d.values() for p in v]
        bands[str(ctx)] = {"old_tps": round(tps(flat(old)), 1), "new_tps": round(tps(flat(new)), 1),
                           "ratio": round(ratio(old, new), 6), "ci95": bootstrap(old, new)}
    b = bands[str(DECIDES)]  # six decimals: three turned 1.02996 into 1.03 and passed the rule
    return rule(b["ratio"] >= GAIN_MIN and b["ci95"][0] > 1.0, bands=bands)


def prefill_rule(camp: Path) -> dict:
    cold, hits, errors = {}, [], 0
    for arm in (OLD, NEW):
        rows = rows_of(camp, arm)
        got = [r["ttft_s"] for r in rows if r["record_type"] == "cold" and r["context"] == DECIDES and not r.get("error")]
        if len(got) < len(BLOCKS[arm]):
            return rule(None, missing=f"cold requests of {arm}")
        cold[arm] = round(statistics.fmean(got), 1)
        if arm == NEW:
            errors = sum(bool(r.get("error")) for r in rows)
            hits = [r["cached_tokens"] / r["prompt_tokens"] for r in rows
                    if r["record_type"] == "decode" and not r.get("error") and r.get("cached_tokens") is not None]
    if not hits:
        return rule(None, missing="cached_tokens")
    r, hit = cold[NEW] / cold[OLD], statistics.median(hits)
    return rule(r <= PREFILL_MAX and hit >= HIT_MIN and not errors, cold_ttft_s=cold, ratio=round(r, 3), hit=round(hit, 3), errors=errors)


def memory_rule(camp: Path) -> dict:
    """The limits of the 0.8.8 campaign, and at most WIRED_EXTRA_GB over 0.8.8 in the same blocks."""
    new, old = D.memory_rule(camp, NEW), D.memory_rule(camp, OLD)
    if new["pass"] is not True:
        return new
    peak = lambda r: max([v["wired_peak_gb"] for k, v in r.get("starts", {}).items() if "-d" in k], default=None)
    a, b = peak(old), peak(new)
    if a is None or b is None:
        return rule(None, missing="mem-sampler files of the decode blocks")
    return rule(b <= a + WIRED_EXTRA_GB, wired_peak_gb=new["wired_peak_gb"], swap_delta_gb=new["swap_delta_gb"],
                refused=new["refused"], blocks_peak_gb={OLD: a, NEW: b})


def apply(camp: Path) -> dict:
    return {"load": D.load_rule(camp, NEW, LOAD_ITEMS, ("effort_applied", "sampling_forced")), "memory": memory_rule(camp),
            "decode": decode_rule(camp), "prefill": prefill_rule(camp), "tool_calls": D.tool_rule(camp, NEW),
            "long_context": D.longctx_rule(camp, NEW)}


def verdict_of(rules: dict) -> str:
    failed = [k for k, r in rules.items() if r["pass"] is False]
    if "load" in failed or "memory" in failed:
        return "stopped"
    if any(r["pass"] is None for r in rules.values()):
        return "incomplete"
    if not failed:
        return "adopt"
    return "keep" if failed == ["decode"] else "reject"


def tables(out: dict) -> str:
    word = {True: "passa", False: "falha", None: "sem dados"}
    lines = ["# oMLX 0.8.9 (`n89`) contra 0.8.8 (`nch`)", "", f"Veredito: **{out['verdict']}**", "",
             "| regra | resultado | detalhe |", "|---|---|---|"]
    for k, r in out["rules"].items():
        detail = {a: b for a, b in r.items() if a not in ("pass", "starts", "bands")}
        lines.append(f"| {LABELS[k]} | {word[r['pass']]} | `{json.dumps(detail, ensure_ascii=False)}` |")
    bands = out["rules"]["decode"].get("bands") or {}
    if bands:
        lines += ["", "| contexto | 0.8.8 tok/s | 0.8.9 tok/s | razão | IC 95% |", "|---:|---:|---:|---:|---|"]
        lines += [f"| {c} | {b['old_tps']} | {b['new_tps']} | {b['ratio']} | {b['ci95'][0]} a {b['ci95'][1]} |" for c, b in bands.items()]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=("load", "memory", "final"))
    ap.add_argument("--campaign", type=Path, default=HERE)
    a = ap.parse_args(argv)
    rules = apply(a.campaign)
    out = {"arm": NEW, "control": OLD, "verdict": verdict_of(rules), "rules": rules}
    results = a.campaign / "results"
    results.mkdir(parents=True, exist_ok=True)
    (results / "rules.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (results / "tables.md").write_text(tables(out), encoding="utf-8")
    if a.stage == "final":
        print(f"final: {out['verdict']}")
        return {"adopt": 0, "incomplete": 66}.get(out["verdict"], 1)
    got = rules[a.stage]
    print(f"{a.stage}: {json.dumps(got, ensure_ascii=False)}")
    return 66 if got["pass"] is None else (0 if got["pass"] else 1)


if __name__ == "__main__":
    sys.exit(main())
