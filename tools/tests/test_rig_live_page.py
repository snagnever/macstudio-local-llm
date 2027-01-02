"""The code of the live page, in node with a false screen, clock and network (rig_live_page.js)."""
import json
import os
import re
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


def noon():
    """A time zone where it is between 12:00 and 13:00, so a note of 20 minutes ago is always of today. The sign of Etc/GMT is the opposite one."""
    east = 12 - time.gmtime().tm_hour
    return f"Etc/GMT{-east:+d}"


pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@pytest.fixture
def page(tmp_path, monkeypatch):
    monkeypatch.setenv("BENCH_REGISTRY", str(tmp_path / "registry"))
    now = time.time()
    Campaign(tmp_path).step(started=now - 3000).real()
    data = tmp_path / "data.json"
    data.write_text(json.dumps({"live": {**reader.View().snapshot(), "local": False},
                                "replay": {**reader.replay("alpha", "b1"), "local": False}}))

    def run(scenario, zone=None):
        done = subprocess.run(["node", str(Path(__file__).with_name("rig_live_page.js")), str(TOOLS / "scripts/rig-live/index.html"),
                               str(data), scenario], capture_output=True, text=True, timeout=30, env={**os.environ, **({"TZ": zone} if zone else {})})
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)
    return run


def test_the_live_page(page):
    found = page("live")
    assert found["mode"] == "Live" and "min in" in found["sub"] and not found["errors"] and not found["lost"]


def test_a_replay_that_arrives_after_the_person_left_is_not_shown(page):
    found = page("leave_a_replay_that_loads")
    assert found["mode"] == "Live" and found["live"] and found["moved"] == 3 and found["drawn"] == 1 and not found["errors"]


def test_a_recording_says_that_it_opens(page):
    found = page("a_recording_that_opens")
    before, click, wait, plays, other = (found[k] for k in ("before", "click", "wait", "plays", "other"))
    assert not found["errors"] and not before["opening"] and before["off"] == [False, False]
    assert click["off"] == [True, True] and not click["playing"] and click["say"] == before["say"]  # a quick answer shows no other words
    assert wait["say"] == "Opening the recording" and wait["title"].startswith(wait["say"]) and wait["opening"] and wait["busy"] == "true"
    assert wait["ask"] == before["ask"] and not wait["fresh"]  # the campaign stays on the page
    assert "min of recording" in wait["sub"] and wait["mode"].startswith("Recording of ")
    assert (click["mode"], click["back"]) == (wait["mode"], wait["back"]) == (plays["mode"], plays["back"])  # the band changes one time, at the click
    assert plays["off"] == [False, False] and plays["playing"] and not plays["opening"] and plays["busy"] == "false" and plays["say"] != wait["say"]
    assert other["opening"] and other["fresh"] and other["ask"] == "" and other["sub"] == ""  # another campaign: nothing of this one stays


def test_a_recording_that_opens_at_once_shows_no_other_words(page):
    found = page("a_recording_that_opens_at_once")
    assert "Opening the recording" not in found["says"] and found["first"] == found["says"][-1]  # and it does not wait for the next frame


def test_a_recording_that_does_not_open_can_be_tried_again(page):
    found = page("a_recording_that_does_not_open")
    assert not found["errors"] and found["busy"] == ["The recording did not open", "The rig reads other recordings now. Try again in some seconds.", False, False, True]
    assert found["more"] == 1 and found["again"][0] == "Opening the recording" and found["again"][2:] == [True, True, True]
    assert found["plays"][2:] == [True, False, False]
    assert found["none"][0] == "This step has no data" and found["none"][2] is True  # to try again does not help


def test_the_next_recording_of_a_phase_is_ready_before_the_end(page):
    found = page("the_next_recording_is_ready")
    assert not found["errors"] and found["early"] == 1 and found["ahead"] == ["s1", "s2"] and found["still"] == "s1"
    assert found["second"] == {"step": "s2", "hash": "#replay=alpha/s2", "asked": 2, "playing": True} and not found["opening"]
    assert found["left"] == "s2" and found["aborted"]


def test_a_next_recording_that_failed_is_asked_again_at_its_time(page):
    found = page("a_next_recording_that_failed_is_asked_again")
    assert not found["errors"] and [found["tries"], found["then"], found["step"]] == [2, 3, "s2"]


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


SITE = "https://snagnever.github.io/macstudio-local-llm/"
LINKS = [SITE + "campaigns.html", SITE, "http://mac.test:4002/ui/"]


def test_the_first_connection_says_what_it_does(page):
    found = page("the_first_connection")
    first, early, slow, then = (found[k] for k in ("first", "early", "slow", "then"))
    assert first["say"] == "Connecting to the Mac Studio" and first["blank"] and not first["lost"]
    assert early["links"] is None and not early["again"]  # a normal connection shows no way out
    assert "longer than usual" in slow["sub"] and slow["again"] and slow["links"] == LINKS and not slow["lost"]
    assert not then["blank"] and not then["again"] and then["links"] is None and not found["errors"]


def test_the_first_connection_that_fails_counts_to_the_next_try(page):
    found = page("the_first_connection_fails")
    fails, tries = found["first"]
    assert not found["errors"] and fails["say"] == "The Mac Studio does not answer" and "last data" not in fails["sub"]  # there is no data yet
    assert fails["blank"] and fails["lost"] and fails["again"] and fails["links"] == LINKS and fails["cut"] == "there" and not fails["trying"]
    assert found["seen"] == [[f"Next try in {s} s", s] for s in (3, 5, 10, 20, 30, 30, 30)]
    assert tries["next"] == "Trying now" and tries["trying"] and tries["say"] == fails["say"]  # the words do not go back and forth
    assert found["count"] == "Next try in 29 s" and found["click"][0] == 1 and found["click"][1]["next"] == "Trying now"
    assert not found["back"]["blank"] and not found["back"]["lost"] and found["back"]["links"] is None
    assert found["say"] == "Reconnecting" and "last data" in found["sub"]  # it starts to count again, now with data


def test_a_visitor_has_no_link_to_the_panel_of_the_owner(page):
    found = page("the_first_connection_fails_of_a_visitor")
    assert found["links"] == LINKS[:2] and "Tailscale" not in found["sub"]


def test_a_connection_that_ends_keeps_the_data(page):
    found = page("a_connection_that_ends")
    one, two = found["one"], found["two"]
    assert one["say"] == two["say"] == "Reconnecting" and "last data" in one["sub"] and one["lost"] and not one["blank"]
    assert not one["again"] and one["links"] is None  # a short cut does not move the page
    assert two["again"] and two["next"] == "Next try in 5 s" and two["links"][0] == LINKS[0] + "#q=id%3Aalpha"
    assert found["kept"] and not found["click"]["blank"] and found["click"]["next"] == "Trying now"


def test_a_connection_that_the_service_refuses(page):
    found = page("a_connection_that_the_service_refuses")
    assert found["503"]["say"] == "Too many pages are open" and found["503"]["next"] == "Next try in 30 s" and found["tries_503"] == 1
    assert found["403"]["say"] == "This link does not work any more" and not found["403"]["again"] and found["403"]["links"] and found["tries_403"] == 0


def test_a_device_with_no_network(page):
    found = page("a_device_with_no_network")
    assert found["off"]["say"] == "This device is offline" and found["off"]["links"] is None and found["off"]["cut"] == "here" and found["tries"] == 1


def test_the_list_of_campaigns_loses_its_connection(page):
    found = page("the_list_loses_its_connection")
    assert found["say"] == "Reconnecting" and not found["blank"] and found["links"] == LINKS  # the whole tracker, not one campaign


def test_a_connection_with_no_answer_fails(page):
    found = page("a_connection_with_no_answer")
    assert found["say"] == "The Mac Studio does not answer" and found["lost"] and found["again"]


def test_another_campaign_that_does_not_come(page):
    found = page("another_campaign_that_does_not_come")
    assert not found["quick"]["blank"] and found["wait"]["blank"] and found["wait"]["say"] == "Connecting to the Mac Studio"  # a quick answer shows no other words
    assert found["fails"]["links"][0] == LINKS[0] + "#q=id%3Abeta"
    assert found["recording"]["say"] == "This step has no data" and found["recording"]["next"] is None and found["recording"]["links"] == [LINKS[0] + "#q=id%3Abeta", SITE]
    assert found["tries"] == 0 and not found["errors"]  # the live connection does not come back in a recording


TRACKER = "https://snagnever.github.io/macstudio-local-llm/campaigns.html#q=id%3A"


def test_the_latest_campaigns(page):
    found = page("the_latest_campaigns")
    assert found["none"] == [[], ""] and found["closed"] and not found["errors"]
    assert found["rows"] == [  # no line for the campaign on the page, nor for one that the rig still runs
        [TRACKER + "a", "Name of a", "8 December 2026", "Is it fast?"], ["#campaign=b", "Name of b", "7 December 2026"],
        *([TRACKER + name, f"Name of {name}", f"{day} December 2026"] for name, day in (("d", 5), ("e", 4), ("f", 3)))]
    assert found["arrows"] == [["down"]] * 4  # each part that opens with a click has its arrow
    assert found["brief"] == "The 5 latest"


def test_the_result(page):
    found = page("the_result")
    assert found["none"] == [True, True] and not found["errors"]
    so_far = found["so_far"]  # while the campaign runs: the table, and the tests that did not start
    assert not so_far["hidden"] and so_far["conclusion"] == so_far["tiles"] == [] and not so_far["final"] and so_far["labels"] == ["reads"]
    assert so_far["table"] == [[["LiveCodeBench hard100 problems"], ["Right answers", "8080 of 100 and 51 of 60", "", "58of 100", "1.4× morewith Swift"]]]
    for words in ("Partial: 2 of 3 phases done", "DeepSWE3 tasksNot started", "Thinking effort: Swift 1.5 xhigh, Qwen4 base high. Engine: Splash 1.8.2 and 1.9.2.", "Qwen4 baseQ8, effort high"):
        assert words in so_far["text"], words
    assert "slot" not in so_far["text"]
    assert found["two"]["table"][0][1][1:] == ["8080 and 80 of 100", "", "5858 and 58 of 100", "The rounds do not agree"] and "100 problems, done twice" in found["two"]["text"]
    # The same model in two packs: the words name the quantization too.
    assert "with Qwen4 base MLX oQ4e" in found["packs"] and "Thinking effort: Qwen4 base MLX oQ4e xhigh, Qwen4 base Q8 high." in found["packs"]
    # The result in words of a campaign. The label is dark only for a real difference, and only a finished campaign has the strip.
    end = found["end"]
    assert end["labels"] == ["reads tag", "reads tag real"] and end["final"] and end["colors"] == ["--side:var(--side-1)", "--side:var(--side-2)"] * 2
    assert end["bars"] == ["width:50%", "width:100%", "width:100%", "width:80%"]
    # The conclusion comes first. With no `plain_result`, the page starts with the quality of each test: these records have no speed and no time.
    assert end["conclusion"] == ["ConclusionYes."] and end["second"] == "conclusion" and end["tiles"] == [] and end["order"][:2] == ["Phases", "Result"]
    assert found["words"] == [["Quality", "Swift", "1.4× more right answers"], ["Quality", "Statistical tie", ""]]
    assert end["text"].startswith("Final ResultConclusionYes.HumanEval") and end["text"].endswith("4 sEffort high.")
    assert found["brief"] == "Mac, Splash 1.8.2 and 1.9.2, 1 model"
    for words in ("How Splash works", "Models and Weights", "41.8 GB on Splash 1.8.2", "The original weights", "the catalog of this project"):
        assert words in found["tech"], words


def test_the_speeds(page):
    found = page("the_speeds")
    assert found["none"] is found["absent"] is None and not found["errors"]
    first = found["first"]
    assert "Result so farPartial: 1 of 3 phases done" in first["text"] and not first["final"] and first["brief"] == "ResultPartial"
    assert first["heads"] == ["Iteration 2: BF16 against pack GSQ"]
    assert first["how"] == ["Partial: 2 starts of each side. A bar is the mean, and each dot is one start of the engine."]
    assert first["labels"] == [["reads tag real", "25% faster"], ["reads tag", "Not clear yet"], ["reads tag", "No difference that matters"], ["reads", "One side measured"], ["reads", "Not started"]]
    turn, time, read, texts, tools, waits = first["tests"]
    assert turn == "Writing speed in an agent turntokens each second, more is better25% fasterBase configuration101.0 tokens/sPack GSQ126.0 tokens/sPack GSQ is 25% faster than base configuration."
    assert time.endswith("Pack GSQ5.19 sThe two means are 15% apart, but 2 starts each are too few: chance can still explain it.")
    assert "125,543 tokens, less is better" in read and read.endswith("The two means are only 0.2% apart.")
    assert "Writing speed in 8 types of text" in texts and texts.endswith("Pack GSQRunning now")
    assert tools == "Tool callsBase configurationNot startedPack GSQFailed" and waits == "HumanEval164 tasksNot started"
    assert first["rails"][:2] == [["rail", "width:76.5%", 2], ["rail", "width:95.4%", 2]]  # the axis ends 4% after the fastest start
    assert [r[0] for r in first["rails"][6:]] == ["rail", "rail none runs", "rail none", "rail none"] and first["rails"][6][2] == 0  # one start: no dot
    assert first["colors"] == ["--side:var(--side-1)", "--side:var(--side-2)"] * 5
    assert first["rows"][0] == ["Measure", "Start 1", "Start 2", "Mean", "With the change", "95% interval"]
    assert ["Pack GSQ", "5.27", "5.11", "5.19", "15% less", "30% less to 3% more"] in first["rows"]
    assert found["open"] and found["tipped"] == ["Base configuration. Start 1: 100.0. Start 2: 102.0. Mean: 101.0 tokens/s", True]  # new data keeps the drawer open


def test_the_speeds_of_the_earlier_phases(page):
    past = page("the_speeds")["both"]
    assert past["heads"] == ["Iteration 2: BF16 against pack GSQ", "Earlier phases"]
    assert past["past"][0] == ["The phase", "Writing speed in an agent turn", "Writing speed in different types of text"]
    assert past["past"][1] == ["Iteration 1: pack GSQ against baseBase configuration → Pack GSQ", "101 → 126 tokens/sPack GSQ is 25% faster than base configuration", "84 → 70 tokens/sBase configuration is 20% faster than pack GSQ"]


def test_the_speeds_of_other_sides(page):
    found = page("the_speeds")
    three = found["three"]
    assert three["labels"][0] == ["reads", ""] and "Pack GSQ is 25% faster than base." in three["tests"][0] and "Pack GSQ against" not in three["tests"][0] and "Setup 3 against base: Not clear yet." in three["tests"][0]
    assert "The campaign did not name" in three["how"][0] and "Setup 1" in found["unnamed"]["tests"][0] and "Setup 2 is 25% faster than Setup 1." in found["unnamed"]["tests"][0]
    assert "Setup" not in found["models"]["tests"][0] and "nemo" in found["models"]["tests"][0]
    assert found["slower"]["tests"][0].endswith("Base configuration is 20% faster than pack GSQ.")
    assert "oMLX 0.8.9126.0" in found["cased"]["tests"][0] and found["cased"]["tests"][0].endswith("oMLX 0.8.9 is 25% faster than Splash 1.9.3.")  # a name that has a capital stays
    assert found["alone"]["labels"][0][1] == found["few"]["labels"][0][1] == "Not clear yet"
    assert found["alone"]["tests"][0].endswith("The two means are 24% apart, but one side has only one start: nothing tells the role of chance.")
    assert found["few"]["tests"][0].endswith("The two means are 18% apart, but 3 types of text are too few: nothing tells the role of chance.")
    assert found["single"]["how"] == ["Partial: 1 start of one side. A bar is one start of the engine."]
    assert [t.split("tokens each")[0] for t in found["contexts"]["tests"][:2]] == ["Writing speed in an agent turn, 32K", "Writing speed in an agent turn, 128K"]


def test_the_speeds_of_a_campaign_that_ended(page):
    found = page("the_speeds")
    ended = found["ended"]
    assert ended["final"] and "Not clear: can be chance" in ended["text"] and "yet" not in ended["text"] and "Partial" not in ended["text"]
    assert "Keep the pack." in found["words"]["text"] and "Writing speed" not in found["words"]["text"]  # the words of the campaign take their place
    quality = found["quality"]
    assert quality["text"].index("Right answers") < quality["text"].index("Writing speed in an agent turn")


