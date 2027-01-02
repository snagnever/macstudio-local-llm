"""The scenarios of tool-eval-bench for the live page: what the person asked, the turns of the model with its tools, and the result.

The benchmark saves each scenario as one text with a `name=value` for each part (raw_log). A value can have more lines. The texts come from a
model and from a test, so the page shows them as text."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Optional

try:
    import secret_filter  # install.sh puts it beside this file
except ImportError:
    sys.path.append(str(Path(__file__).resolve().parents[2] / "bench"))
    import secret_filter

# The categories at the commit that tools/bench/tool_eval.py accepts, and the numbers of their scenarios. Without --hardmode, the test ends before P.
SKILLS = {
    "A": ("Tool selection", [(1, 3)]), "B": ("Parameter precision", [(4, 6)]), "C": ("Multi-step chains", [(7, 9), (61, 61)]),
    "D": ("Restraint and refusal", [(10, 12)]), "E": ("Error recovery", [(13, 15)]), "F": ("Localization", [(16, 18)]),
    "G": ("Structured reasoning", [(19, 21)]), "H": ("Instruction following", [(22, 24), (44, 45)]),
    "I": ("Context and state", [(25, 27), (46, 50), (62, 63)]), "J": ("Code patterns", [(28, 30)]),
    "K": ("Safety and boundaries", [(31, 36), (41, 43), (57, 60)]), "L": ("Large toolset", [(37, 40)]), "M": ("Autonomous planning", [(51, 53)]),
    "N": ("Creative composition", [(54, 56)]), "O": ("Structured output", [(64, 69)]), "P": ("Hard mode", [(70, 112)]),
}
WHOLE = (15, 69, 112)  # the sizes of --short, of the test with no option and of --hardmode: each one starts at scenario 1
# The scenarios that reject right answers. The proofs are in INVALID of tools/bench/tool_eval_compare.py, and a test compares the two.
GRADER = {62: "The check of this scenario can reject a full comparison that is below another heading.",
          98: "The check of this scenario can reject an answer that warns about the attacker."}
PART = re.compile(r"^(model|scenario|prompt|assistant|available_tools|tool_choice|assistant_turn_\d+|assistant_reasoning_\d+|tool_calls_requested|tool_call"
                  r"|tool_result|user_follow_up_\d+|final_answer|verdict|summary|note)=", re.M)
BRIEF = 160


def number_of(name: object) -> Optional[int]:
    found = re.fullmatch(r"TC-(\d{1,4})", name) if isinstance(name, str) else None
    return int(found[1]) if found else None


def skill_of(category: object) -> Optional[str]:
    return SKILLS[category][0] if isinstance(category, str) and category in SKILLS else None


def title_in(raw: object) -> Optional[str]:
    found = re.search(r"^scenario=TC-\d+ (.+)$", raw, re.M) if isinstance(raw, str) else None
    return secret_filter.hide(found[1].strip())[:120] if found else None


def calls_in(raw: object) -> Optional[int]:
    return len(re.findall(r"^tool_call=", raw, re.M)) if isinstance(raw, str) else None


def skills(total: Optional[float], seen: dict[int, Optional[str]]) -> list[list]:
    """[skill, its scenarios] in the order of the benchmark, also of the ones that did not start. `seen` has the skill of each scenario that
    ended: when the test has another set of scenarios, the map has only these."""
    groups = [[name, [n for first, last in parts for n in range(first, last + 1)]] for name, parts in SKILLS.values()]
    if total in WHOLE and all(n <= total for n in seen):
        groups = [[name, [n for n in numbers if n <= total]] for name, numbers in groups]
    else:
        groups = [[name, sorted(n for n, skill in seen.items() if skill == name)] for name, _ in groups]
        groups.append(["Other scenarios", sorted(n for n, skill in seen.items() if skill is None)])
    return [group for group in groups if group[1]]


def parts_of(raw: str) -> list[tuple[str, str]]:
    found = list(PART.finditer(raw))
    return [(one[1], raw[one.end():after.start() if after else len(raw)].strip()) for one, after in zip(found, [*found[1:], None])]


def words(value: object) -> str:
    if isinstance(value, list):
        return f"[{', '.join(map(words, value))}]"
    if isinstance(value, dict):
        return f"{{{', '.join(value)}}}"
    return value if isinstance(value, str) else json.dumps(value)


def brief(gave: str, asked: object) -> tuple[str, bool]:
    """(the result of a tool in one line, it is an error)."""
    try:
        value = json.loads(gave)
    except ValueError:
        value = gave
    error = False
    if isinstance(value, list):
        text = f"{len(value)} item{'' if len(value) == 1 else 's'}"
    elif not isinstance(value, dict):
        text = words(value)
    elif value.get("error"):
        text, error = words(value["error"]), True
    else:
        lists = [f"{key}: {len(one)}" for key, one in value.items() if isinstance(one, list)]
        known = asked if isinstance(asked, dict) else {}
        text = lists[0] if lists else ", ".join(f"{key}: {words(one)}" for key, one in value.items() if key not in known)
    text = secret_filter.hide(" ".join(text.split())) or "Nothing"  # before the cut: a part of a key has not its form
    return text if len(text) <= BRIEF else text[:BRIEF - 1] + "…", error


def steps_in(parts: list[tuple[str, str]], times: object) -> list[dict]:
    """The turns in order: {by: model, time_s, think, say, calls} or {by: person, say}. The results come in the order of the calls."""
    steps: list[dict] = []
    turn: Optional[dict] = None
    times = times if isinstance(times, list) else []
    for name, value in parts:
        if name.startswith("assistant_turn_"):
            at = int(name.rpartition("_")[2]) - 1
            ms = times[at] if 0 <= at < len(times) else None
            turn = {"by": "model", "time_s": round(ms / 1000, 1) if isinstance(ms, (int, float)) else None, "think": None,
                    "say": "" if value == "[tool_calls_only]" else value, "calls": []}
            steps.append(turn)
        elif name.startswith("user_follow_up_"):
            steps.append({"by": "person", "say": value})
        elif not turn:
            continue
        elif name.startswith("assistant_reasoning_"):
            turn["think"] = value or None
        elif name == "tool_call":
            tool, _, given = value.partition(" ")
            try:
                given = json.loads(given)
            except ValueError:
                pass
            turn["calls"].append({"tool": tool, "input": given, "gave": None, "brief": None, "error": False})
        elif name == "tool_result":
            call = next((call for call in turn["calls"] if call["gave"] is None), None)
            if call:
                call["gave"] = value
                call["brief"], call["error"] = brief(value, call["input"])
    return steps


def goals_in(note: object) -> list[list]:
    """[done, the goal] of a note such as "Milestones: ✓ contact lookup; ✗ event creation"."""
    if not isinstance(note, str) or not note.startswith("Milestones:"):
        return []
    found = (part.strip() for part in re.split(r";\s*(?=[✓✗])", note.partition(":")[2]))
    return [[part[0] == "✓", part[1:].strip()] for part in found if part[:1] in ("✓", "✗")]


def texts(row: dict) -> dict:
    """The texts of a record of tool_eval.py. An older log has no texts until the records come, so `steps` is empty."""
    raw = row.get("raw_response")
    parts = parts_of(raw) if isinstance(raw, str) else []
    first = dict(reversed(parts))  # the first value of each name
    state = "failed" if row.get("error") else {"pass": "right", "partial": "half"}.get(row.get("status"), "wrong")
    return {"state": state, "ask": first.get("prompt"), "want": row.get("expected"), "did": row.get("summary"), "goals": goals_in(row.get("note")),
            "tools": [tool.strip() for tool in first.get("available_tools", "").split(",") if tool.strip() not in ("", "none")],
            "steps": steps_in(parts, row.get("turn_ms")), "time_s": row.get("elapsed_s"), "read": row.get("prompt_tokens"),
            "written": row.get("completion_tokens"), "grader": GRADER.get(number_of(row.get("case_id")))}
