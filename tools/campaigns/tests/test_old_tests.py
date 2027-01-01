"""A campaign that waits, or an idea, must not keep a test that another one replaced."""
import re
from pathlib import Path

import pytest
import yaml

import campaign
from load import load_all
from old_tests import mentions, replaced_tests

REPO = Path(__file__).resolve().parents[3]
ATLAS = {"tests": [
    {"id": "new-test", "state": "standard"},
    {"id": "old-test", "state": "regression", "replaced": {"by": "new-test", "since": "2026-12-29", "words": r"\b19 (of|de) 20\b"}},
]}
WAITS = {"status": "proposed", "waiting_for": ["user"], "next_step": "N", "links": {"plans": ["plan.md"]}}


def make(root: Path, plan: str = "# T\n\nAt least 19 of 20.\n", **extra) -> Path:
    atlas = root / "tools" / "reports" / "atlas" / "rig.yaml"
    atlas.parent.mkdir(parents=True, exist_ok=True)
    atlas.write_text(yaml.safe_dump(ATLAS))
    folder = root / "bench" / "a"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "plan.md").write_text(plan)
    (folder / "campaign.yaml").write_text(yaml.safe_dump(
        {"id": "a", "title": "T", "track": "runtime", "topics": ["speed"], "created": "2026-12-01", **WAITS, **extra}))
    return folder


def idea(root: Path, **extra) -> None:
    (root / "bench" / "backlog.yaml").write_text(yaml.safe_dump({"ideas": [
        {"id": "i", "title": "T", "track": "runtime", "topics": ["speed"], "created": "2026-12-01", "question": "Q?", **extra}]}))


def found(root: Path) -> list[str]:
    return [str(i) for i in load_all(root)[2]]


def test_a_plan_with_a_replaced_test_warns_with_its_line_and_the_new_test(tmp_path):
    make(tmp_path)
    [warning] = found(tmp_path)
    assert warning.startswith("warning: bench/a/plan.md:3: ")
    assert all(word in warning for word in ("old-test", "new-test", "2026-12-29", "docs/rig-tests.md", "old_tests"))


def test_a_plan_with_the_present_test_has_no_warning(tmp_path):
    make(tmp_path, plan="# T\n\nnew-test, 119 of 200 points.\n")
    assert found(tmp_path) == []


def test_one_warning_for_each_old_test_of_a_campaign(tmp_path):
    folder = make(tmp_path, plan="19 of 20\n19 de 20\n", question="Does it pass 19 of 20?")
    (folder / "scripts").mkdir()
    (folder / "scripts" / "decide.py").write_text("# 19 of 20\n")
    assert len(found(tmp_path)) == 1


def test_the_scripts_and_the_manifest_count_too(tmp_path):
    folder = make(tmp_path, plan="# T\n", next_step="Run 19 of 20")
    assert "bench/a/campaign.yaml: next_step: " in found(tmp_path)[0]
    make(tmp_path, plan="# T\n")
    (folder / "scripts").mkdir()
    (folder / "scripts" / "queue.txt").write_text("# a\n# 19 of 20\n")
    assert "bench/a/scripts/queue.txt:2: " in found(tmp_path)[0]


@pytest.mark.parametrize("status", ["running", "done"])
def test_a_campaign_that_started_keeps_its_rule(tmp_path, status):
    extra = {"started": "2026-12-02", "waiting_for": [], "verdict": "V", "finished": "2026-12-03" if status == "done" else None}
    make(tmp_path, status=status, **extra)
    assert not [i for i in found(tmp_path) if "old-test" in i]


def test_a_written_reason_removes_the_warning(tmp_path):
    make(tmp_path, old_tests={"old-test": "The engine is new, and the test can show a rare failure"})
    assert found(tmp_path) == []


@pytest.mark.parametrize("value, says", [
    ({"old-test": ""}, "needs a reason"), ({"old-test": None}, "needs a reason"), (["old-test"], "must be a mapping"),
    ({"no-such": "R"}, "'no-such' is not a replaced test")])
def test_an_exception_without_a_reason_or_a_known_test_is_an_error(tmp_path, value, says):
    make(tmp_path, old_tests=value)
    assert any(i.startswith("error: bench/a/campaign.yaml: old_tests: ") and says in i for i in found(tmp_path))


def test_an_idea_warns_and_takes_a_reason_too(tmp_path):
    make(tmp_path, plan="# T\n")
    idea(tmp_path, notes="The rule is 19 of 20")
    [warning] = found(tmp_path)
    assert warning.startswith("warning: bench/backlog.yaml: i: notes: ") and "old-test" in warning
    idea(tmp_path, notes="The rule is 19 of 20", old_tests={"old-test": "R"})
    assert found(tmp_path) == []


def test_a_repository_with_no_atlas_has_no_replaced_test(tmp_path):
    assert replaced_tests(tmp_path) == {}


def test_ready_lists_the_old_test(tmp_path, capsys):
    make(tmp_path)
    (tmp_path / "reports").mkdir()
    assert campaign.main(["--repo-root", str(tmp_path), "ready", "a"]) == 1
    assert "plan.md:3: uses old-test" in capsys.readouterr().out


# --- the data of this repository ---

@pytest.mark.parametrize("test, text", [
    ("tool-sessions", "| **Tool calls** | ≥ 19 de 20 sessões certas |"), ("tool-sessions", "20 sessions of 4 tool turns"),
    ("tool-sessions", 'python3 "$TOOLS/probe/tool_loop.py"'), ("battery-264", "at most 10 fewer right answers of 264 than the base"),
    ("battery-264", "a bateria de 264 questões"), ("battery-264", "254 de 264"), ("lcb-50", "LiveCodeBench 50"), ("lcb-50", "LCB 50")])
def test_the_atlas_finds_the_words_of_the_old_plans(test, text):
    assert test in mentions(text, replaced_tests(REPO))


@pytest.mark.parametrize("text", [
    "tool-eval-bench, 112 scenarios", "lcb-hard-100 and lcb-hard-extra-25", "19 of 200", "20 of 20 images", "264 tok/s", "2640 questions"])
def test_the_atlas_does_not_find_other_text(text):
    assert mentions(text, replaced_tests(REPO)) == {}


def test_every_replaced_test_has_a_test_in_use_in_its_place():
    tests = yaml.safe_load((REPO / "tools/reports/atlas/rig.yaml").read_text(encoding="utf-8"))["tests"]
    state = {t["id"]: t["state"] for t in tests}
    old = replaced_tests(REPO)
    assert {"tool-sessions", "battery-264"} <= set(old)
    assert {state[t["by"]] for t in old.values()} == {"standard"}
    assert all(re.fullmatch(r"\d{4}-\d\d(-\d\d)?", t["since"]) for t in old.values())