def test_the_speeds_in_the_phases(page):
    found = page("the_speeds_in_the_phases")
    assert not found["errors"] and found["kept_node"]
    scores = {name: p["score"] for name, p in found["scroll"].items()}
    assert scores["live"] == ["103 → 126 tokens/s", "Agent turn so far, not clear yet"]  # partial, with no word of a winner
    assert scores["clear"] == ["101 → 123 tokens/s", "Agent turn, clear difference", "1 step failed"]
    assert scores["slower"] == ["106 → 92 tokens/s", "Agent turn, clear difference", "2 failed"]  # requests that failed
    assert scores["same"] == ["100 → 100 tokens/s", "Agent turn, no real difference"]
    assert scores["texts"] == ["86 → 95 tokens/s", "8 text types, clear difference"]  # one line at 210 px: the title has the context
    assert "Writing speed in 8 types of text, 128K: " in found["scroll"]["texts"]["title"]
    assert scores["three"] == ["100, 123, 101 tokens/s", "Agent turn, not all clear"]
    # One side, a smoke and a quality test keep their words.
    assert scores["alone"] == ["16 measurements"] and scores["smoke"] == ["8 measurements", "1 step failed"] and scores["both"] == ["18 right", "2 wrong"] and scores["later"] == []


def test_the_words_of_a_phase_have_its_speeds(page):
    found = page("the_speeds_in_the_phases")
    live, slower = found["scroll"]["live"], found["scroll"]["slower"]
    assert live["said"].endswith("Writing speed in an agent turn so far: base configuration 103 tokens/s, pack GSQ 126 tokens/s. Not clear yet")
    assert live["said"] in live["title"] and "measurements" not in live["said"] and "faster" not in live["said"]
    assert slower["said"].endswith("base configuration 106 tokens/s, pack GSQ 92 tokens/s. Base configuration is 16% faster than pack GSQ. 2 failed")
    assert "pack GSQ against" not in found["scroll"]["three"]["said"] and "KV cache in BF16 against base configuration: Not clear: can be chance" in found["scroll"]["three"]["said"]
    assert "tokens/s" not in found["scroll"]["both"]["said"] + found["scroll"]["alone"]["said"]


def test_the_phases_and_the_result_have_the_same_speeds(page):
    found = page("the_speeds_in_the_phases")
    rows = {row[0].split("Base")[0].removeprefix("Phase "): row[1:] for row in found["past"][1:]}
    for name in ("clear", "slower", "same"):
        assert rows[name][0].startswith(found["scroll"][name]["score"][0]), name


def test_the_speeds_in_every_view_of_the_phases(page):
    found = page("the_speeds_in_the_phases")
    same = found["scroll"]
    for name in ("list", "cards", "groups"):
        shown = {phase: p["score"] for phase, p in found["views"][name].items()}
        assert shown["clear"][:2] == same["clear"]["score"][:2] and shown["slower"][:2] == same["slower"]["score"][:2], name
    assert found["views"]["row"]["live"]["score"] == found["views"]["small"]["live"]["score"] == same["live"]["score"]
    assert any("pack GSQ 123 tokens/s" in hint for hint in found["hints"])  # a narrow phase has them in its box


def test_the_speeds_in_the_phases_change_and_stay(page):
    found = page("the_speeds_in_the_phases")
    assert found["changed"] == ["100 → 140 tokens/s", "Agent turn so far, clear difference"]  # only the speeds changed, and the band is new
    for state in (found["ended"], found["recording"]):  # with the words of the campaign as the result, and in a recording
        assert state["live"]["score"] == ["103 → 126 tokens/s", "Agent turn, not clear"] and state["clear"]["score"][0] == "101 → 123 tokens/s"
    assert "Keep the pack." in found["box"] and "Writing speed" not in found["box"]


ENERGY = ["Energy for 100 right answersalso counts the wrong answers", "523 Wh$0.068", "", "780 Wh$0.10", "33% lesswith Flash-Next"]
HARD = [["LiveCodeBench hard100 problems"],
        ["Right answers", "89.588 and 91 of 100", "", "66of 100", "1.4× morewith Flash-Next"],
        ["Tokens for each answer", "1,000", "", "2,000", "2.0× fewerwith Flash-Next"],
        ["of which thinking", "90090%", "", "1,990more than 99%", "2.2× fewerwith Flash-Next"],
        ["Time for each answer", "4 min 36 s", "", "4 min 33 s", "Statistical tie"],
        ["Average speed", "100 tokens/s", "", "151 tokens/s", "1.5× fasterwith Qwen4"],
        ["Tokens for each right answeralso counts the wrong answers", "1,117", "", "3,030", "2.7× fewerwith Flash-Next"],
        ["Time for each right answeralso counts the wrong answers", "5 min 8 s", "", "6 min 53 s", "4% fasterwith Flash-Next"],
        ENERGY,
        ["API price for 100 right answersalso counts the wrong answers", "≈ $1.46Qwen3.8 Flash, a similar model, Alibaba, 2026-12-30", "", "$2.25Alibaba, 2026-12-30", "Reference price only"]]


def test_a_step_that_starts_again_has_no_model_yet(page, tmp_path):
    """The engine loads again, and the answers of the earlier try are on the disk (`bench2.py --resume`)."""
    campaign, data = Campaign(tmp_path / "again", "beta"), tmp_path / "data.json"
    answers = campaign.dir / "logs/a1-answers/gpqa.jsonl"
    answers.parent.mkdir()
    answers.write_text("".join(json.dumps({"benchmark": "gpqa", "question_num": n, "correct": True, "completion_tokens": 100, "elapsed_s": 2.0}) + "\n" for n in range(1, 11)))

    def look(**fields):
        campaign.state.step("a1", run="a1", **fields)
        data.write_text(json.dumps({**json.loads(data.read_text()), "live": {**reader.View("beta").snapshot(), "local": False}}))
        return page("live")

    campaign.state.begin_step("a1", "a")
    loads, runs = look(stage="load", model_id=None), look(stage="measure", model_id="swift")
    assert loads["errors"] == runs["errors"] == [] and loads["say"]
    assert loads["result"] == "" and "Result so far" in runs["result"] and "10of 10" in runs["result"]


def test_the_final_result_is_the_last_phase(page):
    found = page("the_final_result")
    assert not found["errors"]
    running, final = found["running"], found["final"]
    assert running["table"][0] == HARD and running["tiles"] == running["charts"] == 0 and "Result so far" in running["text"]
    assert running["phase"] == ["phase final next", None, None] and running["hidden"][:2] == [False, False]
    # It takes the place of the last test: no engine, no charts of the step and no questions.
    assert final["hidden"] == [True] * 4 and final["ended"] and final["top"][:2] == ["track", "result"]
    assert final["phase"] == ["phase final open", None, "true"] and final["what"].startswith("Final Result") and final["mode"].startswith("Finished ")
    # A recording shows its test, and the phase is the way back.
    assert found["recording"] == {"hidden": True, "engine": False, "phase": ["phase final", "#campaign=alpha", None], "ended": False}
    assert [view[0].split()[:2] for view in found["views"].values()] == [["phase", shape] for shape in ("entry", "entry", "card", "final", "line", "final")]
    assert all(view[2] == "true" for view in found["views"].values())


def test_the_parts_of_the_final_result(page):
    final = page("the_final_result")["final"]
    names = ["Flash-Next ", "Qwen4 "]
    assert final["tiles"][:3] == [["Quality", "Flash-Next", "1.4× more right answers", names, ["89.5 of 100", "66 of 100"]],
                                  ["Speed", "Qwen4", "writes 1.5× faster", names, ["100 tokens/s", "151 tokens/s"]],
                                  ["Time", "Statistical tie", "", names, ["4 min 36 s", "4 min 33 s"]]]
    # The other test has no speed. Its place stays, so the tiles of the two tests are in line.
    assert final["tiles"][4][1] == "Not enough data" and final["tiles"][5] == ["Speed", "Not measured", "", names, ["Not recorded"] * 2] and len(final["tiles"]) == 8
    # The table has the row of a measure only when a model has it: this test has no thinking and no speed.
    assert final["table"][0] == HARD and [row[0] for row in final["table"][1][1:]] == ["Right answers", "Tokens for each answer", "Time for each answer", HARD[6][0], HARD[7][0], ENERGY[0]]
    # The squares: both right, only one of them, and neither.
    assert final["squares"] == ["61Both right27Only Flash-Next5Only Qwen47Neither"]
    assert final["first"]["bars"] == [["LiveCodeBench hard", "true"], ["tool-eval-bench", "false"]]
    assert final["first"]["figures"] == ["What 100 right answers cost", "The same questions, side by side", "Right answers with a time limit", "Right answers for a budget", "The length of each answer", "One model divided by the other, with 95% intervals",
                                         "The same question in the two models", "Speed and length of the answer", "Is the difference real?", "Spread of the answers", "Totals", "Method"]
    assert final["first"]["dots"] == [2, 4, 6, 8, 3, 6]  # the ends of the curves, the ends and the budget, the answers, the ratios, the questions, the answers
    assert not final["open"] and "9 answers of Qwen4 stopped at the limit of tokens" in final["text"] and "0.99 (0.84 to 1.16)" in final["text"]
    # A click changes the charts of single answers. The other test has no speed. New data keeps the test and the open part.
    assert final["second"]["bars"][1][1] == "true" and "Speed and length of the answer" not in final["second"]["figures"]
    assert final["after"]["open"] and final["after"]["chosen"][1][1] == "true" and "corrected grades" in final["after"]["foot"]


def test_the_words_of_a_cost(page):
    found = page("the_words_of_a_cost")
    assert found["dollars"] == ["$0", "$0.00000014", "$0.00041", "$0.068", "$0.10", "$0.10", "$1.46", "$1,234.50"]
    assert found["marked"] == ["$1.46", "≈ $1.46", "≈ $1.46", "at most $1.46", "at most ≈ $1.46"]
    assert found["source"] == ["Lab, 2026-12-30", "Near 2, a similar model, Lab, 2026-12-30", "Price of the base model, Lab, 2026-12-30"]
    assert found["reference"] == [False, False, True, True]


def test_the_api_price_in_the_table(page):
    found = page("the_api_price_in_the_table")
    name, source, says = "API price for 100 right answers", "Alibaba, 2026-12-30", "The API price is a reference from one provider and one date. It does not measure this Mac."
    assert not found["errors"] and found["reference"]["row"] == HARD[-1] and found["reference"]["bar"] == 0 and name not in found["reference"]["intervals"]
    assert found["sure"]["row"][1:] == ["$1.46" + source, "", "$2.25" + source, "35% lesswith Flash-Next"] and found["sure"]["bar"] == 1 and name in found["sure"]["intervals"]
    assert found["base"]["row"][1:] == ["≈ $1.46Price of the base model, " + source, "", "$2.25" + source, "35% lesswith Flash-Next"]
    assert found["one"]["row"][3:] == ["No price", ""] and found["zero"]["row"][3:] == ["No right answers", ""]
    assert "API price" in found["reference"]["totals"] and "≈ $2.62" in found["reference"]["totals"] and "$1.49" in found["reference"]["totals"] and says in found["reference"]["method"]
    assert "No price" in found["one"]["totals"]
    for old in ("neither", "old"):  # a list of campaigns that is older than the prices
        assert found[old]["row"] is None and "API price" not in found[old]["text"]
    assert found["free"]["row"][1:4] == ["$0" + source, "", "$0" + source]
    assert not any(word in one["text"] for one in found.values() if isinstance(one, dict) for word in ("NaN", "Infinity", "undefined"))


def test_the_energy_price(page):
    found = page("the_energy_price")
    assert not found["errors"]
    costs = {what: (row[1], row[3], row[4]) for what, row, *_ in found["steps"]}
    less = "33% lesswith Flash-Next"
    assert found["steps"][0][1] == ENERGY and found["steps"][0][2] == "Energy price: $0.13for each kWh, without taxes.Use the default"
    assert costs["0,26"] == ("523 Wh$0.14", "780 Wh$0.20", less) and costs["0"] == ("523 Wh$0", "780 Wh$0", less)
    for wrong in ("", "-1", "abc", "1e3", "Infinity", "9" * 400):
        assert costs[wrong] == costs["0"] and found["warnings"][wrong] == "Write a number, such as 0.13."
    assert found["warnings"]["0"] == found["warnings"]["default"] == "" and found["invalid"] == ["false"]
    assert costs["default"] == costs["start"] and found["kept_after_default"] is None
    assert found["other_value"] == "Energy price: $0.26for each kWh.Use the default" and found["kept_value"] == "0.26"
    assert found["opened_again"] == "523 Wh$0.14" and found["no_storage"] == "523 Wh$0.14"  # a browser that keeps nothing uses it until the page closes
    assert found["no_storage_default"] == "523 Wh$0.068"
    assert found["no_price"] == "523 Wh" and found["empty"] == "Energy price: $for each kWh." and found["own"] == "523 Wh$0.14"
    assert found["asked"] == []  # the value goes to no address


def test_a_click_that_leaves_the_field_of_the_energy_price(page):
    pressed = page("the_energy_price")["pressed"]
    # The browser sends no click to a button that a new drawing replaced between the press and the release.
    assert [(one["held"], one["before_click"], one["after"]) for one in pressed.values()] == [(0, 0, True)] * 2
    assert (pressed["other"]["cost"], pressed["other"]["kept"]) == ("523 Wh$0.14", "0.26")
    assert (pressed["reset"]["cost"], pressed["reset"]["kept"]) == ("523 Wh$0.068", None)  # the button is newer than the typed price


def test_new_data_while_a_person_types_the_energy_price(page):
    found = page("the_energy_price")
    assert found["while_typing"] == {"text": "0.2", "focus": True, "selected": [1, 2], "cost": "523 Wh$0.068", "same": True}
    assert found["not_typing"] == [None, None]  # the page takes the focus of nothing
    assert found["after_reset"]  # a person with a keyboard stays at the button


def test_the_energy_that_is_missing(page):
    found = page("the_energy_that_is_missing")
    name, method = ENERGY[0], "The power comes from the sensors of the Mac, not from the wall socket.The energy includes what the Mac uses when it is idle.The cost of the electricity uses the energy price of the field."
    assert not found["errors"] and found["all"]["rows"] == [ENERGY, [name, "Not measured", "", "Not measured", ""]] and found["all"]["field"] == 1
    assert found["old"]["rows"][0] == [name, "Not measured", "", "Not measured", ""] and found["runs"]["rows"][0] == [name, "At the end of the test", "", "At the end of the test", ""]
    assert found["one"]["rows"][0] == [name, "523 Wh$0.068", "", "Not measured", ""] and found["one"]["field"] == 1
    assert found["no_right"]["rows"][0][3:] == ["No right answers", ""] and found["small"]["rows"][0][1] == "8.0 Wh$0.0010"
    assert found["before"]["rows"] == [None, None]  # an older service: the page stays as it was
    for dark in ("old", "runs", "before"):
        assert found[dark]["field"] == 0 and "Electricity" not in found[dark]["text"] and method not in found[dark]["text"]
    assert method in found["all"]["method"] and "Energy for 100 right answers" in found["all"]["intervals"]
    assert "Electricity, kWh" in found["all"]["totals"] and "0.936" in found["all"]["totals"] and "0.515" in found["all"]["totals"] and "Not measured" in found["one"]["totals"]
    assert not any(word in one["text"] for one in found.values() if isinstance(one, dict) for word in ("NaN", "Infinity", "undefined"))


def test_this_mac_or_the_api(page):
    found = page("this_mac_or_the_api")
    way, back = "API price ÷ electricity of this Mac", "electricity of this Mac ÷ API price"
    mac, near = "This Mac, electricity$0.068523 Wh", "API, price of a similar model≈ $1.46"
    assert not found["errors"] and found["similar"] == [f"About 22×{way}", mac, near, 2]
    assert found["exact"] == [f"22×{way}", mac, "API, at Alibaba$1.46", 2]
    assert found["base"] == [f"About 22×{way}", mac, "API, price of the base model≈ $1.46", 2]
    assert found["at_most"] == [f"At most 22×{way}", mac, "API, at Alibabaat most $1.46", 2]
    assert found["at_most_similar"] == [f"At most about 22×{way}", mac, "API, price of a similar modelat most ≈ $1.46", 2]
    assert found["median"][2] == "API, median of 5 providers$1.46" and found["near_ten"][0] == f"10×{way}"  # 9.95 is not "9.9" and not "10.0"
    assert found["cheap_api"] == [f"5.0×{back}", "This Mac, electricity$7.32523 Wh", "API, at Alibaba$1.46", 2]
    assert found["cheap_at_most"][0] == f"At least 5.0×{back}"
    assert found["old"] == ["No comparison yet", "This Mac, electricityNot measured", near, 1]
    assert found["runs"][1] == "This Mac, electricityAt the end of the test"
    assert found["no_api"] == ["No comparison yet", mac, "APINo price", 1]
    assert found["no_price"] == ["No comparison yet", "This Mac, electricity523 Wh", near, 0]
    assert found["zero"] == ["The electricity has no price", "This Mac, electricity$0523 Wh", near, 2]
    assert found["free_api"] == ["The API is free", mac, "API, at Alibaba$0", 2]
    assert found["failed"] == ["No comparison yet", "This Mac, electricityNot measured", "API, price of a similar modelNot measured", 0]
    assert found["neither"] is None
    assert found["limit"] == "This Mac has only the cost of electricity here. The price of the computer is not included."
    assert found["widths"] == [3.0, 65.0, 4.5, 100.0]  # one scale for all the bars of a test
    assert found["order"] == ["duel", "versus", "rate"]
    # A test with no energy and no price has no group, and a model with no right answer has no cost of a right answer.
    assert found["groups"] == [["LiveCodeBench hard", ["Flash-Next Swift 1.5effort high", "Qwen4-35B baseeffort high"]]]
    assert found["no_right"] == ["Qwen4-35B baseeffort high"] and found["nobody_right"] == 0
    assert not any(word in text for text in found["all"] for word in ("NaN", "Infinity", "undefined", "null"))


