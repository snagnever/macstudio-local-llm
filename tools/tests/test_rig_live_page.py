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


TRACKER = "https://snagnever.github.io/macstudio-local-llm/campaigns.html#q=id%3A"


def test_the_next_campaigns(page):
    found = page("the_next_campaigns")
    assert found["none"] and found["recording"] and not found["errors"]
    assert found["found"] == [False, [
        [TRACKER + "beta", ["1. Beta", "Approve it", ["Waits for a decision", "Needs an installation"]]],
        [TRACKER + "gamma", ["2. Gamma", ["After Beta and Alpha"]]], [TRACKER + "delta", ["Delta", "Start it", ["Ready to run"]]]]]


def test_the_screen_with_all_the_campaigns(page):
    found = page("the_screen_with_all_the_campaigns")
    assert found["url"] == "/api/events" and found["on"] and found["off"] and found["title"] == "Campaigns | Rig live" and not found["errors"]
    first, second = found["first"], found["second"]
    assert first["now"] == [["a", "camp live", "#campaign=alpha", ["ShortSplash 1.7.7 against 1.6.1", "Live"]],
                            ["a", "camp", "#campaign=beta", ["Beta", "Between two queues"]]] and first["leave"] == "Back to live"
    assert first["next"] == ["The list of the next campaigns is not here yet."]
    assert [row[2:] for row in first["old"]] == [["#campaign=gamma", ["Gamma", "2 recordings"]], ["#campaign=delta", ["Delta", "No recording"]]]
    assert second["next"] == ["1. BetaApprove it", "2. Gamma", "DeltaStart it", "MoreWait"] and second["leave"] == "Back to the last campaign"
    assert second["now"][0][3] == ["No campaign runs."] and second["old"][0][3] == ["No finished campaign has a recording."]


def test_the_queues_that_did_not_start(page):
    found = page("the_queues_that_did_not_start")
    assert not found["errors"]
    assert [card[3] for card in found["three"]] == ["MMLUIn the queue", "Phase one2 steps, planned", "Phase twoPlanned", "Phase threePlanned"]
    assert [card[3] for card in found["four"]] == ["Phase one2 steps, planned", "Phase twoPlanned", "Later queues3 steps, planned"]
    assert found["bar"] == ["next plan"] * 3
    assert [card[3] for card in found["open"]] == ["Phase threePlanned", "Phase four2 steps, planned"]


def test_the_step_after_a_pause(page):
    found = page("the_step_after_a_pause")
    assert found["waits"][0].startswith("Next: MMLU. At least 5 min more.") and found["waits"][1:] == ["Short", True]
    assert found["between"] == "Between two queues"


def test_the_light_beside_live(page):
    found = page("the_pulse")
    assert found["first"]["pulse"] and found["back"]["pulse"]
    assert not found["old"]["pulse"] and found["ended"]["mode"] == "Nothing runs now" and not found["ended"]["pulse"]
    assert found["quiet"] and found["again"]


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
    assert "3 of 6 questions answered, 1 right." in found["sub"] and found["bar"] == [{"right": 17, "wrong": 17, "done": 17}] and found["measured"] is True
    assert found["list"] == [["4", "", "Problem 4", "leetcode, hard", "Answering now"], ["5", "", "Problem 5", "leetcode, hard", "Next"],
                             ["3", "", "Problem 3", "leetcode, hard", "Not graded, 900 tokens, 8 s"],
                             ["2", "Wrong", "Problem 2", "leetcode, hard", "Cut at the limit, 900 tokens, 8 s"],
                             ["1", "Right", "Problem 1", "leetcode, hard", "900 tokens, 8 s"]]
    assert found["more"] == "1 more question waits" and [[row[0], row[4]] for row in found["waiting"]] == [["6", "Waiting"]]
    assert [[row[0], row[1]] for row in found["after"]] == [["5", ""], ["6", ""], ["4", "Right"], ["3", ""], ["2", "Wrong"], ["1", "Right"]]
    assert found["same"]  # an open question stays open


def test_the_icon_of_each_state(page):
    icons = page("a_test")["icons"]
    assert [name for name, _ in icons] == [f"question {name}" for name in ("now", "wait", "right", "open", "wrong", "right")]
    led, wait, right, none, wrong, _ = [icon for _, icon in icons]
    assert '<i class="led">' in led and "<svg" not in led and 'title="Answering now"' in led
    assert all("<svg" in icon for icon in (wait, right, none, wrong)) and len({wait, right, none, wrong}) == 4
    assert 'title="Right"' in right and '<span class="unseen">Right</span>' in right and '<span class="unseen">Wrong</span>' in wrong


