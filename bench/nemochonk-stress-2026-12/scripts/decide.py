#!/usr/bin/env python3
"""Apply the rules that plan.md fixed before the first run ("Leitura do resultado").

usage: decide.py [--write]     --write saves results/decision.json and results/decision.md

It reads the results that exist. A test with no complete result has no verdict, and the others keep theirs. Python 3.9 and no dependency.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

CAMPAIGN = Path(__file__).resolve().parents[1]
BENCH = CAMPAIGN.parent
sys.path.insert(0, str(BENCH.parent / "tools/bench"))
import stats  # noqa: E402
import tool_eval_compare  # noqa: E402

RESULTS, STANDARD, OMLX = CAMPAIGN / "results", BENCH / "benchmark-standard-2026-12/results", BENCH / "nemochonk-omlx-2026-12/results"
NAMES = {"nemochonk": "NemoChonk-Nano base", "flashnext": "Flash-Next Swift 1.5", "qwen4": "Qwen4 base Q8"}
CANDIDATE, OTHERS = "nemochonk", ("flashnext", "qwen4")
PUBLIC, OWN, LOST_ACCURACY = 600, 60, 5.0
BETTER, WORSE, SAME = "better", "worse", "no difference shown"


def read(path: Path) -> list[dict]:
    return stats.read([path]) if path.exists() else []


def paired(base: dict, cand: dict) -> dict:
    """Two {question: true or false} with the same questions. "won": only the candidate has true."""
    if base.keys() != cand.keys():
        raise ValueError("the two sides do not have the same questions")
    lost, won = sum(base[q] and not cand[q] for q in base), sum(cand[q] and not base[q] for q in base)
    p = stats.mcnemar(lost, won)
    return {"questions": len(base), "base": sum(base.values()), "candidate": sum(cand.values()), "lost": lost, "won": won, "p": p,
            "word": stats.word(p=p, differing=lost + won)}


def solved(rows: list[dict], size: int) -> Optional[dict[str, bool]]:
    """{problem: right}, or None when the run is not complete."""
    found = {row["lcb_question_id"]: bool(row["correct"]) for row in rows if not row.get("error") or "timed out" in row["error"]}
    return found if len(found) == size else None


def side(result: dict) -> str:
    if result["p"] >= 0.05:
        return SAME
    return BETTER if result["won"] > result["lost"] else WORSE


def code(cand100: Optional[dict], base100: dict, cand25: Optional[dict], base25: Optional[dict]) -> Optional[dict]:
    """Tests 1b and 1c. Without the 25 of one side, the comparison uses the 100."""
    if cand100 is None:
        return None
    parts = {"lcb-hard-100": paired(base100, cand100)}
    if cand25 is not None and base25 is not None:
        parts["lcb-hard-extra-25"] = paired(base25, cand25)
        parts["lcb-hard-125"] = paired({**base100, **base25}, {**cand100, **cand25})
    used = "lcb-hard-125" if "lcb-hard-125" in parts else "lcb-hard-100"
    return {"parts": parts, "list": used, "verdict": side(parts[used])}


def humaneval(now: list[dict], before: list[dict], regraded: dict) -> Optional[dict]:
    """Test 1d: the same weights on oMLX 0.8.8, whose old grades have the corrections of the regrade."""
    if len(now) != 164:
        return None
    base = {row["dataset_idx"]: (row["correct"] or row["dataset_idx"] in regraded["to_pass"]) and row["dataset_idx"] not in regraded["to_fail"] for row in before}
    result = paired(base, {row["dataset_idx"]: bool(row["correct"]) for row in now})
    return {**result, "verdict": {WORSE: "the change of engine loses quality", BETTER: "the change of engine loses nothing", SAME: SAME}[side(result)]}


def shares(grades: dict[object, str]) -> dict:
    count = {name: list(grades.values()).count(name) for name in ("correct", "wrong", "partial", "not attempted")}
    total, not_right = len(grades), len(grades) - count["correct"]
    return {**count, "questions": total, "accuracy": 100 * count["correct"] / total,
            "wrong of not right": 100 * count["wrong"] / not_right if not_right else 0.0}


def hallucination(cand: dict, base: dict, size: int = PUBLIC) -> Optional[dict]:
    """Test 2. "won" and "lost" count the wrong answers, so a candidate that wins has fewer of them."""
    if len(cand) != size or len(base) != size:
        return None
    result = paired({q: g != "wrong" for q, g in base.items()}, {q: g != "wrong" for q, g in cand.items()})
    verdict, sides = side(result), {"candidate": shares(cand), "base": shares(base)}
    change = sides["candidate"]["accuracy"] - sides["base"]["accuracy"]
    note = ""
    if (verdict == BETTER and change < -LOST_ACCURACY) or (verdict == WORSE and change > LOST_ACCURACY):
        verdict, note = SAME, "the side with fewer wrong answers loses more than 5 points of accuracy"
    return {**result, "sides": sides, "accuracy change": change, "verdict": verdict, "note": note}


def tools(base: list[Path], cand: list[Path]) -> Optional[dict]:
    cand = [path for path in cand if path.exists()]
    if not cand:
        return None
    result = tool_eval_compare.compare([tool_eval_compare.read(path) for path in base], [tool_eval_compare.read(path) for path in cand])
    word = {tool_eval_compare.PASS: SAME, tool_eval_compare.FAIL: WORSE, tool_eval_compare.AGAIN: "round 2 is necessary"}
    return {**result, "verdict": word[result["verdict"]]}


def recommendation(tests: dict) -> dict[str, str]:
    """For each kind of work: is NemoChonk-Nano recommended? `tests` is {kind: {other: result or None}}."""
    out = {}
    for kind, results in tests.items():
        driver, qwen = results["flashnext"], results["qwen4"]
        if driver is None:
            out[kind] = "no result"
        elif driver["verdict"] == BETTER:
            out[kind] = "NemoChonk-Nano is recommended"
            if qwen and qwen["verdict"] == SAME:
                out[kind] += ", and no difference from Qwen4 is shown. Qwen4 is faster and smaller"
            elif qwen and qwen["verdict"] == WORSE:
                out[kind] = "NemoChonk-Nano is better than the driver, and Qwen4 is better than NemoChonk-Nano"
        elif driver["verdict"] in (SAME, WORSE):
            out[kind] = "the driver stays the recommendation"
        else:
            out[kind] = driver["verdict"]
    return out


def final_grades(rows: list[dict], picked: list[dict], mine: dict[str, str]) -> dict[tuple, str]:
    """{(arm, question): grade}. A grade by hand replaces the "partial" of the judge, or a grade that the judge did not give."""
    out = {(row["arm"], row["question_num"]): row["grade"] for row in rows}
    if len(mine) != len(picked) or [key for key, grade in out.items() if grade == "partial" and key not in {(r["arm"], r["question_num"]) for r in picked}]:
        return {}  # a "partial" waits for the check by hand, so there is no result
    return {**out, **{(row["arm"], row["question_num"]): mine[str(n)] for n, row in enumerate(picked, 1)}}


def all_grades() -> dict[tuple, str]:
    found = [json.loads(path.read_text()) if path.exists() else empty for path, empty in ((RESULTS / "hand.json", []), (RESULTS / "hand-mine.json", {}))]
    return final_grades(read(RESULTS / "omniscience-grades.jsonl"), *found)


def grades(kind: str) -> dict[str, dict]:
    """The numbers from 1 to 600 are the public questions, and the next 60 are our own."""
    out: dict[str, dict] = {arm: {} for arm in NAMES}
    for (arm, number), grade in all_grades().items():
        if (number <= PUBLIC) == (kind == "public"):
            out[arm][number] = grade
    return out


def decide() -> dict:
    baseline = json.loads((STANDARD / "lcb-hard-100-baseline.json").read_text())["solved"]
    ids = json.loads((BENCH.parent / "tools/local-llm-bench-m4-32gb/benchmarks/lcb-hard-100.json").read_text())["ids"]
    hundred = {arm: {q: q in baseline[f"{arm}-r1"] for q in ids} for arm in OTHERS}
    cand100 = solved(read(RESULTS / "nemochonk-lcb-100-r1.jsonl"), 100)
    extra = {arm: solved(read(RESULTS / f"{arm}-lcb-25-r1.jsonl"), 25) for arm in NAMES}
    regrade = json.loads((BENCH / "battery-regrade-2026-12/results/regrade.json").read_text())["runs"]
    regrade = next(r for r in regrade if (r["campaign"], r["arm"], r["suite"]) == ("nemochonk-omlx-2026-12", "nch", "humaneval"))
    public, own = grades("public"), grades("own")
    tests = {
        "tool calls": {arm: tools([STANDARD / f"{arm}-tool-eval-r{n}.jsonl" for n in (1, 2)], [RESULTS / f"nemochonk-tool-eval-r{n}.jsonl" for n in (1, 2)]) for arm in OTHERS},
        "hard code": {arm: code(cand100, hundred[arm], extra[CANDIDATE], extra[arm]) for arm in OTHERS},
        "rare facts": {arm: hallucination(public[CANDIDATE], public[arm]) for arm in OTHERS},
    }
    return {"tests": tests,
            "comparisons": sum(result is not None for results in tests.values() for result in results.values()),
            "engine": humaneval(read(RESULTS / "nemochonk-humaneval-r1.jsonl"), read(OMLX / "battery/t1/nch/humaneval.jsonl"), regrade),
            "own questions": {arm: shares(rows) for arm, rows in own.items() if len(rows) == OWN},
            "own questions, invented things": {arm: shares(rows) for arm, rows in invented().items() if len(rows) == OWN // 2},
            "recommendation": recommendation(tests)}


def invented() -> dict[str, dict]:
    ids = {row["question_num"] for row in read(RESULTS / "nemochonk-omniscience-r1.jsonl") if row["question_id"].startswith("own-i")}
    return {arm: {number: grade for number, grade in rows.items() if number in ids} for arm, rows in grades("own").items()}


def markdown(result: dict) -> str:
    lines = ["# Decision", "", "Written by `scripts/decide.py --write`. The rules are in [plan.md](../plan.md).", "",
             f"Comparisons with a verdict rule: {result['comparisons']}.", "",
             "| work | NemoChonk-Nano base against | right or not wrong, NemoChonk-Nano | the other | only NemoChonk-Nano | only the other | p | noise | verdict |",
             "|---|---|---:|---:|---:|---:|---:|---|---|"]
    for kind, results in result["tests"].items():
        for arm, found in results.items():
            if not found:
                lines.append(f"| {kind} | {NAMES[arm]} | | | | | | | no result |")
            elif kind == "tool calls":
                spread = "; ".join(f"{m:+.1f} points (95% {low:+.1f} to {high:+.1f})" for m, low, high in found["differences"])
                own, other = found["scores"]["tool calls"]["points"][::-1]
                lines.append(f"| {kind} | {NAMES[arm]} | {' and '.join(map(str, own))} | {' and '.join(map(str, other))} | | | | {spread} | {found['verdict']} |")
            else:
                for name, part in (found["parts"].items() if kind == "hard code" else [("600 questions", found)]):
                    last = found["verdict"] if name in (found.get("list"), "600 questions") else "beside the rule"
                    lines.append(f"| {kind}, {name} | {NAMES[arm]} | {part['candidate']} of {part['questions']} | {part['base']} | {part['won']} | {part['lost']} "
                                 f"| {part['p']:.4f} | {part['word']} | {last} |")
    engine = result["engine"]
    lines += ["", "**Change of engine, HumanEval:** " + (
        f"{engine['candidate']} of 164 on Splash 1.9.3 and {engine['base']} on oMLX 0.8.8, {engine['won']} only on Splash and {engine['lost']} only on oMLX, "
        f"p = {engine['p']:.4f}, {engine['word']}: {engine['verdict']}." if engine else "no result."), "", "**Recommendation:**", ""]
    lines += [f"- {kind}: {text}." for kind, text in result["recommendation"].items()]
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    result = decide()
    text = markdown(result)
    print(text)
    if argv == ["--write"]:
        (RESULTS / "decision.json").write_text(json.dumps(result, indent=1) + "\n")
        (RESULTS / "decision.md").write_text(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
