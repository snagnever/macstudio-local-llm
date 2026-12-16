#!/usr/bin/env python3
"""Compare tokens and quality of each arm with the base (q8h), question by question, and apply the plan.md rules.

usage: summarize.py [--results DIR]     writes DIR/tables.md and DIR/rules.json, and prints the tables

Every arm answers the same questions, so each comparison uses only the questions both arms answered. The 95% interval
of the token ratio is a paired bootstrap over questions (seed 42). Python 3.9 stdlib (the rig's).
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from math import comb
from pathlib import Path

BASE = "q8h"
ARMS = {"q8h": "Qwen4 base, high", "tch": "ThinkingCap, high", "swh": "Swift, high", "sph": "Kvark 2.1, high",
        "swx": "Swift, xhigh"}
SUITES = {"gpqa": 50, "livecodebench": 50, "humaneval": 164}
MAX_RATIO, MAX_LOSS_TOTAL, MAX_LOSS_SUITE, TOOL_SESSIONS = 0.80, 5, 3, 20


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.exists() else []


def load_battery(results: Path, arm: str) -> dict:
    """{(suite, dataset_idx): row} of the arm."""
    return {(s, r["dataset_idx"]): r for s in SUITES
            for r in read_jsonl(results / "battery" / "t1" / arm / f"{s}.jsonl")}


def ratio_ci(base: list[float], cand: list[float], n: int = 5000, seed: int = 42) -> tuple[float, float, float]:
    """Ratio of the token totals cand/base, with a paired bootstrap 95% interval."""
    rng, size, out = random.Random(seed), len(base), []
    for _ in range(n):
        pick = [rng.randrange(size) for _ in range(size)]
        b = sum(base[i] for i in pick)
        if b:
            out.append(sum(cand[i] for i in pick) / b)
    out.sort()
    return sum(cand) / sum(base), out[int(0.025 * len(out))], out[int(0.975 * len(out)) - 1]


def mcnemar(only_base: int, only_cand: int) -> float:
    n = only_base + only_cand
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(only_base, only_cand) + 1)) / 2 ** n) if n else 1.0


def arm_stats(rows: dict) -> dict:
    vals = list(rows.values())
    think = [r.get("reasoning_tokens") or 0 for r in vals]
    return {"n": len(vals),
            "right": {s: sum(bool(r.get("correct")) for k, r in rows.items() if k[0] == s) for s in SUITES},
            "answered": {s: sum(k[0] == s for k in rows) for s in SUITES},
            "think_total": sum(think), "think_median": statistics.median(think),
            "out_total": sum(r.get("completion_tokens") or 0 for r in vals),
            "minutes": sum(r.get("elapsed_s") or 0 for r in vals) / 60,
            "truncated": sum(r.get("finish_reason") == "length" for r in vals),
            "errors": sum(bool(r.get("error")) for r in vals)}


def toolcall(results: Path, arm: str) -> dict | None:
    rows = read_jsonl(results / "toolcall" / f"{arm}-fp0.jsonl")
    if not rows:
        return None
    turns = [r for r in rows if r.get("record_type") == "tool_turn"]
    return {"sessions": sum(r.get("record_type") == "verdict" for r in rows),
            "right": sum(r.get("record_type") == "verdict" and bool(r.get("correct")) for r in rows),
            "thinking_only": sum(not r.get("correct") and r.get("finish_reason") == "stop" and not r.get("tool_name")
                                 for r in turns),
            "out_total": sum(r.get("completion_tokens") or 0 for r in turns)}


def compare(base: dict, cand: dict) -> dict:
    keys = sorted(set(base) & set(cand))
    col = lambda rows, f: [rows[k].get(f) or 0 for k in keys]
    ok = lambda rows, k: bool(rows[k].get("correct"))
    lost, won = sum(ok(base, k) and not ok(cand, k) for k in keys), sum(ok(cand, k) and not ok(base, k) for k in keys)
    both = [k for k in keys if "length" not in (base[k].get("finish_reason"), cand[k].get("finish_reason"))]
    tot = lambda rows, f, ks: sum(rows[k].get(f) or 0 for k in ks)
    return {"pairs": len(keys),
            "think": ratio_ci(col(base, "reasoning_tokens"), col(cand, "reasoning_tokens")),
            "out": ratio_ci(col(base, "completion_tokens"), col(cand, "completion_tokens")),
            "think_no_trunc": tot(cand, "reasoning_tokens", both) / max(1, tot(base, "reasoning_tokens", both)),
            "lost": lost, "won": won, "p": mcnemar(lost, won),
            "loss_suite": {s: sum(ok(base, k) - ok(cand, k) for k in keys if k[0] == s) for s in SUITES}}


def verdict(cmp: dict, tool: dict | None, base_tool: dict | None) -> dict:
    """The plan.md rules. None = not measured in full, so no verdict."""
    full = cmp["pairs"] == sum(SUITES.values())
    ratio, _, hi = cmp["think"]
    tokens = (ratio <= MAX_RATIO and hi < 1.0) if full else None
    quality = (cmp["lost"] - cmp["won"] <= MAX_LOSS_TOTAL
               and max(cmp["loss_suite"].values()) <= MAX_LOSS_SUITE) if full else None
    guard = None
    if tool and base_tool and tool["sessions"] == base_tool["sessions"] == TOOL_SESSIONS:
        guard = tool["right"] >= base_tool["right"] - 1 and tool["thinking_only"] == 0
    parts = {"tokens": tokens, "quality": quality, "toolcall": guard}
    vals = list(parts.values())
    return dict(parts, passed=False if False in vals else (None if None in vals else True))


def render(results: Path) -> tuple[str, dict]:
    data = {a: load_battery(results, a) for a in ARMS}
    tools = {a: toolcall(results, a) for a in ARMS}
    word = {True: "passa", False: "falha", None: "—"}
    out = ["# Tabelas (geradas por scripts/summarize.py)", "", "## Bateria", "",
           "| braço | GPQA | LiveCodeBench | HumanEval | thinking total | thinking mediana | saída total | minutos | truncadas | erros |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for a in ARMS:
        if data[a]:
            s = arm_stats(data[a])
            r = " | ".join(f"{s['right'][x]}/{s['answered'][x]}" for x in ("gpqa", "livecodebench", "humaneval"))
            out.append(f"| {ARMS[a]} (`{a}`) | {r} | {s['think_total']} | {s['think_median']:.0f} | {s['out_total']} "
                       f"| {s['minutes']:.0f} | {s['truncated']} | {s['errors']} |")
    out += ["", f"## Contra a base (`{BASE}`), questão a questão", "",
            "| braço | pares | razão de thinking (IC 95%) | sem truncadas | razão de saída (IC 95%) | perdeu / ganhou | p (McNemar) |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    rules = {}
    for a in ARMS:
        if a == BASE or not data[a] or not data[BASE]:
            continue
        c = compare(data[BASE], data[a])
        rules[a] = dict(verdict(c, tools[a], tools[BASE]), think_ratio=c["think"], out_ratio=c["out"],
                        lost=c["lost"], won=c["won"], loss_suite=c["loss_suite"])
        f = lambda t: f"{t[0]:.2f} ({t[1]:.2f}–{t[2]:.2f})"
        out.append(f"| {ARMS[a]} (`{a}`) | {c['pairs']} | {f(c['think'])} | {c['think_no_trunc']:.2f} | {f(c['out'])} "
                   f"| {c['lost']} / {c['won']} | {c['p']:.2f} |")
    out += ["", "## Tool calls", "", "| braço | sessões certas | turnos só de thinking | saída total |", "|---|---:|---:|---:|"]
    out += [f"| {ARMS[a]} (`{a}`) | {t['right']}/{t['sessions']} | {t['thinking_only']} | {t['out_total']} |"
            for a, t in tools.items() if t]
    out += ["", "## Regras", "", "| braço | tokens | qualidade | tool calls | veredito |", "|---|---|---|---|---|"]
    out += [f"| {ARMS[a]} (`{a}`) | {word[r['tokens']]} | {word[r['quality']]} | {word[r['toolcall']]} | {word[r['passed']]} |"
            for a, r in rules.items()]
    return "\n".join(out) + "\n", rules


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=Path, default=Path(__file__).resolve().parents[1] / "results")
    results = ap.parse_args(argv).results
    text, rules = render(results)
    results.mkdir(parents=True, exist_ok=True)
    (results / "tables.md").write_text(text)
    (results / "rules.json").write_text(json.dumps(rules, indent=1) + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
