"""The elements of the live page that a note can point at: their names, and which ones the page shows now."""
from __future__ import annotations

import re
import sys
from pathlib import Path

LIVE = Path(__file__).resolve().parents[1] / "scripts/rig-live"
sys.path.append(str(LIVE))
import note_targets  # noqa: E402

NOW = 1_000_000.0


def snapshot(step=None, situation=None, mac=None, **campaign):
    return {"now": NOW, "situation": situation or {"key": "measure"}, "mac": mac, "campaign": {"live": True, "steps": [{"id": "b1", "phase": "a"}], "phases": [], **campaign},
            "step": step and {"started": NOW - 600, "ended": None, "questions": [], "records": [], "requests": [], "speed": [], "memory": [],
                              "engine": False, "live": None, "check": None, "plan": None, **step}}


def pausing(before="b1", following="b2", **fields):
    return {"key": "cooldown", "pause": {"since": NOW - 60, "until": NOW + 540, "before": before, "next": following, **fields}}


def answered(number, correct=True):
    return {"kind": "question", "question": number, "correct": correct, "failed": False}


def test_each_element_says_what_it_is_and_when_the_page_has_it():
    for name, (what, when) in note_targets.ELEMENTS.items():
        assert re.fullmatch(r"[a-z]+", name) and what and when


def test_the_page_finds_each_element_that_the_command_writes():
    """note_targets.py and guide.js run apart, so each one has the names."""
    block = re.search(r"const ELEMENTS = \{(.*?)\n  \};", (LIVE / "guide.js").read_text(encoding="utf-8"), re.S)[1]
    assert set(re.findall(r"^    ([a-z]+):", block, re.M)) == set(note_targets.ELEMENTS)


def test_a_pause_has_its_timer_and_no_part_of_a_test():
    found = note_targets.shown(snapshot({"records": [answered(1)], "speed": [[NOW, 1, 2]]}, pausing(), mac=[[NOW, 50, 0, 1, 20, 9, 30]]))
    assert {"pause", "timer", "last", "next", "temperature", "power", "track", "now"} <= found
    assert not found & {"mac", "gpu", "test", "score", "measured", "requests", "check"}
    assert not {"last", "next"} & note_targets.shown(snapshot({}, pausing(None, None)))


def test_a_quality_test_has_its_text_and_its_questions():
    live = {"question": 3, "chars": [40, 0]}
    found = note_targets.shown(snapshot({"records": [answered(1), answered(2, False)], "live": live, "engine": True, "check": {"question": 2}}, mac=[[NOW, 50, 0, 1, 20, 9, 30]]))
    assert {"test", "score", "text", "thinking", "requests", "check", "answers", "mac", "gpu"} <= found
    assert not found & {"answer", "timer", "pause", "plan", "measured"}
    writes = note_targets.shown(snapshot({"live": {**live, "chars": [40, 9]}}))
    assert "answer" in writes and "thinking" not in writes  # the answer takes its place


def test_a_page_with_no_test_has_only_the_parts_of_the_campaign():
    assert note_targets.shown(snapshot()) == {"goal", "about", "now", "track"}
    assert {"rivals", "tech"} <= note_targets.shown(snapshot(compares=[1, 2], technical={"computer": {}}))


def test_the_list_says_what_is_on_the_page_now():
    records = [answered(n, n not in (2, 5)) for n in range(1, 8)]
    step = {"id": "q1", "records": records, "questions": [{"question": n} for n in [*range(1, 11), 15]], "speed": [[NOW, 1, 2]], "memory": [[NOW, 3]]}
    campaign = {"phases": [{"id": "p1", "title": "Speed"}, {"id": "p2", "title": "Not used"}], "steps": [{"id": "q1", "phase": "p1"}]}
    now, later = note_targets.lists(snapshot(step, **campaign))
    now = dict(now)
    assert now["phase:p1"] == "Speed" and "phase:p2" not in now
    assert now["question:<number>"] == "1 to 10, 15. Wrong: 2, 5"
    assert now["chart:<reading|writing|memory>@<minute>"] == "minute 0 to 10"
    assert "part:timer" in dict(later) and "in a pause between two tests" in dict(later)["part:timer"]
    assert not set(now) & set(dict(later))


def test_a_test_with_scenarios_has_them_as_questions():
    case = {"kind": "case", "correct": True, "partial": False, "failed": False}
    records = [{**case, "question": 1}, {**case, "question": 2, "correct": False}, {**case, "question": 3, "correct": False, "partial": True}]
    step = {"records": records, "skills": [["Tools", [1, 2]], ["Safety", [3, 4]]], "scenario": {"question": 4}}
    now = dict(note_targets.lists(snapshot(step))[0])
    assert {"part:test", "part:score", "part:scenario"} <= set(now) and "part:measured" not in now
    assert now["question:<number>"] == "1 to 4. Wrong: 2"
    first = note_targets.shown(snapshot({**step, "records": []}))
    assert "test" in first and "scenario" not in first  # its name comes when it ends
    other = note_targets.shown(snapshot({"records": [{**case, "question": None}], "skills": []}))  # another test with tasks has only its table
    assert "measured" in other and not other & {"test", "score", "scenario"}


def test_the_list_in_a_pause_has_no_chart_and_no_question():
    now = dict(note_targets.lists(snapshot({"records": [answered(1)], "speed": [[NOW, 1, 2]]}, pausing()))[0])
    assert "part:timer" in now and not [name for name in now if name.startswith(("question", "chart"))]
