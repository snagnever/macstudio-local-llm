"""The code of the live page, in node with a false screen, clock and network (rig_live_page.js)."""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "scripts/rig-live"), str(TOOLS / "bench"), str(Path(__file__).parent)]
import reader  # noqa: E402
from rig_live_campaign import Campaign  # noqa: E402

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@pytest.fixture
def page(tmp_path, monkeypatch):
    monkeypatch.setenv("BENCH_REGISTRY", str(tmp_path / "registry"))
    now = time.time()
    Campaign(tmp_path).step(started=now - 3000).real()
    data = tmp_path / "data.json"
    data.write_text(json.dumps({"live": {**reader.View().snapshot(), "local": False},
                                "replay": {**reader.replay("alpha", "b1"), "local": False}}))

    def run(scenario):
        done = subprocess.run(["node", str(Path(__file__).with_name("rig_live_page.js")), str(TOOLS / "scripts/rig-live/index.html"),
                               str(data), scenario], capture_output=True, text=True, timeout=30)
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)
    return run


def test_the_live_page(page):
    found = page("live")
    assert found["mode"] == "Live" and "min in" in found["sub"] and not found["errors"] and not found["lost"]


def test_a_replay_that_arrives_after_the_person_left_is_not_shown(page):
    found = page("leave_a_replay_that_loads")
    assert found["mode"] == "Live" and found["live"] and found["moved"] == 3 and found["drawn"] == 1 and not found["errors"]


def test_the_last_replay_stays(page):
    assert page("two_replays")["step"] == "b2"


def test_an_error_in_one_picture_does_not_end_the_drawing(page):
    found = page("an_error_in_one_picture")
    assert found["failed"] and "min in" in found["sub"]


def test_a_connection_that_dies_in_silence(page):
    found = page("silence")
    assert not found["alive"]["lost"] and found["alive"]["sources"] == 1
    assert found["silent"]["lost"] and found["silent"]["say"] == "Reconnecting" and found["silent"]["sources"] > 1
    assert not found["back"]["lost"] and found["back"]["say"] != "Reconnecting"


def test_a_second_campaign_shows_the_menu(page):
    found = page("another_campaign")
    assert found["alone"] and not found["hidden"] and found["options"] == ["Live: Beta", "Live: Splash 1.7.7 against 1.6.1"]


def test_the_menu_shows_when_the_chosen_campaign_is_gone(page):
    assert not page("the_campaign_is_gone")["hidden"]


def test_a_dead_queue_does_not_count_the_time_of_its_step(page):
    found = page("dead_queue")
    assert found["sub"].startswith("Since ") and " in" not in found["sub"].split("Since ")[0]


def test_a_replay_keeps_its_speed_with_slow_frames(page):
    assert page("slow_frames")["speed"] == 30


def test_a_dot_is_more_tokens_when_an_answer_is_long(page):
    found = page("long_answer")
    assert found["key"] == "10 tokens of the answer" and 2300 <= found["dots"] <= 5000 * 4 and not found["errors"]


def test_a_step_that_ended_has_no_open_request(page):
    found = page("ended_step")
    assert found["lane"] == "Finished" and found["moved"] == 0 and not found["errors"]


def test_a_quality_test_shows_its_progress(page):
    found = page("a_test")
    assert found["score"] == "3 of 6 questions answered: 1 right, 1 wrong, 1 not graded." and not found["errors"]
    assert "3 of 6 questions answered, 1 right." in found["sub"] and found["bar"] == "50%" and found["measured"] is True
    assert found["list"] == [["4", "Answering now", "Problem 4", "leetcode, hard", ""], ["5", "Next", "Problem 5", "leetcode, hard", ""],
                             ["3", "Not graded", "Problem 3", "leetcode, hard", "900 tokens, 8 s"],
                             ["2", "Wrong, cut at the limit", "Problem 2", "leetcode, hard", "900 tokens, 8 s"],
                             ["1", "Right", "Problem 1", "leetcode, hard", "900 tokens, 8 s"]]
    assert found["more"] == "1 more question waits" and [row[:2] for row in found["waiting"]] == [["6", "Waiting"]]
    assert [row[:2] for row in found["after"]] == [["5", "Answering now"], ["6", "Next"], ["4", "Right"], ["3", "Not graded"],
                                                   ["2", "Wrong, cut at the limit"], ["1", "Right"]]
    assert found["same"]  # an open question stays open


def test_an_open_question_shows_its_texts(page):
    found = page("an_open_question")
    assert found["urls"] == [f"/api/question?campaign=alpha&step=b1&question={n}" for n in (3, 4)] and not found["errors"]
    old, now = found["before"]
    assert old == ["Grade: pass.", "Question", "Is <b>3</b> odd?", "Answer", "Yes"]
    assert now == ["Question", "Is 4 odd?", "The model is writing the answer. Its text comes when it ends."]
    assert found["after"] == ["Expected: No. Found in the answer: Yes.", "Question", "Is 4 odd?", "Answer", "Yes"] and found["asked"] == 3


def test_a_test_without_the_list_of_questions(page):
    found = page("an_older_test")
    assert found["list"][0] == ["4", "Answering now", "", "", ""] and found["waiting"] == 1 and not found["errors"]


def test_an_ended_test_answers_nothing_now(page):
    found = page("an_ended_test")
    assert [row[1] for row in found["list"]] == ["Not graded", "Wrong, cut at the limit", "Right"]
    assert found["more"] == "3 questions have no answer"


def test_a_text_that_did_not_load_can_be_asked_again(page):
    found = page("a_text_that_failed")
    assert found["failed"].startswith("The text did not load.") and found["asked"] == 2 and not found["errors"]
