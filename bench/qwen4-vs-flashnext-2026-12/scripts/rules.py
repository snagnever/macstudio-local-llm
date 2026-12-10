#!/usr/bin/env python3
"""The decision rules of plan section 5, as functions over the JSON and JSONL files of results/.

usage: rules.py --results D --out D/rules.json [--key logs/pairs-key.json] [--chosen q8h] [--toolcall-suffix b]

Every rule returns {"verdict": True | False | None, "inputs": {...}}. None means data is missing: a rule is False as
soon as one of its parts is False, None when no part is False and one is missing, True otherwise. Nothing here
decides for the user: the campaign only recommends (plan section 5).

Input files under --results (D); arms are the codes of section 3 (k2k q8h q8x q6h sph lqh q4k):
  toolcall/<arm>-fp0-<S>.jsonl   toolcall-probe.sh with --suffix S (default b). "tool_turn" rows
        have correct, finish_reason, tool_name; one "verdict" row per session has correct (session passed).
  ptbr/<arm>.jsonl                  ptbr_probe.py rows; "content" is counted by script_mix.rate.
  battery/t1/<arm>/<suite>.jsonl    run-battery.sh --label <arm>, suites gpqa livecodebench humaneval. Rows have
        correct (true or "True"), finish_reason, completion_tokens, as in summarize_ab.py: a truncated row
        ("length") is never a pass.
  matrix/sessions/<pack>-<harness>-<task>-r<rep>.json   run_session.py records (task_done, wall_s, output_tokens);
        packs k2 q8 q6 sp lq q4. "smoke-*" files are ignored.
  matrix/usage-*.json               matrix_usage.py output; sessions.<stem>.usage.output_tokens replaces the record's
        output_tokens when present.
  specialist/<task>/<name>-r<N>/record.json             specialist.py records (wall_s); the folder prefix is the
        name used in the pairs key. specialist.py writes the pack (k2, q6); an arm name (k2k, q6h) also works,
        because the rules compare both through PACK_OF.
  specialist/claude-verdicts.json, specialist/verdicts-user.json   {pair_id: "A" | "B" | "tie" ("empate" counts as tie)}
  <--key>                           {pair_id: {"A": arm, "B": arm, "task": task}} (logs/pairs-key.json by default;
        read it only after the Claude verdicts are written).
  specialist/auto-outcomes.json     optional, {category: {"outcomes": ["chosen"|"base"|"tie", ...],
        "wall_chosen_s": x, "wall_base_s": y}} for categories without blind pairs (longctx, vision).
  swap-cost.json                    swap_cost.sh output; median.total_s is the cost of one swap.
  chosen.json                       {"arm": "q8h"}, the Qwen4 chosen by the quant rule (when --chosen is absent).

Readings of the plan that the text leaves open (each one is in the "inputs" of the rule that uses it):
  * "in each suite of stage C": gpqa, livecodebench and humaneval; "at most 1 question" is passed(a) - passed(b) <= 1.
  * "ties in the stage B probes" (quant): q6h is not worse than q8h in correct tool sessions of fp0 (fp1 is outside the provider recommendation), and its
    pt-BR leak rate is not higher.
  * "tokens in the median": the median of completion_tokens over the questions of all three suites pooled.
  * leanqwen: the matrix part compares medians over the sessions that are done; "the battery and the guards apply
    to it too" means lqh is within 1 question of the chosen arm per suite and passes both guards (gates=False
    leaves them out).
  * toolcall guard: "zero thinking-only turns" counts the chosen arm's fp0 turns.
  * category_win: with both judges present, both must pass; a tie counts as a win or tie.
  * specialist: time saved is median wall of the base minus the chosen arm's over the category's tasks, against
    swap-cost.json median.total_s; it covers the stage D categories (3d, animation, longctx, vision), not the matrix.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Optional

import script_mix

SUITES = ("gpqa", "livecodebench", "humaneval")
BASE = "k2k"
TOKEN_SAVING = 0.80          # >= 20% fewer tokens
SUITE_MARGIN = 1             # at most 1 question behind
LEAN_RATIO = 0.85
LEAN_TOLERANCE_SHARE = 0.05  # 5% of the sessions of one pack (56 -> 3)
LANG_MARGIN = 0.01
PACK_OF = {"k2k": "k2", "q8h": "q8", "q8x": "q8", "q6h": "q6", "sph": "sp", "lqh": "lq", "q4k": "q4"}
CATEGORY_OF_TASK = {"gear-city": "3d", "horse": "3d", "rubik": "3d", "rafflesia": "animation",
                    "gandalf-lion": "animation"}
TIES = ("tie", "empate")


# ---------------------------------------------------------------- small helpers
def _all(parts: list) -> Optional[bool]:
    if any(p is False for p in parts):
        return False
    if any(p is None for p in parts):
        return None
    return True


def _result(verdict: Optional[bool], **inputs) -> dict:
    return {"verdict": verdict, "inputs": inputs}


def _median(xs: list) -> Optional[float]:
    return statistics.median(xs) if xs else None


def _true(v) -> bool:
    return v is True or str(v) == "True"


def _get(d: dict, *path):
    for key in path:
        if not isinstance(d, dict) or key not in d:
            return None
        d = d[key]
    return d


def _read_jsonl(path: Path) -> list:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def _read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- loading
def load_toolcall(results: Path, suffix: str) -> dict:
    out: dict = {}
    for f in sorted(glob.glob(str(Path(results) / "toolcall" / f"*-fp0-{suffix}.jsonl"))):
        name = Path(f).name[: -len(f"-{suffix}.jsonl")]
        arm, profile = name.rsplit("-", 1)
        rows = _read_jsonl(Path(f))
        verdicts = [r for r in rows if r.get("record_type") == "verdict"]
        turns = [r for r in rows if r.get("record_type") == "tool_turn"]
        out.setdefault(arm, {})[profile] = {
            "sessions": len(verdicts), "correct": sum(_true(r.get("correct")) for r in verdicts),
            "reasoning_only": sum(1 for r in turns if not _true(r.get("correct"))
                                  and r.get("finish_reason") == "stop" and r.get("tool_name") is None)}
    return out


def load_ptbr(results: Path) -> dict:
    out = {}
    for f in sorted(glob.glob(str(Path(results) / "ptbr" / "*.jsonl"))):
        out[Path(f).stem] = [r["content"] for r in _read_jsonl(Path(f)) if isinstance(r.get("content"), str)]
    return out


def load_battery(results: Path) -> dict:
    out: dict = {}
    for arm_dir in sorted(glob.glob(str(Path(results) / "battery" / "t1" / "*"))):
        for suite in SUITES:
            f = Path(arm_dir) / f"{suite}.jsonl"
            if not f.is_file():
                continue
            rows = _read_jsonl(f)
            passed = [_true(r.get("correct")) and r.get("finish_reason") != "length" for r in rows]
            tokens = [int(float(r["completion_tokens"])) for r in rows if r.get("completion_tokens") not in (None, "")]
            out.setdefault(Path(arm_dir).name, {})[suite] = {"n": len(rows), "passed": sum(passed), "tokens": tokens}
    return out


def load_matrix(results: Path) -> tuple:
    records = []
    for f in sorted(glob.glob(str(Path(results) / "matrix" / "sessions" / "*.json"))):
        if not Path(f).name.startswith("smoke-"):
            rec = _read_json(Path(f))
            rec["_stem"] = Path(f).stem
            records.append(rec)
    usage = {}
    for f in sorted(glob.glob(str(Path(results) / "matrix" / "usage-*.json"))):
        for stem, item in (_read_json(Path(f)).get("sessions") or {}).items():
            usage[stem] = item.get("usage")
    return records, usage


def load_specialist(results: Path, key: Optional[Path]) -> dict:
    spec = Path(results) / "specialist"
    out: dict = {"claude": None, "user": None, "key": None, "walls": {}, "auto": None}
    if (spec / "claude-verdicts.json").is_file():
        out["claude"] = _read_json(spec / "claude-verdicts.json")
    for p in (spec / "verdicts-user.json", spec / "pairs" / "verdicts-user.json"):
        if p.is_file():
            out["user"] = _read_json(p)
            break
    if key and Path(key).is_file():
        out["key"] = _read_json(Path(key))
    if (spec / "auto-outcomes.json").is_file():
        out["auto"] = _read_json(spec / "auto-outcomes.json")
    for rec_path in sorted(glob.glob(str(spec / "*" / "*-r*" / "record.json"))):
        task = Path(rec_path).parents[1].name
        arm = Path(rec_path).parent.name.rsplit("-r", 1)[0]
        cat = category_of(task)
        wall = _read_json(Path(rec_path)).get("wall_s")
        if cat and wall is not None:
            out["walls"].setdefault(cat, {}).setdefault(arm, []).append(float(wall))
    return out


def category_of(task: str) -> Optional[str]:
    return "animation" if task.startswith("svgbench") else CATEGORY_OF_TASK.get(task)


def load(results: Path, key: Optional[Path] = None, suffix: str = "b") -> dict:
    results = Path(results)
    matrix, usage = load_matrix(results)
    d = {"toolcall": load_toolcall(results, suffix), "ptbr": load_ptbr(results), "battery": load_battery(results),
         "matrix": matrix, "usage": usage, "specialist": load_specialist(results, key), "swap": None}
    if (results / "swap-cost.json").is_file():
        d["swap"] = _read_json(results / "swap-cost.json")
    return d


# ---------------------------------------------------------------- shared parts
def _suites(d: dict, arm: str) -> Optional[dict]:
    b = _get(d, "battery", arm)
    return b if b and all(s in b for s in SUITES) else None


def _gap_ok(d: dict, behind: str, ahead: str) -> tuple:
    """(verdict, per-suite gaps): `behind` is at most SUITE_MARGIN questions below `ahead` in every suite."""
    b, a = _suites(d, behind), _suites(d, ahead)
    if b is None or a is None:
        return None, None
    gaps = {s: a[s]["passed"] - b[s]["passed"] for s in SUITES}
    return all(g <= SUITE_MARGIN for g in gaps.values()), gaps


def _pooled_median(d: dict, arm: str) -> Optional[float]:
    b = _suites(d, arm)
    if b is None:
        return None
    return _median([t for s in SUITES for t in b[s]["tokens"]])


def _saves_tokens(d: dict, cand: str, base: str) -> tuple:
    mc, mb = _pooled_median(d, cand), _pooled_median(d, base)
    if not mc or not mb:
        return None, None
    return mc <= TOKEN_SAVING * mb + 1e-9, round(mc / mb, 3)


def _leak_rate(d: dict, arm: str) -> Optional[float]:
    texts = _get(d, "ptbr", arm)
    return script_mix.rate(texts)["rate"] if texts else None


def _sessions_correct(d: dict, arm: str, profile: str) -> Optional[int]:
    return _get(d, "toolcall", arm, profile, "correct")


# ---------------------------------------------------------------- the rules
def quant(d: dict) -> dict:
    """q6h replaces q8h: within 1 question per suite (stage C) and not worse in the stage B probes."""
    suites_ok, gaps = _gap_ok(d, "q6h", "q8h")
    tc = {"fp0": (_sessions_correct(d, "q6h", "fp0"), _sessions_correct(d, "q8h", "fp0"))}
    tool_ok = None if any(None in v for v in tc.values()) else all(a >= b for a, b in tc.values())
    r6, r8 = _leak_rate(d, "q6h"), _leak_rate(d, "q8h")
    lang_ok = None if r6 is None or r8 is None else r6 <= r8
    return _result(_all([suites_ok, tool_ok, lang_ok]), q8h_minus_q6h_by_suite=gaps,
                   toolcall_correct_q6h_q8h=tc, leak_rate_q6h=r6, leak_rate_q8h=r8)


def effort(d: dict) -> dict:
    """high wins: q8h within 1 question of q8x per suite and at least 20% fewer output tokens (pooled median)."""
    suites_ok, gaps = _gap_ok(d, "q8h", "q8x")
    saves, ratio = _saves_tokens(d, "q8h", "q8x")
    return _result(_all([suites_ok, saves]), q8x_minus_q8h_by_suite=gaps, token_ratio_q8h_over_q8x=ratio)


def sparkle(d: dict) -> dict:
    """sph replaces the Qwen4 base: within 1 question of q8h per suite and at least 20% fewer tokens."""
    suites_ok, gaps = _gap_ok(d, "sph", "q8h")
    saves, ratio = _saves_tokens(d, "sph", "q8h")
    return _result(_all([suites_ok, saves]), q8h_minus_sph_by_suite=gaps, token_ratio_sph_over_q8h=ratio)


def toolcall_guard(d: dict, chosen: Optional[str]) -> dict:
    """chosen >= k2k - 1 correct sessions in fp0, and no thinking-only turn (fp0 files only)."""
    if not chosen:
        return _result(None)
    c0, b0 = _sessions_correct(d, chosen, "fp0"), _sessions_correct(d, BASE, "fp0")
    only = [_get(d, "toolcall", chosen, p, "reasoning_only") for p in ("fp0",)]
    part_a = None if c0 is None or b0 is None else c0 >= b0 - 1
    part_b = None if None in only else sum(only) == 0
    return _result(_all([part_a, part_b]), chosen=chosen, chosen_fp0=c0, base_fp0=b0, reasoning_only_fp0=only)


def language_guard(d: dict, chosen: Optional[str]) -> dict:
    """pt-BR answers with another script: rate(chosen) <= rate(k2k) + 0.01."""
    if not chosen:
        return _result(None)
    rc, rb = _leak_rate(d, chosen), _leak_rate(d, BASE)
    ok = None if rc is None or rb is None else rc <= rb + LANG_MARGIN + 1e-9
    return _result(ok, chosen=chosen, rate_chosen=rc, rate_base=rb)


def _matrix_stats(d: dict, pack: str) -> Optional[dict]:
    recs = [r for r in d.get("matrix") or [] if r.get("pack") == pack]
    if not recs:
        return None
    done = [r for r in recs if r.get("task_done")]

    def tokens(r):
        stem = r.get("_stem") or f"{r['pack']}-{r['harness']}-{r['task']}-r{r['rep']}"
        u = (d.get("usage") or {}).get(stem)
        return u["output_tokens"] if u and u.get("output_tokens") is not None else r.get("output_tokens")

    toks = [t for t in map(tokens, done) if t is not None]
    return {"sessions": len(recs), "done": len(done), "median_wall_s": _median([r["wall_s"] for r in done]),
            "median_tokens": _median(toks)}


def leanqwen(d: dict, chosen: str = "q8h", lq: str = "lqh", gates: bool = True) -> dict:
    """lqh replaces the chosen arm as the coding agent: done >= chosen - 3 (5% of 56), median wall_s and median
    generated tokens at most 0.85x. With gates, the battery (within 1 question per suite) and both guards count."""
    sc, sl = _matrix_stats(d, PACK_OF[chosen]), _matrix_stats(d, PACK_OF[lq])
    if sc is None or sl is None:
        return _result(None, chosen=chosen)
    tol = math.ceil(LEAN_TOLERANCE_SHARE * sc["sessions"] - 1e-9)
    done_ok = sl["done"] >= sc["done"] - tol

    def ratio(key):
        a, b = sl[key], sc[key]
        return None if not a or not b else round(a / b, 3)

    wall_r, tok_r = ratio("median_wall_s"), ratio("median_tokens")
    wall_ok = None if wall_r is None else wall_r <= LEAN_RATIO + 1e-9
    tok_ok = None if tok_r is None else tok_r <= LEAN_RATIO + 1e-9
    parts = [done_ok, wall_ok, tok_ok]
    extra = {}
    if gates:
        battery_ok, gaps = _gap_ok(d, lq, chosen)
        tg, lg = toolcall_guard(d, lq)["verdict"], language_guard(d, lq)["verdict"]
        parts += [battery_ok, tg, lg]
        extra = {"battery_gap_chosen_minus_lq": gaps, "toolcall_guard_lq": tg, "language_guard_lq": lg}
    return _result(_all(parts), chosen=chosen, done_chosen=sc["done"], done_lq=sl["done"], tolerance=tol,
                   wall_ratio=wall_r, tokens_ratio=tok_r, **extra)


def _same(name: str, arm: str) -> bool:
    """name (an arm or a pack, as the specialist folders and the pairs key hold) is the arm or the arm's pack."""
    return name == arm or name == PACK_OF.get(arm)