def test_an_open_question_shows_its_texts(page):
    found = page("an_open_question")
    assert found["urls"] == [f"/api/question?campaign=alpha&step=b1&question={n}" for n in (3, 4)] and not found["errors"]
    old, now = found["before"]
    button = '<div class="tools"><button>Raw text</button></div>'
    assert old == (f'{button}<p class="facts">Grade:</p><pre class="code">fail_test0:\nline 2</pre><h3>Question</h3><p>Is &lt;b>3&lt;/b> <strong>odd</strong>?</p>'
                   '<h3>Answer</h3><p>Yes:</p><pre class="code"><span class="key-word">return</span> <span class="number">3</span></pre>')
    assert now == (f'{button}<h3>Question</h3><p>Is 4 odd?</p>'
                   '<p class="facts">The model is writing the answer. Its text comes when it ends.</p>')
    assert found["after"] == (f'{button}<p class="facts">Expected: No. Found in the answer: Yes.</p><h3>Question</h3><p>Is 4 odd?</p>'
                              '<h3>Answer</h3><p>Yes</p>') and found["asked"] == 3


def test_the_raw_text_of_a_question(page):
    found = page("an_open_question")
    assert found["pressed"] is True and found["still_raw"] and found["formatted"]
    assert '<h3>Question</h3><pre class="raw">### Question:\nIs &lt;b>3&lt;/b> **odd**?\n\n### Answer: (use' in found["raw"]
    assert '<h3>Answer</h3><pre class="raw">Yes:\n```python\nreturn 3\n```</pre>' in found["raw"]


def test_the_options_show_the_answer_and_the_right_one(page):
    found = page("the_options")
    right, wrong, words, none, open_ = found["out"]
    row = '<li class="{}"><b>{}</b><div>{}</div><span>{}</span></li>'.format
    assert not found["errors"]
    assert row("", "A", "one", "") + row("right", "B", "two", "The model's answer, right") in right
    for text in (wrong, words):
        assert row("wrong", "A", "one", "The model's answer, wrong") + row("right", "B", "two", "The right answer") in text
    for text in (right, wrong):  # the options say it all
        assert "<h3>Answer" not in text and "Expected" not in text and "Grade" not in text and "just the letter" not in text
    assert "<h3>Answer</h3><p>I think that\nit is A</p>" in words
    assert "No option was found in the answer. Grade: truncated." in none and "<h3>Answer</h3><p>none</p>" in none
    assert row("right", "B", "two", "The right answer") in none
    assert row("", "A", "one", "") + row("", "B", "two", "") in open_


def test_only_the_wrong_answers(page):
    found = page("only_the_wrong")
    assert found["first"] == [["4", "5", "3", "2", "1"], ["All 6", True, "Wrong 1", False], False]
    assert found["wrong"] == [["2"], ["All 6", False, "Wrong 1", True], True, True]
    assert found["right"] == [["2"], ["All 6", False, "Wrong 1", True]]  # a right answer does not come in
    assert found["more"] == [["5", "2"], ["All 6", False, "Wrong 2", True]]
    assert found["back"][0] == ["6", "5", "4", "3", "2", "1"] and found["back"][2] is True and not found["errors"]


def test_no_wrong_answer(page):
    found = page("no_wrong_answer")
    assert found["list"] == [] and found["none"] is False


def test_a_formula_in_the_name_of_a_question(page):
    found = page("a_formula_in_a_name")
    assert found["name"] == '<span class="name">mass <span class="formula">$m$</span> and X<sup>0</sup></span>'
    assert found["same"] and found["scripts"] == 1  # a new look does not make it again


def test_a_test_without_the_list_of_questions(page):
    found = page("an_older_test")
    assert found["list"][0] == ["4", "", "", "", "Answering now"] and found["waiting"] == 1 and not found["errors"]


def test_an_ended_test_answers_nothing_now(page):
    found = page("an_ended_test")
    assert [row[0] for row in found["list"]] == ["3", "2", "1"]
    assert found["more"] == "3 questions have no answer"


def test_a_text_that_did_not_load_can_be_asked_again(page):
    found = page("a_text_that_failed")
    assert found["failed"].startswith("The text did not load.") and found["asked"] == 2 and not found["errors"]


# The live text