def test_the_fourth_tile(page):
    found = page("the_cost_in_the_final_result")
    names = ["Flash-Next ", "Qwen4 "]
    assert not found["errors"]
    assert found["tiles"][3] == ["Energy for 100 right answers", "Flash-Next", "uses 33% less", names, ["523 Wh, $0.068", "780 Wh, $0.10"]]
    assert found["tiles"][7] == ["Energy for 100 right answers", "Not measured", "", names, ["Not measured"] * 2]  # its place stays
    assert found["also"] == ["API price: ≈ $1.46 and $2.25. For reference only."]
    assert found["tie"][1:3] == ["Statistical tie", ""] and found["no_tariff"]["tiles"][3][4] == ["523 Wh", "780 Wh"] and found["energy_only"]["also"] == 0
    # With no energy in two models, the tile has the API price.
    price = ["API price for 100 right answers", "Reference price only", "", names, ["≈ $1.46", "$2.25"]]
    assert found["one_energy"]["tiles"][3] == found["gap"]["tiles"][3] == price and found["one_energy"]["also"] == 0
    assert found["gap"]["tiles"][7] == [price[0], "Not measured", "", names, ["No price"] * 2]
    assert found["same_weights"] == ["API price for 100 right answers", "Flash-Next", "costs 35% less", names, ["$1.46", "$2.25"]]
    assert found["none"] == [tile[0] for tile in found["old"]["tiles"]] == ["Quality", "Speed", "Time"] * 2  # no price in any test


def test_what_100_right_answers_cost(page):
    found = page("the_cost_in_the_final_result")
    assert found["figures"][0] == "What 100 right answers cost" and found["halves"] == ["Electricity on this Mac", "The same tokens from a provider"]
    assert found["about"] == ["Measured by the sensors of the Mac.", "Alibaba, 2026-12-30. ≈ The price of Flash-Next is the one of a similar model, Qwen3.8 Flash."]
    assert found["bills"] == [["$0.068523 Wh", "28% went to wrong answers"], ["$0.10780 Wh", "34% went to wrong answers"], ["≈ $1.46", "27% went to wrong answers"], ["$2.25", "34% went to wrong answers"]]
    assert found["parts"] == ["$0.049 in right answers and $0.019 in wrong answers", "$0.067 in right answers and $0.034 in wrong answers", "$1.07 in right answers and $0.40 in wrong answers", "$1.48 in right answers and $0.77 in wrong answers"]
    assert found["focus"] == [0] * 4 and found["tip"] == [False, found["parts"][0]] and found["gone"]
    assert found["widths"] == [[48, 19], [66, 34], [47, 18], [66, 34]]  # one scale for the models


def test_the_electricity_in_the_charts(page):
    found = page("the_cost_in_the_final_result")
    electricity, provider = "Electricity on this Mac", "The same tokens from a provider"
    assert found["one_energy"]["halves"] == [electricity, provider] and found["one_energy"]["bills"] == 3 and found["one_energy"]["buttons"] == 0
    assert found["no_tariff"]["all"][:2] == ["523 Wh", "780 Wh"] and found["no_tariff"]["budget"] == ["2.0 Wh", "1", "1"]
    assert found["free"]["all"][:2] == ["$0523 Wh", "$0780 Wh"] and found["free"]["budget"] == ["2.0 Wh", "1", "1"]  # a budget of $0 says nothing
    for one in ("limit", "energy_only"):
        assert found[one]["halves"] == [electricity] and found[one]["buttons"] == 0 and found[one]["budget"] == ["$0.00026", "1", "1"]
    assert found["energy_gap"]["halves"] == [electricity, provider] and found["energy_gap"]["buttons"] == 0 and found["energy_gap"]["budget"] == ["$0.030", "2", "1"]
    assert found["nobody_right"]["bills"] == 2 and "No right answers" in found["nobody_right"]["text"]
    assert not any(word in found[one]["text"] for one in ("one_energy", "no_tariff", "free", "limit", "energy_gap", "energy_only", "nobody_right") for word in ("NaN", "Infinity", "undefined", "null"))


def test_the_chart_of_the_cost_follows_the_table(page):
    found = page("the_cost_in_the_final_result")
    none, one = found["failed"], found["failed_one"]
    assert none["bills"] == 0 and "What 100 right answers cost" not in none["figures"] and none["row"] is None
    assert one["bills"] == 1 and one["row"][1].startswith("≈ $1.46") and "$2.25" not in one["text"]


def test_right_answers_for_a_budget(page):
    found = page("the_cost_in_the_final_result")
    budget = found["budget"]
    assert found["figures"][2:4] == ["Right answers with a time limit", "Right answers for a budget"] and found["buttons"] == [["Electricity", "true"], ["API price", "false"]]
    assert budget["start"] == ["$0.00026", "1", "1"] and budget["electricity"] == ["$0", "0", "0"]  # the button changes the cost and keeps the place
    assert "Electricity of the answers, in the order of the test." in budget["about"] and budget["buttons"] == [["Electricity", "false"], ["API price", "true"]] and budget["same"]
    assert budget["kept"] == ["false", "true"]  # new data keeps the button too
    assert budget["api"] == ["$0.030", "2", "1"] and budget["label"] == "Budget" and budget["says"] == "$0.030: 2 right with Flash-Next, 1 right with Qwen4"
    assert budget["at_40"] == ["$0.024", "1", "0"] and budget["at_100"] == ["$0.060", "2", "1"] and budget["at_0"] == ["$0", "0", "0"]
    assert budget["again"] == ["$0.024", "1", "0", "40"]  # new data keeps the budget
    assert "≈ The price of Flash-Next is the one of a similar model, Qwen3.8 Flash." in budget["text"] and "This is round 1." in budget["text"]


def test_a_cost_that_is_not_complete(page):
    found = page("the_cost_in_the_final_result")
    bill, budget = "What 100 right answers cost", "Right answers for a budget"
    shown = {name: (bill in found[name]["figures"], budget in found[name]["figures"]) for name in ("at_most", "gap", "no_right", "no_price", "old")}
    # "at most" has another error in each question, so it is not in the charts. A question with no price: the sum has a hole.
    assert shown == {"at_most": (False, False), "gap": (True, False), "no_right": (True, True), "no_price": (True, False), "old": (False, False)}
    assert found["at_most"]["row"][1].startswith("at most ≈ $1.46") and found["no_right"]["row"][3] == "No right answers" and found["no_right"]["bills"] == 1
    assert not any(word in one["text"] for one in map(found.get, shown) for word in ("NaN", "Infinity", "undefined", "null"))


def test_the_result_of_other_campaigns(page):
    found = page("the_result_of_other_campaigns")
    assert not found["errors"]
    one, three, words, alone, bare, empty = (found[name] for name in ("one", "three", "words", "alone", "bare", "empty"))
    # One model alone: its numbers in a column for each test, with no difference.
    assert one["tables"] == [] and one["tiles"] == [] and "Flash-Next Swift 1.5LiveCodeBench hard100 problems" in one["text"] and "Statistical tie" not in one["text"]
    # Three models: one table for each pair, always against the first model.
    assert ["Flash-Next Swift 1.5" in head for head in three["tables"]] == [True, True] and ["Third" in head for head in three["tables"]] == [False, True]
    assert "Only Third" in three["text"] and len(three["tiles"]) == 4
    # The numbers of the campaign take the place of the tiles, and the numbers of the models stay.
    assert words["tiles"] == [] and len(words["tables"]) == 1 and words["text"].startswith("Final ResultConclusionYes.TurnShorter is better")
    # A conclusion with no numbers: the tiles stay below it. It is enough for a result, also when the page compares nothing.
    assert alone["second"] == ["conclusion", "ConclusionIt can.A trial."] and len(alone["tiles"]) == 8 and len(alone["tables"]) == 1
    assert not bare["hidden"] and bare["text"] == "Final ResultConclusionIt can." and bare["phase"] is not None
    assert empty["hidden"] and empty["phase"] is None


def test_the_order_of_the_page(page):
    found = page("the_order_of_the_page")
    live = ["engine", "track", "result"]
    assert not found["errors"]
    assert found["small"] == found["wide"] == [[], live, True]  # the band at the top has the phase of now
    # At the end, the phases and then the result are first on each screen. A recording of that campaign has the order of a live test.
    assert found["end"] == found["small_end"] == [["track", "result"], ["track", "result", "engine"], True]
    assert found["replay"] == found["wide"]


def test_the_contents(page):
    found = page("the_contents")
    assert not found["errors"] and [name for name, _ in found["first"][0]] == ["Live", "Speed", "Phases", "Questions", "Other Campaigns"]
    values = dict(found["first"][0])
    assert values["Live"] == "Question 4 of 6" and values["Questions"] == "1 right, 1 wrong" and values["Speed"].endswith(" tokens/s")
    assert found["moved"] == found["after"] == ["charts"] and found["chosen"] == [["others"], True, 1]  # a click also opens the part
    assert found["phases"] == 1


def test_a_long_list_of_questions_is_short_at_first(page):
    found = page("many_questions")
    assert not found["errors"] and found["six"][:2] == [True, True]
    assert found["many"] == [True, False, "Show all 16 questions"] and found["all"][:2] == [False, True]


def test_the_screen_with_all_the_campaigns(page):
    found = page("the_screen_with_all_the_campaigns")
    assert found["url"] == "/api/events" and found["on"] and found["off"] and found["title"] == "Benchmark Campaigns" and not found["errors"]
    first, second = found["first"], found["second"]
    assert first["now"] == [["a", "row live", "#campaign=alpha", ["", "Short", "Splash 1.7.7 against 1.6.1", "Watch live"]],
                            ["a", "row", "#campaign=beta", ["", "Beta", "Is it fast?", "Waits for its next test"]]] and first["leave"] == "Back to live"
    assert first["next"] == ["The list of the next campaigns is not here yet."]
    assert second["next"][0] == ["1", "Beta", "Approve it", "TrackerNeeds a decision, installation"]
    assert [row[3] for row in second["next"][1:]] == ["TrackerAfter Beta and Alpha", "TrackerReady to start", "TrackerIn preparation", "TrackerNeeds a decision, scripts"]
    assert second["leave"] == "Back to the last campaign"
    assert second["now"][0][3] == ["No campaign runs."] and second["old"] == [["a", "row blank", TRACKER + "old", ["", "Name of old", "Is it old?", "1 December 2026No recording"]]]


def test_a_campaign_with_recordings_invites_the_person_to_watch(page):
    many, none, one = page("the_screen_with_all_the_campaigns")["first"]["old"]
    assert many[1:3] == ["row", "#campaign=gamma"] and many[3][3] == "Watch 2 recordings"
    assert none[1:3] == ["row blank", "#campaign=delta"] and none[3][3] == "No recording"
    assert one[1:3] == ["row", "#replay=one/x"] and one[3][3] == "Watch 1 recording"  # a click plays the only one


def test_the_views_of_the_phases(page):
    found = page("the_views_of_the_phases")  # ten phases: three ended, the fourth runs, six wait
    views = [["scroll", "Scroll"], ["groups", "Groups"], ["small", "Small groups"], ["cards", "Cards"], ["row", "One row"], ["list", "List"]]
    assert not found["errors"] and found["options"] == views
    shapes = {view: {shape: found[view][shape] for shape in ("full", "entry", "slim", "item", "card", "line") if found[view][shape]} for view in [view for view, _ in views] + ["phone"]}
    assert shapes["groups"] == {"full": "4", "entry": "1 2 3 5 6 7 8 9 10"} and found["groups"]["folds"] == []
    assert shapes["small"] == {"full": "4", "slim": "1 2 3", "item": "5 6 7"}
    assert found["groups"]["heads"] == found["small"]["heads"] == ["Done3 phases, 1 failed", "NowPhase 4 of 10", "Next6 phases"]
    assert shapes["cards"] == {"card": ["HumanEval", "Speed probe", "GPQA", "LiveCodeBench", "MMLU"]} and found["cards"]["folds"] == ["5 more phases"]  # three columns
    assert shapes["row"] == {"full": "2 3 4 5", "slim": "1 6 7 8 9 10"} and shapes["phone"] == {"full": "4", "slim": "1 2 3 5 6 7 8 9 10"}
    assert shapes["list"] == {"line": "1 2 3 4 5 6"} and found["list"]["folds"] == ["4 more phases"]
    assert shapes["scroll"] == {"full": "1 2 3 4 5 6 7 8 9 10"}
    assert found["scroll"]["edges"] == ["\u2039 1 earlier", "5 more \u203a"]  # the live phase is in the middle
    middle, moved, turned = found["places"]
    assert moved == 7 and turned == middle + (1200 - 380) / 2  # the row stays where a person moved it, until its width changes
    for view, _ in views:
        assert found[view]["on"] == [f"as-{view}"] and found[view]["kept"] == view
        assert view == "scroll" or found[view]["edges"] == [None, None]
    # The last button of the group shows all the phases that wait, and hides them again.
    assert (found["small"]["folds"], found["open"]["folds"], found["shut"]["folds"]) == (["3 more"], ["Show fewer"], ["3 more"])
    assert (found["open"]["item"], found["shut"]["item"]) == ("5 6 7 8 9 10", "5 6 7")
    assert found["hint"] == ["1. HumanEval", REC("h1"), "Phase 1, HumanEval: Recording, 10 min"]  # a narrow phase has its name and its link
    assert found["watching"]["heads"][1] == "You are watchingPhase 4 of 5"


def test_the_phases_that_ended_are_a_list_with_their_results(page):
    found = page("the_views_of_the_phases")
    assert [entry[:4] for entry in found["entry"]] == [[REC("h1"), ["sign ok", "sign play"], "", "10 min"], [REC("s1"), ["sign failed", "sign play"], "1 step failed", "20 min"]]
    # Eight phases ended. The last four are on the page, and the first four are one line with the sum of their results. A click opens them.
    assert (found["many"]["entry"], found["many"]["folds"]) == ("5 6 7 8 10", ["4 earlier: 12 right, 4 wrong"])
    assert (found["all"]["entry"], found["all"]["folds"]) == ("1 2 3 4 5 6 7 8 10", ["Show fewer"])
    # A card has the right answers at the left of the bar, and all the others at its right.
    assert found["bar"] == ["3", [["fill right", "width:60%"], ["fill wrong", "width:40%"]], "2"]


@pytest.mark.parametrize("kept, after", [("none", "list"), ("old", "list"), ("closed", "scroll")])
def test_the_page_starts_with_the_scroll_and_keeps_the_choice(page, kept, after):
    found = page(f"first_view_{kept}")  # the browser has no choice, a view that is gone, or no place to keep it
    assert not found["errors"] and (found["first"], found["then"], found["kept"]) == ("scroll", "list", after)


def test_the_pause(page):
    """On 2026-12-29 the page showed the charts of the test before the pause, and it looked as if the rig was stuck."""
    found = page("the_pause")
    first, late = found["first"], found["late"]
    assert not found["errors"] and found["test"][:3] == ["pause", "mac", "plan"] == found["after"][:3]
    assert first["hidden"] == ["mac", "plan", "engine", "charts", "measured", "test"]
    assert first["head"] == ["Just finished", "Pause", "Next"] and first["names"] == ["LiveCodeBench", None, "MMLU"]
    assert "In 3 min 17 s." in first["words"] and "Read a new prompt at 1,000 tokens/s and wrote at 92 tokens/s." in first["words"]
    assert "left of 12 min" in first["words"] and "First test of phase 5" in first["words"] and "Takes about 2 min." in first["words"]
    assert first["full"].startswith("scaleX(0.08") and first["signs"] == ["Pause"] and first["where"] == 1
    left = [60 * int(text[:-3]) + int(text[-2:]) for text in (first["count"], found["later"]["count"])]  # the page draws once in a second
    assert 657 <= left[0] <= 660 and 59 <= left[0] - left[1] <= 62
    assert found["later"]["same"]  # the nodes stay: only the number and the line change
    longer = "The pause is longer before a new phase, and the next test starts below 50 °C."
    assert "left of 12 min. " + longer in first["words"] and "left of 4 min. " + longer in found["sized"]["240"]
    assert found["sized"]["120"].endswith("left of 2 min. The next test starts below 50 °C.")  # not longer than the pause between two tests
    assert late["count"] == "50.5 °C" and "below 50 °C" in late["words"] and "Pause, longer than planned" in late["words"] and late["say"] == "Too warm"
    assert found["unknown"] == "Waiting"


