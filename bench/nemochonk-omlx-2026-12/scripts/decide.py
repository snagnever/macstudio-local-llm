#!/usr/bin/env python3
"""Apply the decision rules of plan.md to one arm. Writes results/rules.json and results/tables.md on every call
(rules-<arm>.json and tables-<arm>.md for an arm that is not the candidate ncx).

usage: decide.py <load|memory|speed|final> <arm> [--campaign DIR]
Exit 0 = the rule passes, 1 = it fails, 66 = its data is missing or partial.
`final` passes only when every rule passes. Its verdict is one of: driver-candidate, second-model (only the speed
rule fails), stopped (load or memory fails), diagnose-mtp (tool calls or long context fails), rejected, incomplete.
Runs on the rig's Python 3.9.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Optional

HERE = Path(__file__).resolve().parents[1]
BENCH = HERE.parent

# The t8k driver on Splash 1.8.2 (bench/flashnext-ngram-q8-2026-12/results/summary.md). It does not run again.
CONTROL = {"t_turno": {131072: 5.8, 262144: 5.9}, "battery": {"gpqa": 43, "livecodebench": 48, "humaneval": 145}}
CANDIDATE = "ncx"
WIRED_MAX_GB, SWAP_MAX_GB = 110.0, 0.5
QUALITY_TOTAL_MARGIN, QUALITY_SUITE_MARGIN = 5, 3
TOOL_SESSIONS, TOOL_MIN_RIGHT = 20, 19
LONGCTX_BANDS, LONGCTX_QUESTIONS, LONGCTX_SERVER_CTX = (131072, 262144), 8, 262144  # 8 questions per band, 16 in total
PTBR_PROMPTS, PTBR_MAX_LEAKS = 30, 1
HIT_MIN = 0.90
# The items scripts/smoke_checks.py writes. None means "could not be verified"; only the two below may be None.
LOAD_ITEMS = ("health", "model_type", "context", "reasoning_levels", "needle", "cached_field", "mtp_log",
              "effort_max", "sampling_forced", "tool_call", "cache_hit")
LOAD_MAY_BE_UNVERIFIED = ("effort_max", "sampling_forced")
# cache_probe writes "http_507: ...", longctx_probe "HTTP 507: ...", tool_loop "HTTPError: HTTP Error 507: ...".
REFUSAL = re.compile(r"memory[ _]guard|\b507\b|insufficient storage", re.I)
RULES = ("load", "memory", "speed", "tool_calls", "long_context", "quality", "language", "claude_code")
LABELS = {"load": "Carga", "memory": "Memória", "speed": "Velocidade", "tool_calls": "Tool calls",
          "long_context": "Contexto longo", "quality": "Qualidade", "language": "Idioma", "claude_code": "Claude Code"}


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


S = _load("nemochonk_less_thinking_summarize", BENCH / "qwen4-less-thinking-2026-12" / "scripts" / "summarize.py")
SD = _load("nemochonk_summarize_driver", BENCH / "qwen38-flashnext-daily-driver-2026-09" / "scripts" / "summarize_driver.py")
MIX = _load("nemochonk_script_mix", BENCH / "qwen4-vs-flashnext-2026-12" / "scripts" / "script_mix.py")


def read_jsonl(path: Path) -> list:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def rule(ok: Optional[bool], **detail) -> dict:
    """pass: True, False, or None when the data is missing or partial."""
    return {"pass": ok, **detail}


def load_rule(camp: Path, arm: str, want: tuple = LOAD_ITEMS, may_be_none: tuple = LOAD_MAY_BE_UNVERIFIED) -> dict:
    path = camp / "results" / f"smoke-{arm}.json"
    if not path.is_file():
        return rule(None, missing=str(path.name))
    try:
        items = json.loads(path.read_text(encoding="utf-8")).get("items") or {}
    except ValueError:  # the queue empties the file before the smoke; a smoke that did not finish leaves it empty
        return rule(None, missing=f"{path.name} is empty or not JSON")
    absent = [k for k in want if k not in items or (items[k] is None and k not in may_be_none)]
    failed = [k for k in want if items.get(k) is False]
    unverified = [k for k in may_be_none if k in items and items[k] is None]
    if failed:
        return rule(False, failed=failed, unverified=unverified)
    if absent:
        return rule(None, missing=absent)
    return rule(True, failed=[], unverified=unverified)


def memory_rule(camp: Path, arm: str) -> dict:
    """Worst server start of the arm: the mem-sampler files of logs/ (wired peak, swap growth) and the refusals."""
    starts = {}
    for path in sorted((camp / "logs").glob(f"{arm}-*-mem.jsonl")):
        rows = [r for r in read_jsonl(path) if "wired_gb" in r]
        if rows:
            swaps = [r.get("swap_used_gb") or 0.0 for r in rows]
            starts[path.name[: -len("-mem.jsonl")]] = {"wired_peak_gb": max(r["wired_gb"] for r in rows),
                                                      "swap_delta_gb": round(max(swaps) - swaps[0], 2)}
    if not starts:
        return rule(None, missing=f"logs/{arm}-*-mem.jsonl")
    refused = 0
    for path in (camp / "results").rglob("*.jsonl") if (camp / "results").is_dir() else []:
        rel = path.relative_to(camp / "results")
        if arm in rel.parts or rel.name.startswith(arm + "-") or rel.stem == arm:
            refused += sum(bool(REFUSAL.search(str(r.get("error") or ""))) for r in read_jsonl(path))
    peak = max(s["wired_peak_gb"] for s in starts.values())
    swap = max(s["swap_delta_gb"] for s in starts.values())
    ok = peak <= WIRED_MAX_GB and swap <= SWAP_MAX_GB and refused == 0
    return rule(ok, wired_peak_gb=peak, swap_delta_gb=swap, refused=refused, starts=starts)


def _band(records: list) -> dict:
    """T_turno and the gates of one context band, from unrounded medians (summarize_driver.py rounds for display)."""
    served = [r for r in records if SD._is_served(r)]
    by = {}
    for r in served:
        by.setdefault(r.get("scenario"), []).append(r)
    ttft = SD._median_raw([r["ttft_ms"] / 1000 for r in by.get("tool_turn", [])])
    decode = SD._median_raw([r.get("decode_tps") for s in SD.WARM for r in by.get(s, [])])
    cold = SD._median_raw([r["ttft_ms"] / 1000 for r in by.get("cold", [])])
    gates = []
    for s in ("append", "tool_turn"):
        hit = SD._median_raw([r.get("cache_hit_ratio") for r in by.get(s, [])])
        if hit is not None and hit < HIT_MIN:
            gates.append(f"hit_{s}<0.90")
    if any(not r.get("correct") and r.get("finish_reason") != "length" for r in records):
        gates.append("needle")
    if any(SD._is_http_error(r.get("error")) for r in records):
        gates.append("http_errors")
    t = ttft + 512 / decode if ttft is not None and decode else None
    return {"t_turno_s": round(t, 3) if t is not None else None, "tool_turn_ttft_s": ttft, "warm_decode_tps": decode,
            "cold_ttft_s": cold, "gates_failed": gates, "n": len(records)}


def speed_rule(camp: Path, arm: str) -> dict:
    bands, ratio = {}, {}
    for ctx in (32768,) + tuple(CONTROL["t_turno"]):
        records = read_jsonl(camp / "results" / f"{arm}-{ctx}-t1.0-b.jsonl")
        if records:
            bands[ctx] = _band(records)
    for ctx, control in CONTROL["t_turno"].items():
        t = (bands.get(ctx) or {}).get("t_turno_s")
        if t is not None:
            ratio[ctx] = round(t / control, 3)
    detail = {"bands": {str(k): v for k, v in bands.items()}, "t_turno_ratio": {str(k): v for k, v in ratio.items()}}
    if len(ratio) < len(CONTROL["t_turno"]):
        gated = [c for c in CONTROL["t_turno"] if (bands.get(c) or {}).get("gates_failed")]
        return rule(False if gated else None, **detail)
    ok = all(bands[c]["t_turno_s"] <= CONTROL["t_turno"][c] for c in CONTROL["t_turno"]) \
        and not any(b["gates_failed"] for b in bands.values())
    return rule(ok, **detail)


def tool_rule(camp: Path, arm: str) -> dict:
    t = S.toolcall(camp / "results", arm)
    if not t or t["sessions"] < TOOL_SESSIONS:
        return rule(None, sessions=(t or {}).get("sessions", 0))
    return rule(t["right"] >= TOOL_MIN_RIGHT and t["thinking_only"] == 0, **t)


def longctx_rule(camp: Path, arm: str) -> dict:
    right = {}
    for band in LONGCTX_BANDS:
        rows = [r for r in read_jsonl(camp / "results" / "longctx" / f"{arm}-{LONGCTX_SERVER_CTX}-{band}.jsonl")
                if r.get("record_type") == "longctx"]
        if len(rows) < LONGCTX_QUESTIONS:
            return rule(None, band=band, rows=len(rows))
        right[str(band)] = sum(bool(r.get("correct")) for r in rows)
    return rule(all(v == LONGCTX_QUESTIONS for v in right.values()), right=right)


def quality_rule(camp: Path, arm: str) -> dict:
    rows = S.load_battery(camp / "results", arm)
    want = sum(S.SUITES.values())
    if len(rows) < want:
        return rule(None, rows=len(rows), want=want)
    right = {s: sum(bool(r.get("correct")) for k, r in rows.items() if k[0] == s) for s in S.SUITES}
    loss = {s: CONTROL["battery"][s] - right[s] for s in S.SUITES}
    ok = sum(loss.values()) <= QUALITY_TOTAL_MARGIN and all(v <= QUALITY_SUITE_MARGIN for v in loss.values())
    return rule(ok, right=right, total=sum(right.values()), control_total=sum(CONTROL["battery"].values()), loss=loss)


def language_rule(camp: Path, arm: str) -> dict:
    rows = read_jsonl(camp / "results" / "ptbr" / f"{arm}.jsonl")
    if len(rows) < PTBR_PROMPTS:
        return rule(None, rows=len(rows))
    # A failed request has an error and an empty content: it is not an answer, and it must not count as "no leak".
    texts = [r["content"] for r in rows if isinstance(r.get("content"), str) and r["content"].strip() and not r.get("error")]
    leaks = MIX.rate(texts)["leaks"] if texts else 0
    if len(texts) < PTBR_PROMPTS:
        return rule(False if leaks > PTBR_MAX_LEAKS else None, leaks=leaks, answers=len(texts), rows=len(rows))
    return rule(leaks <= PTBR_MAX_LEAKS, leaks=leaks, answers=len(texts), rows=len(rows))


def claude_rule(camp: Path, arm: str) -> dict:
    done = {}
    for task in ("a", "b"):
        path = camp / "results" / f"cc-{arm}-{task}.json"
        if not path.is_file():
            return rule(None, missing=path.name)
        data = json.loads(path.read_text(encoding="utf-8"))
        done[task] = {"task_done": bool(data.get("task_done")), "wall_s": data.get("wall_s")}
    return rule(all(v["task_done"] for v in done.values()), tasks=done)


FUNCS = {"load": load_rule, "memory": memory_rule, "speed": speed_rule, "tool_calls": tool_rule,
         "long_context": longctx_rule, "quality": quality_rule, "language": language_rule, "claude_code": claude_rule}


def verdict_of(rules: dict) -> str:
    failed = [k for k in RULES if rules[k]["pass"] is False]
    if "load" in failed or "memory" in failed:
        return "stopped"
    if any(rules[k]["pass"] is None for k in RULES):
        return "incomplete"
    if not failed:
        return "driver-candidate"
    if failed == ["speed"]:
        return "second-model"
    if "tool_calls" in failed or "long_context" in failed:
        return "diagnose-mtp"
    return "rejected"


def tables(arm: str, out: dict) -> str:
    word = {True: "passa", False: "falha", None: "sem dados"}
    lines = [f"# Regras de decisão: `{arm}` contra o `t8k`", "", f"Veredito: **{out['verdict']}**", "",
             "| regra | resultado | detalhe |", "|---|---|---|"]
    for k in RULES:
        r = out["rules"][k]
        detail = {a: b for a, b in r.items() if a not in ("pass", "starts", "bands")}
        lines.append(f"| {LABELS[k]} | {word[r['pass']]} | `{json.dumps(detail, ensure_ascii=False)}` |")
    bands = out["rules"]["speed"].get("bands") or {}
    if bands:
        lines += ["", "| contexto | `T_turno` s | controle s | razão | cold TTFT s | decode quente tok/s | gates |",
                  "|---:|---:|---:|---:|---:|---:|---|"]
        for ctx, b in bands.items():
            control = CONTROL["t_turno"].get(int(ctx))
            num = lambda v: "—" if v is None else f"{v:.1f}"
            lines.append(f"| {ctx} | {b['t_turno_s'] if b['t_turno_s'] is not None else '—'} | {control or '—'} | "
                         f"{out['t_turno_ratio'].get(ctx, '—')} | {num(b['cold_ttft_s'])} | {num(b['warm_decode_tps'])} | "
                         f"{', '.join(b['gates_failed']) or 'passa'} |")
    return "\n".join(lines) + "\n"


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("rule", choices=("load", "memory", "speed", "final"))
    ap.add_argument("arm")
    ap.add_argument("--campaign", type=Path, default=HERE)
    a = ap.parse_args(argv)
    rules = {k: FUNCS[k](a.campaign, a.arm) for k in RULES}
    out = {"arm": a.arm, "control": "t8k", "verdict": verdict_of(rules),
           "t_turno_ratio": rules["speed"].get("t_turno_ratio", {}), "rules": rules}
    results = a.campaign / "results"
    results.mkdir(parents=True, exist_ok=True)
    suffix = "" if a.arm == CANDIDATE else f"-{a.arm}"  # the candidate owns rules.json; other arms get their own
    (results / f"rules{suffix}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (results / f"tables{suffix}.md").write_text(tables(a.arm, out), encoding="utf-8")
    if a.rule == "final":
        print(f"final {a.arm}: {out['verdict']}")
        return {"driver-candidate": 0, "incomplete": 66}.get(out["verdict"], 1)
    ok = rules[a.rule]["pass"]
    print(f"{a.rule} {a.arm}: {json.dumps(rules[a.rule], ensure_ascii=False)}")
    return 66 if ok is None else (0 if ok else 1)


if __name__ == "__main__":
    sys.exit(main())
