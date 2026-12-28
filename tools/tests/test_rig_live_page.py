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
    hidden, cards = found["found"]
    assert not hidden and [card[:4] for card in cards] == [
        [TRACKER + "beta", "1", "BetaTracker", "Needs a decision, installation"],
        [TRACKER + "gamma", "2", "GammaTracker", "After Beta and Alpha"], [TRACKER + "delta", "", "DeltaTracker", "Ready to run"]]
    assert cards[0][4] == "The long title of beta\nApprove it"  # the next step is in the title


def test_the_screen_with_all_the_campaigns(page):
    found = page("the_screen_with_all_the_campaigns")
    assert found["url"] == "/api/events" and found["on"] and found["off"] and found["title"] == "Campaigns | Rig live" and not found["errors"]
    first, second = found["first"], found["second"]
    assert first["now"] == [["a", "row live", "#campaign=alpha", ["", "Short", "Splash 1.7.7 against 1.6.1", "Watch live"]],
                            ["a", "row", "#campaign=beta", ["", "Beta", "", "Between two queues"]]] and first["leave"] == "Back to live"
    assert first["next"] == ["The list of the next campaigns is not here yet."]
    assert second["next"][0] == ["1", "Beta", "Approve it", "TrackerNeeds a decision, installation"] and second["next"][3][3] == "TrackerNot ready"
    assert second["leave"] == "Back to the last campaign"
    assert second["now"][0][3] == ["No campaign runs."] and second["old"][0][3] == ["No finished campaign has a recording."]


def test_a_campaign_with_recordings_invites_the_person_to_watch(page):
    many, none, one = page("the_screen_with_all_the_campaigns")["first"]["old"]
    assert many[1:3] == ["row", "#campaign=gamma"] and many[3][3] == "Watch 2 recordings"
    assert none[1:3] == ["row blank", "#campaign=delta"] and none[3][3] == "No recording"
    assert one[1:3] == ["row", "#replay=one/x"] and one[3][3] == "Watch 1 recording"  # a click plays the only one


def test_the_queues_that_did_not_start(page):
    found = page("the_queues_that_did_not_start")
    assert not found["errors"]
    # Four cards ran. What did not start completes their row, and the last place of the row opens the rest.
    assert found["three"] == found["two"] == ["MMLU", "6 more steps"] and found["one"] == ["7 more steps"]
    assert found["full"] == ["MMLU", "Phase one", "4 more steps"]  # three cards ran: the row was full, so there is a new one
    assert found["fits"] == ["MMLU", "Phase one"]  # nothing to hide
    assert found["open"] == ["MMLU", "Phase one", "Phase two", "Phase three", "Phase four", "Show fewer steps"] and found["state"] == "true"
    assert found["words"] == ["MMLUIn the queue", "Phase one2 steps, planned", "Phase twoPlanned", "Phase threePlanned", "Phase four2 steps, planned"]
    assert found["title"].split("\n") == ["Phase one", "Phase two", "Phase three", "Phase four"] and found["again"] == 2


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


def test_each_request_in_the_engine_is_a_row(page):
    found = page("the_requests_in_the_engine")
    assert not found["errors"] and found["lanes"] == [
        ["part read", "Reading", "4,500 of 9,000 tokens", ""], ["part write", "Writing", "9,000 tokens read", "1,200 tokens written, 8,000 from the cache"],
        ["wait", "Waiting", "0 of 9,000 tokens", ""], ["right", "Finished", "9,000 tokens read", "55 tokens written"]]
    assert found["key"][0] == "Read, 256 tokens each" and found["cached"] and found["listed"] and found["scale"] is None
    # 36 empty squares for each request, the ones that it read, and the strip of the dots. One dot is 2 tokens.
    assert found["now"] == {"squares": 4 * 36 + 17 + 36 + 36 + 4, "open": 0, "full": 600 + 27} and found["key"][2] == "Answer, 2 tokens each"


def test_a_film_rolls_in_a_square_when_the_model_read_all_of_it(page):
    found = page("the_squares_roll")
    gray, blue = [[0, 1]], [[0, 1], [0, 1]]
    assert not found["errors"] and found["first"] == [blue] * 3 + [gray] * 7  # what the model read before the page came does not roll
    assert found["start"][:3] == [blue] * 3 and found["start"][6:] == [gray] * 4
    rolling = found["middle"][3:6]
    assert all(part not in (gray, blue) for part in rolling) and found["middle"][6:] == [gray] * 4
    assert all(0 <= top and top + height <= 1.01 for square in rolling for top, height in square)  # no frame leaves its square
    tops = found["tops"]
    assert sum(b > a for a, b in zip(tops, tops[1:])) >= 3  # a frame goes up, and the next one comes from below
    assert found["end"] == [blue] * 6 + [gray] * 4 and found["back"] == [blue] + [gray] * 9