def test_the_energy_of_a_pause(page):
    found = page("the_energy_of_a_pause")
    (test, pause, coming), first = found["first"]["traces"], found["first"]
    assert not found["errors"] and not first["mac"] and "In 3 min 17 s, with 17 Wh." in first["words"]
    assert first["parents"] == ["is-done", "is-now", "is-next"] and coming == {"tags": [], "svg": None}  # the three bars stay on one line
    assert sorted(t[0] for t in test["tags"]) == ["115 W on average", "72 °C"]
    (power, chip) = sorted(pause["tags"])[::-1]
    assert (power[0], chip[0]) == ("6 W", "44 °C") and power[1] == chip[1] != "auto"
    assert float(chip[3][:-2]) - float(power[3][:-2]) >= 18  # one does not cover the other
    for svg in (test["svg"], pause["svg"]):
        assert "NaN" not in svg and "undefined" not in svg and "Infinity" not in svg and "var(--chip-hot)" in svg
    assert 'class="limit"' in pause["svg"] and 'class="limit"' not in test["svg"]
    assert "the next test starts below 50 °C." in first["words"]
    assert found["next"]["same"] and "43 °C" in [t[0] for t in found["next"]["traces"][1]["tags"]]


def test_the_colours_of_the_pause_do_not_reach_the_text_of_the_model():
    roots = re.findall(r":root[^{]*\{([^}]*)\}", (TOOLS / "scripts/rig-live/index.html").read_text())
    assert sum("--chip-cool:" in root for root in roots) == 2  # light and dark
    assert not any(re.search(r"--cool\s*:", root) for root in roots)  # talk.js has its own value for a place that does not set --cool


def test_a_pause_with_a_part_of_its_sensors(page):
    found = page("the_energy_of_a_pause")
    assert [t[0] for t in found["part"]["traces"][0]["tags"]] == ["47 °C"] and "Wh" not in found["part"]["words"]
    assert 'class="limit"' not in found["part"]["traces"][1]["svg"]
    assert found["unknown"][0] == {"tags": [], "svg": None} and found["unknown"][1]["tags"]
    assert found["old"][1]["tags"] == [] and "NaN" not in found["late"][1]["svg"] and 'class="limit"' in found["late"][1]["svg"]
    assert found["none"] == 0  # a queue with no sensors has the bars only


def test_the_pause_after_a_quality_test(page):
    found = page("the_pause_after_a_quality_test")
    assert not found["errors"] and "41 right of 50." in found["words"] and "tokens/s" not in found["words"]


def test_a_person_uses_the_mac(page):
    """The page says it in the band, in the title and in the list of the phases. The test that waits is not a test that failed."""
    found = page("a_person_uses_the_mac")
    goes_on = found["goes_on"]
    assert not found["errors"] and goes_on["say"] == "Paused: a person uses the rig"
    assert (goes_on["mode"], goes_on["pulse"]) == ("Paused", False)
    assert "5 min in this state." in goes_on["sub"] and "LiveCodeBench goes on after the pause and keeps its answers." in goes_on["sub"]
    assert goes_on["signs"] == 1 and goes_on["far"] == ["Pause"] and goes_on["bad"] == 1    # a test of the speed probe
    assert any("LiveCodeBench: Paused" in title for title in goes_on["titles"]) and any("9 right" in score for score in goes_on["scores"])
    assert goes_on["heading"].startswith("3 of 5 done") and goes_on["contents"] == "3 of 5 done"
    assert goes_on["part"] == ["Pauses"]
    assert "LiveCodeBench runs again after the pause." in found["again"]["sub"]
    assert "Next: MMLU." in found["starts"]["sub"] and found["starts"]["signs"] == 1
    assert found["older"]["mode"] == "Paused" and found["older"]["signs"] == 0 and "Next" not in found["older"]["sub"]
    assert found["one"] == "1 pause, 5 min" and found["recording"] == {"signs": 1, "bad": 1}


def test_a_request_for_a_pause(page):
    found = page("a_request_for_a_pause")
    words = {"answer": "after this answer", "step": "after this test", "unknown": "after an answer or after this test", "soon": "in some seconds"}
    assert not found["errors"] and "pause" not in found["without"]
    for waits, text in words.items():
        assert f"A person asked for the Mac: the tests pause {text}." in found["subs"][waits]


def test_the_history_of_the_pauses(page):
    found = page("the_history_of_the_pauses")
    assert not found["errors"] and found["none"] and not found["hidden"]
    assert found["brief"] == "3 pauses, 65 min" and found["later"] == "3 pauses, 67 min"   # the one with no end does not count
    now, lost, first = found["rows"]
    assert now[1:] == ["5 min so far", "It interrupted LiveCodeBench. The person asked 6 min before."]
    assert lost[1:] == ["No end recorded", "It interrupted a test. The person asked 10 s before."]
    assert first[1:] == ["60 min", "Before MMLU. The person asked 5 min before."]
    assert found["last"][1] == "7 min so far"


def test_a_pause_with_nothing_before_it(page):
    found = page("a_pause_with_nothing_before_it")
    assert not found["errors"] and found["heads"] == ["Pause", "Next"]


def test_the_mac_now(page):
    found = page("the_mac_now")
    test, pause, recording = found["test"], found["pause"], found["recording"]
    assert not found["errors"] and found["none"] == [True, [False, "charts"]]
    assert not test["hidden"] and test["title"] == ["The Mac now", "Last 10 min"]
    assert test["reads"] == [["Temperature", "74°C", "", False], ["GPU power", "36W", "", False], ["GPU use", "96%", "", False]]
    assert test["charts"] == [False, "charts"]  # the memory stays beside the two speeds
    assert test["menu"] == [["Chip temperature", True, "74 °C"], ["GPU power", True, "36 W"], ["GPU use", True, "96 %"], ["CPU use", False, "7 %"],
                            ["SSD read and write", True, "No data"]]  # the rows of an older queue
    before = found["before"]
    assert [r[1] for r in before["reads"]] == ["70°C", "20W", "40%"] and before["marks"] == [False] * 3  # one time for all the sensors
    assert before["title"] == ["The Mac now", "Last 10 min"] and before["after"] == [test["reads"], [True] * 3]
    assert found["blank"][0][:2] == ["Temperature", "74°C"] and found["blank"][1][:2] == ["GPU use", "0%"]
    assert [r[3] for r in found["stale"]] == [True, True] and found["stale"][1][2].endswith("s ago")
    # A pause between two tests has its own charts, and the sensors stay below them with the values of now.
    assert not pause["hidden"] and pause["charts"] and pause["own"] and pause["title"] == ["The Mac now", "Last 10 min"]
    assert pause["reads"] == [["Temperature", "55°C", "", False], ["GPU power", "0W", "", False], ["GPU use", "0%", "", False]]
    assert [r[1] for r in pause["next"]] == ["52°C", "2W", "0%"]
    assert not found["person"]["hidden"] and [r[1] for r in found["person"]["reads"]] == ["48°C", "9W", "30%"]  # a person uses the Mac
    assert recording["title"] == ["The Mac", "Last 10 min"] and [r[1] for r in recording["reads"]] == ["61°C", "31W", "90%"]  # not the rows after the clock
    assert found["old"] == [True, [False, "charts"]]  # a recording from before the sensors


def test_a_sensor_is_a_line_with_a_gap_where_it_has_no_value(page):
    found = page("the_mac_now")
    assert found["lines"] == [[3, 1], [4, 1], [4, 1]]  # one null is not a gap, 40 s are, and a row older than the 10 minutes is not drawn
    assert found["ends"] == [1] * 3


def test_a_person_chooses_the_sensors(page):
    found = page("the_mac_now")
    assert found["other"]["names"] == ["GPU power", "GPU use", "CPU use"]
    assert json.loads(found["other"]["kept"]) == {"temp": False, "power": True, "use": True, "cpu": True, "ssd": True}
    assert found["nothing"] == [0, False] and found["reset"] == ["Temperature", "GPU power", "GPU use"]
    assert found["older"] == {"names": ["Temperature", "GPU use"], "menu": ["GPU power", True, "No data"]}


def test_the_read_and_the_write_of_the_ssd_are_on_one_chart(page):
    found = page("the_speeds_of_the_ssd")
    quiet, load = found["quiet"], found["load"]
    assert not found["errors"] and quiet["reads"][3:] == [["SSD", "R100W25MB/s"]] and quiet["menu"] == "R 100 W 25 MB/s"
    assert quiet["lines"] == [["var(--second)", [48, 37.5]], ["var(--ink-2)", [27, 6]]] and quiet["row"] == "many" and quiet["letters"] == ["var(--ink-2)", "var(--second)"]
    assert load["reads"][3:] == [["SSD", "R3,000W1,500MB/s"]]
    assert load["lines"] == [["var(--second)", [48, 37.5]], ["var(--ink-2)", [6, 27]]]  # a row older than the 10 minutes does not change the top
    assert found["pointed"] == ["R6,000W0MB/s", 2]  # a dot at the end of each line
    assert found["half"] == "R–W7MB/s"
    assert found["five"] == [["Temperature", "GPU power", "GPU use", "CPU use", "SSD"], "five"]


def test_a_time_is_the_same_on_all_the_charts(page):
    found = page("one_time_on_all_the_charts")
    now, waits, old, middle = found["now"], found["waits"], found["old"], found["middle"]
    assert not found["errors"] and now["marks"] == now["dots"] == [None] * 3 and now["sensors"] == ["74°C", "43W", "96%"]
    # the charts of the whole test: the line and the time on each one, and a dot only where there is a value
    assert waits["values"] == ["420 tokens/s", "–", "60 GB"] and [m["words"] for m in waits["marks"]] == ["15:00"] * 3
    assert [m["dot"] for m in waits["marks"]] == [True, False, True] and all(m["band"] for m in waits["marks"])
    assert [m["says"] for m in waits["marks"] + waits["dots"]] == [False, False, True, False, False, False]  # the chart with the pointer
    # the page had only the last minutes of the sensors, so it asked for the others, once
    assert waits["sensors"] == ["–"] * 3 and waits["urls"] == ["/api/sensors?campaign=alpha&step=b1"] and old["asked"] == 1
    assert old["title"] == ["The Mac", "10 min around 14:59"] and old["sensors"] == found["kept"] == ["55°C", "30W", "20%"]
    assert [(m["dot"], m["words"]) for m in old["dots"]] == [(True, "14:59")] * 3
    assert found["left"]["sensors"] == ["75°C", "44W", "97%"] and found["left"]["values"][1:] == ["100 tokens/s", "80 GB"] and found["left"]["marks"] == [None] * 3
    # a sensor moves the others too, and its 10 minutes stay
    assert middle["title"] == ["The Mac now", "Last 10 min"] and middle["sensors"] == ["72°C", "41W", "91%"] and len({m["words"] for m in middle["marks"] + middle["dots"]}) == 1
    assert [m["says"] for m in middle["marks"] + middle["dots"]] == [False] * 3 + [True, False, False]
    assert found["stays"] and found["end"]["marks"] == [None] * 3  # a pointer that does not move does not hide what happens now


def test_the_style_of_the_pointer_is_of_the_charts_only():
    """The class `mark` is the line of the median in the drawing of the tokens: a style with that name moved it out of its place."""
    source = (TOOLS / "scripts/rig-live/index.html").read_text()
    assert [source.count(f"class: '{name}'") for name in ("moment", "mark")] == [1, 1]
    assert len(re.findall(r"\.mark\{", source)) == 1 and ".mark>" not in source


def test_the_title_of_a_chart_keeps_its_height():
    """A value that wraps only when it is long moves the chart away from the pointer, and back, without end."""
    source = (TOOLS / "scripts/rig-live/index.html").read_text()
    assert re.search(r"\.chart h2\{[^}]*white-space:nowrap", source)
    # the longest title and value, "Reading speed" and "last 10,000 tokens/s", need 253 px in one line
    limit = re.search(r"@container \(max-width:(\d+)px\)\{\.chart h2\{flex-direction:column", source)
    assert limit and int(limit[1]) >= 253 and re.search(r"\.chart\{container-type:inline-size", source)


def test_the_parts_of_a_test(page):
    found = page("the_parts_of_a_test")
    parts = found["first"]["parts"]
    assert not found["errors"] and found["first"]["say"] == "Part 2 of 3: Same prompt again" and not found["first"]["charts"]
    assert parts[0] == ["1 min", "New prompt", "Read at 2,000, wrote at 92 tokens/s."]
    assert parts[1][:2] == ["Now", "Same prompt again"] and parts[1][2].endswith("so far.") and parts[2] == ["Next", "Other thing"]
    assert found["alone"] == "charts one-of" and found["none"]


def test_the_types_of_text(page):
    found = page("the_types_of_text")
    alone = found["alone"]
    assert not found["errors"] and alone["none"]
    assert alone["cells"] == [
        ["Text", "Context", "From the cache", "First token", "Answer tokens", "Writing speed"],
        ["Prose in Portuguese", "32K", "95.0%", "1.5 s", "900", "91 tokens/s"],
        ["New-task", "32K", "95.0%", "failed", "", ""],  # a task that the page does not know keeps its name
        ["New prompt", "128K", "none", "10.0 s", "1", ""],
        ["SQL code", "32K", "95.0%", "1.5 s", "1,024", "85 tokens/s"],
        ["Python code", "32K", "95.0%", "1.6 s", "1,024", "83 tokens/s"],
        ["New prompt", "32K", "none", "30.0 s", "1", ""]]
    # The engine gives no speed, so the charts have those of the records.
    assert alone["charts"] == [False, "charts"] and alone["values"][:2] == ["last 900 tokens/s", "last 91 tokens/s"]
    # A line for the time of each new prompt, and a gap in the writing while the model reads the next one.
    assert alone["lines"][:2] == ["MhLMhL", "MhLMh"]
    assert found["mac"] == [False, "charts"]
    assert found["live"][:2] == ["last 500 tokens/s", "last 44 tokens/s"]  # an engine that tells its speeds: the records do not replace them


def test_a_step_with_no_server(page):
    found = page("a_step_with_no_server")
    assert not found["errors"] and found["alone"] == {
        "charts": [False, "charts one-of"], "memory": "42 GB", "name": "Memory",
        "none": "This step uses no model server. It has no result yet that this page can read."}
    assert found["server"] == {"charts": [False, "charts"], "memory": "42 GB", "name": "Speed", "none": "No measurement has finished yet."}


def test_the_runs_of_decode_profile(page):
    found = page("the_runs_of_decode_profile")
    assert not found["errors"] and found["tables"] == 1 and found["none"] and not found["section"]
    assert found["caption"].startswith("Time of one writing step, in milliseconds.")
    assert found["head"] == ["What ran", "1 token", "4 tokens"]
    assert found["rows"] == [["oq base", "12.50", "22.90, mean of 2"], ["oq all", "", "failed"]] and found["bad"] == "bad"


def test_the_steps_of_decode_profile(page):
    found = page("the_steps_of_decode_profile")
    first, more, four = found["first"], found["more"], found["four"]
    assert not found["errors"] and found["groups"][0] == "oQ4e" and not found["part"]
    assert first["lanes"] == [["No change", "22.00 ms", "reference", "74 tokens/s", 3], ["All changes", "17.77 ms", "−19.2%", "91 tokens/s", 2]]  # the reference is first
    assert "checks 2 tokens at the same time: the next one, and 1 guess of the one after it" in first["what"] and "how long one step takes" in first["what"]
    assert first["how"] == ["A dot is one step", "The black line is the mean", "The change", "Tokens each second"]
    assert "only one run" in first["limits"][0] and "not the speed of a real answer" in first["limits"][1] and "starts at 17 ms" in first["limits"][2]
    assert more["lanes"][0][1] == "22.50 ms" and more["lanes"][0][-1] == 6 and more["lanes"][2] == ["PR 1", "failed", "", "", 0]
    assert "1 to 2 runs" in more["limits"][0] and more["pressed"] == [["2 tokens", "true"], ["4 tokens", "false"]]
    assert four["pressed"][1] == ["4 tokens", "true"] and "3 guesses" in four["what"] and "has no result with 4 tokens" in four["limits"][0]
    assert four["lanes"][1] == ["All changes", "22.32 ms", "94 tokens/s", 2]  # with no reference there is no column of changes
    assert found["counted"][0].startswith("5 runs ended so far.") and found["named"] == ["Run 3 of 4 is in progress: oQ4e, PR 1, 2 tokens. It shows here when it ends.", ["old", "old", "now", ""]]
    assert found["old"] == [True, 1]  # a record with no steps has only the table


