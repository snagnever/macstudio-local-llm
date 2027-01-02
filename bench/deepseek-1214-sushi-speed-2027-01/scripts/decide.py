#!/usr/bin/env python3
"""The rules of plan.md. Python 3.9 (the rig's) and no dependency.

usage: decide.py <smoke|settings|code|kernels|combination|ane-code|ane-smoke|ane-shared>    writes results/decision-<stage>.json and prints it
Exit 0 the stage has its result, 1 the smoke failed, 66 a result is missing or not valid. An arm with such a result is in "incomplete"
and does not pass; the other arms keep their result. Without the base there is no result at all.
"times" has the time of a turn and the total times, with no limit: they inform, and the limits above decide.
"""
from __future__ import annotations

import json
import math
import re
import statistics
import sys
from pathlib import Path

CAMPAIGN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CAMPAIGN.parents[1] / "tools/bench"))
sys.path.insert(0, str(CAMPAIGN / "scripts"))
import ane_code_test  # noqa: E402
import speed  # noqa: E402
import stats  # noqa: E402

RESULTS = CAMPAIGN / "results"
SWAP_GB, WIRED_GB = 0.5, 118
WRITE_MIN, TURN_MAX, APPEND_MAX, COLD_MAX = 1.03, 0.95, 0.5, 1.03
REPLIES, CONTEXT = 16, 32768
GO, STOP, MISSING = 0, 1, 66
# stage: (base, {test: (starts, arms against the base)})
STAGES = {"settings": ("base", {"write": (4, ("index", "rows", "mem100")), "turn": (2, ("mem100", "cp16", "cp8"))}),
          "code": ("built", {"write": (4, ("block", "draft8")), "turn": (3, ("ahead",))}),
          "kernels": ("base", {"turn": (2, ("index", "rows"))}),
          "combination": ("built", {"turn": (2, ("ahead16", "ahead8"))}),
          "ane-shared": ("ane-off", {"turn": (2, ("ane-shared",))})}
# Queues 4 and 5 ran after the others, so their base has starts of its own.
FIRST_BASE = {"kernels": 3, "combination": 4}
# The total of a session is the sum of these answers, each of stats.ANSWER_TOKENS tokens. The numbers are an assumption of plan.md.
SESSION = {"cold": 1, "tool_turn": 20, "append": 1}
SMOKE = ("base", "index", "rows", "mem100", "cp8")
ANE_SMOKE = ("ane-off", "ane-shared")
ANE_LINE = re.compile(r"\[dsv41-ane\] shared N=(\d+) blocks=(\d+) fallback=(\d+) wait=([\d.]+)ms")


class Missing(Exception):
    """A result that the stage needs is not there, or is not valid."""


def read(results: Path, name: str) -> list[dict]:
    path = results / f"{name}.jsonl"
    if not path.exists():
        raise Missing(path.name)
    return stats.read([path])


def memory(results: Path, name: str) -> list[str]:
    """What breaks the memory rule. A run with no measure breaks it too."""
    rows = [r for r in read(results, "runs") if r["name"] == name]
    if not rows:
        raise Missing(f"{name} in runs.jsonl")
    swap, wired = rows[-1].get("swap_delta_gb"), rows[-1].get("ram_peak_gb")
    return [f"{name}: {label} {value} GB, limit {limit}" for label, value, limit in (("swap grew", swap, SWAP_GB), ("wired memory", wired, WIRED_GB))
            if value is None or value > limit]


def neural(results: Path, name: str) -> tuple[dict, list[str]]:
    """What the Neural Engine did in one start, from the log of its server, and what is wrong with it. An arm that says that it uses the
    Neural Engine and leaves a block to the GPU did not test the hypothesis."""
    log = results.parent / "logs" / f"{name}-server.log"
    if not log.exists():
        raise Missing(log.name)
    rows = [tuple(map(float, found)) for found in ANE_LINE.findall(log.read_text(errors="replace"))]
    did = {"reads": len(rows), "blocks": int(sum(r[1] for r in rows)), "fallback": int(sum(r[2] for r in rows)), "wait, s": sum(r[3] for r in rows) / 1000}
    wrong = did["fallback"] > 0 or not did["blocks"] if name.startswith("ane-shared") else bool(rows)
    return did, [f"{name}: the Neural Engine did {did}"] if wrong else []


def gm(values) -> float:
    return math.exp(statistics.mean(map(math.log, values)))


def written(results: Path, name: str) -> dict[str, float]:
    """{type of text: tok/s} of one start."""
    rows = [r for r in read(results, name) if r["record_type"] == "decode"]
    bad = [f"{name} {r['task']}: {r['error'] or r['completion_tokens']}" for r in rows if r["error"] or r["completion_tokens"] < speed.MIN_TOKENS]
    if bad or len(rows) != REPLIES:
        raise Missing(f"{name}: {len(rows)} of {REPLIES} replies; not valid: {bad}")
    return speed.by_text([results / f"{name}.jsonl"], CONTEXT)