def test_the_front_of_an_answer_is_a_comet(page):
    found = page("the_front_of_an_answer")
    first, middle, grown = found["first"], found["middle"], found["grown"]
    assert not found["errors"] and len(first) == 200 and first == sorted(first) and (first[0], first[-1]) == (1.7, 2.8)  # thin behind, and thick in front
    assert sum(size > 1.7 for size in first) == 63 and sum(size > 2.79 for size in first) >= 32  # 16 columns of 4 dots, and half of them have the full size
    assert len(middle) == 300 and max(found["start"][200:]) < .1 and all(0 < size < 2.8 for size in middle[-20:])  # each dot grows
    assert grown[-200:] == first  # the thick part follows the front
    assert 1.7 < found["stops"][-1] < 2.8 and found["end"] == [1.7] * 300  # it gets thin when the model stops


def test_the_front_of_an_answer_does_not_move_on_the_rig(page):
    found = page("the_front_on_the_rig")
    assert not found["errors"] and found["first"] == [1.7] * 200 and found["start"] == found["middle"] == found["end"] == [1.7] * 300


def test_the_digits_of_a_number_roll(page):
    found = page("the_numbers_roll")
    assert not found["errors"] and found["word"] == "Reading" and found["turn"] == ["turn", "Reading", "Writing"]
    assert found["first"] == ["95 tokens written", []]  # a new number does not roll
    text, digits = found["start"]
    assert text == "118 tokens written" and [d[0] for d in digits] == ["1", "1", "8"]  # the text always has the value
    assert digits[0][1] == "" and digits[2][1] in "56789"  # no zero before the number
    assert found["turns"] > 10  # the last digit goes through the values from 95 to 118, not only from 5 to 8
    assert found["end"] == ["118 tokens written", []]
    assert (found["waits"], found["last"]) == ("130 tokens written", "131 tokens written")  # a value waits for its turn, and the last one always shows
    assert found["less"] == ["20 tokens written", []]


def test_the_text_rolls_to_a_new_line(page):
    found = page("the_text_rolls")
    tops = found["tops"]
    assert not found["errors"] and tops == sorted(tops) and tops[0] == 0 and tops[-1] == 22
    steps = [b - a for a, b in zip(tops, tops[1:]) if b > a]
    assert len(steps) > 15 and steps[0] > steps[-1]  # fast at first, and slow at the end
    assert found["far"] == 834 and found["held"] == 5  # a long way is a jump, and a person who reads keeps the place


def test_nothing_moves_on_the_rig(page):
    found = page("no_movement_on_the_rig")
    assert not found["errors"] and set(found["tops"]) <= {0, 22} and found["plain"]
    assert found["text"] == ["part write", "Writing", "640 tokens read", "118 tokens written"] and found["heights"] == 2  # a square and the strip, and no part of a square


def test_a_dot_is_more_tokens_when_an_answer_is_long(page):
    found = page("long_answer")
    assert found["key"][2] == "Answer, 50 tokens each" and 460 <= found["full"] <= 640 * 4 and not found["errors"]


def test_a_step_that_ended_has_no_open_request(page):
    found = page("ended_step")
    assert found["lane"] == "Finished" and found["moved"] == 0 and not found["errors"]


def test_a_quality_test_shows_its_progress(page):
    found = page("a_test")
    assert found["score"] == "3 of 6 questions answered: 1 right, 1 wrong, 1 not graded." and not found["errors"]
    assert "3 of 6 questions answered, 1 right." in found["sub"] and found["bar"] == {"right": 17, "wrong": 17, "done": 17} and found["measured"] is True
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
    assert [name for _, name, _ in think["stages"]] == ["Read", "Thinking", "Answer"] and think["start"] == "Is 4 odd?"
    assert (write["state"], write["answer"], write["reply"]) == ("Writing the answer", "<p><strong>No</strong></p>", False)
    assert done["state"] == "Finished" and [kind for kind, *_ in done["stages"]] == ["done"] * 3
    assert (after["state"], after["thinking"], after["reply"], found["name"]) == ("Reading the question", "", True, "5. Problem 5")


def test_the_live_text_of_an_engine_with_no_progress(page):
    found = page("an_engine_with_no_progress_and_live_text")
    assert not found["errors"] and not found["engine"] and found["work"] and found["title"] == "Thinking about question 4"
    assert "no live progress" not in found["sub"] and found["stages"][1] == ["on", "Thinking", "20,000 characters"]  # it has no tokens