def test_the_predictions_of_each_change(page):
    found = page("the_predictions_of_each_change")
    end, now, first, over = (found[name] for name in ("end", "now", "first", "over"))
    assert not found["errors"] and end["names"] == ["How far each change moves the predictions", "Predictions", "How far each change moves the predictions"]
    assert end["lanes"] == [["No change, smaller parts", "1.0×", "0.0017", "255 of 258", "40.0%"], ["PR 1706", "identical", "0", "258 of 258", ""],
                            ["State in BF16", "1.3×", "0.0022", "253 of 258", "52.8%"]]  # the noise is first, and a bar has no width when nothing moved
    assert end["found"] == ["found", "Both changes are within the limit."] and end["limit"] == "80.0%" and end["ticks"] == ["0", "1×", "limit 2×"]
    assert "at 258 places" in end["what"] and "with the change and without it" in end["what"] and end["how"][2] == "The line is the limit, 2×"
    assert "not a test of quality" in end["limits"][0] and "Do not rank" in end["limits"][1]
    assert now["lanes"][2:] == [["State in BF16", "running", "", "", ""], ["Neural Engine", "not yet", "", "", ""]]
    assert now["found"][1] == "1 of 3 changes ended, within the limit." and now["runs"] == ["Run 3 of 4 is in progress: State in BF16. It shows here when it ends.", ["old", "old", "now", ""]]
    assert [lane[1] for lane in first["lanes"]] == ["not yet"] * 4 and first["found"] is None and first["limit"] is None  # the limit comes with the first record
    assert first["runs"][0] == "In progress: GPU alone. The other runs are compared with it." and not first["limits"]
    assert over["found"] == ["found over", "1 of 2 changes is above the limit: State in BF16."] and over["lanes"][2][1] == "3.7×" and over["over"] == 1
    assert found["failed"]["lanes"][2][1] == "failed" and found["failed"]["found"] == ["found over", "1 of 2 changes has no result. The other is within the limit."]


def test_the_rows_of_runs_do_not_change_the_lanes_of_the_engine():
    """The two have the class `lane`. A rule of the rows with no `.lanes-of` made the squares of a live request half as wide."""
    css = (TOOLS / "scripts/rig-live/index.html").read_text().split("/* The runs of decode-profile (profile.js)", 1)[1].split("\n.charts{", 1)[0]
    selectors = [one.strip() for rule in re.findall(r"([^{}]*)\{", css.split("*/", 1)[1]) for one in re.split(r",(?![^(]*\))", re.sub(r"/\*.*?\*/", "", rule))]
    assert [one for one in selectors if re.search(r"\.(lane|dots|ticks|reference)\b", one) and not re.match(r"\.(lanes-of|moves)\b", one)] == []


def test_the_predictions_with_no_noise_have_only_a_table(page):
    found = page("the_predictions_with_no_noise")
    assert not found["errors"] and found["hidden"] and found["head"] == ["What ran", "Distance (KL)", "Same first choice"]
    assert found["rows"] == [["gsq turbo", "failed", ""], ["gsq st16", "0.0022", "253 of 258"]] and found["after"] == [False, "Writing steps"]  # a step of decode-profile has its own name again


def test_the_predictions_in_a_recording(page):
    """A recording shows a run only after its time."""
    found = page("the_predictions_in_a_recording")
    assert not found["errors"] and [lane[1] for lane in found["lanes"]] == ["1.0×"] and found["found"] is None


def test_the_pause_after_the_types_of_text(page):
    assert page("the_pause_after_the_types_of_text")["result"] == "Read a new prompt at 1,000 tokens/s and wrote at 85 tokens/s."


def test_the_step_after_a_pause(page):
    found = page("the_step_after_a_pause")
    assert found["waits"][0].startswith("Next: MMLU.") and found["waits"][1:] == ["Benchmark Campaign: Short", True]
    assert found["between"] == "Waits for its next test"


def test_the_light_beside_live(page):
    found = page("the_pulse")
    assert found["first"]["pulse"] and found["back"]["pulse"]
    assert not found["old"]["pulse"] and found["ended"]["mode"] == "Nothing runs now" and not found["ended"]["pulse"]
    assert found["quiet"] and found["again"]


def test_the_line_below_the_title_keeps_its_height(page):
    """The model stays in the title between two requests, and the words that change have a line of their own with a reserved height."""
    found = page("the_line_below_the_title")
    assert not found["errors"]
    for now in (found["during"], found["gap"]):
        assert now["say"].startswith("Flash-Next Swift 1.5 ") and "Flash-Next" not in now["sub"]
        assert now["own"][0] == "now" and " in." in now["own"][1]
    assert found["gap"]["say"] == "Flash-Next Swift 1.5 has no large request now" and "in this state." in found["gap"]["own"][1]


def test_the_title_before_the_first_question(page):
    """bench2.py takes some seconds to send the first question, and the model has nothing to do until then."""
    found, name = page("before_the_first_question"), "Flash-Next Swift 1.5"
    assert not found["errors"]
    assert found["first"] == f"{name} is ready. The test prepares its first question"
    assert found["resumed"] == f"{name} is ready. The test prepares its next question"  # the test goes on and has answers
    assert found["asked"] == f"{name} is reading question 4 of 6"
    assert found["other_test"] == f"{name} has no large request now"  # with no live text, the page cannot know it
    assert found["request"] == f"{name} is writing one answer"


def test_the_head_names_the_model_that_runs(page):
    found = page("the_head_names_the_model")
    assert not found["errors"]
    small, wide, name = found["small"], found["wide"], "Flash-Next Swift 1.5 + Heretic v2 LoRA"
    assert small["say"] == wide["say"] == f"{name} is reading question 4 of 6"
    # The phases say how many questions there are. On a small screen they are lower on the page. The right answers are with the map.
    assert small["sub"].startswith("LiveCodeBench hard, 100 problems, round 2. ") and small["sub"].endswith("3 of 6 questions answered.")
    assert wide["sub"].startswith("LiveCodeBench hard, round 2. ") and "answered" not in wide["sub"] and " in." in wide["sub"]
    assert wide["button"] == [False, "Model details", "false"] and wide["more"] is None
    assert found["open"]["button"] == [False, "Model details", "true"]
    rows = dict(found["open"]["more"])
    assert rows["LoRA"].startswith("Heretic v2, someone/heretic @ c6bd0c1") and rows["Engine"] == "Splash 1.9.2" and rows["Quantization"] == "GGUF IQ4_XS, n-gram table Q8_0"
    assert rows["Memory after loading"] == "71.1 GB" and rows["Draft model"] == "DFlash2, incoai/Fast-DFlash2 @ a22a174" and rows["Thinking effort"] == "xhigh"
    assert found["shut"]["more"] is None and found["shut"]["button"][2] == "false"
    assert found["load"]["say"] == f"Loading {name}" and found["load"]["sub"].startswith("LiveCodeBench hard, round 2. ")
    assert found["cooldown"]["say"] == "Cooling down before the next step" and found["cooldown"]["button"][:2] == [False, "Last model: details"]
    assert dict(found["trial"]["more"]) == {"Quantization": "Q2_0"}  # only what the page knows
    assert found["opening"]["button"][0] and found["opening"]["more"] is None and found["none"]["button"][0]


def test_a_step_whose_title_is_not_its_model_still_has_it_in_the_title(page):
    found = page("the_name_of_the_model_in_a_step_with_another_name")
    assert found["say"] == "Fast is writing one answer" and found["sub"].startswith("Two sessions of 256K. ") and not found["errors"]


def test_the_sides_of_the_campaign_are_at_the_top(page):
    found = page("the_sides_at_the_top")
    assert not found["errors"] and found["none"] is found["one_model"] is None
    running, texts = found["running"], lambda name: [side[2] for side in found[name]["sides"]]
    assert running["says"].startswith("Competing models") and texts("running") == ["Qwen4 baseQ8_K_XL", "FastIQ4_XSrunning now"]
    assert [side[0] for side in running["sides"]] == ["", "here"] and running["table"] is None
    assert [side[1] for side in running["sides"]] == ["--side:var(--side-1)", "--side:var(--side-2)"]
    rows = {row[0]: row[1:] for row in found["open"]["table"]}
    assert rows["Quantization"] == ["GGUF Q8_K_XL", "GGUF IQ4_XS, n-gram table Q8_0"] and rows["Thinking effort"] == ["high", "xhigh"]
    assert rows["Engine"] == ["Splash 1.9.2"] and rows["LoRA"] == ["None"]  # the same in both, so it has one value
    assert found["outside"]["says"].endswith("The current phase is not part of this comparison. It tests Fast + Heretic v2 LoRA.")
    assert not any(side[0] for side in found["outside"]["sides"])
    assert texts("loading")[1].endswith("loading now") and texts("last")[1].endswith("ran last") and "not part" not in found["last"]["says"]


def test_the_sides_are_the_versions_of_an_engine(page):
    found = page("the_sides_at_the_top")
    assert found["engines"]["says"].startswith("Competing engines") and "both with Fast" in found["engines"]["says"]
    assert [side[2] for side in found["engines"]["sides"]] == ["Splash 1.8.2", "Splash 1.9.2running now"]
    rows = {row[0]: row[1:] for row in found["engines_open"]["table"]}
    assert rows["Engine"] == ["Splash 1.8.2", "Splash 1.9.2"] and rows["Memory after loading"] == ["Not recorded", "71.1 GB"]
    unknown = found["engine_not_known"]  # an old index does not say the version, so the page does not guess
    assert not any(side[0] for side in unknown["sides"]) and "not part" not in unknown["says"]


def test_a_campaign_that_gives_no_sides_shows_the_models_that_ran(page):
    found = page("the_sides_at_the_top")
    assert found["no_sides"]["says"].startswith("Fast") and [side[2] for side in found["no_sides"]["sides"]] == ["FastIQ4_XSrunning now", "Qwen4 baseQ8_K_XL"]
    assert found["no_pack"]["sides"][0][2] == "new-one" and "Compare" not in found["no_pack"]["says"]  # no pack in the catalog, so nothing to compare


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
    assert found["now"] == {"squares": 4 * 36 + 17 + 36 + 36 + 4, "open": 0, "full": 600 + 27} and found["key"][2] == "Written, 2 tokens each"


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
    assert found["key"][2] == "Written, 50 tokens each" and 460 <= found["full"] <= 640 * 4 and not found["errors"]


def test_a_step_that_ended_has_no_open_request(page):
    found = page("ended_step")
    assert found["lane"] == "Finished" and found["moved"] == 0 and not found["errors"]


def test_a_question_with_no_answer_and_a_scenario(page):
    found = page("no_answer_and_scenarios")
    assert not found["errors"] and found["question"]["score"] == "3 of 6 questions answered: 1 right, 0 wrong, 1 with no answer, 1 not graded."
    assert found["question"]["filter"] == "Wrong or no answer 1" and len(found["question"]["row"]) == 1
    assert found["table"] == [["TC-03", "no answer"], ["TC-02", "wrong, right in part"], ["TC-01", "right"]]
    assert "3 scenarios done, 1 right." in found["sub"] and found["list"]  # the list of questions is only for questions


def test_the_scenarios_of_a_test_that_runs(page):
    """The page knows how many scenarios the test has and which ones are right, but not their tokens."""
    found = page("scenarios_from_the_log")
    assert not found["errors"] and "2 of 112 scenarios done, 1 right." in found["sub"]
    assert found["phase"] == ["Phase 1, Two sessions of 256K: Live, 2 of 112 scenarios. 1 right, 1 wrong, of 112", {"right": 1, "wrong": 1},
                              ["1 right", "1 wrong"], ["2% done", "left:2%;transform:translateX(-2%)"]]
    assert found["rows"] == [["TC-02", "wrong", "", "", "", "45 s"], ["TC-01", "right", "", "", "", "45 s"]]


def test_a_quality_test_shows_its_progress(page):
    found = page("a_test")
    assert found["score"] == "3 of 6 questions answered: 1 right, 1 wrong, 1 not graded." and not found["errors"]
    assert found["sub"].endswith("3 of 6 questions answered.") and found["bar"] == {"right": 17, "wrong": 17, "done": 17} and found["measured"] is True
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
    assert [name for _, name, _ in think["stages"]] == ["Read", "Thinking", "Answer", "Check"] and think["start"] == "Is 4 odd?"
    assert (write["state"], write["answer"], write["reply"]) == ("Writing the answer", "<p><strong>No</strong></p>", False)
    assert done["state"] == "Finished" and [kind for kind, *_ in done["stages"]] == ["done"] * 3 + ["later"]
    assert (after["state"], after["thinking"], after["reply"], found["name"]) == ("Reading the question", "", True, "5. Problem 5")


def test_a_recording_shows_its_text_at_each_time(page):
    found = page("the_text_of_a_recording")
    assert not found["errors"] and len(found["urls"]) == 2 and found["before"] and found["start"]
    first, second = (float(url.split("&t=")[1]) for url in found["urls"])
    assert found["urls"][0].startswith("/api/texts?campaign=alpha&step=b1&t=") and 98 < second - first <= 100  # the next part comes before its time
    assert found["read"]["stages"] == [["on", "Read", "10 of 20 tokens"], ["later", "Thinking", ""], ["later", "Answer", ""]]
    assert found["read"]["question"] == "<p>Is 1 odd?</p>" and found["read"]["title"] == "Reading question 1"
    assert found["part"] == found["back"] == "one two "  # a word comes in whole, and the text goes back with the time
    assert (found["think"]["thinking"], found["think"]["title"], found["think"]["class"]) == ("one two three four", "Thinking about question 1", "think")
    assert found["lane"][3].endswith("tokens written")  # the request in the engine is too short for the list, and the record has its tokens
    assert found["write"]["answer"] == "<p><strong>Yes</strong></p>" and found["write"]["class"] == "write"
    assert found["done"]["stages"] == [["done", "Read", "20 tokens"], ["done", "Thinking", "28 tokens"], ["done", "Answer", "11 tokens"]]
    assert found["failed"]["title"] == "Question 2 got no answer" and "did not load" in found["failed"]["question"]
    assert found["waits"]["title"] == "Question 2 got no answer" and not found["waits"]["hidden"]
    assert (found["next"]["title"], found["next"]["question"], found["name"], found["asked"]) == ("Thinking about question 3", "<p>Is 3 odd?</p>", "Question 3", 2)


def test_a_recording_stops_while_a_person_reads_its_text(page):
    found = page("a_recording_stops_while_a_person_reads")
    assert not found["errors"] and found["held"][:3] == [False, "Follow again", "Play"] and found["held"][3] == "one two three four"
    assert found["follows"][:3] == [True, "Pause to read", "Pause"] and found["moved"] == pytest.approx(1)
    assert found["plays"] == [True, "Pause to read", "Pause"] and found["seeks"] == [False, "Pause to read", "Play", ""]


def test_a_part_of_the_text_that_does_not_come_is_asked_again(page):
    found = page("a_part_of_the_text_that_does_not_come")
    assert not found["errors"] and found["first"] == [1, True] and found["then"] == [False, "one two three four"]
    assert found["left"] and found["aborted"]  # the page is live again


def test_a_recording_with_no_text_asks_for_none(page):
    found = page("a_recording_with_no_text")
    assert (found["asked"], found["hidden"], found["errors"]) == (0, True, [])


def test_an_open_question_has_its_thinking(page):
    found = page("the_thinking_of_a_question")
    assert '<details class="thought"><summary>Thinking, 1,234 tokens</summary><pre>a &lt;b>c</pre></details><h3>Answer</h3>' in found["texts"]
    assert found["closed"] is None and found["open"] == "" and not found["errors"]  # it stays open when the texts are drawn again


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
    assert not found["errors"] and found["stages"] == [["done", "Read", "200 tokens"], ["done", "Thinking", "≈60 tokens"], ["on", "Answer", "≈40 tokens"], ["later", "Check", ""]]
    assert not found["work"] and not found["engine"] and found["when"] and found["lanes"] == 1  # the stages are the title of the drawing
    assert found["now"] == {"squares": 4 * 2 + 2, "open": 30, "full": 20}  # 64 tokens for each square, the strip of the dots and the line of the median
    assert found["marks"] == ["part read", "part think", "part write", "part check"] and not found["key"]  # the stages are the legend too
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
    assert not found["errors"] and found["usual"] == ["Written, 2 tokens each", 500]
    assert found["start"][0] == "Written, 10 tokens each" and 550 < found["middle"] < found["start"][1] <= 640 and found["end"] == 550  # the strip gets narrower slowly
    assert found["sizes"][:480] == [1.7] * 480 and found["sizes"][-1] == 2.8  # the front of the answer is thick


def test_a_recording_shows_the_thinking_that_the_record_tells(page):
    found = page("the_thinking_of_a_recording")
    assert not found["errors"]
    thinking, answer, written = "Thinking, 1 token each", "Answer, 1 token each", "Written, 1 token each"
    assert found["thinks"] == [40, 0, False, thinking, answer] and found["answers"] == [60, 30, False, thinking, answer]
    assert found["ended"][:2] in ([60, 40], [0, 0])  # the lane is free, or it keeps the request that ended
    assert found["no_thinking"] == [0, 100, False, thinking, answer]
    assert found["not_known"] == [0, 100, False, thinking, written]  # the full dots can have thinking in them