def _pair_outcomes(d: dict, category: str, chosen: str, base: str, judge: str) -> Optional[list]:
    sp = d.get("specialist") or {}
    verdicts, key = sp.get(judge), sp.get("key")
    if not verdicts or not key:
        return None
    out = []
    for pid, v in verdicts.items():
        pair = key.get(pid)
        if not pair or category_of(pair.get("task", "")) != category:
            continue
        if not ((_same(pair["A"], chosen) and _same(pair["B"], base)) or (_same(pair["A"], base) and _same(pair["B"], chosen))):
            continue
        v = str(v)
        if v.lower() in TIES:
            out.append("tie")
        elif v in ("A", "B"):
            out.append("chosen" if _same(pair[v], chosen) else "base")
    return out or None


def category_win(d: dict, category: str, chosen: Optional[str], base: str = BASE) -> dict:
    """The chosen arm wins or ties at least 50% of the blind pairs, and its median wall is at most the base's."""
    if not chosen:
        return _result(None, category=category)
    judges = {j: _pair_outcomes(d, category, chosen, base, j) for j in ("claude", "user")}
    auto = _get(d, "specialist", "auto", category)
    if auto and not any(judges.values()):
        judges = {"auto": auto.get("outcomes")}
    rates, parts = {}, []
    for j, outcomes in judges.items():
        if outcomes:
            rates[j] = round(sum(o != "base" for o in outcomes) / len(outcomes), 3)
            parts.append(rates[j] >= 0.5)
    walls = _get(d, "specialist", "walls", category) or {}
    wc = _median(walls.get(chosen) or walls.get(PACK_OF.get(chosen), []))
    wb = _median(walls.get(base) or walls.get(PACK_OF.get(base), []))
    if auto and (wc is None or wb is None):
        wc, wb = auto.get("wall_chosen_s"), auto.get("wall_base_s")
    parts.append(None if wc is None or wb is None else wc <= wb)
    if not rates:
        parts.append(None)
    return _result(_all(parts), category=category, win_or_tie_rate=rates, median_wall_chosen_s=wc,
                   median_wall_base_s=wb)