def test_the_live_text_reads_thinks_and_answers(page):
    found = page("the_live_text")
    assert not found["errors"] and len(found["urls"]) == 1 and found["urls"][0].endswith("&question=4")
    read, half, think, write, done, after = (found[k] for k in ("read", "half", "think", "write", "done", "next"))
    assert (read["state"], read["title"], read["question"], read["reply"]) == ("Reading the question", "Reading question 4", "<p>Is 4 odd?</p>", True)
    whole = "Let me see <b>it</b>."
    assert half["thinking"] != whole and whole.startswith(half["thinking"])  # the text enters slowly
    assert (think["state"], think["thinking"], think["title"]) == ("Thinking", whole, "Thinking about question 4")
    assert think["count"] == "21 characters of thinking"
    assert (write["state"], write["answer"], write["reply"]) == ("Writing the answer", "<p><strong>No</strong></p>", False)
    assert done["state"] == "Finished" and done["count"] == "21 characters of thinking, 6 of the answer"
    assert (after["state"], after["thinking"], after["reply"], found["name"]) == ("Reading the question", "", True, "Question 5")


def test_the_live_text_of_an_engine_with_no_progress(page):
    found = page("an_engine_with_no_progress_and_live_text")
    assert not found["errors"] and not found["engine"] and found["work"] and found["title"] == "Thinking about question 4"
    assert "no live progress" not in found["sub"]


def test_pause_to_read_opens_all_the_text_and_stops_it(page):
    found = page("pause_to_read")
    assert not found["errors"] and found["moving"] <= 12000 and found["held"] == found["still_held"] == 20000
    assert found["words"] == ["Follow again", True, "The page opened later than this question: the first 10,000 characters of the thinking are not here.", False]
    assert (found["other"], found["name"], found["after"], found["button"], found["left"]) == ("Question 4", "Question 5", "five", "Pause to read", True)


def test_a_new_connection_does_not_type_the_text_again(page):
    found = page("a_new_connection_does_not_type_again")
    assert not found["errors"] and found["thinking"].startswith("one two") and found["asked"] == 1


def test_a_new_connection_keeps_the_text_that_the_page_has(page):
    found = page("a_new_connection_keeps_the_text")
    assert not found["errors"] and found["length"] == 20005 and found["end"] == "word after" and found["left"]


def test_a_coding_question_has_its_format_from_the_first_look(page):
    found = page("a_coding_question")
    assert not found["errors"] and found["out"][0] == found["out"][1] and "### Question" not in found["out"][0] and "<h4>Example 1:</h4>" in found["out"][0]


def test_a_pause_before_the_question_loads_gets_the_question(page):
    assert page("a_pause_before_the_question_loads")["question"] == "<p>Is 4 odd?</p>"


def test_an_answer_that_did_not_come(page):
    found = page("an_answer_that_did_not_come")
    assert (found["state"], found["title"]) == ("The answer did not come", "Question 4 got no answer") and not found["errors"]


def test_the_live_text_shows_only_during_the_measurement(page):
    found = page("no_live_text_out_of_the_measurement")
    assert found["hidden"] and found["title"].startswith("Paused") and not found["errors"]


def test_the_dots_of_the_thinking_are_open(page):
    found = page("the_dots_of_the_thinking")
    assert not found["errors"] and (found["open"], found["full"]) == (60, 40)
    assert found["ring"] == "1 token of the thinking" and not found["legend"] and found["lane"] == "Writing the answer"


# The steps: the cards at the top, the band and the list of the recordings

REC = "#replay=alpha/{}".format


def test_the_card_of_each_step_says_what_it_opens(page):
    found = page("the_steps_of_a_live_queue")
    assert not found["errors"] and found["same"]  # a new look keeps the nodes, so a click and the focus stay
    assert [card[:3] for card in found["cards"]] == [["blank", "div", None], ["rec", "button", None], ["rec", "a", REC("g1")],
                                                     ["live", "div", None], ["next", "div", None]]
    words = [text for *_, text in found["cards"]]
    assert words[:3] == ["HumanEvalNo recording", "Speed probe2 recordings, 1 failed", "GPQARecording, 10 min"]
    assert words[3].startswith("LiveCodeBenchLive, ") and words[4] == "MMLUIn the queue"
    assert not any(tag in ("a", "button") for _, tag, _, _ in found["before"])  # no link before the page knows which steps have data
    assert "o recording" not in str(found["before"])
    assert found["band"]["mode"] == "Live" and found["band"]["what"] == "LiveCodeBench"
    assert found["band"]["back"] is None and found["band"]["engine"] == "In the engine now"


def test_a_phase_with_more_steps_is_one_card_that_opens(page):
    found = page("the_steps_of_a_live_queue")
    assert found["bar"] == ["rec", "rec failed"] and found["states"] == ["false", "true", "false"]
    assert found["open"][5:] == [["rec", "a", REC("s1"), "Title of s1Recording, 10 min"],
                                 ["rec failed", "a", REC("s2"), "Title of s2Recording, failed after 10 min"]]
    assert len(found["cards"]) == found["again"] == 5