def test_the_dots_of_a_recording_keep_their_size(page):
    found = page("the_dots_of_a_recording")
    assert not found["errors"] and len(set(found["keys"])) == 1 and found["keys"][0] == "Written, 50 tokens each"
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


def test_an_answer_that_was_not_measured_to_its_end_is_not_in_the_median(page):
    found = page("answers_with_no_exact_end")
    assert not found["errors"] and found["mark"] == "Median of this step: 300 tokens"
    assert found["out"] == ["at least 40 tokens written", "answer not measured", "500 tokens written"]


def test_the_reading_of_a_question_fills_the_squares(page):
    found = page("the_reading_of_a_question")
    assert not found["errors"] and found["stages"] == [["on", "Read", "100 of 400 tokens"], ["later", "Thinking", ""], ["later", "Answer", ""], ["later", "Check", ""]]
    assert found["class"] == "read" and found["start"] == "Is 4 odd?"
    assert found["now"]["squares"] == 7 + 1 + 2  # with the strip and the median: the list of requests does not have this small prompt yet


def test_the_squares_are_full_when_the_text_says_that_the_model_thinks(page):
    found = page("the_text_is_before_the_engine")
    assert not found["errors"] and found["before"] == [10 + 2, "Each square is 64 tokens. Each dot is 2 tokens. The line is the median of this test: 900 tokens."]  # with the strip and the median
    stages, now, scale = found["thinks"]
    assert stages == [["done", "Read", "640 tokens"], ["on", "Thinking", ""], ["later", "Answer", ""], ["later", "Check", ""]]
    assert now == found["listed"] == {"squares": 2 * 10 + 2, "open": 0, "full": 0}  # each square has its blue part. Three characters are not one token
    assert scale.startswith("Each square is 64 tokens, and a pale one came from the cache.")


def test_the_dots_go_with_the_live_text(page):
    found = page("the_dots_go_with_the_text")
    assert not found["errors"]
    assert found["reads"] == {"open": 0, "full": 0, "stages": [["later", ""], ["later", ""]]}
    assert found["first"] == {"open": 54, "full": 0, "stages": [["on", "≈108 tokens"], ["later", ""]]}  # before the first sample
    assert found["sample"] == {"open": 100, "full": 0, "stages": [["on", "≈200 tokens"], ["later", ""]]}
    assert found["after"] == found["fewer"] == {"open": 150, "full": 0, "stages": [["on", "≈300 tokens"], ["later", ""]]}
    assert found["answer"] == {"open": 140, "full": 35, "stages": [["done", "≈280 tokens"], ["on", "≈70 tokens"]]}
    assert found["ended"] == ["Finished", {"open": 140, "full": 35, "stages": [["done", "≈280 tokens"], ["done", "≈70 tokens"]]}]
    assert found["exact"] == {"open": 140, "full": 30, "stages": [["done", "280 tokens"], ["done", "60 tokens"]]}


def test_a_page_that_comes_late_has_all_the_tokens(page):
    found = page("the_dots_of_a_page_that_comes_late")
    assert not found["errors"] and found["stages"][1] == ["on", "Thinking", "≈11,000 tokens"]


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


def test_each_phase_has_its_number_and_says_what_it_opens(page):
    found = page("the_steps_of_a_live_queue")
    assert not found["errors"] and found["same"] and found["heading"] == "Phases 3 of 5 done, 1 failed"  # a new look keeps the nodes, so a click and the focus stay
    assert [p["name"] for p in found["phases"]] == ["1. HumanEval", "2. Speed probe", "3. GPQA", "4. LiveCodeBench", "5. MMLU"]
    assert [(p["kind"], p["tag"], p["href"]) for p in found["phases"]] == [
        ("blank", "div", None), ("rec", "a", REC("s1")), ("rec", "a", REC("g1")), ("live", "div", None), ("next", "div", None)]
    says = [p["says"] for p in found["phases"]]
    assert says[:3] == ["No recording", "2 recordings, one after the other, 1 failed", "Recording, 10 min"]
    assert says[3].startswith("Live, ") and says[4] == "In the queue"
    assert found["phases"][1]["title"] == f"Phase 2, Speed probe: {says[1]}"
    assert not any(p["tag"] == "a" for p in found["before"])  # no link before the page knows which steps have data
    assert "o recording" not in str(found["before"])
    assert found["band"]["mode"] == "Live" and found["band"]["what"] == "Phase 4 of 5"
    assert found["band"]["back"] is None and found["band"]["engine"] == "In the engine now"

def test_the_recordings_of_a_phase_play_one_after_the_other(page):
    found = page("the_recordings_of_a_phase")
    first, between, second, end, again = (found[name] for name in ("first", "between", "second", "end", "again"))
    assert not found["errors"] and first["clock"].endswith("of 20:00")  # the time of the phase, not of one recording
    assert first["player"] == [["piece now", None, "Title of s1 10 min"], ["piece", REC("s2"), "Title of s2 10 min"]]
    assert between["hash"] == REC("s2") and not between["lost"]  # the old recording stays until the next one is here
    assert second["player"][0][:2] == ["piece old", REC("s1")] and second["play"] == "Pause" and second["clock"].startswith("10:")
    assert end["hash"] == REC("s2") and end["play"] == "Play" and end["clock"] == "20:00 of 20:00"  # the phase ended: it stops
    assert again["hash"] == REC("s1") and again["play"] == "Pause" and again["at"] < 60  # the phase again, from its start
    assert again["added"] == 0  # one phase is one place in the history
    assert found["alone"] == ["seek"]

def test_a_phase_with_the_live_step(page):
    found = page("a_phase_with_the_live_step")
    [running], [test], [waiting] = found["running"], found["test"], found["waiting"]
    assert not found["errors"] and running["says"] == "Live, step 5 of 6. 10 measurements" and running["sign"] == "live"
    assert running["score"] == ["10 measurements", "1 step failed"]  # a failure is always visible
    # The step that waits counts too: 60 of 150 questions, not 60 of 100. The label is at the end of the full part of the bar.
    assert test["bar"] == {"right": 33, "done": 7} and test["score"] == ["50 right", "10 no result yet"]
    assert test["far"] == ["40% done", "left:40%;transform:translateX(-40%)"]
    assert waiting["kind"] == waiting["sign"] == "next" and waiting["says"] == "2 steps, in the queue" and waiting["score"] == [] and waiting["far"] is None

def test_a_phase_shows_its_answers_in_a_bar_and_in_words(page):
    found = page("the_scores_of_the_phases")
    assert not found["errors"]
    old, many, gpqa, live, waits = found["running"]
    assert gpqa["score"] == ["30 right", "10 wrong", "10 no answer"]  # it ended: a question that it did not reach has no answer
    assert gpqa["bar"] == {"right": 60, "wrong": 20, "blank": 20} and gpqa["far"] is None
    assert "30 right, 10 wrong, 10 with no answer, of 50" in gpqa["title"]
    assert live["score"] == ["1 right", "1 wrong", "1 no result yet"] and live["bar"] == {"right": 17, "wrong": 17, "done": 17}
    assert live["far"][0] == "50% done"
    assert many["score"] == ["4 measurements", "1 failed", "1 step failed"]
    assert old["score"] == waits["score"] == [] and waits["bar"] == {} and old["bar"] == {"done": 100}

def test_a_recording_shows_only_the_answers_until_its_time(page):
    _, _, gpqa, live, _ = page("the_scores_of_the_phases")["watching"]
    assert gpqa["score"] == ["1 right", "1 wrong"] and gpqa["bar"] == {"right": 17, "wrong": 17}  # the rest of the bar stays empty
    assert live["score"] == ["2 right"] and live["bar"] == {"right": 50} and live["far"][0] == "50% done"

def test_the_sign_of_a_phase_is_its_state_or_what_the_page_shows(page):
    found = page("the_scores_of_the_phases")
    signs = {when: [phase["sign"] for phase in found[when]] for when in ("running", "watching", "rest")}
    assert signs["running"] == ["ok", "failed", "ok", "live", "next"]
    assert signs["watching"] == ["ok", "failed", "watch", "live", "next"]
    assert signs["rest"] == ["ok", "failed", "ok", "ok", "next"]
    assert "The page shows it" in found["rest"][3]["title"] and found["rest"][3]["open"] and "The page shows it" not in found["running"][3]["title"]

def test_the_play_and_the_time_of_a_phase(page):
    found = page("the_steps_of_a_live_queue")
    assert [phase["go"] for phase in found["phases"]] == ["", "20 min", "10 min", "", ""]  # the time of all the recordings of the phase
    assert found["phases"][1]["score"] == ["1 step failed"]
    assert "4 measurements, 1 failed" in page("the_scores_of_the_phases")["running"][1]["title"]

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
    assert first["band"]["mode"].startswith("Recording of ") and first["band"]["what"] == "Phase 3 of 5"
    assert first["band"]["back"] == ["Go to live", "#"] and first["band"]["engine"].startswith("In the engine at ")
    watch, live = first["phases"][2], first["phases"][3]
    assert (watch["kind"], watch["tag"], watch["sign"]) == ("watch", "div", "watch") and "You are watching" in watch["says"]
    assert (live["kind"], live["href"], live["go"]) == ("live", "#campaign=alpha", "Go to live")  # the step that runs stays marked, and it is the way back
    assert first["list"]["live"][0][:2] == ["a", "#campaign=alpha"] and first["list"]["rows"][0][0] == "recording watch"


def test_a_recording_follows_the_state_of_the_campaign(page):
    found = page("the_steps_during_a_recording")
    assert found["urls"] == ["/api/state?campaign=alpha"] and found["more"] == 0
    assert (found["second"]["phases"][3]["kind"], found["second"]["phases"][3]["href"]) == ("rec", REC("b1"))
    assert found["second"]["band"]["back"] == ["Back to the campaign", "#campaign=alpha"]


def test_nothing_runs(page):
    found = page("the_steps_when_nothing_runs")
    assert not found["errors"] and found["alone"] == {"mode": "Nothing runs now", "campaign": "Benchmark Campaign: Splash 1.7.7 against 1.6.1", "what": "",
                                                      "back": ["All Benchmark Campaigns", "#campaigns"],
                                                      "engine": "In the engine at the end of LiveCodeBench"}
    assert [phase["kind"] for phase in found["phases"]] == ["blank", "rec", "rec", "rec", "next"]
    assert found["phases"][4]["says"] == "Not started" and found["list"]["live"] == []
    assert found["other"]["mode"] == "This campaign does not run now" and found["other"]["back"] == ["Go to live", "#"]


def test_a_long_list_of_recordings_is_short_at_first(page):
    found = page("a_queue_with_many_recordings")
    assert len(found["few"]["rows"]) == 6 and found["few"]["words"] == "Show all 12 recordings" and found["few"]["all"] is False
    assert len(found["every"]["rows"]) == 12 and found["every"]["words"] == "Show fewer" and not found["errors"]


def test_the_words_of_a_check(page):
    found = page("the_words_of_a_check")
    assert not found["errors"] and found["words"] == [
        ["Checking", "Test 12 of 44", None, []],
        ["Checking", "The result comes when the check ends.", None, []],  # no number of tests
        ["Right", "It passed all 43 tests.", None, []],
        ["Right", None, None, []],  # no number of tests
        ["Wrong", "Test 33 of 44 gave another output.", None, [["Input", "<b>1 & 2"], ["Expected", "9"], ["The program gave", "10"]]],
        ["Wrong", "Test 33 of 44 gave another output.", None, [["Input", "1"], ["One right output", "9"], ["The program gave", "Nothing"]]],
        ["Wrong", "The program stopped with an error in test 1 of 24.", None, [["Input", "1"], ["Expected", "9"], ["Error", "TypeError: x"]]],
        ["Wrong", "The program stopped with an error.", None, [["Error", "AssertionError"]]],  # HumanEval
        ["Wrong", "Test 7 of 40 took too long.", None, [["Input", "1"], ["Expected", "9"]]],
        ["Wrong", "It chose B, and the right answer is D.", None, []],
        ["Wrong", "It gave another answer.", None, [["Expected", "4"], ["The answer", "5"]]],
        ["Wrong", "The answer has no code.", None, []],
        ["Wrong", "The answer has no result.", None, []],
        ["Wrong", "The answer reached the token limit.", None, []],
        ["Wrong", "Test 33 gave another output.", "This test did not save the input and the output.", []],  # code fail_test32:mismatch
        ["Wrong", "Test 1 took too long.", "This test did not save the input and the output.", []],
        ["Wrong", "The program stopped with an error in test 1.", "This test did not save the input and the output.", []],
        ["Wrong", "It chose B, and the right answer is D.", None, []],  # code wrong(exp=D,got=B)
        ["Wrong", "The answer reached the token limit.", None, []],  # code truncated
        ["Wrong", "The answer has no code.", None, []],
        ["Wrong", "The answer has no result.", None, []],  # code no_boxed
        ["Wrong", "The answer has no result.", None, []],  # code wrong(exp=C,got=?)
        ["Wrong", "This question has no tests.", None, []],  # code no_tests
        ["Wrong", "The test does not name the function to call.", None, []],  # code no_fn_name
        ["Wrong", "This test did not save the reason.", None, []],
        ["Not graded", "This test gives no grade to this answer.", None, []],
        ["No answer", "The model reached the token limit before the first text of its answer.", None, []],
        ["Failed", "The request to the model failed.", None, []]]


def test_when_the_line_is_there(page):
    found = page("when_the_line_is_there")
    assert not found["errors"]
    assert found["first"]["whose"] is None and found["first"]["sentence"] == "The first result comes when the answer to question 1 is complete."
    assert found["checking"]["whose"] == "Last" and found["checking"]["bar"] and found["checking"]["name"] == "4. Problem 4"
    assert found["wrong"]["whose"] == "Last" and not found["wrong"]["bar"] and found["said"] == "4. Problem 4. Wrong: test 33 of 44 gave another output"
    assert [found[k]["hidden"] for k in ("first", "checking", "wrong", "only_failed", "rig_pause")] == [False] * 5
    # Records with no grade, the same with a check that has no number of tests, tool-eval-bench, a probe, a pause between two tests and a recording.
    assert [found[k]["hidden"] for k in ("ungraded", "ungraded_checking", "case", "probe", "pause", "recording", "not_live")] == [True] * 7
    assert found["left"]["hidden"] and not found["left"]["checked"]  # at once, before the recording is here
    assert found["wrong"]["checked"] and not found["ungraded"]["checked"]


def test_the_check_is_the_fourth_stage(page):
    found = page("the_check_is_the_fourth_stage")
    assert [found[k][3] for k in ("think", "checking", "over")] == [["later", "Check", ""], ["on", "Check", "12 of 44"], ["done", "Check", "33 of 44"]]
    assert found["marks"][3] == "part check" and len(found["ungraded"]) == 3
    assert found["plain"][3] == ["done", "Check", ""] and found["none"][3] == ["later", "Check", ""]  # no number of tests, and no answer to check


def test_what_a_screen_reader_hears(page):
    found = page("what_a_screen_reader_hears")
    assert not found["errors"] and found["result"] == ["4. Problem 4. Wrong: test 33 of 44 gave another output"]
    assert [found[k] for k in ("there", "named", "checking", "more", "again")] == [[]] * 5  # only a result that arrives has words
    assert found["next_step"] == [""] and found["first"] == ["1. Problem 1. Right"] and found["later_step"] == [""]


def test_the_stage_changes_only_with_its_state(page):
    found = page("the_stage_that_does_not_change")
    assert not found["errors"] and found["times"] == 0 and found["stage"] == ["on", "Check", "12 of 44"]


def test_a_result_comes_after_its_tests(page):
    found = page("a_result_comes")
    counts = [int(s.split()[1]) for s in found["sentences"] if s.endswith("of 44")]
    assert not found["errors"] and counts == sorted(counts) and len(set(counts)) >= 3 and found["took"] <= 2
    assert found["words"] == ["Checking", "Wrong"]                       # each word one time, in this order
    assert found["titles"] == ["Checking the answer to question 4", "Question 4 is wrong"]
    assert set(found["scores_before"]) == {"3 of 6 questions answered: 1 right, 1 wrong, 1 not graded."}
    assert found["score_after"] == "4 of 6 questions answered: 1 right, 2 wrong, 1 not graded."
    before, after = found["before"], found["after"]  # two pictures, one after the other: everything changes in the same one
    assert (before["contents"], after["contents"]) == ("1 right, 1 wrong", "1 right, 2 wrong") and (before["state"], after["state"]) == ("", "Wrong")
    assert before["sub"].endswith("3 of 6 questions answered.") and after["sub"].endswith("4 of 6 questions answered.")  # the count is with the map
    assert found["stages"][-1] == "done,Check,33 of 44" and all(s.startswith("on,Check,") for s in found["stages"][:-1])