def test_pause_to_read_opens_all_the_text_and_stops_it(page):
    found = page("pause_to_read")
    assert not found["errors"] and found["moving"] <= 12000 and found["held"] == found["still_held"] == 20000
    assert found["words"] == ["Follow again", True, "The page opened later than this question: the first 10,000 characters of the thinking are not here.", False]
    assert (found["other"], found["name"], found["after"], found["button"], found["left"]) == ("4. Problem 4", "5. Problem 5", "five", "Pause to read", True)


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


def test_the_stages_have_the_tokens_of_the_engine(page):
    found = page("the_tokens_of_the_live_text")
    assert not found["errors"] and found["stages"] == [["done", "Read", "200 tokens"], ["done", "Thinking", "60 tokens"], ["on", "Answer", "40 tokens"]]
    assert not found["work"] and not found["engine"] and found["when"] and found["lanes"] == 1  # the stages are the title of the drawing
    assert found["now"] == {"squares": 4 * 2 + 2, "open": 30, "full": 20}  # 64 tokens for each square, the strip of the dots and the line of the median
    assert found["marks"] == ["part read", "part think", "part write"] and not found["key"]  # the stages are the legend too
    assert found["scale"] == ("Each square is 64 tokens, and a pale one came from the cache. Each dot is 2 tokens. "
                              "The line is the median of this test: 900 tokens.")  # the strip has room for the median answer
    assert found["colors"] == {"open": [[], ["--hot-think", "--think"]], "full": [[], ["--hot", "--write"]]}  # the front has the strong color of its stage
    assert found["held"] == {"squares": 0, "open": 0, "full": 0}  # the drawing stops with the text
    assert found["name"] == "4. Defect"


def test_a_line_marks_the_median_answer_of_the_test(page):
    found = page("the_median_of_a_test")
    assert not found["errors"] and found["seen"] == [None, ["Median of this test: 900 tokens", "225px"]]  # 4 rows of 5 tokens: column 45
    assert found["out"] == ["1,000 tokens written", "2,700 tokens written, 3 times the median"]
    assert found["talks"] == [None, "Each square is 64 tokens. Each dot is 5 tokens. The line is the median of this test: 900 tokens. This answer has 3 times the median."]
    assert found["few"].endswith("tokens.") and "median" not in found["few"]  # two answers are too few


def test_a_long_answer_before_does_not_make_the_dots_of_now_slow(page):
    found = page("the_scale_of_the_dots")
    assert not found["errors"] and found["usual"] == ["Answer, 2 tokens each", 500]
    assert found["start"][0] == "Answer, 10 tokens each" and 550 < found["middle"] < found["start"][1] <= 640 and found["end"] == 550  # the strip gets narrower slowly
    assert found["sizes"][:480] == [1.7] * 480 and found["sizes"][-1] == 2.8  # the front of the answer is thick


def test_the_dots_of_a_recording_keep_their_size(page):
    found = page("the_dots_of_a_recording")
    assert not found["errors"] and len(set(found["keys"])) == 1 and found["keys"][0] == "Answer, 50 tokens each"
    assert found["counts"] == sorted(found["counts"]) and found["counts"][-1] > found["counts"][0]  # the front never goes back


def test_whole_words_come_in_and_no_letter_comes_twice(page):
    found = page("whole_words_come_in")
    seen, words = found["seen"], found["words"]
    assert not found["errors"] and seen[-1] == words + "x mu" and len(seen) > 8
    assert all(b.startswith(a) for a, b in zip(seen, seen[1:]))  # the text only grows
    assert all(text == words or text.endswith(" ") for text in seen if text and len(text) <= len(words))


def test_a_step_with_no_test_has_the_median_of_its_requests(page):
    found = page("the_median_of_a_step")
    assert not found["errors"] and (found["mark"], found["out"]) == ("Median of this step: 300 tokens", "400 tokens written")


def test_the_reading_of_a_question_fills_the_squares(page):
    found = page("the_reading_of_a_question")
    assert not found["errors"] and found["stages"] == [["on", "Read", "100 of 400 tokens"], ["later", "Thinking", ""], ["later", "Answer", ""]]
    assert found["class"] == "read" and found["start"] == "Is 4 odd?"
    assert found["now"]["squares"] == 7 + 1 + 2  # with the strip and the median: the list of requests does not have this small prompt yet