def specialist(d: dict, category: str, chosen: Optional[str], base: str = BASE) -> dict:
    """Both guards pass, the arm wins the category, and the time saved per task beats the cost of one swap."""
    if not chosen:
        return _result(None, category=category)
    tg, lg = toolcall_guard(d, chosen), language_guard(d, chosen)
    win = category_win(d, category, chosen, base)
    wc, wb = win["inputs"]["median_wall_chosen_s"], win["inputs"]["median_wall_base_s"]
    swap = _get(d, "swap", "median", "total_s")
    saved = None if wc is None or wb is None else round(wb - wc, 1)
    time_ok = None if saved is None or swap is None else saved > swap
    return _result(_all([tg["verdict"], lg["verdict"], win["verdict"], time_ok]), category=category,
                   toolcall_guard=tg["verdict"], language_guard=lg["verdict"], category_win=win["verdict"],
                   time_saved_s=saved, swap_cost_s=swap)


def run_all(d: dict, chosen: Optional[str]) -> dict:
    out = {"quant": quant(d), "effort": effort(d), "sparkle": sparkle(d), "toolcall_guard": toolcall_guard(d, chosen), "language_guard": language_guard(d, chosen),
           "leanqwen": leanqwen(d, chosen) if chosen else _result(None)}
    for cat in ("3d", "animation", "longctx", "vision"):
        out[f"category_win.{cat}"] = category_win(d, cat, chosen)
        out[f"specialist.{cat}"] = specialist(d, cat, chosen)
    return out


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--key", type=Path, default=None, help="pairs key, {pair_id: {A, B, task}}")
    ap.add_argument("--chosen", default=None, help="the Qwen4 chosen (default: results/chosen.json)")
    ap.add_argument("--toolcall-suffix", default="b")
    a = ap.parse_args(argv)
    chosen = a.chosen
    if not chosen and (a.results / "chosen.json").is_file():
        chosen = _read_json(a.results / "chosen.json").get("arm")
    out = run_all(load(a.results, a.key, a.toolcall_suffix), chosen)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    for name, r in out.items():
        print(f"{name}: {r['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