def test_a_result_that_was_there_does_not_play(page):
    found = page("a_result_that_was_there")
    assert found["first"] == ["Wrong", "Test 33 of 44 gave another output."] and found["later"] == ["Wrong"] and not found["errors"]


def test_the_next_question_can_start_at_once(page):
    found = page("the_next_question_starts_at_once")  # its `start` comes in the same update as the result of question 4
    assert found["words"] == ["Checking", "Wrong"] and found["score_after"].startswith("4 of 6") and found["title"] == "Reading question 5"
    assert found["titles"] == ["Reading question 5"] and not found["errors"]


def test_less_motion_shows_the_result_at_once(page):
    found = page("a_result_with_less_motion")
    assert found["words"] == ["Wrong"] and found["scores"] == ["4 of 6 questions answered: 1 right, 2 wrong, 1 not graded."] and not found["errors"]


def test_the_tests_of_a_check_come_in_one_after_the_other(page):
    found = page("the_tests_of_a_check_come_in")
    assert not found["errors"] and found["two"][-1] == "Test 2 of 44" and found["ten"][-1] == "Test 10 of 44"
    assert found["ten"][:2] == ["Test 4 of 44", "Test 6 of 44"]  # at least 8 tests in a second
    assert found["last"] == ["Checking", "Right"] and found["score"] == "4 of 6 questions answered: 2 right, 1 wrong, 1 not graded."


def test_a_result_waits_for_the_last_words_of_the_answer(page):
    found = page("a_result_after_the_last_words")
    assert not found["errors"] and found["at_the_count"] == 1499 and found["words"] == ["Checking", "Wrong"]  # the text has a space at its end
    assert found["titles"][-3:] == ["Writing the answer to question 4", "Checking the answer to question 4", "Question 4 is wrong"] and found["stage"] == ["later", "Check", ""]


def test_a_result_does_not_play_late(page):
    found, score = page("a_result_in_the_background"), "4 of 6 questions answered: 1 right, 2 wrong, 1 not graded."
    assert not found["errors"] and found["half"] == "Checking"
    assert found["whole"] == found["rest"] == {"words": ["Wrong"], "scores": [score], "said": ""}
    lost = page("a_result_after_a_lost_connection")
    assert lost["words"] == ["Wrong"] and lost["said"] == "" and not lost["errors"]


def test_a_result_with_no_live_text_shows_at_once(page):
    found = page("a_result_with_no_live_text")
    assert not found["errors"] and found["words"] == ["Wrong"] and found["scores"] == ["4 of 6 questions answered: 1 right, 2 wrong, 1 not graded."]
    assert found["said"] == ["4. Problem 4. Wrong: test 33 of 44 gave another output"]


def test_a_result_with_no_line_counts_at_once(page):
    found = page("a_pause_during_a_result")
    assert not found["errors"] and found["before"].startswith("3 of 6") and found["after"].startswith("4 of 6") and found["hidden"]


@pytest.mark.parametrize("scenario", ["a_check_that_goes_away", "a_check_that_goes_away_with_its_step"])
def test_an_old_result_is_said_only_one_time(page, scenario):
    found = page(scenario)
    assert found["during"] == ["Checking", "Test 3 of 44"] and found["words"] == ["Wrong"] and not found["errors"]
    assert found["said"] == [] and found["comes"] == 0 and found["scores"] == ["4 of 6 questions answered: 1 right, 2 wrong, 1 not graded."]


def test_a_result_can_come_before_its_record(page):
    found, score = page("a_result_before_its_record"), "{} of 6 questions answered: 1 right, {} wrong, 1 not graded."
    assert found["before"] == [["Checking", "Wrong"], [score.format(3, 1)]] and not found["errors"]
    assert found["after"] == [["Wrong"], [score.format(4, 2)]]  # the counts wait for the record, and the result does not play again


def test_the_reason_of_the_record_does_not_play_the_result_again(page):
    score = "4 of 6 questions answered: 1 right, 2 wrong, 1 not graded."
    found = page("the_record_says_why")
    assert found["before"] == ["Checking", "Wrong"] and found["after"] == ["Wrong"] and found["scores"] == [score] and not found["errors"]
    assert found["sentence"] == "This question has no tests." and len(found["first"]) == 1 and found["said"] == [] and found["comes"] == 0
    quick = page("the_record_says_why_at_once")
    assert quick["before"] == ["Checking"] and quick["after"] == ["Checking", "Wrong"] and quick["scores"][-1] == score and not quick["errors"]
    assert quick["sentence"] == "This question has no tests." and quick["said"] == ["4. Problem 4. Wrong: this question has no tests"]


def test_a_question_that_does_not_load_does_not_hold_the_result(page):
    found, score = page("a_question_that_does_not_load"), "{} of 6 questions answered: 1 right, {} wrong, 1 not graded."
    assert found["words"] == ["Checking", "Wrong"] and found["scores"] == [score.format(3, 1), score.format(4, 2)] and not found["errors"]
    assert 5 < found["took"] <= 10 and "did not load" in found["asked"] and found["thinking"] == "one"
    assert found["after"] == [["Wrong"], [score.format(4, 2)], ["Question 4 is wrong"]] and found["said"] == [] and "Is 4 odd?" in found["question"]


def test_a_test_with_no_grade_says_so(page):
    found = page("a_test_with_no_grade")
    assert found["sub"].endswith("3 of 6 questions answered, 3 not graded.") and found["contents"] == "3 not graded" and not found["errors"]


def test_a_check_with_few_facts(page):
    found = page("a_check_with_few_facts")
    assert not found["errors"] and found["words"] == [["It passed the only test.", []], ["The program took too long.", []], ["Test 2 gave another output.", []], ["Test 1 of 44", []]]


def test_the_line_does_not_need_an_engine_with_progress(page):
    found = page("the_check_of_an_engine_that_says_nothing")
    assert not found["errors"] and found["there"] == [False, True, "Wrong"] and found["none"]


def test_the_name_in_the_line_opens_the_question(page):
    found = page("the_name_opens_the_question")
    assert not found["errors"] and found["first"] == [True, 1, True]
    assert found["kept"] == [True, True, True]  # the button stays the same node, so it keeps the focus while the tests run
    assert found["sentence"] == "Test 13 of 44" and found["width"].startswith("29.5")


def test_the_map_of_errors(page):
    found = page("the_map_of_errors")  # 6 questions: right, wrong, not graded, no answer, the one of now, waiting
    assert found["marks"] == ["right", "wrong", "open", "none", "now", "wait"] and found["label"] == "1 right, 1 wrong, of 6 questions"
    assert found["score"] == "1 right, 1 wrong, 1 with no answer, 1 not graded" and found["none"] == [False, ""]
    assert found["tip"] == "2. Problem 2: wrong" and found["opened"] == 2
    assert found["checking"][4] == "now" and found["last"][4] == "wrong last"  # the mark waits for the result
    assert found["of_200"] == 200 and found["of_201"] is None
    assert (found["row_100"], found["row_200"]) == ([100, 50], [200, 50])  # the marks in a row, on a wide screen and on a small one
    assert [tip.split(": ")[1] for tip in found["tips"]] == ["right", "not graded", "no answer", "answering now", "waiting"] and found["gone"]
    assert found["tip_checking"] == "5. Problem 5: checking" and found["tip_last"] == "5. Problem 5: wrong"
    assert found["times"] == 0 and found["same"] and not found["errors"]  # a mark with no change stays as it is


def test_the_map_changes_with_the_score(page):
    found = page("the_map_waits_for_the_result")
    assert found["all"] == ["now,Checking,3,", "wrong last,Wrong,4,Wrong"] and not found["errors"]


def test_the_details_open_with_the_button(page):
    found = page("the_details_open")
    shut, opened = {"open": False, "shows": False, "button": True, "label": "Show the details", "expanded": False, "kept": None}, {"open": True, "shows": True, "button": True, "label": "Hide the details", "expanded": True, "kept": "open"}
    assert not found["errors"] and found["first"] == shut and found["open"] == found["noted"] == found["new_visit"] == opened
    assert found["right"] == {**opened, "shows": False, "button": False}  # a right answer has no details
    assert found["shut"] == {**shut, "kept": "shut"} and found["no_storage"] == [False, True, False]


def test_a_long_sentence_has_the_button(page):
    found = page("a_sentence_that_does_not_fit")
    assert not found["errors"] and (found["fits"], found["cut"], found["open"], found["again"]) == (False, True, True, False)
    assert found["placed"]  # the page opened before the line had a width


def test_the_arrow_keeps_the_focus_of_the_keyboard(page):
    found = page("the_arrow_keeps_the_focus")
    assert not found["errors"] and found["kept"] == ["arrow", "arrow"] and found["cut"] == found["opened"] == "arrow"
    assert found["gone"] == ["open-it", True]  # nothing to open: the focus goes to the name of the question


def test_the_result_says_whose_it_is(page):
    found = page("whose_result_it_is")
    assert not found["errors"] and found["checking"] == "Current" and found["result"] == ["Current", "Wrong"]
    assert found["reads"] == "Current" and found["next"] == ["Previous", "Wrong", "Previous question"] and found["no_text"] == "Last"
    assert found["held"] == "Previous" and found["newer"] == ["Last", "Last question"]
    assert found["none"] == [None, "The first result comes when the answer to question 1 is complete.", False]


def test_an_open_question_has_its_check(page):
    found = page("an_open_question_has_its_check")
    assert "Wrong: test 33 of 44 gave another output" in found["with"] and "&lt;b>1 &amp; 2" in found["with"] and "Grade" not in found["with"]
    assert "Grade: fail_test32:mismatch" in found["without"]
    assert "Wrong: this question has no tests" in found["fault"] and "Grade" not in found["fault"] and "did not save" not in found["fault"]
    assert "Right: it passed all 43 tests" in found["right"] and found["value"].count("Expected") == 1 and not found["errors"]


def test_the_bars_grow(page):
    """A bar and its number grow one time, when a person sees them. New data makes the nodes again and does not start them again."""
    found = page("the_bars_grow")
    before, first, second, third = (found[key] for key in ("before", "first", "second", "third"))
    assert not found["errors"] and before["waits"] == before["of"] == 16 and before["moves"] == []
    assert first["waits"] == 14 and first["moves"] == [[["scaleX(0)", 0]], [["scaleX(0)", -45]], []] and first["places"] == ["0px 0"] * 2
    # The text of the page has the real value during the movement, and the whole of "89.5 of 100" does not move.
    assert before["text"] == first["text"] == second["text"] == found["end"]["text"] == "Flash-Next 89.5 of 100"
    assert first["seen"].endswith(" of 100") and float(first["seen"].split()[0]) < float(second["seen"].split()[0]) < 89.5 and found["end"]["digits"] == 0
    assert second["again"] and second["waits"] == 14 and [len(one) for one in second["moves"]] == [1, 1, 0] and second["moves"][0][0][1] > 200  # it goes on from there
    assert third == {"waits": 14, "moves": [[], [], []], "digits": 0}
    assert found["other"] == 16  # another visit starts them again


def test_the_bars_with_less_motion(page):
    found = page("the_bars_with_less_motion")
    assert found["bars"] == 16 and found["waits"] == found["moves"] == found["digits"] == 0 and not found["errors"]


def test_the_movement_of_a_screen(page):
    found = page("the_movement_of_a_screen")
    assert found["start"] == [""] and found["new_data"] == ["comes"] and not found["errors"]
    assert found["leaves"] == ["comes | leaves"] and found["waits"] == ["comes | leaves, ended"]  # the words of a slow connection show
    assert found["comes"] == ["comes | leaves, ended | comes"] and found["at_once"] == ["comes | leaves, ended | comes | leaves, ended | comes"]


def test_a_live_value_rolls(page):
    found = page("a_live_value_rolls")
    assert not found["errors"] and found["digits"] == 0
    rolls = {name: found[name][0] != found[name][1] for name in ("chart", "zero", "up", "down", "soon", "pointed", "leaves", "words", "still")}
    assert [name for name, moves in rolls.items() if moves] == ["chart", "zero", "up", "down"]
    assert found["end"] == ["1,250 tokens/s", "1,250 tokens/s", 0] and "1,250" < found["up"][1].split()[0] < "1,310"


def test_a_part_that_opens(page):
    """Only a click that opens a part moves it: not the click that closes it, and nothing with less motion."""
    assert page("a_part_that_opens")["marks"] == ["", None, None]


def test_no_movement_changes_the_layout():
    """A movement of a width or of a background makes the browser draw the page again in each picture. On the Mac Studio nothing moves."""
    text = (TOOLS / "scripts/rig-live/index.html").read_text()
    frames = "".join(re.findall(r"@keyframes [\w-]+\{((?:[^{}]*\{[^{}]*\})*)\}", text))
    assert set(re.findall(r"([\w-]+):", frames)) == {"opacity", "transform"}
    assert not re.search(r"transition:[^;}]*\b(width|height|margin|top|left)\b", text)
    assert "body.local *,body.local *::before,body.local *::after{transition:none!important; animation:none!important}" in text


# The notes of the agent

def test_the_notes_of_the_agent(page):
    found = page("the_notes_of_the_agent", zone=noon())
    first, opened, calls, during = (found[k] for k in ("first", "opened", "calls", "during"))
    assert not found["errors"] and found["before"] == [True, True]  # no note: no face, and no empty part
    assert (first["view"], first["unread"], first["label"]) == ("face", "2", "Open the notes of Claude, an AI agent. 2 new")
    assert found["heard"] == ""  # a note from before the page opened does not call
    assert (found["hidden"], found["title"], found["brief"]) == (False, "Notes from Claude", "2 notes") and found["contents"] == ["2 notes"]
    assert found["role"] == "An AI agent starts the tests, follows them and writes these notes. A person approved the plan."
    assert found["list"] == ["Today", "It does not fit. | Phase 1: Two sessions of 256K", "day", "The campaign starts."]
    assert (opened["view"], opened["label"], opened["words"], opened["rows"]) == ("chat", "Close the notes", [4, 4], ["Before the first testThe campaign starts."])
    assert "20 min ago" in opened["text"] and "Two sessions of 256K" in opened["text"] and "A person approved the plan." in opened["text"]
    assert found["stays"] == "chat" and calls["calls"] and calls["view"] == "chat" and calls["words"] == [0, 3]
    assert during["words"] == [3, 3] and during["rows"] == ["Two sessions of 256KRunning nowIt does not fit.", "Before the first testThe campaign starts."] and during["fresh"]
    assert during["heard"] == "Note from Claude, an AI agent: A new one." and during["list"] == "A new one. | Phase 1: Two sessions of 256K"
    assert (found["escape"]["view"], found["escape"]["unread"]) == ("face", None)  # the person saw it
    assert found["twice"] == found["shut"] == found["shade"] == "face"


def test_the_test_of_a_note(page):
    found = page("the_test_of_a_note")
    assert not found["errors"] and found["open"] == [  # the last note is first
        ["exact: s5", "Running now"], ["exact: s4, failed", "2 right, 1 wrong, of 20, in 2 min"],
        ["Speed", "50 → 60 tokens/s. Agent turn, not clear yet"],  # the same words as the phase of the page
        ["exact: s3", "Took 2 min"], ["exact: s2", "6 measurements in 2 min"], ["exact: s2", "6 measurements in 2 min"],
        ["Load", "4 right, 1 wrong, of 5, in 20 s"], ["Before the first test", ""]]
    assert [found[k][1] for k in ("some", "part", "asks")] == ["7 done so far", "2 of 5 parts done so far", "4 of 20 questions done so far"]
    assert found["ended"] == ["exact: s5", "15 right, 5 wrong, of 20, in 2 min"]  # what the test found, also when it ended after the note
    assert found["balloon"] == ["Tools, 1 failed17 right, 6 wrong, of 40, in 3 min"]
    assert found["stopped"][0] == "exact: s5, stopped"  # a test that stopped can run again, so its phase is not done
    assert found["known"] == ["Phase 2: Speed", ""]  # with no times, the phase of the note is all that the page knows
    assert found["none"] is None


def test_a_note_comes_in(page):
    found = page("a_note_comes_in")
    calls, part, whole, closes, old = (found[k] for k in ("calls", "part", "all", "closes", "old"))
    assert (found["start"]["view"], found["start"]["unread"]) == ("face", None)  # the notes from before the page opened are not new
    assert not found["errors"] and calls["calls"] and calls["view"] == "note" and calls["words"] == [0, 5]
    assert found["heard"] == "Note from Claude, an AI agent: It runs again with 64k."
    assert part["talks"] and not part["calls"] and 0 < part["words"][0] < part["words"][1]
    assert whole["words"] == [5, 5] and whole["fresh"] and not whole["talks"] and "It runs again with 64k." in whole["text"] and "All 3 notes" in whole["text"]
    assert found["stays"] == "note" and (closes["view"], closes["unread"], closes["label"]) == ("face", "1", "Open the notes of Claude, an AI agent. 1 new")
    assert (found["again"]["view"], found["again"]["unread"]) == ("face", "1")  # the same note after a new connection is not new
    assert old["view"] == "chat" and not old["fresh"] and found["read"]["unread"] is None