def write(base: list[dict], cand: list[dict]) -> dict:
    """ratio: writing speed over the 8 texts. Two intervals: between the texts, and between the starts."""
    sides = [{text: gm(start[text] for start in side) for text in side[0]} for side in (base, cand)]
    names = sorted(sides[0])
    texts = [math.exp(v) for v in stats.difference_paired(*[[math.log(side[t]) for t in names] for side in sides])]
    starts = stats.ratio_runs(*[[gm(start.values()) for start in side] for side in (base, cand)])
    return {"base": gm(sides[0].values()), "cand": gm(sides[1].values()), "ratio": texts[0], "95% between texts": texts[1:],
            "95% between starts": list(starts[1:]), "passes": texts[0] >= WRITE_MIN and texts[1] > 1 and starts[1] > 1}


def waits(results: Path, name: str) -> dict[str, float]:
    """{scenario: seconds to the first token} of one start, and "answer": seconds to write an answer at its median warm speed."""
    rows = {r.get("scenario"): r for r in read(results, name)}
    bad = [s for s in ("cold", "identical", "append", "tool_turn") if s not in rows or not stats.served(rows[s]) or not rows[s].get("correct")]
    if bad:
        raise Missing(f"{name}: no valid answer in {bad}")
    speed_warm = stats.turn(list(rows.values()))["warm_decode_tps"]
    if not speed_warm:
        raise Missing(f"{name}: no writing speed")
    return {**{s: r["ttft_ms"] / 1000 for s, r in rows.items() if s}, "answer": stats.ANSWER_TOKENS / speed_warm}


def totals(start: dict[str, float]) -> dict[str, float]:
    """Seconds from the request to the last token. "turn" is T_turno of stats.py."""
    whole = {s: start[s] + start["answer"] for s in SESSION}
    return {"turn": whole["tool_turn"], "first read": whole["cold"], "change near the end": whole["append"],
            "session": sum(whole[s] * n for s, n in SESSION.items())}


def times(base: list[dict], cand: list[dict]) -> dict:
    """"same writing" gives both sides the writing speed of the base, so only the wait differs: a short answer makes that speed noisy."""
    answer = statistics.mean(start["answer"] for start in base)
    views = {"": [[totals(s) for s in side] for side in (base, cand)],
             ", same writing": [[totals({**s, "answer": answer}) for s in side] for side in (base, cand)]}
    out = {}
    for view, sides in views.items():
        for name in sides[0][0]:
            values = [[start[name] for start in side] for side in sides]
            ratio = stats.ratio_runs(*values)
            out[name + view] = {"base": gm(values[0]), "cand": gm(values[1]), "ratio": ratio[0], "95% between starts": list(ratio[1:])}
    return out


def turn(base: list[dict], cand: list[dict], arm: str) -> dict:
    """cp16 and cp8 change the restore points, so their rule is the wait after a change near the end of the prompt. The rule of the two
    combinations is of 2027-01-02, when any faster time counts: the whole session is faster, and the first read keeps its limit. The rule of
    ane-shared is in plan-ane.md: a faster first read, and no slower agent turn."""
    out = {}
    for scenario in ("cold", "append", "tool_turn"):
        sides = [[start[scenario] for start in side] for side in (base, cand)]
        ratio = stats.ratio_runs(*sides)
        out[scenario] = {"base": sides[0], "cand": sides[1], "ratio": ratio[0], "95% between starts": list(ratio[1:])}
    out["times"] = times(base, cand)
    if arm in ("ahead16", "ahead8"):
        out["passes"] = out["times"]["session, same writing"]["95% between starts"][1] < 1 and out["cold"]["ratio"] <= COLD_MAX
    elif arm == "ane-shared":
        out["passes"] = out["cold"]["95% between starts"][1] < 1 and out["tool_turn"]["ratio"] <= COLD_MAX
    elif arm.startswith("cp"):
        out["passes"] = out["append"]["ratio"] <= APPEND_MAX and out["cold"]["ratio"] <= COLD_MAX
    else:
        out["passes"] = out["tool_turn"]["ratio"] <= TURN_MAX
    return out


def times_of_writing(wait: list[dict], result: dict) -> dict:
    """The times of an arm that was measured only in writing. Calculated: the waits of the base at 128K, and the two speeds at 32K."""
    means = {s: gm(start[s] for start in wait) for s in SESSION}
    sides = [totals({**means, "answer": stats.ANSWER_TOKENS / result[side]}) for side in ("base", "cand")]
    return {name: {"base": sides[0][name], "cand": sides[1][name], "ratio": sides[1][name] / sides[0][name]} for name in sides[0]}


