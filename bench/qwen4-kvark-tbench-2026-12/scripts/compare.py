#!/usr/bin/env python3
"""Compare the Terminal-Bench 2.1 arms task by task. Reads results/tbench/tbench21-<arm>-tasks.csv and writes
results/tables.md: one row per arm and one exact McNemar test per pair of complete arms.
usage: compare.py [--results DIR] [--expected N]      Python 3.9 stdlib.
"""
from __future__ import annotations
import argparse
import csv
import statistics
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ARMS = {"q8h": "Base Q8", "sph": "Kvark Q8", "hvh": "Heretic v3 + LoRA do Kvark"}
PAIRS = (("sph", "hvh"), ("q8h", "hvh"), ("q8h", "sph"))
TASKS = 89


def mcnemar(only_a: int, only_b: int) -> float:
    """Two-sided exact p of the discordant pairs."""
    n, k = only_a + only_b, min(only_a, only_b)
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def load(tbench: Path, arm: str) -> dict | None:
    path = tbench / f"tbench21-{arm}-tasks.csv"
    if not path.is_file():
        return None
    return {r["task"]: r for r in csv.DictReader(path.open())}


def render(tbench: Path, expected: int = TASKS) -> str:
    rows = {arm: load(tbench, arm) for arm in ARMS}
    done = {arm: r for arm, r in rows.items() if r is not None and len(r) == expected}
    out = ["# Tabelas (geradas por scripts/compare.py)", "", "## Braços", "",
           "| braço | aprovadas | timeouts do agente | outros erros | tempo total (h) | mediana por tarefa (min) "
           "| tokens de saída (M) |", "|---|---:|---:|---:|---:|---:|---:|"]
    for arm, r in rows.items():
        if r is None:
            out.append(f"| `{arm}` | sem resultado | | | | | |")
            continue
        v = list(r.values())
        passed = sum(float(x["reward"]) >= 1 for x in v)
        note = "" if len(v) == expected else f" incompleto ({len(v)} de {expected})"
        mins = [float(x["total_min"]) for x in v if x["total_min"]]
        out.append(f"| `{arm}` | {passed}/{len(v)}{note} | {sum(x['timeout'] == '1' for x in v)} "
                   f"| {sum(bool(x['error']) and x['error'] != 'AgentTimeoutError' for x in v)} "
                   f"| {sum(mins) / 60:.1f} | {statistics.median(mins) if mins else 0:.1f} "
                   f"| {sum(int(x['output_tokens'] or 0) for x in v) / 1e6:.2f} |")
    out += ["", "## Pares (McNemar exato, por tarefa)", "",
            "| par | só o primeiro passa | só o segundo passa | p |", "|---|---:|---:|---:|"]
    for a, b in PAIRS:
        if a not in done or b not in done:
            continue
        tasks = sorted(set(done[a]) & set(done[b]))
        ok = lambda arm, t: float(done[arm][t]["reward"]) >= 1
        only_a = sum(ok(a, t) and not ok(b, t) for t in tasks)
        only_b = sum(ok(b, t) and not ok(a, t) for t in tasks)
        out.append(f"| `{a}` contra `{b}` | {only_a} | {only_b} | {mcnemar(only_a, only_b):.2f} |")
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=Path, default=HERE / "results")
    ap.add_argument("--expected", type=int, default=TASKS)
    a = ap.parse_args()
    text = render(a.results / "tbench", a.expected)
    (a.results / "tables.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