def test_notes_that_come_while_nobody_looks(page):
    found = page("notes_that_come_while_nobody_looks")
    assert not found["errors"] and found["both"]["view"] == "note" and "Two." in found["both"]["text"] and "One." not in found["both"]["text"]
    assert found["closed"]["unread"] == "2" and (found["late"]["view"], found["late"]["unread"]) == ("face", "3")  # an old note opens no balloon
    assert found["opened"]["view"] == "chat" and found["read"]["unread"] is None


def test_a_deleted_note_goes_away(page):
    """Also the words for a screen reader."""
    found = page("a_deleted_note_goes_away")
    assert found["before"][0] == "note" and found["before"][2] is None and "A wrong note." in found["before"][1]
    assert found["after"] == ["face", "", "2 notes", False, None] and found["none"] == [True, True, ""]


def test_a_note_that_a_person_reads_stays_open(page):
    found = page("a_note_that_a_person_reads_stays_open")
    assert not found["errors"] and found["held"]["view"] == found["near"] == "note" and found["left"] == "face"
    assert not found["held"]["fresh"]  # after a minute it is not "Live"


def test_the_first_note_of_a_campaign_comes_in(page):
    found = page("the_first_note_of_a_campaign_comes_in")
    assert not found["errors"] and found["first"]["view"] == "note" and found["title"] == "Notes from Codex" and found["more"] == 0
    assert found["list"] == ["Today", "The campaign starts."]  # with no phase, it says none


def test_the_writers_of_the_notes(page):
    found = page("the_writers_of_the_notes")
    assert not found["errors"]
    names = {"claude": "Claude", "codex": "Codex", "qwen": "Qwen", "opencode": "OpenCode"}
    for agent in (*names, "Hermes", "<b>x</b>", "constructor"):  # a name with no logo is text
        name, one = names.get(agent, agent), found[agent]
        assert one["title"] == f"Notes from {name}" and one["label"] == f"Open the notes of {name}, an AI agent" and one["tags"] == [name]
        assert one["logo"] == (agent in names) and one["rows"] == ["Note 0. | Phase 1: Two sessions of 256K"]
    assert (found["null"]["title"], found["null"]["label"], found["null"]["tags"]) == ("Notes from the AI Agent", "Open the notes of the AI agent", [])
    assert found["two"]["title"] == "Notes from Codex and Claude" and found["two"]["tags"] == ["Codex", "Claude", "Codex"]
    assert found["two"]["rows"][:2] == ["Note 2. | Codex. Phase 1: Two sessions of 256K", "Note 1. | Claude. Phase 1: Two sessions of 256K"]


def test_the_face_goes_away_with_the_campaign(page):
    found = page("the_face_goes_away_with_the_campaign")
    assert not found["errors"] and found["between"][:2] == ["face", False] and found["live"][:2] == ["face", False]
    assert found["closed"] == [None, False, "An AI agent ran the tests, followed them and wrote these notes. A person approved the plan."]
    assert found["index"] is None and found["replay"] == [None, False]


def test_a_note_comes_in_while_a_person_uses_the_rig(page):
    found = page("a_note_in_a_pause")
    assert not found["errors"] and found["mode_"] == "Paused"
    assert found["note"]["view"] == "note" and "So far, 31 of 50 answers are right." in found["note"]["text"]


def test_a_note_with_no_motion(page):
    found = page("a_note_with_no_motion")
    assert not found["errors"] and found["open"]["view"] == "note" and found["open"]["words"] == [3, 3] and not found["open"]["calls"]
    assert found["closes"] == "face"


def test_the_page_has_a_logo_for_each_agent_that_the_command_knows():
    """rig note writes these names (AGENTS in rig.py)."""
    known = re.search(r"^AGENTS = \{(.*?)\}", (TOOLS / "scripts/rig.py").read_text(), re.M)[1]
    source = (TOOLS / "scripts/rig-live/agent.js").read_text()
    for name in re.findall(r'"(\w+)":', known):
        assert len(re.findall(rf"^    {name}: ", source, re.M)) == 1


# The place that a note points at

def test_the_guide_finds_a_question(page):
    found = page("the_guide_finds_a_question")
    assert not found["errors"]
    assert found["states"] == {"newest": "shown", "eleventh": "hidden", "waits": "hidden", "no_such": "absent", "other_step": "absent", "other_try": "absent"}
    assert found["reveal"] == ["shown", "shown"] and found["closed"]  # to show an answer does not open the list of the ones that wait
    assert found["filter"] == ["hidden", "shown"] and found["pressed"] is False
    assert found["moves"] == ["shown", "shown"]  # its answer comes while it is the target
    assert found["scrolled"] == [0, 3]  # only reveal() scrolls


def test_the_guide_finds_a_point_of_a_chart(page):
    found = page("the_guide_finds_a_point_of_a_chart")
    assert not found["errors"] and found["box"] == [34, 34] and found["tip"] == [9, 9]
    assert found["right"] and found["scale"] and found["scrolled"] == 1  # the chart has a new scale, and the place goes with it
    assert found["states"] == dict.fromkeys(["gap", "before", "other_step", "no_engine", "in_a_pause"], "absent")


def test_the_guide_finds_a_phase_in_each_view(page):
    found = page("the_guide_finds_a_phase_in_each_view")
    assert not found["errors"]
    for view in ("scroll", "groups", "small", "cards", "row", "list"):
        one = found[view]
        assert (one["now"], one["no_such"]) == ("shown", "absent"), view
        assert set(one["all"]) == ({"shown"} if view == "row" else {"shown", "hidden"}), view
        assert set(one["after"]) == {"shown"}, view
    assert found["groups"]["all"][0] == found["groups"]["all"][-1] == "hidden" == found["list"]["all"][0] == found["list"]["all"][-1]  # both folds


def test_the_guide_finds_the_title_of_a_part(page):
    found = page("the_guide_finds_the_title_of_a_part")
    assert not found["errors"] and found["states"] == {"test": "shown", "track": "shown", "measured": "absent"}  # a quality test has no measurements
    assert found["box"] == {"x": 9, "y": 97, "w": 226, "h": 36} and found["tip"] == [223, 136] and found["scrolled"] == 1


def test_the_guide_finds_the_elements_of_a_pause(page):
    found = page("the_guide_finds_the_elements_of_a_pause")
    assert not found["errors"]
    assert {name for name, state in found["pause"].items() if state == "shown"} == {"pause", "timer", "last", "next", "temperature", "power", "gpu", "mac"}
    assert found["test"]["test"] == found["test"]["score"] == "shown" and found["test"]["timer"] == found["test"]["pause"] == "absent"
    assert found["words"]["timer"] and "°C" in found["words"]["temperature"] and "W" in found["words"]["power"]


def test_the_cursor_points_at_the_timer_until_the_pause_ends(page):
    found = page("the_cursor_points_at_the_timer")
    assert not found["errors"] and found["points"] == [["points", True, "The timer."], True]
    assert found["after"] == ["note", False, "The timer."]


def test_a_question_has_its_words_marked_and_not_its_row(page):
    found = page("a_question_has_its_words_marked")
    assert not found["errors"] and found["wide"] == 415 < found["cost"] and found["phone"] == 1000 - 11  # the line stays on the screen


# The cursor that goes to the place

def test_the_places_of_the_cursor_and_of_the_balloon(page):
    found = page("the_places_of_the_guide")  # a window of 1000 x 800, a balloon of 370 x 150
    assert found["spot"] == {"middle": ["here", [500, 400]], "below": ["down", [500, 786]], "above": ["up", [500, 14]], "left": ["down", [30, 786]],
                             "right": ["up", [940, 14]], "foot": ["down", [500, 606]]}  # foot: 800 - 150 - 30 - 14
    assert found["beside"] == {"room": [520, 426, "tl"], "right_edge": [524, 426, "tr"], "low": [520, 530, "bl"], "down": [520, 602, "bl"],
                               "up": [520, 48, "tl"], "phone": [315, 636, ""]}


def test_the_cursor_goes_to_its_target(page):
    found = page("the_cursor_goes_to_its_target")
    assert not found["errors"] and found["start"] == found["from"] and found["arrived_after"] <= 1.1
    assert found["half"] not in (found["from"], found["tip"]) and found["end"] == found["tip"] == [503, 436]
    assert found["before"] == [False, 0] and found["after"] == [True, 1]  # the mark and the balloon come when it is there
    assert found["balloon"] == 1 and found["said"] and found["left"] == [False, 0]
    assert (found["home"], found["on"], found["gone"]) == (1, False, 0)  # it goes back, and nothing stays


def test_the_cursor_stays_on_the_screen(page):
    found = page("the_cursor_stays_on_the_screen")  # the curve goes to the middle of the screen, and not out of it
    assert not found["errors"]
    for side in ("left_up", "left_down", "right_up", "right_down"):
        assert 14 <= found[side][0] and found[side][1] <= 986, (side, found[side])


def test_the_cursor_follows_a_scroll_at_once_and_waits_at_the_edge(page):
    found = page("the_cursor_follows_a_scroll")
    assert not found["errors"] and found["moved"] == 100 and found["edge"] == ["far", False] and found["back"] == ["", True]
    assert found["low"] == [503, 786] and not found["up"] and found["high"] == [[503, 14], True]
    assert found["arrives"] == 1  # the balloon is the same one


def test_the_cursor_waits_for_a_hidden_target(page):
    found = page("the_cursor_waits_for_a_hidden_target")
    assert not found["errors"] and found["waits"] == [1, True, False] and found["shows"] == [1, True] and found["lost"] == 0


def test_a_target_that_goes_away_says_so_one_time(page):
    found = page("a_target_goes_away")
    assert not found["errors"] and found["lost"] == 1 and found["on"] is False and found["nodes"] == 0 and found["absent"] is False


def test_the_guide_with_no_motion(page):
    found = page("the_guide_with_no_motion")  # all in the same call, with no frame
    assert not found["errors"] and found["at_once"] == [True, 1, found["tip"]] and found["moved"] == 50 and found["home"] == [False, 1]


def test_a_note_with_a_target_points_at_it(page):
    found = page("a_note_points")
    said = "In question 2, no answer."
    assert not found["errors"] and found["calls"] == [["face", False, None], True]  # the face calls first
    assert found["leaves"][0] == ["points", True, None] and abs(found["leaves"][1][0] - 930) < 30  # the cursor comes from the face
    assert found["points"] == ["points", True, said] and found["tip"] == [503, 436] and found["label"] == "Claude"
    assert found["heard"] == f"Note from Claude, an AI agent: {said}" and found["buttons"] == ["Show me", "All 3 notes", "Close"]
    assert found["words"] == [5, 5] and found["held"] == "points"  # the pointer on the balloon stops the time
    assert found["closes"] == ["face", False, None, "1"]
    assert found["offers"] and found["again"] == ["points", True, said]  # the conversation can point again
    assert found["escape"] == found["shut"] == ["face", False, None] and found["chat"] == ["chat", False]
    assert found["scrolled"] == 0  # the page does not scroll without "Show me"


def test_a_note_opens_beside_the_face_when_it_cannot_point(page):
    found = page("a_note_cannot_point")
    assert not found["errors"]
    for why in ("absent", "other_try", "no_target", "in_a_pause"):
        assert found[why] == ["note", False, why]


def test_a_target_that_goes_away_opens_the_note(page):
    found = page("the_target_of_a_note_goes_away")
    assert not found["errors"] and found["before"] == ["points", True, "It is here."]
    assert found["gone"] == ["note", False, "It is here."] and found["after"] == ["chat", False, None]
    assert found["hidden"]  # the conversation does not offer to show it


def test_two_notes_with_targets(page):
    found = page("two_notes")
    assert not found["errors"] and found["together"] == ["points", True, "The second."]  # both in one second: only the last one points
    assert found["near"] < 30 and found["next"] == ["points", True, "The third."] and found["to"] == [503, 236]  # from target to target, not by the face
    assert found["no_target"] == ["note", False, "The fourth."] and found["in_chat"] == ["chat", False, True]


def test_a_note_that_points_and_the_page_around_it(page):
    found = page("a_note_points_and_the_page_changes")
    assert not found["errors"] and found["new_connection"] == found["before"]  # the same notes again: nothing starts again
    assert found["resized"] == ["points", True, "It is here."]
    assert found["first_view"] == found["old"] == ["face", False, None]  # there when the page opened, or older than 10 min
    assert found["points"] == ["points", True, "New."]
    for gone in ("replay", "index", "closed"):
        assert found[gone] == [None, False, None], gone


def test_a_note_points_with_no_motion(page):
    found = page("a_note_points_with_no_motion")
    assert not found["errors"] and found["open"] == ["points", True, "It is here."] and found["words"] == [3, 3] and not found["calls"]
    assert found["closes"] == ["face", False, None]


def test_a_note_of_a_test_that_ended_opens_beside_the_face(page):
    found = page("a_note_of_a_test_that_ended")  # in the pause between two tests, the data still has the test
    assert not found["errors"] and found["before"] == ["shown", "shown"] and found["same"]
    assert found["question"] == ["note", False, "A question."] and found["chart"] == ["note", False, "A chart."]


def test_the_cursor_on_a_phone_stays_above_the_balloon(page):
    found = page("the_cursor_on_a_phone")  # a window of 800 px, and a balloon of 265 px at its foot
    assert not found["errors"] and found["low"] == [True, False, [503, 491]] and found["tell"][1] == 800 - 265 - 14
    assert found["scrolled"] == 1 and found["margin"] == "309px"  # "Show me" puts the place in the middle of the free part
    assert found["free"] == [False, True] and found["wide"] == ""


def test_the_mark_leaves_out_words_that_are_empty(page):
    found = page("a_question_with_no_name")
    assert not found["errors"] and found["box"]["y"] == 407 and found["box"]["h"] == 26  # an empty node is at 0, 0


def test_the_keyboard_stays_in_the_notes(page):
    found = page("the_keyboard_and_the_cursor")
    assert not found["errors"] and found["show_me"] == ["agent-shut", True]  # the button "Show me" goes away
    assert found["second"] == [["agent-open", True], ["points", True, "The second."]]
    assert found["closes"] == "face" and found["stays"] == "points" and found["shut"] == ["agent-open", True]


def test_the_scenarios(page):
    """The path, the result and the map of the scenarios of tool-eval-bench. A person who reads a scenario keeps it until they say so."""
    found = page("the_scenarios")
    empty, result, held = found["empty"], found["result"], found["held"]
    assert not found["errors"] and found["say"] == "Working on scenario 70"
    assert empty["one"] and empty["now"] == "Now: 1. Name 1, Tool selection" and empty["map"] == ["now", "wait", "wait", "wait"]  # the whole map from the start
    assert found["url"] == "/api/question?campaign=alpha&step=b1&question=2"
    assert result["name"] == "|2. Name 2|Right in part" and result["map"] == ["right", "half open", "now", "wait"] and result["score"].endswith("3 of 4 points")
    assert result["cost"] == ["Read900 tokens", "Written50 tokens", "Tools1 call", "Time of the model9.0 s"]
    assert result["stops"] == ["The person asksWhere is <b>Paris</b>?", "mapsParisno map", "The person answersTry again.", "AnswerIn France.", "Right in part"]
    assert all(words in result["more"] for words in ("It calls maps once.", "Goals: 1 of 2", "Not done: one call", "Read this check with care."))
    assert "The tool gave an error" in found["opened"]["more"] and found["opened"]["pressed"][1] == "true" and found["closed"]
    assert held["name"] == result["name"] and held["hold"] == "Follow again" and held["map"] == ["right", "half open", "failed", "now"]
    assert found["talk"]["path"] and found["talk"]["more"] and not found["talk"]["talk"] and "Calls a tool, which gives an error" in found["talk"]["text"]
    assert "did not load" in found["failed"]["path"] and found["again"] == found["failed"]["asked"] + 1
    assert found["late"] == {"path": "The texts of this scenario come when the test ends.", "more": "What the model didThe server did not answer.", "view": True}
    assert found["mark"] == "question=1"


def test_the_list_of_the_scenarios(page):
    found = page("the_scenarios")
    rows = found["list"]["rows"]
    assert found["list"]["title"] == "Scenarios of this test" and not found["list"]["hidden"] and not found["list"]["tables"]
    assert rows[0] == ["70", "", "Name 70", "Hard mode", "Running now"] and [row[4] for row in rows[1:]] == [
        "Failed, 1 call, 50 tokens, 9 s", "Right in part, 1 call, 50 tokens, 9 s", "1 call, 50 tokens, 9 s"]
    assert "It calls maps once." in found["row"] and "In France." in found["row"] and found["waits"] == "The texts of this scenario come when it ends."
