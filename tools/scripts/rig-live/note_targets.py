"""The elements of the live page that a note of the agent can point at with `rig note --at part:<name>`, and the ones that the page shows now.

The service and the command rig.py use this list. guide.js has the same names, with the node of each one: a test compares the two. To add an element,
add a line here and one in ELEMENTS of guide.js. A person can close a part or a sensor in the browser, so "now" is what the page shows at first."""
from __future__ import annotations

TEST, PAUSE = "in a test", "in a pause between two tests"
ALWAYS, QUESTIONS, LIVE = "always", "in a test with questions or scenarios, until the next pause", "when the test shows its text live"

# name: (what it is, when the page has it)
ELEMENTS = {
    "goal": ("the question of the campaign, at the top", ALWAYS),
    "about": ("the text below it, about the campaign", ALWAYS),
    "rivals": ("the button that compares the models or engines", "when the campaign compares two or more"),
    "now": ("the sentence about what the rig does now", ALWAYS),
    "pause": ("the title of the pause", PAUSE),
    "timer": ("the time that is left of the pause, or what the next test waits for", PAUSE),
    "last": ("the name of the test that ended before the pause", PAUSE),
    "next": ("the name of the test that comes after the pause", PAUSE),
    "temperature": ("the temperature of the chip now", "when the queue records the sensors"),
    "power": ("the power now: of the GPU in a test, of the whole Mac in a pause", "when the queue records the sensors"),
    "gpu": ("the use of the GPU now, in %", "in a test, when the queue records the sensors"),
    "mac": ("the title of the sensors", "in a test, when the queue records the sensors"),
    "plan": ("the part of the test that runs now", "in a test with some parts, on an engine that shows no progress"),
    "text": ("the name of the question that the model answers now", LIVE),
    "thinking": ("the thinking that the model writes now", "before the answer starts, when the test shows its text live"),
    "answer": ("the answer that the model writes now", LIVE),
    "requests": ("the drawing of the requests in the engine", "in a test, when the engine shows its progress"),
    "check": ("the check of the last answer", "after an answer, in a test with questions"),
    "answers": ("the map of the right and the wrong answers so far", "after two answers, in a test with questions"),
    "scenario": ("the name of the last scenario that ended", "in a test with scenarios, after the first one"),
    "steps": ("the title of the time of one writing step, or of how far a change moves the predictions", "in a test that measures one of the two"),
    "track": ("the title of the phases, with how many ended", ALWAYS),
    "test": ("the title of the questions or of the scenarios", QUESTIONS),
    "score": ("the line with how many answers are right and wrong", QUESTIONS),
    "measured": ("the title of the tables with the speeds", "in a test of speed"),
    "recordings": ("the title of the recordings", "after the first test ends"),
    "tech": ("the title of the technical details: the computer, the engines and the models", "when the campaign has them"),
}


def asked(step: dict) -> list[dict]:
    """The records of the questions and of the scenarios that have a number. The others are only in a table."""
    return [r for r in step["records"] if r.get("kind") in ("question", "case") and r.get("question") is not None]


def shown(snapshot: dict) -> set[str]:
    """The names that the page shows now. `snapshot` is the one that the service sends to a browser."""
    campaign, step, mac = snapshot.get("campaign"), snapshot.get("step"), snapshot.get("mac")
    situation = snapshot.get("situation") or {}
    pause = situation.get("pause")
    if not campaign:
        return set()
    steps = campaign["steps"]
    found = {"goal": True, "now": True, "track": steps, "about": True, "rivals": len(campaign.get("compares") or []) > 1,
             "tech": campaign.get("technical"), "recordings": any(s.get("ended") for s in steps),
             "temperature": mac, "power": mac, "gpu": mac and not pause, "mac": mac and not pause}
    if pause:
        found.update(pause=True, timer=True, last=pause.get("before"), next=pause.get("next"))
    elif step:
        records, live, check = step["records"], not step.get("ended") and step.get("live"), step.get("check")
        kinds, asks = {r.get("kind") for r in records}, bool(asked(step) or step["questions"] or step.get("skills"))
        thinking, answer = live["chars"] if live else (0, 0)
        found.update(text=live, thinking=thinking and not answer, answer=answer, requests=step.get("engine") or step["requests"], check=check,
                     answers=check and sum(r.get("kind") == "question" for r in records) > 1, test=asks, score=asks,
                     measured=not asks or len(asked(step)) < len(records), scenario=step.get("skills") and asked(step),
                     steps=kinds & {"profile", "predictions"},
                     plan=step.get("plan") and situation.get("key") == "no_engine")
    return {name for name, on in found.items() if on}


def ranges(numbers: list[int]) -> str:
    """1, 2, 3, 7 as "1 to 3, 7"."""
    groups: list[list[int]] = []
    for n in sorted(set(numbers)):
        if groups and n == groups[-1][-1] + 1:
            groups[-1].append(n)
        else:
            groups.append([n])
    return ", ".join(f"{g[0]} to {g[-1]}" if len(g) > 1 else str(g[0]) for g in groups)


def lists(snapshot: dict) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """(target, text) of what the page shows now, and of the other parts with the time when it has them."""
    on, step = shown(snapshot), snapshot.get("step")
    now = [(f"part:{name}", what) for name, (what, _) in ELEMENTS.items() if name in on]
    later = [(f"part:{name}", f"{what}. The page has it {when}") for name, (what, when) in ELEMENTS.items() if name not in on]
    if "test" in on:
        done = asked(step)
        wrong = ranges([r["question"] for r in done if r.get("correct") is False and not r.get("partial") and not r.get("failed")])
        numbers = ranges([q["question"] for q in step["questions"]] + [n for _, own in step.get("skills") or [] for n in own] + [r["question"] for r in done])
        now.append(("question:<number>", f"{numbers}{f'. Wrong: {wrong}' if wrong else ''}"))
    if step and not (snapshot.get("situation") or {}).get("pause") and (step["speed"] or step["memory"]):
        minutes = ((step.get("ended") or snapshot["now"]) - step["started"]) / 60
        now.append(("chart:<reading|writing|memory>@<minute>", f"minute 0 to {minutes:.0f}"))
    campaign = snapshot.get("campaign") or {"phases": [], "steps": []}
    used = {s.get("phase") for s in campaign["steps"]}
    now += [(f"phase:{p['id']}", p.get("title") or p["id"]) for p in campaign["phases"] if p["id"] in used]
    return now, later
