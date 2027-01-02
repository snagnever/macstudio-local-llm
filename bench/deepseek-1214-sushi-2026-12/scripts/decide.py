#!/usr/bin/env python3
"""Apply the rules that plan.md fixed before the first run ("Regras de decisão").

usage: decide.py <smoke|speed|tools|first5|final> [--write]     --write saves results/decision-<stage>.json

Each stage reads the results of its queue. speed names the arm of the later stages, and they read its name from the same files.
Exit 0 go on, 1 stop, 3 round 2 of the tool calls is necessary, 66 a result is missing. Python 3.9 and no dependency.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

CAMPAIGN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CAMPAIGN.parents[1] / "tools/bench"))
import stats  # noqa: E402
import tool_eval_compare  # noqa: E402

RESULTS, LOGS = CAMPAIGN / "results", CAMPAIGN / "logs"
STRESS, STANDARD = CAMPAIGN.parent / "nemochonk-stress-2026-12/results", CAMPAIGN.parent / "benchmark-standard-2026-12/results"
ARMS, STARTS = ("exact", "bias"), (1, 2)
SWAP_GB, WIRED_GB = 0.5, 118
COLD_S, DECODE, TURN_S, BIAS_GAIN = 600, 20, 30, 1.15  # at 128K
SESSIONS, SESSIONS_MIN, FIRST, FIRST_MAX_H, PROBLEMS = 20, 19, 5, 24, 25
GO, STOP, AGAIN, MISSING = 0, 1, 3, 66
REPEATS, LONGEST_BLOCK = 8, 1000


class Missing(Exception):
    """A result that the stage needs is not there."""


def read(path: Path) -> list[dict]:
    if not path.exists():
        raise Missing(path)
    return stats.read([path])


def run_of(name: str) -> dict:
    """The newest record of a run. An interrupted start has an earlier one."""
    rows = [row for row in read(RESULTS / "runs.jsonl") if row["name"] == name]
    if not rows:
        raise Missing(f"{name} in runs.jsonl")
    return rows[-1]


def memory(run: dict) -> list[str]:
    """What breaks the memory rule. A run with no measure breaks it too."""
    swap, wired, found = run.get("swap_delta_gb"), run.get("ram_peak_gb"), []
    if swap is None or swap > SWAP_GB:
        found.append(f"{run['name']}: swap grew {swap} GB, limit {SWAP_GB}")
    if wired is None or wired > WIRED_GB:
        found.append(f"{run['name']}: wired memory {wired} GB, limit {WIRED_GB}")
    return found


def smoke(rows: list[dict], run: dict) -> dict:
    found = memory(run)
    cold = [row for row in rows if row.get("scenario") == "cold"]
    if not cold or not all(row["correct"] for row in cold):
        found.append("the answer to the short prompt is wrong or missing")
    return {"failed": found, "exit": STOP if found else GO}


def speed_of(starts: list[list[dict]]) -> dict:
    """The mean of the starts for each measure. None when one start has no value."""
    turns = [stats.turn(rows) for rows in starts]
    return {field: None if any(t[field] is None for t in turns) else sum(t[field] for t in turns) / len(turns) for field in turns[0]}


def slow(at128: dict) -> list[str]:
    checks = (("cold_ttft_s", "first token", lambda v: v <= COLD_S, f"at most {COLD_S} s"),
              ("warm_decode_tps", "decode", lambda v: v >= DECODE, f"at least {DECODE} tok/s"),
              ("t_turno_s", "turn", lambda v: v <= TURN_S, f"at most {TURN_S} s"))
    return [f"{label} {at128[field]}, limit {limit}" for field, label, good, limit in checks if at128[field] is None or not good(at128[field])]


def speed(starts: dict[str, list[list[dict]]], runs: dict[str, list[dict]]) -> dict:
    """starts has the records at 128K of each arm. bias goes on only when it is 1.15 times as fast as exact."""
    arms = {arm: {"at 128K": speed_of(rows), "failed": slow(speed_of(rows)) + [p for run in runs[arm] for p in memory(run)]}
            for arm, rows in starts.items()}
    decode = [arms[arm]["at 128K"]["warm_decode_tps"] for arm in ARMS]
    gain = decode[1] / decode[0] if all(decode) else None
    arm = None
    if not arms["bias"]["failed"] and gain is not None and gain >= BIAS_GAIN:
        arm = "bias"
    elif not arms["exact"]["failed"]:
        arm = "exact"
    return {"arms": arms, "bias over exact, decode": gain, "arm": arm, "exit": STOP if arm is None else GO}


def tools(base: list[dict], rounds: list[dict], sessions: list[dict], runs: list[dict]) -> dict:
    verdicts = [row for row in sessions if row.get("record_type") == "verdict"]
    if len(verdicts) < SESSIONS:
        raise Missing(f"{SESSIONS} sessions; there are {len(verdicts)}")
    right = sum(bool(row["correct"]) for row in verdicts)
    found = [p for run in runs for p in memory(run)]
    if right < SESSIONS_MIN:
        found.append(f"{right} of {len(verdicts)} sessions, limit {SESSIONS_MIN}")
    result = tool_eval_compare.compare(base, rounds)
    if result["verdict"] == tool_eval_compare.FAIL:
        found.append("the tool calls are worse than those of the driver")
    again = not found and result["verdict"] == tool_eval_compare.AGAIN
    return {"sessions": right, "tool-eval-bench": result, "failed": found, "exit": STOP if found else AGAIN if again else GO}


def looped(text: str) -> bool:
    """The text ends with the same block, of at most 1000 characters, at least 8 times."""
    for size in range(1, min(LONGEST_BLOCK, len(text) // REPEATS) + 1):
        span = max(size * REPEATS, 200)  # a row of 8 dots is not a loop
        if len(text) >= span and text[-span:-size] == text[-span + size:]:
            return True
    return False


def texts(rows: list[dict]) -> dict[tuple, str]:
    """{(question, "think" or "answer"): text} of the live text. A question that was asked again has its last text."""
    out: dict[tuple, str] = {}
    for row in rows:
        if row["kind"] == "start":
            out = {key: text for key, text in out.items() if key[0] != row["question"]}
        elif row["kind"] in ("think", "answer"):
            key = (row["question"], row["kind"])
            out[key] = out.get(key, "") + row["value"]
    return out


def loops(written: dict[tuple, str]) -> list:
    return sorted({key[0] for key, text in written.items() if looped(text)})


def cuts(log: Path) -> list[str] | None:
    """The loops that Sushi cut by itself, from its log. Such a text does not end with the loop, so loops() does not see it.

    It is for a person to read: it changes no verdict. None when there is no log."""
    if not log.exists():
        return None
    return [line.strip() for line in log.read_text(errors="replace").splitlines() if "[loop-stop]" in line or "[loop-recover]" in line]


def first5(rows: list[dict], written: dict[tuple, str], run: dict) -> dict:
    if len(rows) < FIRST:
        raise Missing(f"{FIRST} answers; there are {len(rows)}")
    found, loop = memory(run), loops(written)
    unread = [row["question_num"] for row in rows if not any(key[0] == row["question_num"] for key in written)]
    if loop:
        found.append(f"a loop in the problems {loop}")
    if unread:
        found.append(f"no live text for the problems {unread}, so nobody checked them for a loop")
    hours = sum(row["elapsed_s"] for row in rows) / len(rows) * PROBLEMS / 3600
    if hours > FIRST_MAX_H:
        found.append(f"{hours:.1f} h expected for the {PROBLEMS}, limit {FIRST_MAX_H}")
    return {"right": sum(bool(row["correct"]) for row in rows), "hours expected": hours, "failed": found,
            "read by hand, no end": [row["question_num"] for row in rows if row["finish_reason"] == "length"], "exit": STOP if found else GO}


def final(rows: list[dict], others: dict[str, list[dict]], written: dict[tuple, str]) -> dict:
    if len(stats.by_question(rows)) < PROBLEMS:
        raise Missing(f"{PROBLEMS} answers; there are {len(rows)}")
    right = sum(bool(row["correct"]) for row in rows)
    step = ("propose lcb-hard-100" if right >= 22 else "the user decides" if right >= 20 else "close: no role in hard code")
    return {"right": right, "next step": step, "loops": loops(written),
            "against": {name: stats.compare_answers(base, rows) for name, base in others.items()}, "exit": GO}


def chosen() -> str:
    arm = stage_speed()["arm"]
    if arm is None:
        raise Missing("an arm that passes the speed rules")
    return arm


def stage_speed() -> dict:
    names = {arm: [f"{arm}-speed-131072-{n}" for n in STARTS] for arm in ARMS}
    short = {arm: [f"{arm}-speed-32768-{n}" for n in STARTS] for arm in ARMS}
    result = speed({arm: [read(RESULTS / f"{name}.jsonl") for name in names[arm]] for arm in ARMS},
                   {arm: [run_of(name) for name in names[arm] + short[arm]] for arm in ARMS})
    for arm in ARMS:
        result["arms"][arm]["at 32K"] = speed_of([read(RESULTS / f"{name}.jsonl") for name in short[arm]])
    return result


def stage_tools() -> dict:
    arm = chosen()
    rounds = [RESULTS / f"{arm}-tool-eval-{n}.jsonl" for n in (1, 2)]
    if not rounds[0].exists():
        raise Missing(rounds[0])
    rounds = [path for path in rounds if path.exists()]
    return tools([tool_eval_compare.read(STANDARD / f"flashnext-tool-eval-r{n}.jsonl") for n in (1, 2)],
                 [tool_eval_compare.read(path) for path in rounds], read(RESULTS / f"{arm}-tool-loop.jsonl"),
                 [run_of(path.stem) for path in rounds] + [run_of(f"{arm}-tool-loop")])


def stage_first5() -> dict:
    name = f"{chosen()}-lcb-first5"
    result = first5(read(RESULTS / f"{name}.jsonl"), texts(read(LOGS / f"{name}-text.jsonl")), run_of(name))
    return {**result, "read by hand, cut by Sushi": cuts(LOGS / f"{name}-server.log")}


def stage_final() -> dict:
    arm = chosen()
    parts = ("lcb-first5", "lcb-last20")  # each answer is in one file only, or its tokens count twice
    written = {key: text for test in parts for key, text in texts(read(LOGS / f"{arm}-{test}-text.jsonl")).items()}
    result = final([row for test in parts for row in read(RESULTS / f"{arm}-{test}.jsonl")],
                   {name: read(STRESS / f"{name}-lcb-25-r1.jsonl") for name in ("nemochonk", "flashnext", "qwen4")}, written)
    return {**result, "read by hand, cut by Sushi": {test: cuts(LOGS / f"{arm}-{test}-server.log") for test in parts}}


STAGES = {"smoke": lambda: smoke(read(RESULTS / "exact-smoke.jsonl"), run_of("exact-smoke")),
          "speed": stage_speed, "tools": stage_tools, "first5": stage_first5, "final": stage_final}


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in STAGES or argv[1:] not in ([], ["--write"]):
        print(__doc__, file=sys.stderr)
        return 64
    try:
        result = STAGES[argv[0]]()
    except Missing as missing:
        print(f"decide: missing: {missing}", file=sys.stderr)
        return MISSING
    text = json.dumps(result, indent=1, ensure_ascii=False)
    print(text)
    if argv[1:]:
        (RESULTS / f"decision-{argv[0]}.json").write_text(text + "\n")
    return result["exit"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