def test_the_squares_are_full_when_the_text_says_that_the_model_thinks(page):
    found = page("the_text_is_before_the_engine")
    assert not found["errors"] and found["before"] == [10 + 2, "Each square is 64 tokens. Each dot is 2 tokens. The line is the median of this test: 900 tokens."]  # with the strip and the median
    stages, now, scale = found["thinks"]
    assert stages == [["done", "Read", "640 tokens"], ["on", "Thinking", ""], ["later", "Answer", ""]]
    assert now == found["listed"] == {"squares": 2 * 10 + 2, "open": 0, "full": 0}  # each square has its blue part. The page does not guess the dots
    assert scale.startswith("Each square is 64 tokens, and a pale one came from the cache.")


def test_the_live_text_opens_and_stops(page):
    found = page("expand_and_pause")
    assert not found["errors"] and found["out"] == [
        ["think", None, "", "Pause to read"], ["think open", "true", "Collapse", "Pause to read"], ["think held open", "true", "Collapse", "Follow again"],
        ["think held", "false", "Expand", "Follow again"], ["think", "false", "Expand", "Pause to read"]]
    more, less = "Show all of the question", "Show less of the question"
    assert found["long"] == [[False, more, False], [False, less, True], [False, more, False]]
    assert found["next"] == [False, more, False] and found["stays"] == "read open"  # the next question: the text stays open, and its question is short again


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
    assert found["states"] == ["false", "true", "false"]
    assert found["open"][5:] == [["rec", "a", REC("s1"), "Title of s1Recording, 10 min"],
                                 ["rec failed", "a", REC("s2"), "Title of s2Recording, failed after 10 min"]]
    assert len(found["cards"]) == found["again"] == 5


def test_a_phase_with_the_live_step(page):
    found = page("a_phase_with_the_live_step")
    assert not found["errors"] and found["running"] == [["live", "button", None, "Speed probeLive, step 5 of 6. 10 measurements"]]
    assert [card["sign"] for card in found["closed"]] == ["light"] and found["closed"][0]["rest"] == "1 failed"
    assert [card["sign"] for card in found["open"]] == ["light", "right", "right", "wrong", "right", "light", "wait"]  # its steps too
    assert found["waiting"] == [["next", "div", None, "Speed probe2 steps, in the queue"]]  # nothing to choose


def test_a_card_shows_the_right_and_the_wrong_answers_at_the_ends_of_its_bar(page):
    found = page("the_scores_of_the_cards")
    assert not found["errors"]
    old, many, gpqa, live, waits = found["running"]
    assert gpqa["ends"] == ["30", "20"] and gpqa["bar"] == {"right": 60, "wrong": 40}  # it ended: a question with no answer is a miss
    assert "30 right, 10 wrong, 10 with no answer, of 50 questions" in gpqa["title"]
    assert live["ends"] == ["1", "1"] and live["bar"] == {"right": 17, "wrong": 17, "done": 17}  # an answer with no grade is not a miss
    assert "1 with no grade" in live["title"]
    assert [card["bar"] for card in (old, many, waits)] == [None] * 3  # no questions, no bar
    assert gpqa["widths"] == live["widths"] == "--count:2;--miss:2"  # each side has one width, so the bars have the same length


def test_a_recording_shows_only_the_answers_until_its_time(page):
    _, _, gpqa, live, _ = page("the_scores_of_the_cards")["watching"]
    assert gpqa["ends"] == ["1", "1"] and gpqa["bar"] == {"right": 17, "wrong": 17}  # the rest of the bar stays empty
    assert live["ends"] == ["2", "0"] and live["bar"] == {"right": 50}


def test_the_sign_of_a_card_is_its_state_or_what_the_page_shows(page):
    found = page("the_scores_of_the_cards")
    signs = {when: [card["sign"] for card in found[when]] for when in ("running", "watching", "rest")}
    assert signs["running"] == ["right", "wrong", "right", "light", "wait"]
    assert signs["watching"] == ["right", "wrong", "eye", "light", "wait"]
    assert signs["rest"] == ["right", "wrong", "right", "eye", "wait"]
    assert "The page shows it" in found["rest"][3]["title"] and "The page shows it" not in found["running"][3]["title"]  # also for a screen reader


def test_the_play_and_the_time_come_with_the_pointer(page):
    found = page("the_steps_of_a_live_queue")
    assert [card["go"] for card in found["looks"]] == ["", "2 steps", "10 min", "", ""]
    assert found["looks"][1]["rest"] == "1 failed"  # a failure is always visible
    assert page("the_scores_of_the_cards")["running"][1]["rest"] == "1 failed"
    assert "4 measurements, 1 failed" in page("the_scores_of_the_cards")["running"][1]["title"]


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