def test_a_phase_with_the_live_step(page):
    found = page("a_phase_with_the_live_step")
    assert not found["errors"] and found["running"] == [["live", "button", None, "Speed probeLive, step 5 of 6"]]
    assert found["bar"] == ["blank", "rec", "blank", "blank", "live open", "next"]
    assert len(found["fills"]) == 2 and found["fills"][0] == found["fills"][1]  # in the card and in the open steps
    assert found["waiting"] == [["next", "div", None, "Speed probe2 steps, in the queue"]]  # nothing to choose


def test_the_bars_show_the_state_and_the_answers(page):
    found = page("the_bars_and_the_flags")
    assert not found["errors"]
    old, many, gpqa, live, waits = found["running"]
    assert old["bars"] == [{"done": 100}]  # it ended with no error, also when its data is gone
    assert many["bars"] == [{"wrong": 25, "done": 75}, {"wrong": 100}] and many["score"] == "4 measurements, 1 failed"
    assert gpqa["bars"] == [{"right": 60, "wrong": 20}] and gpqa["score"] == "30 right of 50"
    assert live["bars"] == [{"right": 17, "wrong": 17, "done": 17}] and live["score"] == "1 right of 6"
    assert waits["bars"] == [{}]
    _, _, gpqa, live, _ = found["watching"]
    assert gpqa["bars"] == [{"right": 17, "wrong": 17}]  # only the answers until the time of the recording
    assert live["bars"] == [{"right": 50}] and live["score"] == "2 right of 4"


def test_one_flag_says_what_is_live_and_one_what_the_page_shows(page):
    found = page("the_bars_and_the_flags")
    flags = {when: [card["flags"] for card in found[when]] for when in ("running", "watching", "rest")}
    assert flags["running"] == [[], [], [], [["live here", "LIVE"]], []]
    assert flags["watching"] == [[], [], [["here", "Watching"]], [["live", "LIVE"]], []]
    assert flags["rest"] == [[], [], [], [["here", "Open"]], []]


def test_the_list_has_the_live_step_and_the_newest_recording_first(page):
    found = page("the_steps_of_a_live_queue")["list"]
    assert found["hidden"] is False and found["all"] is True
    assert [row[0] for row in found["live"]] == ["div"] and "LiveCodeBench" in found["live"][0][2]
    assert [row[1] for row in found["rows"]] == [REC("g1"), REC("s2"), REC("s1")]
    assert "failed after 10 min" in found["rows"][1][2]


def test_a_recording_does_not_look_live(page):
    found = page("the_steps_during_a_recording")
    first, second = found["first"], found["second"]
    assert not found["errors"] and found["loading"]["mode"] == "Recording" and found["loading"]["back"] == ["Leave the recording", "#"]
    assert first["band"]["mode"].startswith("Recording of ") and first["band"]["what"] == "GPQA"
    assert first["band"]["back"] == ["Go to live", "#"] and first["band"]["engine"].startswith("In the engine at ")
    watch, live = first["cards"][2], first["cards"][3]
    assert watch[:3] == ["watch", "div", None] and "You are watching" in watch[3]
    assert live[:3] == ["live", "a", "#campaign=alpha"]  # the step that runs stays marked, and it is the way back
    assert first["list"]["live"][0][:2] == ["a", "#campaign=alpha"] and first["list"]["rows"][0][0] == "recording watch"


def test_a_recording_follows_the_state_of_the_campaign(page):
    found = page("the_steps_during_a_recording")
    assert found["urls"] == ["/api/state?campaign=alpha"] and found["more"] == 0
    assert found["second"]["cards"][3][:3] == ["rec", "a", REC("b1")]
    assert found["second"]["band"]["back"] == ["Back to the campaign", "#campaign=alpha"]


def test_nothing_runs(page):
    found = page("the_steps_when_nothing_runs")
    assert not found["errors"] and found["alone"] == {"mode": "Nothing runs now", "what": "", "back": None,
                                                      "engine": "In the engine at the end of LiveCodeBench"}
    assert [card[0] for card in found["cards"]] == ["blank", "rec", "rec", "rec", "next"]
    assert found["cards"][4][3] == "MMLUNot started" and found["list"]["live"] == []
    assert found["other"]["mode"] == "This campaign does not run now" and found["other"]["back"] == ["Go to live", "#"]


def test_a_long_list_of_recordings_is_short_at_first(page):
    found = page("a_queue_with_many_recordings")
    assert len(found["few"]["rows"]) == 6 and found["few"]["words"] == "Show all 12 recordings" and found["few"]["all"] is False
    assert len(found["every"]["rows"]) == 12 and found["every"]["words"] == "Show fewer" and not found["errors"]