def stage(name: str, results: Path = RESULTS) -> dict:
    base, tests = STAGES[name]
    found: dict = {"arms": {}, "memory": [], "incomplete": {}}
    for test, (starts, arms) in tests.items():
        get = written if test == "write" else waits
        sides, broken = {}, {}
        for arm in (base, *arms):
            try:
                first = FIRST_BASE.get(name, 1) if arm == base else 1
                names = [f"{arm}-{test}-{n}" for n in range(first, first + starts)]
                side, problems = [get(results, n) for n in names], [p for n in names for p in memory(results, n)]
                if name.startswith("ane-"):
                    for n in names:
                        did, wrong = neural(results, n)
                        found.setdefault("neural engine", {})[n] = did
                        problems += wrong
            except Missing as missing:
                if arm == base:
                    raise
                found["incomplete"].setdefault(arm, []).append(str(missing))
                continue
            sides[arm], broken[arm] = side, problems
        if test == "turn":
            base_waits = sides[base]
        for arm in sides.keys() - {base}:
            result = write(sides[base], sides[arm]) if test == "write" else turn(sides[base], sides[arm], arm)
            found["arms"].setdefault(arm, {})[test] = result
            if broken[arm]:
                result["passes"] = False
        found["memory"] += [p for problems in broken.values() for p in problems]
    # A start of the base with no result stopped this function before, so the waits of the base are here when the stage has a turn.
    for by_test in found["arms"].values():
        if "write" in by_test and "turn" not in by_test:
            by_test["write"]["times, calculated"] = times_of_writing(base_waits, by_test["write"])
    # A memory problem in one test takes the arm out of both.
    out = {p.split(":")[0].rsplit("-", 2)[0] for p in found["memory"]} | found["incomplete"].keys()
    order = [arm for _, arms in tests.values() for arm in arms]
    found["arms"] = {arm: found["arms"][arm] for arm in dict.fromkeys(order) if arm in found["arms"]}
    passed = [arm for arm, by_test in found["arms"].items() if arm not in out and any(r["passes"] for r in by_test.values())]
    if {"cp16", "cp8"} <= set(passed):  # one distance only: the one with the shorter wait
        wait = {arm: found["arms"][arm]["turn"]["append"]["ratio"] for arm in ("cp16", "cp8")}
        passed.remove(max(wait, key=wait.get))
    return {**found, "passed": passed}


def ane_code(results: Path = RESULTS) -> dict:
    """The last result of each test of ane_code_test.py."""
    last = {r["name"]: r for r in read(results, "ane-code")}
    return {"failed": [f"{name}: {'exit ' + str(last[name]['exit']) if name in last else 'no result'}" for name in ane_code_test.TESTS
                       if name not in last or not last[name]["passed"]]}


def smoke(results: Path = RESULTS, arms: tuple = SMOKE) -> dict:
    found = []
    for arm in arms:
        name = f"{arm}-smoke-1"
        rows = {r.get("scenario"): r for r in read(results, name)}
        found += memory(results, name) + [f"{name}: no valid answer in {s}" for s in ("cold", "append")
                                          if s not in rows or not stats.served(rows[s]) or not rows[s].get("correct")]
    if arms == ANE_SMOKE:
        checks = {arm: neural(results, f"{arm}-smoke-1") for arm in arms}
        return {"failed": found + [p for _, problems in checks.values() for p in problems], "neural engine": {arm: did for arm, (did, _) in checks.items()}}
    cached = {arm: next((r.get("cached_tokens") for r in read(results, f"{arm}-smoke-1") if r.get("scenario") == "append"), None) for arm in ("base", "cp8")}
    if not cached["cp8"] or cached["cp8"] < 16384:
        found.append(f"cp8: append took {cached['cp8']} tokens from the cache, so the writing test would read the whole prompt for each reply")
    return {"failed": found, "append, tokens from the cache": cached}


CHECKS = {"smoke": smoke, "ane-code": ane_code, "ane-smoke": lambda: smoke(arms=ANE_SMOKE)}


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in (*CHECKS, *STAGES):
        print(__doc__, file=sys.stderr)
        return 64
    try:
        result = CHECKS[argv[0]]() if argv[0] in CHECKS else stage(argv[0])
    except Missing as missing:
        print(f"decide: missing or not valid: {missing}", file=sys.stderr)
        return MISSING
    text = json.dumps(result, indent=2)
    (RESULTS / f"decision-{argv[0]}.json").write_text(text + "\n", encoding="utf-8")
    print(text)
    return STOP if result.get("failed") else MISSING if result.get("incomplete") else GO


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
