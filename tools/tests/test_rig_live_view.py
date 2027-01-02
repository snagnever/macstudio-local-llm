"""What the live page gets: the campaign, the situation, and the changes since the last look."""
import copy
import json
import re
import shutil
import subprocess
import sys
import time
from contextlib import nullcontext
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "scripts/rig-live"), str(TOOLS / "bench"), str(Path(__file__).parent)]
import reader  # noqa: E402
import recordings  # noqa: E402
from rig_live_campaign import FILES, Campaign, lines  # noqa: E402

SAMPLES, RECORDS = lines("status.jsonl"), lines("records.jsonl")


@pytest.fixture(autouse=True)
def registry(tmp_path, monkeypatch):
    monkeypatch.setenv("BENCH_REGISTRY", str(tmp_path / "registry"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))  # the real keys of this Mac change no test
    monkeypatch.setattr(reader.secret_filter, "addresses", lambda: set())


@pytest.fixture
def campaign(tmp_path):
    return Campaign(tmp_path)


def situation(campaign, live=True, last=None, now=None, engine=True, chip=None):
    return reader.situation(campaign.document(), live, now or time.time(), last, engine, chip=chip)


def applied(data, kind, change):
    """The reference for the code of the page: the data after one event."""
    if kind == "snapshot":
        return change
    data = copy.deepcopy(data)
    data.update({k: v for k, v in change.items() if k not in ("step", "mac_add")})
    if "mac_add" in change:
        data["mac"] = [row for row in data["mac"] + change["mac_add"] if row[0] > change["mac_add"][-1][0] - reader.MAC_KEEP_S]
    step = change.get("step")
    if step:
        data["step"].update(step["fields"])
        for name, rows in step["add"].items():
            data["step"][name] += rows
        for at, request in step["requests"]:
            data["step"]["requests"][at:at + 1] = [request]
        for name, value in step.get("text", {}).items():
            data["step"]["live"][name] = data["step"]["live"][name] + value if isinstance(value, str) else value
    return data


TEXTS = {**FILES, "text": "logs/r-text.jsonl"}


def write(campaign, question, *rows):
    with (campaign.dir / TEXTS["text"]).open("a") as f:
        f.writelines(json.dumps({"t": time.time(), "question": question, "kind": kind, "value": value}) + "\n" for kind, value in rows)


# The situation

def test_no_campaign():
    view = reader.View()
    data = view.snapshot()
    assert (data["campaign"], data["step"], data["situation"]["key"]) == (None, None, "none")


def test_a_check_before_the_first_step(campaign):
    assert situation(campaign)["key"] == "checking"


@pytest.mark.parametrize("kind, limit", [("cooldown", 50), ("gap", None)])
def test_a_pause_has_its_start_its_end_and_the_steps_beside_it(campaign, kind, limit):
    """The page looked as if nothing happened. The pause is now a planned part of the campaign, with what is before and after it."""
    campaign.finished("b0", 100).finished("b1", 110)
    campaign.state.begin_step("b2", "a")
    campaign.state.end_step("b2", 0)
    since = time.time()
    campaign.state.activity(kind, since + 60, since=since, next="b3", limit_c=limit)
    campaign.edit(lambda d: d["steps"].append({**d["steps"][0], "id": "b3", "status": "pending", "started": None, "ended": None}))
    now = situation(campaign)
    assert (now["key"], now["title"]) == (kind, "Planned pause: the Mac is cooling down") and "Nothing is stuck" in now["detail"]
    assert now["until"] == since + 60
    assert {k: v for k, v in now["pause"].items() if k != "next_s"} == {"since": since, "until": since + 60, "late": False, "before": "b2", "next": "b3", "limit_c": limit}


def test_the_time_that_the_step_after_a_pause_takes(campaign):
    campaign.finished("b0", 100).finished("b1", 110)
    campaign.edit(lambda d: d["steps"].append({**d["steps"][0], "id": "b3", "status": "pending", "started": None, "ended": None}))
    campaign.state.activity("gap", time.time() + 60, next="b3")
    assert situation(campaign)["pause"]["next_s"] == 105


def test_a_pause_of_older_tools_finds_the_next_step(campaign):
    campaign.finished("b0", 100)
    campaign.edit(lambda d: d["steps"].append({**d["steps"][0], "id": "b1", "status": "pending", "started": None, "ended": None}))
    campaign.state.activity("cooldown", time.time() + 60)
    pause = situation(campaign)["pause"]
    assert (pause["next"], pause["before"], pause["limit_c"]) == ("b1", None, None)  # b0 ended long ago: it is not "just finished"


@pytest.mark.parametrize("chip, title", [(62.0, "The Mac is still too warm for the next test"), (44.0, "The next test waits for free memory"),
                                         (None, "The next test waits for a cool and free Mac")])
def test_a_cooldown_after_its_end_says_what_it_waits_for(campaign, chip, title):
    campaign.state.activity("cooldown", time.time() - 1, limit_c=50)
    now = situation(campaign, chip=chip)
    assert now["title"] == title and "Nothing is stuck" in now["detail"] and now["until"] is None and now["pause"]["late"]


def test_only_a_pause_has_the_data_of_a_pause(campaign):
    assert "pause" not in situation(campaign)


@pytest.mark.parametrize("stage, key, title", [
    ("wait_memory", "wait_memory", "Waiting for free memory"), ("load", "load", "Loading the model"),
    ("ready_check", "load", "Loading the model"), ("stop_server", "stop_server", "Stopping the model"),
    ("measure", "measure", "Measuring"), (None, "running", "Running the step")])
def test_each_stage(campaign, stage, key, title):
    now = situation(campaign.step(stage=stage, started=time.time()), last=time.time())
    assert (now["key"], now["title"]) == (key, title) and abs(now["since"] - time.time()) < 5


def test_an_engine_with_no_status_page(campaign):
    now = time.time()
    assert situation(campaign.step(), last=now + 20, now=now + 20, engine=False)["key"] == "no_engine"


def test_sushi_has_live_progress(campaign):
    """Sushi 2.0.0 has another status page than Splash, and the page said that it had no progress."""
    now, samples = time.time(), lines("sushi-status.jsonl")[:12]
    campaign.step(stage_since=now - 90)
    rows = [{**row, "t": now - 5 * (len(samples) - 1 - i)} for i, row in enumerate(samples)]
    (campaign.dir / FILES["engine_status"]).write_text("".join(json.dumps(row) + "\n" for row in rows))
    data = reader.View().snapshot()
    assert data["situation"]["key"] == "measure" and data["step"]["engine"]
    assert data["step"]["requests"][0]["points"][-1][1:] == [16384, 0]


def test_before_the_first_sample_nothing_is_said_about_the_engine(campaign):
    found = situation(campaign.step(), last=time.time(), engine=False)
    assert (found["key"], found["detail"]) == ("measure", "")


def test_an_engine_that_stopped_answering(campaign):
    now = time.time()
    campaign.step().real(until=now - 60)
    campaign.add("memory", {"t": int(now), "wired_gb": 90.5})
    found = reader.View().snapshot()["situation"]
    assert (found["key"], found["title"]) == ("no_data", "No new data from the engine") and abs(found["since"] - (now - 60)) < 1


@pytest.mark.parametrize("model, shown", [("/Users/someone/models/a.gguf", "a.gguf"), ("~/models/a/", "a"), ("owner/repo", "owner/repo"),
                                          (None, None)])
def test_the_model_has_no_path(campaign, model, shown):
    assert reader.View().snapshot()["step"] is None
    assert reader.View(campaign.step(model_id=model).dir.name).snapshot()["step"]["model_id"] == shown


@pytest.mark.parametrize("stage, age, key", [("measure", 16, "no_data"), ("load", 16, "no_data"), ("measure", 14, "measure"),
                                             ("stop_server", 60, "stop_server"), ("wait_memory", 60, "wait_memory")])
def test_old_samples_say_that_there_is_no_data(campaign, stage, age, key):
    now = time.time()
    found = situation(campaign.step(stage=stage), last=now - age, now=now)
    assert found["key"] == key and (key != "no_data" or found["since"] == now - age)


def test_each_reason_of_a_stop_says_what_to_do(campaign):
    details = set()
    for reason in ("server_running", "idle_timeout", "disk", "swap", "wired", "stop_file", "signal", "error", "held"):
        campaign.state.end_runner("stopped", reason)
        now = situation(campaign, live=False)
        assert now["key"] == "stopped" and len(now["detail"]) > 20
        details.add(now["detail"])
        campaign.state.start_runner("queue", "q")
    assert len(details) == 9 and reader.situation({"activity": {"kind": "stopped", "reason": "new"}}, False, 0, None)["detail"] not in details


def test_a_rig_lent_to_a_person(campaign):
    campaign.step()
    campaign.state.end_step("b1", None)
    campaign.state.activity("paused")
    now = situation(campaign)
    assert (now["key"], now["title"]) == ("paused", "Paused: a person uses the rig")
    assert "rig resume" in now["detail"] and abs(now["since"] - time.time()) < 5
    assert reader.View().snapshot()["campaign"]["pauses"] == []    # a queue with older tools


@pytest.mark.parametrize("interrupted, resumes, after", [(True, True, "goes_on"), (True, False, "again"), (False, True, "starts")])
def test_what_comes_after_the_person(campaign, interrupted, resumes, after):
    campaign.step()
    campaign.state.part("b1", "answers", done=12, total=100, resumes=resumes)
    campaign.state.end_step("b1", None)
    campaign.state.begin_pause(time.time() - 60, "b1", interrupted)
    (now,) = reader.View().snapshot()["campaign"]["pauses"]
    assert situation(campaign)["key"] == "paused" and (now["next"], now["ended"], now["after"]) == ("b1", None, after)
    campaign.state.activity("check")    # its queue died and started again: this pause is not the one of now
    assert reader.View().snapshot()["campaign"]["pauses"][0]["after"] is None


def test_a_request_that_waits_is_on_the_page(campaign):
    campaign.step().real()
    campaign.state.part("b1", "answers", done=12, total=100, resumes=True)
    view, file = reader.View(), campaign.dir / "logs/PAUSE"
    assert view.snapshot()["situation"]["asked"] is None
    file.write_text("part\n")
    kind, change = view.poll()
    asked = change["situation"]["asked"]
    assert kind == "update" and asked["waits"] == "answer" and abs(asked["since"] - time.time()) < 5
    file.write_text("line\n")
    assert view.poll()[1]["situation"]["asked"]["waits"] == "step"
    file.unlink()       # rig resume before the pause started
    assert view.poll()[1]["situation"]["asked"] is None


def test_the_request_is_not_news_when_the_queue_cannot_pause_or_did_it(campaign):
    (campaign.dir / "logs/PAUSE").write_text("part\n")
    campaign.step()
    campaign.edit(lambda d: d["runner"].pop("can_pause"))
    assert reader.View().snapshot()["situation"]["asked"] is None
    campaign.edit(lambda d: d["runner"].update(can_pause=True))
    campaign.state.begin_pause(None, "b1", False)
    assert reader.View().snapshot()["situation"]["asked"] is None
    campaign.state.end_runner("stopped", "signal")
    assert reader.View().snapshot()["situation"]["asked"] is None


def test_the_pauses_of_the_campaign(campaign):
    campaign.step()
    assert reader.View().snapshot()["campaign"]["pauses"] == []
    campaign.state.begin_pause(5.0, "b1", True)
    campaign.state.end_pause()
    campaign.edit(lambda d: d["pauses"].extend(["broken", {"started": None}]))
    (one,) = reader.View().snapshot()["campaign"]["pauses"]
    assert set(one) == {"requested", "started", "ended", "next", "interrupted", "after"} and one["after"] is None and one["requested"] == 5.0 and one["ended"] >= one["started"]


@pytest.mark.parametrize("pauses", [5, "broken", {"started": 1}, None])
def test_a_list_of_pauses_that_is_not_a_list(campaign, pauses):
    campaign.step()
    campaign.edit(lambda d: d.update(pauses=pauses))
    assert reader.View().snapshot()["campaign"]["pauses"] == []


def test_a_pause_with_wrong_values_does_not_break_the_page(campaign):
    campaign.step()
    campaign.edit(lambda d: d.update(pauses=[{"started": 5.0, "ended": float("nan"), "requested": "x", "next": {}, "interrupted": 1}]))
    (one,) = reader.View().snapshot()["campaign"]["pauses"]
    assert one == {"started": 5.0, "ended": None, "requested": None, "next": None, "interrupted": True, "after": None}


def test_a_recording_has_the_pauses_of_its_campaign(campaign, tmp_path):
    campaign.step().real()
    campaign.state.end_step("b1", 0)
    campaign.state.begin_pause(5.0, "b2", False)
    campaign.state.end_pause()
    recordings.save(campaign.dir)
    shutil.rmtree(campaign.dir)
    assert [p["requested"] for p in reader.replay("alpha", "b1")["campaign"]["pauses"]] == [5.0]


def test_an_unknown_reason_has_a_text(campaign):
    campaign.state.end_runner("stopped", "new_reason")
    assert situation(campaign, live=False)["detail"]


def test_a_dead_queue(campaign):
    campaign.step()
    now = situation(campaign, live=False)
    assert (now["key"], now["title"], now["since"]) == ("dead", "The queue ended without closing", campaign.document()["updated"])


def test_a_finished_queue_counts_its_failures(campaign):
    campaign.finished("a1", 10).finished("a2", 10, code=3).state.end_runner("done")
    now = situation(campaign, live=False)
    assert now["key"] == "done" and "1 step failed" in now["detail"]


# The estimate

@pytest.mark.parametrize("seconds, expected", [((100, 110, 120), 110), ((100, 150), 125), ((100, 151), None), ((), None)])
def test_the_estimate_is_the_median_of_similar_steps(campaign, seconds, expected):
    for i, s in enumerate(seconds):
        campaign.finished(f"a{i}", s)
    campaign.finished("other-phase", 9, phase="b").finished("failed", 5, code=1).step()
    document = campaign.document()
    assert reader.estimate(document, campaign.find(document, "b1")) == expected


# The view

def test_the_snapshot_of_the_real_step(campaign):
    campaign.step(model_id="flashnext-concise", parts_total=10).real()
    campaign.state.part("b1", "s1", plan=["cold"], done=3)
    campaign.state.part("b1", "s2", plan=["cold"], done=4)
    data = reader.View().snapshot()
    assert set(data) == {"now", "campaigns", "next", "finished", "campaign", "notes", "situation", "mac", "step"}
    assert data["campaigns"] == [{"id": "alpha", "title": "Splash 1.7.7 against 1.6.1", "name": None, "question": None, "about": None, "live": True,
                                  "running": True, "closed": False, "updated": campaign.document()["updated"]}]
    assert data["campaign"]["current"] == "b1" and data["campaign"]["phases"][1] == {"id": "b", "title": "b"}
    step = data["campaign"]["steps"][0]
    assert (step["parts_done"], step["parts_total"], step["status"]) == (7, 10, "running")
    step = data["step"]
    assert (step["id"], step["model_id"], step["engine"], step["interval_s"], step["short_requests"]) == ("b1", "flashnext-concise", True, 10, 79)
    assert (len(step["requests"]), len(step["records"]), len(step["speed"]), len(step["memory"])) == (13, 10, 268, 268)
    assert step["memory"][-1][1] == 90.5 and data["situation"]["key"] == "measure"


def answers(campaign, *numbers, name="b1", at=100.0):
    """The file that bench2.py writes during a quality test."""
    path = campaign.dir / f"logs/{name}-answers/gpqa.jsonl"
    path.parent.mkdir(exist_ok=True)
    with path.open("a") as f:
        f.writelines(json.dumps({"benchmark": "gpqa", "question_num": n, "question_of": 50, "wall_end": at + n, "prompt_tokens": 200,
                                 "completion_tokens": 900, "correct": n != 2, "raw_response": "SECRET"}) + "\n" for n in numbers)
    return str(path.relative_to(campaign.dir))


def test_the_answers_of_a_test_come_while_it_runs(campaign):
    campaign.step(files={**FILES, "answers": answers(campaign, 1, 2)}, started=time.time())  # the answers are from before a pause
    view = reader.View()
    assert [(r["question"], r["correct"]) for r in view.snapshot()["step"]["records"]] == [(1, True), (2, False)]
    answers(campaign, 3)
    kind, change = view.poll()
    assert kind == "update" and [r["question"] for r in change["step"]["add"]["records"]] == [3]
    campaign.add("records", {"question_num": 1, "question_of": 50, "wall_end": time.time()})  # the copy at the end of the step
    assert view.poll() is None and "SECRET" not in json.dumps(view.snapshot())


def test_the_answers_are_found_without_the_index(campaign):
    """An older bench2.py does not name its file in the index. The folder is the one of tools/bench/README.md."""
    campaign.step(run="s192-gpqa", started=time.time())
    view = reader.View()
    assert view.snapshot()["step"]["records"] == []
    answers(campaign, 1, 2, name="s192-gpqa")
    kind, data = view.poll()
    assert kind == "snapshot" and [r["question"] for r in data["step"]["records"]] == [1, 2]
    answers(campaign, 3, name="s192-gpqa")
    kind, change = view.poll()
    assert kind == "update" and [r["question"] for r in change["step"]["add"]["records"]] == [3]


@pytest.mark.parametrize("run", ["../../outside", "link", None, 7])
def test_answers_outside_the_campaign_are_not_read(campaign, run):
    outside = campaign.dir.parent / "outside-answers"
    outside.mkdir()
    (outside / "gpqa.jsonl").write_text('{"question_num": 1}\n')
    (campaign.dir / "logs/link-answers").symlink_to(outside)
    campaign.step(run=run)
    assert reader.View().snapshot()["step"]["records"] == []


def questions(campaign, count=4, name="b1", **fields):
    path = campaign.dir / f"logs/{name}-answers/gpqa_questions.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps([{"question": n, "name": None, "detail": "hard", "text": f"What  is\n{n}? " + "x" * 200, **fields}
                                for n in range(1, count + 1)]))


def test_the_questions_of_a_test(campaign):
    campaign.step(run="b1", started=time.time())
    view = reader.View()
    answers(campaign, 1)
    assert view.poll()[1]["step"]["questions"] == []
    questions(campaign)  # also when the file comes later
    kind, data = view.poll()
    found = data["step"]["questions"]
    assert kind == "snapshot" and len(found) == 4 and set(found[0]) == {"question", "name", "detail"}
    assert found[0]["name"].startswith("What is 1? xxx") and len(found[0]["name"]) == 120 and found[0]["name"].endswith("…") and found[0]["detail"] == "hard"
    answers(campaign, 2)
    assert "questions" not in view.poll()[1]["step"]["fields"]  # they go one time


@pytest.mark.parametrize("text", ["", "{}", "[1, {}]", '[{"question": "x"}]'])
def test_a_broken_list_of_questions_is_ignored(campaign, text):
    campaign.step(run="b1")
    answers(campaign, 1)
    (campaign.dir / "logs/b1-answers/gpqa_questions.json").write_text(text)
    step = reader.View().snapshot()["step"]
    assert step["questions"] == [] and len(step["records"]) == 1


def test_one_question_with_its_answer(campaign):
    campaign.step(run="b1")
    answers(campaign, 1)
    questions(campaign, name="b1")
    found = reader.question("alpha", "b1", 1)
    assert found["text"].startswith("What  is\n1?") and found["answer"] == "SECRET" and found["question"] == 1
    assert set(found) == {"question", "text", "answer", "expected", "extracted", "reason", "error", "thinking", "check"}
    assert reader.question("alpha", "b1", 3)["answer"] is None
    assert reader.question("alpha", "b1", 9) is reader.question("alpha", "x", 1) is reader.question("beta", "b1", 1) is None


def test_an_answer_without_the_list_of_questions(campaign):
    campaign.step(run="b1")
    answers(campaign, 1)
    found = reader.question("alpha", "b1", 1)
    assert (found["text"], found["answer"]) == (None, "SECRET")


def test_a_step_with_only_answers_has_a_replay(campaign):
    campaign.step(files={"answers": answers(campaign, 1)})
    campaign.state.end_step("b1", 0)
    assert [s["id"] for s in reader.steps()[0]["steps"]] == ["b1"]


def test_nothing_new_gives_no_update(campaign):
    campaign.step().real()
    view = reader.View()
    assert view.poll() is None and view.poll() is None


def test_a_new_sample_gives_only_that_sample(campaign):
    campaign.step()
    campaign.add("engine_status", *SAMPLES[:100])
    view = reader.View()
    campaign.add("engine_status", SAMPLES[100])
    kind, change = view.poll()
    assert kind == "update" and "campaign" not in change and len(change["step"]["add"]["speed"]) == 1


def test_the_updates_give_the_same_data_as_a_new_snapshot(campaign):
    campaign.step()
    view = reader.View()
    data, records = json.loads(json.dumps(view.snapshot())), list(RECORDS)
    for i in range(0, len(SAMPLES), 3):
        campaign.add("engine_status", *SAMPLES[i:i + 3])
        campaign.add("memory", *({"t": int(s["t"]), "wired_gb": 80} for s in SAMPLES[i:i + 3]))
        while records and records[0]["wall_end"] <= SAMPLES[i]["t"]:
            campaign.add("records", records.pop(0))
        if i == 90:
            campaign.state.part("b1", "s1", done=1)
        event = view.poll()
        if event:
            data = applied(data, *json.loads(json.dumps(event)))
    fresh = json.loads(json.dumps(reader.View().snapshot()))
    for one in (data, fresh):
        one.pop("now")
    assert data == fresh and len(data["step"]["records"]) >= 8


def test_records_that_were_written_again_are_not_doubled(campaign):
    campaign.step()
    campaign.add("records", *RECORDS[:3])
    view = reader.View()
    path, part = campaign.dir / FILES["records"], campaign.dir / "results/r.part"
    part.write_text("".join(json.dumps({**r, "ram_peak_gb": 90}) + "\n" for r in RECORDS[:3]))
    part.replace(path)
    assert view.poll() is None
    part.write_text("".join(json.dumps(r) + "\n" for r in RECORDS[:4]))
    part.replace(path)
    kind, change = view.poll()
    assert kind == "update" and [r["prompt"] for r in change["step"]["add"]["records"]] == [RECORDS[3]["prompt_tokens"]]


def test_records_with_another_content_start_again(campaign):
    campaign.step()
    campaign.add("records", *RECORDS[:3])
    view = reader.View()
    (campaign.dir / FILES["records"]).write_text(json.dumps(RECORDS[5]) + "\n")
    kind, data = view.poll()
    assert kind == "snapshot" and [r["prompt"] for r in data["step"]["records"]] == [RECORDS[5]["prompt_tokens"]]


def test_the_next_step_is_a_new_snapshot(campaign):
    campaign.step().real()
    view = reader.View()
    campaign.state.end_step("b1", 0)
    assert view.poll()[0] == "update"  # the step that ended stays on the page
    campaign.step("b2", files={"line_log": "logs/lines/b2.log"})
    kind, data = view.poll()
    assert (kind, data["step"]["id"], data["step"]["speed"]) == ("snapshot", "b2", [])


def test_a_repeated_step_has_nothing_of_the_try_before(campaign):
    campaign.step().real()
    view = reader.View()
    for key in ("engine_status", "memory", "records"):
        (campaign.dir / FILES[key]).write_text("")
    campaign.step()
    campaign.add("engine_status", SAMPLES[0])
    kind, data = view.poll()
    assert kind == "snapshot" and len(data["step"]["speed"]) == 1 and data["step"]["records"] == []


def test_a_repeated_step_that_waits_for_memory_shows_nothing_of_the_try_before(campaign):
    """with_server.py names the files in `wait_memory`, and moves or empties the old ones after that wait."""
    now = time.time()
    campaign.step().real(until=now - 100)
    campaign.add("records", {"some": "other kind", "wall_end": now - 100})
    view = reader.View()
    campaign.step(stage="wait_memory", started=now - 5)
    kind, data = view.poll()
    step = data["step"]
    assert kind == "snapshot" and not any(step[k] for k in ("speed", "memory", "records", "requests", "short_requests", "other_records"))
    campaign.state.end_step("b1", 75)
    step = reader.replay("alpha", "b1")["step"]
    assert not any(step[k] for k in ("speed", "memory", "records", "requests", "short_requests", "other_records"))
    campaign.step(started=now - 4)
    for key in ("engine_status", "memory", "records"):
        (campaign.dir / FILES[key]).write_text("")
    campaign.add("memory", {"t": int(now - 4), "wired_gb": 12.5})  # the clock of the memory has whole seconds
    assert reader.View().snapshot()["step"]["memory"] == [[int(now - 4), 12.5]]


def test_a_request_that_is_open_at_the_end_of_the_step_gets_its_end(campaign):
    campaign.step().real(until=time.time() - 20)
    assert reader.View().snapshot()["step"]["requests"][-1]["end"] is None
    campaign.state.end_step("b1", 0)
    last = reader.View().snapshot()["step"]["requests"][-1]
    assert last["end"] and (last["cached"], last["points"][-1][2]) == (256640, 1163)
    assert reader.View().snapshot()["step"]["short_requests"] == 79


def test_the_memory_of_the_engine_replaces_a_missing_file(campaign):
    campaign.step(files={"engine_status": FILES["engine_status"]})
    campaign.add("engine_status", *SAMPLES[:4])
    assert reader.View().snapshot()["step"]["memory"][0][1] == 71.5


def test_the_newest_live_campaign_is_shown(tmp_path):
    old = Campaign(tmp_path, "old")
    new = Campaign(tmp_path, "new")
    assert reader.View().snapshot()["campaign"]["id"] == "new"
    new.state.end_runner("done")
    view = reader.View()
    assert view.snapshot()["campaign"]["id"] == "old"
    assert reader.View("new").snapshot()["campaign"]["id"] == "new"
    old.state.end_runner("done")
    kind, data = view.poll()
    assert view.snapshot()["campaign"]["id"] == "old"


def test_a_campaign_that_was_deleted_leaves_the_page(tmp_path):
    other, gone = Campaign(tmp_path, "other"), Campaign(tmp_path, "gone")
    gone.step().real()
    view, chosen = reader.View(), reader.View("gone")
    shutil.rmtree(gone.dir)
    assert view.poll()[1]["campaign"]["id"] == "other"
    kind, data = chosen.poll()
    assert (kind, data["campaign"], data["situation"]["key"]) == ("snapshot", None, "none")


def test_an_index_that_is_not_readable_for_a_moment_does_not_change_the_page(campaign):
    campaign.step().real()
    view, text = reader.View(), campaign.state.path.read_text()
    campaign.state.path.write_text("{")
    assert view.poll() is None
    campaign.state.path.write_text(text)
    assert view.poll() is None


def test_ps_runs_at_most_once_in_five_seconds(campaign, monkeypatch):
    calls = []
    real = reader.state.process_start
    monkeypatch.setattr(reader.state, "process_start", lambda pid: calls.append(pid) or real(pid))
    view = reader.View()
    for _ in range(5):
        view.poll()
    assert len(calls) == 1


# Replay

def test_the_steps_that_have_data(campaign):
    campaign.step().real()
    campaign.state.end_step("b1", 0)
    campaign.finished("empty", 10)
    found = reader.steps()
    assert [(c["id"], [s["id"] for s in c["steps"]]) for c in found] == [("alpha", ["b1"])]
    assert set(found[0]["steps"][0]) == {"id", "title", "phase", "status", "started", "ended"}


def test_the_replay_has_the_format_of_a_snapshot(campaign):
    campaign.step().real()
    campaign.state.end_step("b1", 0)
    data = reader.replay("alpha", "b1")
    assert {*data, "next"} == set(reader.View().snapshot()) and len(data["step"]["speed"]) == 268 and data["situation"] is None


@pytest.mark.parametrize("name, step", [("alpha", "x"), ("x", "b1"), ("../alpha", "b1"), ("alpha", "../b1"), (None, None)])
def test_an_unknown_replay(campaign, name, step):
    campaign.step()
    assert reader.replay(name, step) is None


def test_the_state_of_a_campaign_reads_no_step(campaign, monkeypatch):
    campaign.step().real()
    monkeypatch.setattr(reader, "opened", lambda *_: pytest.fail("it read a step"))
    data = reader.campaign_state("alpha")
    assert set(data) == {"now", "campaigns", "campaign", "notes"}
    assert data["campaign"]["live"] is True and data["campaign"]["current"] == "b1" and data["campaigns"][0]["live"] is True
    assert reader.campaign_state("x") is None and reader.campaign_state(None) is None


def asked(question, correct, **fields):
    return {"question_num": question, "question_of": 4, "benchmark": "gpqa", "correct": correct, "wall_end": 1500.0, **fields}


def test_each_step_has_the_count_of_its_answers(campaign):
    campaign.step()
    answers = lambda: reader.campaign_state("alpha")["campaign"]["steps"][0]["answers"]  # noqa: E731
    assert answers() is None
    campaign.add("records", asked(1, True), asked(2, False), asked(3, None, error="no answer"))
    assert answers() == {"right": 1, "wrong": 1, "none": 1, "open": 0, "of": 4}
    campaign.add("records", asked(3, True), asked(4, None))  # the question ran again
    assert answers() == {"right": 2, "wrong": 1, "none": 0, "open": 1, "of": 4}
    campaign.add("records", asked(4, False, finish_reason="length", raw_response=""))  # it reached the token limit in its thinking
    assert answers() == {"right": 2, "wrong": 1, "none": 1, "open": 0, "of": 4}
    assert reader.View().snapshot()["campaign"]["steps"][0]["answers"] == answers()


def test_the_count_of_a_speed_probe_leaves_out_an_earlier_try(campaign):
    campaign.step(started=1000.0)
    row = {"scenario": "cold", "prompt_tokens": 5}
    campaign.add("records", {**row, "wall_end": 900.0}, {**row, "wall_end": 1100.0}, {**row, "wall_end": 1200.0, "error": "x"})
    assert reader.campaign_state("alpha")["campaign"]["steps"][0]["answers"] == {"right": 0, "wrong": 1, "none": 0, "open": 1, "of": None}


def test_the_count_of_a_test_with_scenarios(campaign):
    campaign.step(started=1000.0)
    row = {"benchmark": "tool-eval-bench", "wall_end": 1100.0}
    campaign.add("records", *({**row, "case_id": f"TC-{i}", "status": status, "correct": status == "pass", "error": error}
                              for i, (status, error) in enumerate([("pass", None), ("pass", None), ("partial", None), ("fail", None), ("fail", "timeout")])))
    assert reader.campaign_state("alpha")["campaign"]["steps"][0]["answers"] == {"right": 2, "wrong": 2, "none": 1, "open": 0, "of": 5}


def scenario(n, status, **fields):
    """The line that tool-eval-bench writes at the end of a scenario."""
    return {"event": "scenario_result", "scenario_id": f"TC-{n:02}", "status": status, "points": 2, "index": n - 1, "total": 112,
            "duration_seconds": 44.5, **fields}


@pytest.fixture
def scenarios(campaign):
    """A step of tool_eval.py that runs: its records come only at its end."""
    campaign.step(started=1000.0, parts={"scenarios": {"plan": [], "done": 3, "current": "TC-04", "total": 112, "resumes": True}})
    (campaign.dir / "logs/lines").mkdir(exist_ok=True)
    with (campaign.dir / FILES["line_log"]).open("a") as f:
        f.write(">>> ready after 1.0 s\n")
    campaign.add("line_log", {"event": "scenario_start", "scenario_id": "TC-01", "title": "Direct Match", "category": "A", "index": 0, "total": 112},
                 scenario(1, "pass"), scenario(2, "partial"), scenario(3, "fail", wall_end=1200.0))
    return campaign


def test_a_scenario_has_its_result_before_the_end_of_the_test(scenarios):
    shown = reader.View().snapshot()
    assert shown["campaign"]["steps"][0]["answers"] == {"right": 1, "wrong": 2, "none": 0, "open": 0, "of": 112}
    records = shown["step"]["records"]
    assert [(r["kind"], r["test"], r["case"], r["correct"], r["partial"], r["time_s"], r["of"], r["t"]) for r in records] == [
        ("case", "tool-eval-bench", "TC-01", True, False, 44.5, 112, None), ("case", "tool-eval-bench", "TC-02", False, True, 44.5, 112, None),
        ("case", "tool-eval-bench", "TC-03", False, False, 44.5, 112, 1200.0)]
    assert shown["step"]["other_records"] == 0 and [(r["question"], r["name"], r["skill"]) for r in records][0] == (1, "Direct Match", "Tool selection")


TRACE = {"raw_response": "model=m\nscenario=TC-04 Units\nprompt=Which\nunits?\n\nassistant=starting\navailable_tools=get_weather, send_email\ntool_choice=auto\n"
         "assistant_turn_1=[tool_calls_only]\nassistant_reasoning_1=Look first.\ntool_calls_requested=get_weather, get_weather\n"
         "tool_call=get_weather {\"city\": \"Paris\"}\ntool_call=get_weather {\"city\": \"Rome\"}\ntool_result={\"city\": \"Paris\", \"days\": [1, 2]}\n"
         "tool_result={\"error\": \"No such city\"}\nassistant_turn_2=Which one?\nuser_follow_up_1=Paris.\nassistant_turn_3=It is 8 C.\n\n- cold\n"
         "final_answer=It is 8 C.\nverdict=partial\nsummary=x\nnote=y",
         "expected": "Use the units.", "turn_ms": [1500.4, 300, 900], "summary": "It read /Users/me/x.", "turns": 3, "prompt_tokens": 90, "completion_tokens": 20,
         "note": "Milestones: ✓ read the weather; ✗ used the units"}


@pytest.mark.parametrize("ended", [False, True])
def test_the_texts_of_a_scenario(scenarios, ended):
    """The log has them right after the scenario, and the records at the end."""
    if ended:
        scenarios.add("records", {**TRACE, "benchmark": "tool-eval-bench", "case_id": "TC-04", "category": "B", "status": "partial", "correct": False,
                                  "elapsed_s": 44.5, "wall_end": 1300.0})
        scenarios.state.end_step("b1", 0)
    else:
        scenarios.add("line_log", scenario(4, "partial", category="B", wall_end=1300.0, trace=TRACE))
    found = reader.question("alpha", "b1", 4)["scenario"]
    steps = found.pop("steps")
    assert found == {"name": "Units", "skill": "Parameter precision", "state": "half", "ask": "Which\nunits?", "tools": ["get_weather", "send_email"],
                     "want": "Use the units.", "did": "It read x.", "goals": [[True, "read the weather"], [False, "used the units"]],
                     "time_s": 44.5, "read": 90, "written": 20, "grader": None}
    assert [step["by"] for step in steps] == ["model", "model", "person", "model"]
    assert steps[0] == {"by": "model", "time_s": 1.5, "think": "Look first.", "say": "", "calls": [
        {"tool": "get_weather", "input": {"city": "Paris"}, "gave": '{"city": "Paris", "days": [1, 2]}', "brief": "days: 2", "error": False},
        {"tool": "get_weather", "input": {"city": "Rome"}, "gave": '{"error": "No such city"}', "brief": "No such city", "error": True}]}
    assert steps[2] == {"by": "person", "say": "Paris."} and steps[3]["say"] == "It is 8 C.\n\n- cold" and steps[3]["time_s"] == 0.9


def test_a_scenario_with_no_texts(scenarios):
    """An older tool_eval.py writes only the result in the log."""
    found = reader.question("alpha", "b1", 3)["scenario"]
    assert (found["state"], found["steps"], found["ask"], found["want"]) == ("wrong", [], None, None)
    assert reader.question("alpha", "b1", 4) is None


def test_the_scenario_of_now_and_the_map(scenarios):
    view = reader.View()
    step = view.snapshot()["step"]
    assert step["scenario"] is None
    assert [name for name, _ in step["skills"]][-1] == "Hard mode" and sorted(n for _, ns in step["skills"] for n in ns) == list(range(1, 113))
    scenarios.add("line_log", {"event": "scenario_start", "scenario_id": "TC-04", "title": "Units", "category": "B", "index": 3, "total": 112})
    assert view.poll()[1]["step"]["fields"]["scenario"] == {"question": 4, "name": "Units", "skill": "Parameter precision"}
    scenarios.add("line_log", scenario(4, "pass", trace=TRACE))
    _, data = view.poll()
    assert data["step"]["fields"]["scenario"] is None
    assert [(r["name"], r["skill"], r["output"], r["calls"]) for r in data["step"]["add"]["records"]] == [("Units", "Parameter precision", 20, 2)]


def test_a_new_scenario_comes_as_an_update(scenarios):
    view = reader.View()
    scenarios.add("line_log", scenario(4, "pass"))
    kind, data = view.poll()
    assert kind == "update" and [r["case"] for r in data["step"]["add"]["records"]] == ["TC-04"]


@pytest.mark.parametrize("empty", [True, False])
def test_the_records_of_the_end_replace_the_scenarios_of_the_log(scenarios, empty):
    if empty:  # with_server.py empties the file at the start
        (scenarios.dir / FILES["records"]).touch()
    view = reader.View()
    assert len(view.snapshot()["step"]["records"]) == 3
    scenarios.add("records", *({"benchmark": "tool-eval-bench", "case_id": f"TC-{n:02}", "status": "pass", "correct": True, "wall_end": 1100.0 + n,
                                "prompt_tokens": 10, "completion_tokens": 5} for n in (1, 2)))
    view.poll()
    shown = view.snapshot()
    assert [(r["case"], r["output"]) for r in shown["step"]["records"]] == [("TC-01", 5), ("TC-02", 5)]
    assert shown["campaign"]["steps"][0]["answers"] == {"right": 2, "wrong": 0, "none": 0, "open": 0, "of": 2}


def test_a_test_that_failed_keeps_the_scenarios_of_the_log(scenarios):
    scenarios.state.end_step("b1", 1)
    assert [r["case"] for r in reader.replay("alpha", "b1")["step"]["records"]] == ["TC-01", "TC-02", "TC-03"]


def test_the_scenarios_of_the_log_have_no_tokens_to_compare(scenarios):
    """A scenario with no tokens is not a request that failed."""
    step = scenarios.document()["steps"][0]
    _, grades, _, used = reader.graded(scenarios.dir, step)
    assert len(grades) == 3 and used == {}


def test_the_log_of_another_step_is_not_read(campaign):
    campaign.step(started=1000.0)
    (campaign.dir / "logs/lines").mkdir(exist_ok=True)
    campaign.add("line_log", scenario(1, "pass"))
    assert reader.campaign_state("alpha")["campaign"]["steps"][0]["answers"] is None


def test_the_records_of_an_ended_step_are_read_once(campaign, monkeypatch):
    campaign.step()
    campaign.add("records", asked(1, True))
    campaign.state.end_step("b1", 0)
    first = reader.campaign_state("alpha")
    monkeypatch.setattr(reader, "files_of", lambda *_: pytest.fail("it looked at the files again"))
    assert reader.campaign_state("alpha")["campaign"] == first["campaign"]


# The stored recordings

def ended(campaign, **fields):
    campaign.step(**fields).real()
    campaign.state.end_step("b1", 0)
    return campaign


def no_reading(monkeypatch):
    monkeypatch.setattr(reader, "opened", lambda *_: pytest.fail("it read the files of the step again"))


def test_a_recording_is_read_with_no_live_text(campaign, monkeypatch):
    ended(campaign, files={**FILES, "text": "logs/r-text.jsonl"})
    (campaign.dir / "logs/r-text.jsonl").write_text('{"t": 1, "kind": "start", "question": 1}\n')
    read, real = [], reader.Tail.read
    monkeypatch.setattr(reader.Tail, "read", lambda self: read.append(self.path.name) or real(self))
    assert len(reader.replay("alpha", "b1")["step"]["requests"]) == 13
    assert "r-status.jsonl" in read and "r-text.jsonl" not in read


def test_the_files_of_a_recording_are_read_once(campaign, monkeypatch):
    ended(campaign)
    first = reader.replay("alpha", "b1")
    no_reading(monkeypatch)
    again = reader.replay("alpha", "b1")
    assert again["step"] == json.loads(json.dumps(first["step"])) and len(again["step"]["speed"]) == 268


def test_a_stored_recording_has_the_words_of_today(campaign, monkeypatch):
    ended(campaign)
    reader.replay("alpha", "b1")
    campaign.edit(lambda d: campaign.find(d, "b1").update(title="A new title"))
    no_reading(monkeypatch)
    assert reader.replay("alpha", "b1")["step"]["title"] == "A new title"


def test_a_stored_recording_is_good_for_the_copy_of_the_campaign(campaign, monkeypatch):
    saved(campaign)
    first = reader.replay("alpha", "b1")
    shutil.rmtree(campaign.dir)
    no_reading(monkeypatch)
    assert reader.replay("alpha", "b1")["step"] == json.loads(json.dumps(first["step"]))


@pytest.mark.parametrize("change", ["file", "time", "reader", "broken"])
def test_a_stored_recording_that_is_old_is_read_again(campaign, monkeypatch, change):
    ended(campaign)
    reader.replay("alpha", "b1")
    if change == "file":
        campaign.add("memory", {"t": int(time.time()), "wired_gb": 1.0})
    elif change == "time":
        campaign.edit(lambda d: campaign.find(d, "b1").update(started=2.0))
    elif change == "reader":
        monkeypatch.setattr(reader, "VERSION", "another")
    else:
        for path in reader.kept().iterdir():
            path.write_bytes(b"no gzip")
    read, real = [], reader.opened
    monkeypatch.setattr(reader, "opened", lambda *a: read.append(1) or real(*a))
    for _ in range(2):
        assert reader.replay("alpha", "b1")["step"]["requests"]
    assert len(read) == 1  # and it is stored again


def test_a_step_that_runs_is_not_stored(campaign):
    campaign.step().real()
    before = len(reader.replay("alpha", "b1")["step"]["memory"])
    campaign.add("memory", {"t": int(time.time()), "wired_gb": 1.0})
    assert len(reader.replay("alpha", "b1")["step"]["memory"]) == before + 1 and not reader.kept().exists()


def test_a_recording_plays_when_nothing_can_be_stored(campaign):
    ended(campaign)
    reader.kept().parent.mkdir(exist_ok=True)
    reader.kept().write_text("a file in the place of the folder")
    assert len(reader.replay("alpha", "b1")["step"]["speed"]) == 268


def test_a_recording_with_a_file_that_failed_is_not_stored(campaign):
    ended(campaign)
    status = campaign.dir / FILES["engine_status"]
    status.chmod(0)
    assert not reader.replay("alpha", "b1")["step"]["speed"]
    status.chmod(0o600)  # the size and the time of the file are the same
    assert len(reader.replay("alpha", "b1")["step"]["speed"]) == 268


def test_the_stored_recordings_are_private_and_have_no_name(campaign):
    ended(campaign)
    reader.replay("alpha", "b1")
    (path,) = reader.kept().iterdir()
    assert path.stat().st_mode & 0o077 == 0 and "alpha" not in path.name


def test_the_reading_stops_when_the_browser_left(campaign):
    ended(campaign)
    looks = []

    def look():
        looks.append(1)
        if len(looks) == 5:
            raise reader.Left
    with pytest.raises(reader.Left):
        reader.replay("alpha", "b1", lambda: nullcontext(look))
    assert len(looks) == 5 and not reader.kept().exists()


# The sensors of the Mac, from the queue

def sensors(campaign, *rows, name="logs/queue-sensors.jsonl"):
    campaign.edit(lambda d: d["runner"].update(sensors=name))
    with (campaign.dir / name).open("a") as f:
        f.writelines(json.dumps(row) + "\n" for row in rows)


NO_MORE = [None] * 3  # the power of the Mac and the two speeds of the SSD, which older tools did not write


def sensor(t, chip=55.25, gpu=0.5, cpu=0.071, wired=4.5, power=36.04):
    return {"t": t, "gpu_temp_c": 3.9, "gpu_power_w": power, "gpu_use": gpu, "chip_temp_c": chip, "cpu_use": cpu, "wired_gb": wired}


def test_the_page_gets_the_last_minutes_of_the_sensors(campaign):
    now = time.time()
    assert reader.View().snapshot()["mac"] is None  # an older queue, or one with no sensors
    sensors(campaign, sensor(now - 900), sensor(now - 300), sensor(now - 5, chip=None))
    assert reader.View().snapshot()["mac"] == [[now - 300, 55.2, 50, 7, 4.5, 36.0, *NO_MORE], [now - 5, None, 50, 7, 4.5, 36.0, *NO_MORE]]


def test_a_new_row_of_the_sensors_is_an_update(campaign):
    now = time.time()
    sensors(campaign, sensor(now - 5))
    view = reader.View()
    sensors(campaign, sensor(now))
    kind, change = view.poll()
    assert kind == "update" and change["mac_add"] == [[now, 55.2, 50, 7, 4.5, 36.0, *NO_MORE]] and "mac" not in change
    assert view.poll() is None and len(view.snapshot()["mac"]) == 2


def test_the_sensors_of_another_queue_replace_the_old_ones(campaign):
    now = time.time()
    sensors(campaign, sensor(now - 9), sensor(now - 5))
    view = reader.View()
    (campaign.dir / "logs/queue-sensors.jsonl").write_text(json.dumps(sensor(now, chip=41.0)) + "\n")
    assert view.poll()[1]["mac"] == [[now, 41, 50, 7, 4.5, 36.0, *NO_MORE]]


def test_a_long_file_of_sensors_is_not_read_from_its_start(campaign):
    now = time.time()
    full = {"gpu_temp_c": 76.1413803100586, "gpu_power_w": 47.12916564941406, "gpu_use": 0.9999999403953552, "chip_temp_c": 76.1413803100586,
            "cpu_use": 0.05027548968791962, "sys_power_w": 123.73157501220703, "chip_power_w": 48.038963317871094, "wired_gb": 98.61,
            "ssd_read_mb_s": 16123.4, "ssd_write_mb_s": 12345.6}  # a row is not longer than this one, and the first look reads 15 minutes of them
    sensors(campaign, *({"t": round(now - 5 * i, 1), **full} for i in range(9000, 0, -1)))
    rows = reader.View().snapshot()["mac"]
    assert len(rows) == 179 and rows[-1][0] == round(now - 5, 1)


def test_the_sensors_of_a_queue_that_ended_are_not_the_ones_of_now(campaign):
    sensors(campaign, sensor(time.time()))
    campaign.state.end_runner("done")
    assert reader.View().snapshot()["mac"] is None


def before_a_pause(campaign, seconds, *rows):
    """b1 ended now after `seconds`, and a pause started. Each row is (s after the start, chip, whole Mac in W)."""
    end = time.time()
    campaign.finished("b1", seconds)
    campaign.edit(lambda d: next(s for s in d["steps"] if s["id"] == "b1").update(started=end - seconds, ended=end))
    sensors(campaign, *({**sensor(end - seconds + at, chip=chip), "sys_power_w": watts, "chip_power_w": 1} for at, chip, watts in rows))
    campaign.state.activity("gap", end + 120, since=end)
    return end - seconds


def test_a_pause_has_what_the_test_before_it_used(campaign):
    start = before_a_pause(campaign, 600, *((5 * i, 70, 120) for i in range(1, 121)))
    used = reader.View().snapshot()["situation"]["pause"]["used"]
    assert (used["wh"], used["watts"]) == (20, 120) and len(used["rows"]) <= reader.USED_ROWS
    assert used["rows"][0] == [pytest.approx(start + 5, abs=.1), 70, 120]


def test_a_long_test_before_a_pause_has_few_points(campaign):
    before_a_pause(campaign, 7200, *((5 * i, 60 + i % 2, 100) for i in range(1, 1440)))
    used = reader.View().snapshot()["situation"]["pause"]["used"]
    assert len(used["rows"]) == reader.USED_ROWS and used["rows"][5][1:] == [60.5, 100] and used["wh"] == 200


def test_sensors_that_do_not_cover_the_test_give_no_energy(campaign):
    before_a_pause(campaign, 600, (5, 70, 120), (10, 71, None))
    used = reader.View().snapshot()["situation"]["pause"]["used"]
    assert (used["wh"], used["watts"]) == (None, None) and [row[1:] for row in used["rows"]] == [[70, 120], [71, None]]


def test_a_pause_looks_again_for_the_sensors_of_the_test(campaign, monkeypatch):
    start = before_a_pause(campaign, 60)
    view, looks, real = reader.View(), [], reader.what_used
    monkeypatch.setattr(reader, "what_used", lambda *args: looks.append(1) or real(*args))
    assert view.snapshot()["situation"]["pause"]["used"] is None
    sensors(campaign, sensor(start + 30))
    view.poll()
    assert not looks  # not at each look: the file of a long queue is large
    monkeypatch.setattr(reader, "USED_AGAIN_S", 0)
    view.used = (*view.used[:2], 0)
    assert view.poll()[1]["situation"]["pause"]["used"]["rows"] and len(looks) == 1
    view.poll()
    assert len(looks) == 1


def test_a_pause_with_no_test_before_it_used_nothing(campaign):
    campaign.state.activity("gap", time.time() + 60)
    assert reader.View().snapshot()["situation"]["pause"]["used"] is None


def test_a_recording_has_the_sensors_of_its_step(campaign):
    campaign.step().real()
    campaign.state.end_step("b1", 0)
    step = next(s for s in campaign.document()["steps"] if s["id"] == "b1")
    middle = (step["started"] + step["ended"]) / 2
    assert reader.replay("alpha", "b1")["mac"] is None  # an older queue
    sensors(campaign, sensor(step["started"] - 5), sensor(middle), sensor(step["ended"] + 5))
    assert reader.replay("alpha", "b1")["mac"] == [[middle, 55.2, 50, 7, 4.5, 36.0, *NO_MORE]]
    kept = reader.state.sensors_path(reader.state.recordings() / campaign.dir.name, "b1")
    kept.parent.mkdir(parents=True)
    kept.write_text(json.dumps(sensor(middle, chip=60)) + "\n")
    (campaign.dir / "logs/queue-sensors.jsonl").write_text("")  # a new queue
    assert reader.replay("alpha", "b1")["mac"] == [[middle, 60, 50, 7, 4.5, 36.0, *NO_MORE]]


def test_the_sensors_of_a_step_that_runs(campaign):
    campaign.step().real()
    step = next(s for s in campaign.document()["steps"] if s["id"] == "b1")
    assert reader.sensors("alpha", "b1") is None
    sensors(campaign, sensor(step["started"] - 5), sensor(step["started"] + 1), sensor(time.time() - 1))
    assert [row[0] for row in reader.sensors("alpha", "b1")] == [step["started"] + 1, pytest.approx(time.time() - 1, abs=5)]
    assert reader.sensors("alpha", "x") is None and reader.sensors(None, "b1") is None


def test_the_sensors_outside_the_campaign_are_not_read(campaign, tmp_path):
    (tmp_path / "outside.jsonl").write_text(json.dumps(sensor(time.time())) + "\n")
    campaign.edit(lambda d: d["runner"].update(sensors="../outside.jsonl"))
    assert reader.View().snapshot()["mac"] is None


# A step that runs a program and no model server: with_server.py writes no file for it

def without_server(campaign, name="b1", **fields):
    return campaign.step(name, stage=None, files={"line_log": f"logs/lines/{name}.log"}, **fields)


def test_a_step_with_no_server_has_the_memory_of_the_sensors(campaign):
    now = time.time()
    without_server(campaign, started=now - 100)
    sensors(campaign, sensor(now - 105, wired=1), sensor(now - 95, wired=20.04), sensor(now - 90, wired=None))
    view = reader.View()
    step = view.snapshot()["step"]
    assert step["server"] is False and step["speed"] == [] and step["memory"] == [[now - 95, 20]]
    sensors(campaign, sensor(now - 5, wired=41.9))
    kind, change = view.poll()
    assert kind == "update" and change["step"]["add"] == {"memory": [[now - 5, 41.9]]}


def test_the_memory_of_a_step_with_no_server_stops_at_its_end(campaign):
    now = time.time()
    without_server(campaign, started=now - 100)
    sensors(campaign, sensor(now - 95, wired=20))
    view = reader.View()
    campaign.state.end_step("b1", 0)
    campaign.edit(lambda d: campaign.find(d, "b1").update(ended=now - 50))
    sensors(campaign, sensor(now - 55, wired=30), sensor(now - 45, wired=5))
    view.poll()
    assert view.snapshot()["step"]["memory"] == reader.View().snapshot()["step"]["memory"] == [[now - 95, 20], [now - 55, 30]]


def test_the_kept_sensors_give_the_memory_of_a_step_that_ended(campaign):
    now = time.time()
    without_server(campaign, started=now - 100)
    campaign.state.end_step("b1", 0)
    sensors(campaign, sensor(now - 5, wired=9))  # a new queue replaced the rows of the step
    campaign.edit(lambda d: campaign.find(d, "b1").update(ended=now - 50))
    kept = reader.state.sensors_path(reader.state.recordings() / campaign.dir.name, "b1")
    kept.parent.mkdir(parents=True)
    kept.write_text(json.dumps(sensor(now - 95, wired=20)) + "\n")
    assert reader.View().snapshot()["step"]["memory"] == [[now - 95, 20]]


def test_a_step_gets_its_server_later(campaign):
    """A script can work before it starts with_server.py. The memory then comes from the file of the run only."""
    now = time.time()
    without_server(campaign, started=now - 100)
    sensors(campaign, sensor(now - 95, wired=20))
    view = reader.View()
    campaign.state.step("b1", stage="wait_memory", run="r", files=FILES)
    campaign.add("memory", {"t": int(now - 10), "wired_gb": 60})
    view.poll()
    step = view.snapshot()["step"]
    assert step["server"] is True and step["memory"] == [[int(now - 10), 60]]


@pytest.mark.parametrize("fields", [{"run": "r"}, {"server_command": "splash serve"}, {"stage": "load"}, {"files": {"records": "results/r.jsonl"}}])
def test_a_step_with_a_sign_of_a_server(campaign, fields):
    campaign.step(**{"stage": None, "files": {}, **fields})
    assert reader.View().snapshot()["step"]["server"] is True


# decode-profile of Splash runs with no server, and the steps of a phase share the file of its records

def profile(t, arm="base", rows=2, ms=20.5, name="cycles", campaign=None, **fields):
    row = {"pack": "oq", "arm": arm, "rows": rows, "record_type": "profile", "command": ["/a/b"], "wall_start": t - 60, "wall_end": t, "error": None, "wall_ms": ms, **fields}
    with (campaign.dir / f"results/{name}.jsonl").open("a") as f:
        f.write(json.dumps(row) + "\n")


def shown_runs(step):
    return [(r["side"], r["rows"], r["wall_ms"], r["failed"]) for r in step["records"]]


def test_the_runs_of_decode_profile_come_while_the_step_runs(campaign):
    now = time.time()
    profile(now - 200, campaign=campaign)  # an earlier step of the same file
    without_server(campaign, started=now - 100)
    view = reader.View()
    assert view.snapshot()["step"]["records"] == []
    profile(now - 50, campaign=campaign)
    view.poll()
    step = view.snapshot()["step"]
    assert shown_runs(step) == [("oq base", 2, 20.5, False)] and step["server"] is False and step["other_records"] == 0
    assert "/a/b" not in json.dumps(step)
    profile(now - 1, name="cycles", arm="all", ms=None, error="exit 1: no memory", campaign=campaign)
    kind, change = view.poll()
    assert kind == "update" and [r["failed"] for r in change["step"]["add"]["records"]] == [True]
    profile(now, arm="all", side=1, campaign=campaign)
    view.poll()
    assert shown_runs(view.snapshot()["step"]) == shown_runs(reader.View().snapshot()["step"])


def test_the_steps_of_one_file_have_their_own_runs(campaign):
    now = time.time()
    for name, start in (("b1", now - 300), ("b2", now - 200)):
        without_server(campaign, name, started=start)
        campaign.state.end_step(name, 0)
        campaign.edit(lambda d: campaign.find(d, name).update(ended=start + 90))
        profile(start + 80, arm=name, campaign=campaign)
    without_server(campaign, "b3", started=now - 50)  # it has no run
    assert [shown_runs(reader.replay("alpha", name)["step"]) for name in ("b1", "b2")] == [[("oq b1", 2, 20.5, False)], [("oq b2", 2, 20.5, False)]]
    assert [s["id"] for s in reader.steps()[0]["steps"]] == ["b1", "b2"]


def test_a_run_can_have_a_name_for_the_reader(campaign):
    now = time.time()
    without_server(campaign, started=now - 100)
    (campaign.dir / "results/a.jsonl").write_text(json.dumps({"record_type": "checks", "wall_end": now}) + "\n")  # another kind of file
    profile(now, campaign=campaign, **{"repeat": 1})
    path = campaign.dir / "results/cycles.jsonl"
    path.write_text(json.dumps({**json.loads(path.read_text()), "name": "oQ4e, no change"}) + "\n")
    assert shown_runs(reader.View().snapshot()["step"]) == [("oQ4e, no change", 2, 20.5, False)]


@pytest.mark.parametrize("steps, seen", [([22.041, 21.9], [22.04, 21.9]), (None, None), ([], None), ([22, "x"], None), ([22, 0], None), ([22.0] * 513, None)])
def test_a_run_can_have_the_time_of_each_step(campaign, steps, seen):
    now = time.time()
    without_server(campaign, started=now - 100)
    profile(now, campaign=campaign, name="cycles", group="oQ4e", reference=True, tokens_per_cycle=1.62, context=32768, steps_ms=steps)
    (run,) = reader.View().snapshot()["step"]["records"]
    assert run["steps"] == seen and (run["group"], run["reference"], run["kept"], run["context"]) == ("oQ4e", True, 1.62, 32768)


def test_the_copy_of_a_campaign_has_the_runs_of_decode_profile(campaign):
    now = time.time()
    without_server(campaign, started=now - 100)
    profile(now - 50, campaign=campaign)
    campaign.state.end_step("b1", 0)
    recordings.save(campaign.dir)
    shutil.rmtree(campaign.dir)
    assert shown_runs(reader.replay("alpha", "b1")["step"]) == [("oq base", 2, 20.5, False)]


# A program of Splash compares the predictions of each change with the ones of no change. It has no server too

def predictions(campaign, t, arm="noise", **fields):
    row = {"record_type": "predictions", "pack": "gsq", "arm": arm, "options": ["--secret"], "wall_start": t - 40, "wall_end": t, "error": None, "positions": 258,
           "kl": 0.0016676, "kl_max": 0.0136, "same_first_choice": 0.98837, **fields}
    with (campaign.dir / "results/predictions.jsonl").open("a") as f:
        f.write(json.dumps(row) + "\n")


def test_the_predictions_of_each_change(campaign):
    now = time.time()
    predictions(campaign, now - 200, "earlier")  # another step of the same file
    without_server(campaign, started=now - 100)
    predictions(campaign, now - 50, name="No change, prompt read in smaller parts", group="GSQ-RCO, about 3 bits", noise=True, limit=2.0)
    predictions(campaign, now - 10, "st16", kl=None, same_first_choice=None, positions=None, error="exit 1: no memory")
    step = reader.View().snapshot()["step"]
    noise, failed = step["records"]
    assert {k: noise[k] for k in ("kind", "side", "group", "noise", "limit", "kl", "same", "places", "failed")} == {
        "kind": "predictions", "side": "No change, prompt read in smaller parts", "group": "GSQ-RCO, about 3 bits", "noise": True, "limit": 2.0, "kl": 0.0016676,
        "same": 0.98837, "places": 258, "failed": False}
    assert (failed["side"], failed["noise"], failed["limit"], failed["kl"], failed["failed"]) == ("gsq st16", False, None, None, True)  # the fields of the page are optional
    assert step["server"] is False and step["other_records"] == 0 and "--secret" not in json.dumps(step)


def test_the_copy_of_a_campaign_has_the_predictions(campaign):
    now = time.time()
    without_server(campaign, started=now - 100)
    predictions(campaign, now - 50)
    campaign.state.end_step("b1", 0)
    recordings.save(campaign.dir)
    shutil.rmtree(campaign.dir)
    assert [r["kl"] for r in reader.replay("alpha", "b1")["step"]["records"]] == [0.0016676]


def test_the_plan_of_the_predictions_has_its_names(campaign):
    """The page shows a row for each run that is still to come, before the first record."""
    without_server(campaign, started=time.time() - 9)
    campaign.state.part("b1", "predictions", plan=["No change, prompt read in smaller parts", "State in BF16", "a/../b_c"], done=0, current="GPU alone")
    assert reader.View().snapshot()["step"]["progress"] == {"of": 3, "done": 0, "now": "GPU alone", "names": ["No change, prompt read in smaller parts", "State in BF16", "other"]}


# The parts of a step: an engine with no live progress has nothing else to show

def test_the_parts_of_a_step(campaign):
    campaign.step()
    assert reader.View().snapshot()["step"]["plan"] is None
    campaign.state.part("b1", "s1", plan=["cold", "identical", "append"], done=1, current="identical")
    assert reader.View().snapshot()["step"]["plan"] == {"names": ["cold", "identical", "append"], "done": 1}


def test_the_progress_of_a_step_with_many_parts(campaign):
    campaign.step()
    assert reader.View().snapshot()["step"]["progress"] is None
    campaign.state.part("b1", "runs", plan=[f"run {n}" for n in range(12)], done=4, current="oQ4e: no change, 2 tokens")
    step = reader.View().snapshot()["step"]
    assert step["progress"] == {"of": 12, "done": 4, "now": "oQ4e: no change, 2 tokens"} and step["plan"] is None


@pytest.mark.parametrize("parts", [{"s1": 8}, {"s1": 2, "s2": 2}])
def test_many_parts_or_two_sessions_have_no_plan(campaign, parts):
    campaign.step()
    for key, n in parts.items():
        campaign.state.part("b1", key, plan=[f"turn {i}" for i in range(n)], done=0)
    assert reader.View().snapshot()["step"]["plan"] is None


# What leaves the rig

def test_the_page_gets_no_path_and_no_text(campaign, tmp_path):
    campaign.step().real()
    campaign.add("records", {"scenario": "cold", "prompt_tokens": 5, "content_head": "SECRET", "reasoning_tail": "SECRET"},
                 {"answer": "SECRET"})
    campaign.edit(lambda d: campaign.find(d, "b1").update(command="SECRET"))
    text = json.dumps([reader.View().snapshot(), reader.steps(), reader.replay("alpha", "b1"), reader.campaign_state("alpha")])
    assert not re.search(r"SECRET|/Users/|\.jsonl|\.log|queue\.txt", text) and str(tmp_path) not in text
    assert reader.View().snapshot()["step"]["other_records"] == 1


def test_a_file_outside_the_campaign_is_not_read(campaign, tmp_path):
    (tmp_path / "outside.jsonl").write_text(json.dumps(SAMPLES[0]) + "\n")
    campaign.step(files={"engine_status": "../outside.jsonl"})
    assert reader.View().snapshot()["step"]["speed"] == []


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_page_applies_the_updates_as_the_reference_does(campaign, tmp_path):
    campaign.step(files=TEXTS)
    sensors(campaign)
    view = reader.View()
    data = json.loads(json.dumps(view.snapshot()))
    events = [["snapshot", data]]
    for i in range(0, len(SAMPLES), 20):
        campaign.add("engine_status", *SAMPLES[i:i + 20])
        campaign.add("records", RECORDS[i // 30])
        sensors(campaign, sensor(time.time() - 640 + 3 * i))
        write(campaign, i // 60, *([("start", None)] if i % 60 == 0 else []), ("think", f"thinking {i}"), ("read", [i, i, 0]), ("answer", "é"))
        kind, change = json.loads(json.dumps(view.poll()))
        events.append([kind, change])
        data = applied(data, kind, change)
    page = (TOOLS / "scripts/rig-live/index.html").read_text()
    store = re.search(r"^const store = \{.*?^\};$", page, re.S | re.M).group()
    (tmp_path / "events.json").write_text(json.dumps(events))
    (tmp_path / "run.js").write_text(f"const MAC_KEEP_S = {reader.MAC_KEEP_S};\n" + store + """
for (const [kind, data] of JSON.parse(require('fs').readFileSync(process.argv[2]))) kind === 'snapshot' ? store.put(data) : store.apply(data);
console.log(JSON.stringify(store.data));""")
    done = subprocess.run(["node", str(tmp_path / "run.js"), str(tmp_path / "events.json")], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == data
    now = json.loads(json.dumps(reader.View().snapshot()))["step"]["live"]
    assert data["step"]["live"] == now and now["thinking"].count("thinking") > 1


# The live text of an answer

def test_the_text_comes_while_the_model_writes(campaign):
    campaign.step(files=TEXTS, started=time.time() - 60)
    view = reader.View()
    assert view.snapshot()["step"]["live"] is None
    write(campaign, 1, ("start", None))
    kind, change = view.poll()
    live = change["step"]["fields"]["live"]
    assert kind == "update" and live["question"] == 1 and time.time() - live["started"] < 5
    assert {k: v for k, v in live.items() if k not in ("question", "started")} == {
        "read": None, "thinking": "", "answer": "", "chars": [0, 0], "answer_at": None, "ended": None, "tokens": []}
    write(campaign, 1, ("read", [100, 200, 64]), ("think", "Let me "), ("think", "see."))
    assert view.poll()[1]["step"] == {"fields": {}, "add": {}, "requests": [],
                                      "text": {"read": [100, 200, 64], "thinking": "Let me see.", "chars": [11, 0]}}
    write(campaign, 1, ("answer", "B"), ("end", True))
    text = view.poll()[1]["step"]["text"]
    assert text["answer"] == "B" and text["chars"] == [11, 1] and text["ended"] is True and time.time() - text["answer_at"] < 5
    assert view.poll() is None
    live = view.snapshot()["step"]["live"]
    assert live["thinking"] == "Let me see." and live["answer"] == "B" and live["ended"] is True


def test_the_page_knows_that_a_step_writes_its_live_text_before_the_first_question(campaign):
    campaign.step(started=time.time() - 60)
    assert reader.View().snapshot()["step"]["live_text"] is False
    campaign.step(files=TEXTS, started=time.time() - 60)
    step = reader.View().snapshot()["step"]
    assert step["live_text"] is True and step["live"] is None


def test_the_next_question_replaces_the_text(campaign):
    campaign.step(files=TEXTS, started=time.time() - 60)
    write(campaign, 1, ("start", None), ("think", "one"))
    view = reader.View()
    write(campaign, 1, ("answer", "A"), ("end", True))
    write(campaign, 2, ("start", None), ("think", "two"))
    change = view.poll()[1]["step"]
    assert change["fields"]["live"]["question"] == 2 and change["fields"]["live"]["thinking"] == "two" and "text" not in change


def test_a_browser_that_comes_late_gets_only_the_end_of_a_long_text(campaign):
    campaign.step(files=TEXTS, started=time.time() - 60)
    write(campaign, 1, ("start", None), *[("think", f"{i:06d} words ") for i in range(10000)])
    live = reader.View().snapshot()["step"]["live"]
    assert live["chars"] == [130000, 0] and len(live["thinking"]) == reader.TEXT_KEEP and live["thinking"].endswith("009999 words ")


def test_the_characters_are_counted_as_the_browser_counts_them(campaign):
    campaign.step(files=TEXTS, started=time.time() - 60)
    write(campaign, 1, ("start", None), ("think", "a\U0001f600"), ("answer", "\ud800"))
    assert reader.View().snapshot()["step"]["live"]["chars"] == [3, 1]


def say(campaign, t, kind, value=None, question=1):
    with (campaign.dir / TEXTS["text"]).open("a") as f:
        f.write(json.dumps({"t": t, "question": question, "kind": kind, "value": value}) + "\n")


def wrote(t, *requests):
    """A sample of the engine. A request is (id, tokens that it wrote, start)."""
    return {"t": t, "status": {"active_requests": [{"id": i, "phase": "decode", "prompt_tokens": 100, "prompt_processed": 100, "generated_tokens": n,
                                                    "age_ms": None if start is None else 1000 * (t - start)} for i, n, start in requests]}}


@pytest.fixture
def speaking(campaign):
    """Question 1 started 30 s ago, and wrote 100 characters each second."""
    start = time.time() - 30
    campaign.step(files=TEXTS, started=start - 5)
    say(campaign, start, "start")
    for second in range(1, 11):
        say(campaign, start + second, "think", "x" * 100)
    return start


def tokens():
    return reader.View().snapshot()["step"]["live"]["tokens"]


def test_each_sample_tells_the_tokens_of_the_text_at_its_time(campaign, speaking):
    campaign.add("engine_status", wrote(speaking + 5.5, (7, 130, speaking)), wrote(speaking + 9, (7, 240, speaking)))  # small: the list of requests has it later
    assert tokens() == [[500, 130], [900, 240]]


def test_a_sample_that_comes_after_its_text_is_an_update(campaign, speaking):
    view = reader.View()
    campaign.add("engine_status", wrote(speaking + 5, (7, 130, None)))
    assert view.poll()[1]["step"]["text"] == {"tokens": [[500, 130]]}
    campaign.add("engine_status", wrote(speaking + 10, (7, 260, None)))
    assert view.poll()[1]["step"]["text"] == {"tokens": [[500, 130], [1000, 260]]}


@pytest.mark.parametrize("seconds, requests", [
    (-1, [(7, 50, -4)]),             # before the question
    (5, [(7, 50, -4)]),              # the request of the question before
    (5, [(7, 50, 0), (8, 60, 0)]),   # nobody knows which one has the text
    (5, [(7, 0, 0)]), (5, []),       # it did not write yet
    (.5, [(7, 20, 0)]),              # the text did not come yet
])
def test_a_sample_that_is_not_of_the_text_tells_nothing(campaign, speaking, seconds, requests):
    campaign.add("engine_status", wrote(speaking + seconds, *((i, n, speaking + start) for i, n, start in requests)))
    assert tokens() == []


def test_a_sample_after_the_end_of_the_text_tells_nothing(campaign, speaking):
    say(campaign, speaking + 11, "end", True)
    campaign.add("engine_status", wrote(speaking + 12, (9, 5, None)))
    assert tokens() == []


def test_the_record_has_the_exact_tokens_of_the_text(campaign, speaking):
    record = {"question_num": 1, "benchmark": "lcb", "prompt_tokens": 100}
    campaign.add("engine_status", wrote(speaking + 5, (7, 130, None)), wrote(speaking + 10, (7, 260, None)))
    campaign.add("records", {**record, "completion_tokens": 9, "wall_end": speaking - 1})  # an earlier try
    assert tokens() == [[500, 130], [1000, 260]]
    say(campaign, speaking + 11, "end", True)
    view = reader.View()
    campaign.add("records", {**record, "completion_tokens": 266, "wall_end": speaking + 12})
    assert view.poll()[1]["step"]["text"] == {"tokens": [[500, 130], [1000, 266]]}
    assert view.poll() is None


def test_the_next_question_has_its_own_tokens(campaign, speaking):
    campaign.add("engine_status", wrote(speaking + 5, (7, 130, None)))
    say(campaign, speaking + 20, "start", question=2)
    say(campaign, speaking + 21, "think", "x" * 40, question=2)
    campaign.add("engine_status", wrote(speaking + 22, (8, 10, speaking + 20)))
    assert tokens() == [[40, 10]]


def test_a_step_that_ended_and_a_replay_have_no_live_text(campaign):
    campaign.step(files=TEXTS, started=time.time() - 60)
    write(campaign, 1, ("start", None), ("think", "one"))
    view = reader.View()
    campaign.state.end_step("b1", 0)
    view.poll()
    assert view.snapshot()["step"]["live"] is None
    assert reader.replay("alpha", "b1")["step"]["live"] is None


def test_the_text_of_an_earlier_try_is_not_shown(campaign):
    write(campaign, 1, ("start", None), ("think", "old"))
    campaign.step(files=TEXTS, started=time.time() + 60)
    assert reader.View().snapshot()["step"]["live"] is None


@pytest.mark.parametrize("row", [{"kind": "think", "value": 5}, {"kind": "read", "value": "x"}, {"kind": "read", "value": [1, None, "a"]},
                                 {"kind": "start"}, {"kind": "other", "value": "x"}, {"question": 9, "kind": "think", "value": "of another"}])
def test_a_row_that_is_not_right_changes_nothing(campaign, row):
    campaign.step(files=TEXTS, started=time.time() - 60)
    write(campaign, 1, ("start", None), ("think", "one"))
    with (campaign.dir / TEXTS["text"]).open("a") as f:
        f.write(json.dumps({"t": time.time(), "question": None, **row}) + "\n")
    live = reader.View().snapshot()["step"]["live"]
    assert live["question"] == 1 and live["thinking"] == "one" and live["read"] is None


def spoken(campaign, *tries, **fields):
    """A step that ended, with the text of some answers: (question, start, its rows)."""
    campaign.step(files=TEXTS, run="b1", **{"started": 100.0, **fields})
    for question, start, *rows in tries:
        for seconds, kind, value in [(0, "start", None), *rows]:
            say(campaign, start + seconds, kind, value, question)
    campaign.state.end_step("b1", 0)


def whole(text, seconds=5):
    return (1, "read", [0, 20, 4]), (2, "read", [20, 20, 4]), (3, "think", text), (4, "answer", "No"), (seconds, "end", True)


def test_a_recording_gives_the_text_of_its_answers_with_the_times(campaign):
    spoken(campaign, (1, 110, *whole("one"), (6, "check", 3), (7, "verdict", {"correct": True})), (2, 120, (1, "think", "two"), (2, "end", False)))
    questions(campaign, 1)
    (campaign.dir / "logs/b1-answers/gpqa.jsonl").write_text("")
    assert reader.replay("alpha", "b1")["step"]["texts"] is True
    found = reader.texts("alpha", "b1", 115)
    assert (found["from"], found["next"]) == (None, None)
    first, second = found["tries"]
    assert first.pop("text").startswith("What  is\n1?") and second["text"] is None
    assert first == {"question": 1, "started": 110, "until": 115, "ended": True, "read": [[1, 0, 20, 4], [2, 20, 20, 4]], "rows": [[3, 0, "one"], [4, 1, "No"]]}
    assert (second["started"], second["until"], second["ended"], second["rows"]) == (120, 122, False, [[1, 0, "two"]])


def test_the_text_comes_in_parts_from_the_time_that_the_page_shows(campaign, monkeypatch):
    spoken(campaign, *((n, 100 + 10 * n, *whole("x" * 60)) for n in range(1, 6)))
    monkeypatch.setattr(reader, "TEXTS_KEEP", 100)
    look = lambda t: (lambda d: (d["from"], [one["question"] for one in d["tries"]], d["next"]))(reader.texts("alpha", "b1", t))
    assert look(0) == look(119.9) == (None, [1, 2], 130)
    assert look(130) == (130, [3, 4], 150) and look(145) == (140, [4, 5], None) and look(9999) == (150, [5], None)


def test_an_answer_with_no_end_did_not_come(campaign):
    spoken(campaign, (1, 110, (1, "think", "one")), (2, 120, *whole("two")))
    with (campaign.dir / TEXTS["text"]).open("a") as f:
        f.write('{"t": 130, "question": 3, "kind": "sta')
    tries = reader.texts("alpha", "b1", 0)["tries"]
    assert [(one["ended"], one["until"]) for one in tries] == [(False, 111), (True, 125)]


def test_the_text_of_an_earlier_try_is_not_in_the_recording(campaign):
    spoken(campaign, (1, 50, *whole("old")), (1, 110, *whole("new")))
    found = reader.texts("alpha", "b1", 0)
    assert found["from"] is None and [one["rows"][0][2] for one in found["tries"]] == ["new"]


@pytest.mark.parametrize("row", [{"kind": "think", "value": 5}, {"kind": "read", "value": "x"}, {"kind": "read", "value": [1, None, "a"]}, {"t": None, "kind": "start"},
                                 {"question": None, "kind": "start"}, {"kind": "other", "value": "x"}, {"question": 9, "kind": "think", "value": "of another"}])
def test_a_wrong_row_changes_nothing_in_a_recording(campaign, row):
    campaign.step(files=TEXTS, started=100.0)
    with (campaign.dir / TEXTS["text"]).open("w") as f:
        rows = [{"kind": "start"}, row, {"kind": "think", "value": "one"}, {"kind": "end", "value": True}]
        f.writelines(json.dumps({"t": 110, "question": 1, "value": None, **one}) + "\n" for one in rows)
    (one,) = reader.texts("alpha", "b1", 0)["tries"]
    assert (one["read"], one["rows"], one["ended"]) == ([], [[0, 0, "one"]], True)


def test_a_recording_with_no_text(campaign):
    campaign.step(run="b1")
    campaign.state.end_step("b1", 0)
    assert reader.replay("alpha", "b1")["step"]["texts"] is False and reader.texts("alpha", "b1", 0) is None
    assert reader.texts("alpha", "x", 0) is reader.texts("beta", "b1", 0) is None


def test_an_open_question_has_the_thinking_of_its_last_answer(campaign):
    spoken(campaign, (1, 50, *whole("old")), (1, 110, *whole("new")), (2, 120, (1, "answer", "No"), (2, "end", True)), (1, 130, (1, "think", "cut")))
    answers(campaign, 1, 2)
    assert [reader.question("alpha", "b1", n)["thinking"] for n in (1, 2)] == ["new", None]


def test_a_question_with_no_answer_reads_no_thinking(campaign, monkeypatch):
    spoken(campaign, (1, 110, *whole("one")))
    questions(campaign)
    (campaign.dir / "logs/b1-answers/gpqa.jsonl").write_text("")
    monkeypatch.setattr(reader, "starts_in", lambda *_: pytest.fail("it read the text"))
    assert reader.question("alpha", "b1", 1)["thinking"] is None  # the live page asks for the question that the model reads now


# The check of an answer

REASON = {"kind": "output", "test": 2, "input": "1", "expected": "9", "got": "2"}


def answered(campaign, n, correct, **more):
    campaign.add("records", {"benchmark": "livecodebench", "question_num": n, "question_of": 3, "wall_end": time.time(), "elapsed_s": 1,
                             "completion_tokens": 5, "correct": correct, "finish_reason": "stop", "raw_response": "x", **more})


def check(campaign, view=None):
    return ((view.poll(), view)[1] if view else reader.View()).snapshot()["step"]["check"]


def checked(question, state, of=None, done=None, reason=None, code=None):
    return {"question": question, "of": of, "done": done, "state": state, "reason": reason, "code": code}


def test_the_check_while_it_runs(campaign):
    campaign.step(files=TEXTS)
    view = reader.View()
    assert check(campaign, view) is None
    write(campaign, 1, ("start", None), ("answer", "x"), ("end", True))
    assert check(campaign, view) == checked(1, "checking")  # also a bench2.py that does not write its check
    write(campaign, 1, ("check", 3), ("test", 1))
    assert check(campaign, view) == checked(1, "checking", 3, 1)
    write(campaign, 1, ("verdict", {"correct": False, "done": 2, "of": 3, "reason": REASON}))
    assert check(campaign, view) == checked(1, "wrong", 3, 2, REASON)
    answered(campaign, 1, False, grade_reason="fail_test1:mismatch")  # the record of the same question does not take the reason away
    write(campaign, 2, ("start", None), ("think", "x"))
    assert check(campaign, view) == checked(1, "wrong", 3, 2, REASON)
    write(campaign, 2, ("end", True), ("check", 4))
    assert check(campaign, view) == checked(2, "checking", 4, 0)


def test_only_the_change_goes_to_the_page(campaign):
    campaign.step(files=TEXTS)
    view = reader.View()
    data = view.snapshot()
    write(campaign, 1, ("start", None), ("end", True), ("check", 3))
    data = applied(data, *view.poll())
    write(campaign, 1, ("test", 2))
    kind, change = view.poll()
    assert kind == "update" and change["step"]["fields"] == {"check": checked(1, "checking", 3, 2)}
    assert applied(data, kind, change)["step"] == view.snapshot()["step"]


def test_a_check_with_no_verdict_goes_away(campaign):
    campaign.step(files=TEXTS)
    answered(campaign, 1, True, grade_detail={"done": 3, "of": 3, "reason": None})
    write(campaign, 2, ("start", None), ("end", True), ("check", 3))
    view = reader.View()
    assert check(campaign, view)["question"] == 2
    campaign.state.end_step("b1", None)  # rig pause --now
    assert check(campaign, view) == checked(1, "right", 3, 3)
    campaign.step(files=TEXTS, started=1.0)
    write(campaign, 2, ("start", None))  # the same question again
    assert check(campaign, view) == checked(1, "right", 3, 3)


@pytest.mark.parametrize("more, found", [
    ({"correct": False, "grade_detail": {"done": 2, "of": 3, "reason": REASON}}, checked(1, "wrong", 3, 2, REASON)),
    ({"correct": False, "grade_reason": 'fail_test0:rc=1: File "/var/folders/x/T/lcb_a.py", line 3'},
     checked(1, "wrong", code='fail_test0:rc=1: File "lcb_a.py", line 3')),
    ({"correct": False}, checked(1, "wrong")), ({"correct": None}, checked(1, "open")),
    ({"correct": False, "error": "refused"}, checked(1, "failed")),
    ({"correct": False, "finish_reason": "length", "raw_response": ""}, checked(1, "none"))])
def test_the_check_of_a_record(campaign, more, found):
    campaign.step()
    answered(campaign, 1, **more)
    assert check(campaign) == found


@pytest.mark.parametrize("rows, found", [
    ([("check", "many"), ("test", None)], checked(1, "checking")), ([("test", 4)], checked(1, "checking")),
    ([("check", 3), ("test", 4)], checked(1, "checking", 3, 0)), ([("check", 3), ("verdict", "yes")], checked(1, "checking", 3, 0)),
    ([("check", 3), ("verdict", {"correct": False, "reason": {"kind": "<b>", "test": []}})], checked(1, "wrong"))])
def test_a_bad_row_changes_nothing_else(campaign, rows, found):
    campaign.step(files=TEXTS)
    write(campaign, 1, ("start", None), ("end", True), *rows)
    assert check(campaign) == found


@pytest.mark.parametrize("row", [("check", 9), ("test", 2), ("verdict", {"correct": True, "done": 3, "of": 3, "reason": None})])
def test_a_row_of_another_question_changes_nothing(campaign, row):
    campaign.step(files=TEXTS)
    write(campaign, 1, ("start", None), ("end", True), ("check", 3), ("test", 1))
    write(campaign, 2, row)
    assert check(campaign) == checked(1, "checking", 3, 1)


@pytest.mark.parametrize("again, kept", [({"correct": False, "grade_reason": "fail_test1:mismatch"}, True), ({"correct": True, "grade_reason": "pass"}, False),
                                         ({"correct": False, "grade_reason": "fail_test2:mismatch"}, False), ({"correct": False}, False)])
def test_a_corrected_grade_keeps_the_detail_only_of_the_same_error(campaign, again, kept):
    campaign.step()
    answered(campaign, 1, False, grade_reason="fail_test1:mismatch", grade_detail={"done": 2, "of": 3, "reason": REASON})
    path = campaign.dir / "results/regraded/r.jsonl"
    path.parent.mkdir()
    path.write_text(json.dumps({"question_num": 1, "wall_end": time.time() + 9, **again}) + "\n")
    found = check(campaign)
    assert (found["reason"] == REASON) is kept and found["state"] == ("right" if again["correct"] else "wrong")
    assert found["code"] == (None if kept or again["correct"] else again.get("grade_reason"))


@pytest.mark.parametrize("more, found", [
    ({"finish_reason": "stop", "raw_response": "", "grade_detail": {"done": None, "of": None, "reason": {"kind": "missing", "what": "code"}}},
     checked(1, "wrong", reason={"kind": "missing", "what": "code"})),  # an empty answer that ended by itself is graded
    ({"grade_detail": "x", "grade_reason": ["x"]}, checked(1, "wrong")),
    ({"grade_detail": {"done": None, "of": None, "reason": None}, "grade_reason": "no_tests"}, checked(1, "wrong", code="no_tests")),  # the test has a fault
    ({"grade_detail": {"done": 9, "of": 3, "reason": []}}, checked(1, "wrong", 3)),
    ({"grade_detail": {"done": True, "of": 10 ** 400, "reason": {"kind": ["output"]}}}, checked(1, "wrong")),
    ({"grade_detail": {"reason": {"kind": "output", "test": "2", "input": 5, "got": "x" * 900, "many": 1, "more": "x"}}},
     checked(1, "wrong", reason={"kind": "output", "got": "x" * 299 + "…"})),
    ({"grade_detail": {"reason": {"kind": "error", "error": "OSError: '/Users/x/y/a.py'", "got": "of another kind"}}},
     checked(1, "wrong", reason={"kind": "error", "error": "OSError: 'a.py'"})),
    ({"correct": True, "grade_detail": {"done": 3, "of": 3, "reason": REASON}}, checked(1, "right", 3, 3))])
def test_the_check_of_a_strange_record(campaign, more, found):
    campaign.step()
    answered(campaign, 1, **{"correct": False, **more})
    assert check(campaign) == found


def test_the_data_of_a_question_keeps_its_paths(campaign):
    campaign.step()
    reason = {"kind": "output", "test": 1, "input": "/home//user/", "expected": "/home/user/Pictures", "got": "/home/x/Pictures"}
    answered(campaign, 1, False, grade_detail={"done": 1, "of": 3, "reason": reason})
    assert check(campaign) == checked(1, "wrong", 3, 1, reason)


def test_a_request_that_failed_replaces_the_check_before_it(campaign):
    campaign.step(files=TEXTS)
    write(campaign, 1, ("start", None), ("end", True), ("check", 3), ("verdict", {"correct": True, "done": 3, "of": 3, "reason": None}))
    write(campaign, 2, ("start", None), ("end", False))
    view = reader.View()
    assert check(campaign, view) == checked(1, "right", 3, 3)  # no answer came, so nothing is graded
    answered(campaign, 2, False, error="refused")
    assert check(campaign, view) == checked(2, "failed")
    write(campaign, 3, ("start", None), ("think", "x"))
    assert check(campaign, view) == check(campaign) == checked(2, "failed")  # also in a page that opens now
    write(campaign, 3, ("end", True))
    assert check(campaign, view) == check(campaign) == checked(3, "checking")


def test_the_record_ends_a_check_of_an_older_bench2(campaign):
    campaign.step(files=TEXTS)
    write(campaign, 1, ("start", None), ("end", True))
    answered(campaign, 1, False, grade_reason="fail_test1:mismatch")
    assert check(campaign) == checked(1, "wrong", code="fail_test1:mismatch")


@pytest.mark.parametrize("record, found", [
    ({"grade_reason": "no_tests"}, checked(1, "wrong", code="no_tests")),
    ({"grade_detail": {"done": 2, "of": 3, "reason": REASON}}, checked(1, "wrong", 3, 2, REASON)),
    ({}, checked(1, "wrong", 3))])  # the record does not know more
def test_the_record_gives_the_reason_that_the_live_check_does_not_have(campaign, record, found):
    campaign.step(files=TEXTS)
    view = reader.View()
    write(campaign, 1, ("start", None), ("end", True), ("check", 3), ("verdict", {"correct": False, "done": None, "of": 3, "reason": None}))
    assert check(campaign, view) == checked(1, "wrong", 3)
    answered(campaign, 1, False, **{"grade_detail": {"done": None, "of": None, "reason": None}, **record})
    assert check(campaign, view) == check(campaign) == found
    write(campaign, 2, ("start", None), ("end", True))
    assert check(campaign, view) == checked(2, "checking")


def test_an_open_question_has_the_code_of_a_test_with_a_fault(campaign):
    campaign.step(run="b1")
    path = campaign.dir / "logs/b1-answers/lcb.jsonl"
    path.parent.mkdir()
    path.write_text(json.dumps({"question_num": 1, "correct": False, "grade_reason": "no_fn_name", "grade_detail": {"done": None, "of": 3, "reason": None}}) + "\n")
    assert reader.question("alpha", "b1", 1)["check"] == checked(1, "wrong", 3, code="no_fn_name")


def test_a_recording_has_the_check_of_its_last_record(campaign):
    campaign.step(files=TEXTS)
    answered(campaign, 1, False, grade_detail={"done": 2, "of": 3, "reason": REASON})
    campaign.state.end_step("b1", 0)
    for _ in range(2):  # the second one is stored
        assert reader.replay("alpha", "b1")["step"]["check"] == checked(1, "wrong", 3, 2, REASON)


def graded(campaign, name, model, right, wrong=(), test="gpqa", ended=True, effort="high"):
    """A quality test with its answers. `right` and `wrong` are the numbers of the questions."""
    path = campaign.dir / f"logs/{name}-answers/{test}.jsonl"
    path.parent.mkdir()
    path.write_text("".join(json.dumps({"benchmark": test, "question_num": n, "wall_end": 100.0, "correct": n in right, "raw_response": "x",
                                        "reasoning_effort": effort}) + "\n" for n in sorted({*right, *wrong})))
    campaign.step(name, files={"answers": str(path.relative_to(campaign.dir))}, model_id=model)
    if ended:
        campaign.state.end_step(name, 0)


def compared(campaign):
    return reader.comparisons(campaign.dir, campaign.document())


def test_two_models_with_the_same_questions_are_compared(campaign):
    graded(campaign, "a1", "swift", range(1, 11), effort="xhigh")
    assert compared(campaign) == []  # one model alone
    graded(campaign, "b1", "qwen", range(1, 4), range(4, 11))
    [found] = compared(campaign)
    assert found["sides"] == [{"model": "swift", "step": "a1", "right": 10, "effort": "xhigh"}, {"model": "qwen", "step": "b1", "right": 3, "effort": "high"}]
    assert found["rounds"] == [{"right": [10, 3], "only": [7, 0], "of": 10, "p": 0.015625, "reads": "likely real"}]
    assert (found["test"], found["of"], found["more"]) == ("gpqa", 10, [])


def test_the_rounds_of_a_comparison(campaign):
    for name, model in (("a1", "swift"), ("b1", "qwen"), ("a2", "swift")):
        graded(campaign, name, model, range(1, 11))
    graded(campaign, "b2", "qwen", range(1, 5), ended=False)  # it runs, so only its questions count
    [found] = compared(campaign)
    assert [(r["right"], r["of"], r["reads"]) for r in found["rounds"]] == [([10, 10], 10, "not enough data"), ([4, 4], 4, "not enough data")]
    campaign.state.end_step("b2", 1)  # it stopped with a part of the questions: it is not a round
    [found] = compared(campaign)
    assert len(found["rounds"]) == 1 and found["more"] == [{"side": 0, "step": "a2", "right": 10, "done": 10}]


def test_different_questions_are_not_compared(campaign):
    graded(campaign, "a1", "swift", range(1, 11))
    graded(campaign, "b1", "qwen", range(20, 31))
    graded(campaign, "c1", "qwen", range(1, 11), test="humaneval")
    graded(campaign, "d1", "qwen", range(1, 4))  # a short trial
    assert compared(campaign) == []


def used(campaign, name, model, answers, ended=True, test="gpqa"):
    """A quality test with the tokens of its answers. `answers` is {question: fields of its record}."""
    path = campaign.dir / f"logs/{name}-answers/{test}.jsonl"
    path.parent.mkdir()
    path.write_text("".join(json.dumps({"benchmark": test, "question_num": n, "correct": True, "raw_response": "x", "prompt_tokens": 10,
                                        "elapsed_s": 2.0, **fields}) + "\n" for n, fields in answers.items()))
    campaign.step(name, files={"answers": str(path.relative_to(campaign.dir))}, model_id=model)
    if ended:
        campaign.state.end_step(name, 0)


def spent(campaign):
    return reader.usage(campaign.dir, campaign.document())


def cost(written, thinking=None):
    return {"completion_tokens": written, "reasoning_tokens": thinking or 0, "reasoning_chars": 5}


def test_the_tokens_and_the_speed_of_two_models(campaign):
    used(campaign, "a1", "swift", {n: cost(100, 80) for n in range(1, 11)})
    [alone] = spent(campaign)  # one model has its numbers too
    assert [m["model"] for m in alone["models"]] == ["swift"] and "ratios" not in alone["models"][0]
    used(campaign, "b1", "qwen", {n: cost(200, 150) for n in range(1, 11)})
    used(campaign, "a2", "swift", {n: cost(300, 280) for n in range(1, 11)})
    [found] = spent(campaign)
    swift, qwen = found["models"]
    assert (found["test"], found["unit"], found["common"], found["all"]) == ("gpqa", "question", 10, True)
    assert (swift["answers"], swift["total_written"], swift["total_read"], swift["written"], swift["thinking"], swift["time_s"]) == (20, 4000, 200, 200, 180, 2)
    assert (swift["tps"], qwen["tps"], swift["cut"]) == (100, 100, 0)
    assert swift["spread"] == {"written": [200, 100, 200, 300, 300], "time_s": [2, 2, 2, 2, 2], "tps": [100, 50, 100, 150, 150]}
    same = {"ratio": 1, "low": 1, "high": 1, "reads": "within noise"}
    assert qwen["ratios"] == {**dict.fromkeys(("right", "written", "time_s", "tps", "written_right", "time_right"), same), "api_right": None, "energy_right": None,
                              "thinking": {"ratio": pytest.approx(150 / 180), "low": pytest.approx(150 / 180), "high": pytest.approx(150 / 180), "reads": "likely real"}}
    assert swift["points"] == [[100, 2, True, None, None]] * 10 and qwen["points"] == [[200, 2, True, None, None]] * 10  # of the first round


def test_the_cost_of_a_right_answer_counts_the_wrong_answers(campaign):
    used(campaign, "a1", "swift", {n: cost(100) for n in range(1, 11)})
    used(campaign, "a2", "swift", {n: {**cost(100), "correct": n > 2} for n in range(1, 11)})
    used(campaign, "b1", "qwen", {n: {**cost(100), "correct": n > 5, "finish_reason": "length" if n == 1 else "stop"} for n in range(1, 11)})
    [found] = spent(campaign)
    swift, qwen = found["models"]
    assert (swift["right"], swift["of"], swift["rounds"]) == (9, 10, [{"right": 10, "of": 10}, {"right": 8, "of": 10}])
    assert swift["again"] == {"only": [2, 0], "of": 10, "p": 0.5, "reads": "not enough data"} and qwen["again"] is None
    assert (qwen["right"], qwen["cut"]) == (5, 1) and [p[2] for p in qwen["points"]] == [False] * 5 + [True] * 5
    # 1,000 tokens for 5 right answers against 1,000 for 9
    assert [qwen["ratios"][key]["ratio"] for key in ("written_right", "time_right")] == pytest.approx([9 / 5, 9 / 5])
    assert qwen["ratios"]["right"]["ratio"] == pytest.approx(5 / 9) and qwen["ratios"]["thinking"] is None


def test_the_corrected_grades_replace_the_first_ones(campaign):
    """The grader had an error, so an answer was graded again after the end of the campaign."""
    graded(campaign, "a1", "swift", range(1, 5), range(5, 11))
    graded(campaign, "b1", "qwen", range(1, 5), range(5, 11))
    campaign.edit(lambda d: campaign.find(d, "a1")["files"].update(records="results/swift.jsonl"))
    assert compared(campaign)[0]["sides"][0]["right"] == 4
    again = campaign.dir / "results/regraded/swift.jsonl"
    again.parent.mkdir()
    grades = [{"question_num": 5, "correct": True, "grade_reason": "pass", "wall_end": 200.0}, {"question_num": 6, "correct": True, "wall_end": 50.0},
              {"question_num": 7, "correct": None}]  # the grade of 6 is older than the answer, and 7 has no grade
    again.write_text("".join(json.dumps(row) + "\n" for row in grades))
    assert compared(campaign)[0]["sides"][0]["right"] == 5
    step = reader.replay("alpha", "a1")
    assert [r["question"] for r in step["step"]["records"] if r["correct"]] == [1, 2, 3, 4, 5]
    assert next(s for s in step["campaign"]["steps"] if s["id"] == "a1")["answers"]["right"] == 5
    assert step["campaign"]["regraded"] and reader.question("alpha", "a1", 5)["reason"] == "pass"


def test_the_averages_count_only_the_questions_of_all_models(campaign):
    used(campaign, "a1", "swift", {n: cost(100 * n) for n in range(1, 11)})
    used(campaign, "b1", "qwen", {1: cost(50), 2: cost(150), 3: {"error": "timeout"}}, ended=False)
    [found] = spent(campaign)
    swift, qwen = found["models"]
    assert (found["common"], found["all"]) == (2, False)
    assert (swift["written"], swift["total_written"], swift["answers"]) == (150, 5500, 10) and (qwen["written"], qwen["answers"]) == (100, 2)
    assert swift["thinking"] is None  # a 0 with characters of thinking: the engine did not count them
    assert qwen["ratios"]["written"] == {"ratio": 200 / 300, "low": None, "high": None, "reads": "not enough data"}
    campaign.state.end_step("b1", 1)  # it stopped: its tokens do not count
    [found] = spent(campaign)
    assert [m["model"] for m in found["models"]] == ["swift"] and found["models"][0]["written"] == 550


def test_a_step_that_starts_again_waits_for_its_model(campaign):
    """The answers of the earlier try are there while the engine loads, and the index does not have the model yet."""
    for name, model in (("a1", "swift"), ("b1", "qwen"), ("a2", "swift")):
        used(campaign, name, model, {n: cost(100) for n in range(1, 11)})
    campaign.state.begin_step("a2", "a")
    campaign.state.step("a2", stage="load", run="a2", model_id=None)
    assert reader.answers_of(campaign.dir, campaign.find(campaign.document(), "a2"))["right"] == 10
    [found], [pair] = spent(campaign), compared(campaign)  # not a third model with the name of the step
    assert [(m["model"], m["answers"]) for m in found["models"]] == [("swift", 10), ("qwen", 10)]
    assert [side["model"] for side in pair["sides"]] == ["swift", "qwen"] and len(pair["rounds"]) == 1 and pair["more"] == []
    campaign.state.step("a2", stage="measure", model_id="swift")
    [found], [pair] = spent(campaign), compared(campaign)
    assert [(m["model"], m["answers"]) for m in found["models"]] == [("swift", 20), ("qwen", 10)] and [m["step"] for m in pair["more"]] == ["a2"]


def test_a_task_of_an_agent_has_a_time_and_no_speed(campaign):
    path = campaign.dir / "logs/deepswe.jsonl"
    now = time.time()
    path.write_text(json.dumps({"benchmark": "deepswe", "case_id": "one", "wall_start": now, "wall_end": now + 60, "completion_tokens": 600,
                                "prompt_tokens": 5, "correct": True}) + "\n")
    campaign.step("d1", files={"records": "logs/deepswe.jsonl"}, model_id="swift")
    [found] = spent(campaign)
    assert found["unit"] == "task" and found["models"][0]["time_s"] == pytest.approx(60) and found["models"][0]["tps"] is None


def test_a_campaign_with_no_quality_test_has_no_cost(campaign):
    campaign.step().real()
    assert spent(campaign) == []


# The price of the answers from a provider

PRICE = {"as_of": "2026-12-30", "provider": "Lab", "read": 0.1, "cached": 0.01, "write": 0.4, "similar": False, "name": None}


@pytest.fixture
def priced(campaign, monkeypatch):
    slots = {"swift": {"tune": "Base", "api": [PRICE]}, "qwen": {"tune": "Base", "api": [PRICE]}, "tuned": {"tune": "Swift 1.5 fine-tune", "api": [PRICE]},
             "near": {"tune": "Base", "api": [{**PRICE, "similar": True, "name": "Near 2"}]}, "free": {"tune": "Base", "api": []}}
    monkeypatch.setattr(reader.catalog, "technical", {"models": slots})
    return campaign


def test_the_api_price_counts_the_wrong_answers(priced):
    used(priced, "a1", "swift", {n: cost(100) for n in range(1, 11)})
    used(priced, "a2", "swift", {n: {**cost(100), "correct": n > 2} for n in range(1, 11)})
    used(priced, "b1", "qwen", {n: {**cost(100), "correct": n > 5} for n in range(1, 11)})
    swift, qwen = spent(priced)[0]["models"]
    one = (10 * 0.1 + 100 * 0.4) / 1e6
    assert swift["api"] == qwen["api"] == pytest.approx(one) and swift["total_api"] == pytest.approx(20 * one)
    assert swift["price"] == {"provider": "Lab", "as_of": "2026-12-30", "name": None, "mark": None, "at_most": False}
    assert swift["split"]["api"] == pytest.approx([9 * one, one]) and qwen["split"]["api"] == pytest.approx([5 * one, 5 * one])
    assert qwen["ratios"]["api_right"]["ratio"] == pytest.approx(9 / 5) and qwen["points"][0] == [100, 2, False, None, pytest.approx(one)]


def test_the_tokens_from_the_cache_have_their_price(priced):
    used(priced, "a1", "swift", {n: {**cost(100), "prompt_tokens": 1000, "cached_tokens": 900} for n in range(1, 11)})
    assert spent(priced)[0]["models"][0]["api"] == pytest.approx((100 * 0.1 + 900 * 0.01 + 100 * 0.4) / 1e6)


@pytest.mark.parametrize("model, mark", [("tuned", "base"), ("near", "similar")])
def test_a_price_of_other_weights_has_a_mark(priced, model, mark):
    used(priced, "a1", "swift", {n: cost(100) for n in range(1, 11)})
    used(priced, "b1", model, {n: cost(200) for n in range(1, 11)})
    other = spent(priced)[0]["models"][1]
    assert other["price"]["mark"] == mark and (other["ratios"]["api_right"] is None) == (mark == "similar")


def test_a_model_with_no_price(priced):
    used(priced, "a1", "free", {n: cost(100) for n in range(1, 11)})
    used(priced, "b1", "gone", {n: cost(100) for n in range(1, 11)})
    for m in spent(priced)[0]["models"]:
        assert m["api"] is m["price"] is m["split"]["api"] is m["total_api"] is None


@pytest.mark.parametrize("day, want", [("2026-12-01", 1), ("2027-01-10", 1), ("2027-02-01", 2), ("2027-03-01", 2)])
def test_a_new_price_does_not_change_an_old_result(day, want):
    slot = {"tune": "Base", "api": [{**PRICE, "read": 1}, {**PRICE, "as_of": "2027-02-01", "read": 2}]}
    assert reader.price_at(slot, day)["read"] == want


@pytest.mark.parametrize("fields, at_most", [({"turns": 2}, True), ({"turns": 2, "cached_tokens": 900}, False), ({"turns": 1}, False), ({}, True)])
def test_a_test_with_many_requests_and_no_cache_has_a_highest_price(priced, fields, at_most):
    """The records have the sum of the prompts of all the requests. Without the tokens of the cache, their price is a maximum."""
    for name, model in (("a1", "swift"), ("b1", "qwen")):
        path, now = priced.dir / f"logs/{name}.jsonl", time.time()
        path.write_text("".join(json.dumps({"benchmark": "tool-eval-bench", "case_id": f"TC-{n}", "wall_start": now, "wall_end": now + 2, "elapsed_s": 2.0,
                                            "prompt_tokens": 1000, "completion_tokens": 100, "correct": True, **fields}) + "\n" for n in range(1, 11)))
        priced.step(name, files={"records": str(path.relative_to(priced.dir))}, model_id=model)
        priced.state.end_step(name, 0)
    swift, qwen = spent(priced)[0]["models"]
    read = 100 * 0.1 + 900 * 0.01 if "cached_tokens" in fields else 1000 * 0.1
    assert swift["api"] == pytest.approx((read + 100 * 0.4) / 1e6) and swift["price"]["at_most"] is at_most
    assert (qwen["ratios"]["api_right"] is None) == at_most


def test_a_corrected_grade_moves_the_price_of_its_answer(priced):
    used(priced, "a1", "swift", {n: {**cost(100), "correct": n > 5, "wall_end": 100.0} for n in range(1, 11)})
    priced.edit(lambda d: priced.find(d, "a1")["files"].update(records="results/swift.jsonl"))
    one = (10 * 0.1 + 100 * 0.4) / 1e6
    assert spent(priced)[0]["models"][0]["split"]["api"] == pytest.approx([5 * one, 5 * one])
    again = priced.dir / "results/regraded/swift.jsonl"
    again.parent.mkdir()
    again.write_text('{"question_num": 5, "correct": true, "grade_reason": "pass", "wall_end": 200.0}\n')
    assert spent(priced)[0]["models"][0]["split"]["api"] == pytest.approx([6 * one, 4 * one])


def test_an_answer_with_no_grade_has_no_side(priced):
    used(priced, "a1", "swift", {n: {**cost(100), "correct": None if n == 1 else True} for n in range(1, 11)})
    [model] = spent(priced)[0]["models"]
    assert model["split"]["api"] is None and model["api"] is not None


def test_an_answer_with_no_prompt_tokens_has_no_price(priced):
    used(priced, "a1", "swift", {n: {**cost(100), "prompt_tokens": None if n == 1 else 10} for n in range(1, 11)})
    [model] = spent(priced)[0]["models"]
    assert model["api"] is model["total_api"] is model["split"]["api"] is None and model["price"]["provider"] == "Lab"
    assert [p[4] is None for p in model["points"]] == [True] + [False] * 9


def test_an_old_list_of_campaigns_has_no_price(campaign, monkeypatch):
    used(campaign, "a1", "swift", {n: cost(100) for n in range(1, 11)})
    used(campaign, "b1", "qwen", {n: cost(200) for n in range(1, 11)})
    for technical in ({}, {"models": {"swift": {"tune": "Base"}, "qwen": {}}}):
        monkeypatch.setattr(reader.catalog, "technical", technical)
        swift, qwen = spent(campaign)[0]["models"]
        assert swift["written"] == 100 and qwen["ratios"]["written"]["ratio"] == 2 and qwen["ratios"]["api_right"] is None
        assert [m[key] for m in (swift, qwen) for key in ("api", "price", "total_api")] == [None] * 6


# The energy of each answer (tools/bench/energy.py), which with_server.py writes in the records at the end of the test

def records(campaign, step, *rows):
    """The copy of the answers in results/, with their energy."""
    (campaign.dir / f"results/{step}.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    campaign.edit(lambda d: campaign.find(d, step)["files"].update(records=f"results/{step}.jsonl"))


def test_the_energy_comes_at_the_end_of_the_test(campaign):
    answers = {n: {**cost(100), "correct": n > 5, "wall_end": 100.0 + n} for n in range(1, 11)}
    used(campaign, "a1", "swift", answers, ended=False)
    records(campaign, "a1", *({"question_num": n, "wall_end": 100.0 + n, "energy_wh": 2.0} for n in answers))
    [before] = spent(campaign)[0]["models"]
    assert before["energy"] is None and before["waits"]
    campaign.state.end_step("a1", 0)
    [after] = spent(campaign)[0]["models"]
    assert (after["energy"], after["total_energy"], after["split"]["energy"], after["waits"]) == (2.0, 20.0, [10.0, 10.0], False)
    assert after["points"][0] == [100, 2, False, 2.0, None]


def test_the_energy_of_a_right_answer_counts_the_wrong_answers(campaign):
    for name, model, right in (("a1", "swift", 10), ("b1", "qwen", 5)):
        used(campaign, name, model, {n: {**cost(100), "correct": n <= right, "wall_end": 100.0 + n} for n in range(1, 11)}, ended=False)
        records(campaign, name, *({"question_num": n, "wall_end": 100.0 + n, "energy_wh": 3.0} for n in range(1, 11)))
        campaign.state.end_step(name, 0)
    qwen = spent(campaign)[0]["models"][1]
    assert qwen["energy"] == 3 and qwen["ratios"]["energy_right"]["ratio"] == pytest.approx(2)


def test_an_answer_of_another_try_does_not_get_the_energy(campaign):
    used(campaign, "a1", "swift", {1: {**cost(100), "wall_end": 101.0}, 2: {**cost(100), "wall_end": 102.0}}, ended=False)
    records(campaign, "a1", {"question_num": 1, "wall_end": 101.0, "energy_wh": 2.0}, {"question_num": 2, "wall_end": 99.0, "energy_wh": 2.0})
    campaign.state.end_step("a1", 0)
    [model] = spent(campaign)[0]["models"]
    assert model["energy"] is model["total_energy"] is model["split"]["energy"] is None and [p[3] for p in model["points"]] == [2.0, None]


@pytest.mark.parametrize("wrong", [None, "2", True, -1, float("nan")])
def test_a_wrong_energy_is_no_energy(campaign, wrong):
    used(campaign, "a1", "swift", {1: {**cost(100), "wall_end": 101.0}}, ended=False)
    records(campaign, "a1", {"question_num": 1, "wall_end": 101.0, "energy_wh": wrong})
    campaign.state.end_step("a1", 0)
    assert spent(campaign)[0]["models"][0]["energy"] is None


def test_the_energy_of_a_scenario_is_in_its_own_record(campaign):
    """tool-eval-bench has no folder of answers: the page reads the records."""
    now = time.time()
    (campaign.dir / "results/a1.jsonl").write_text("".join(json.dumps(
        {"benchmark": "tool-eval-bench", "case_id": f"TC-{n}", "wall_start": now, "wall_end": now + 2, "elapsed_s": 2.0, "prompt_tokens": 10,
         "completion_tokens": 100, "correct": n > 1, "energy_wh": 0.5}) + "\n" for n in range(1, 5)))
    campaign.step("a1", files={"records": "results/a1.jsonl"}, model_id="swift")
    campaign.state.end_step("a1", 0)
    [model] = spent(campaign)[0]["models"]
    assert (model["energy"], model["split"]["energy"]) == (0.5, [1.5, 0.5])


def test_the_power_of_the_whole_mac_or_nothing():
    row = {"t": 1, "sys_power_w": 61.52, "chip_power_w": 48.0}
    assert reader.sensors_of(row)[6] == 61.5 and reader.sensors_of({**row, "chip_power_w": 61.52})[6] is None and reader.sensors_of({"t": 1})[6] is None


def test_the_speeds_of_the_ssd_are_the_last_values_of_a_row():
    assert reader.sensors_of({"t": 1, "ssd_read_mb_s": 5912.34, "ssd_write_mb_s": 0})[7:] == [5912.3, 0]



# The copy of a campaign (tools/bench/recordings.py)

def saved(campaign):
    """The campaign ended and has a copy, and then its worktree is removed."""
    campaign.step().real()
    campaign.state.end_step("b1", 0)
    campaign.state.end_runner("done")
    assert recordings.save(campaign.dir) == 1


def test_a_recording_plays_after_its_worktree_is_gone(campaign):
    saved(campaign)
    before = reader.replay("alpha", "b1")
    shutil.rmtree(campaign.dir)
    after = reader.replay("alpha", "b1")
    assert after["step"] == before["step"] and after["step"]["requests"] and after["campaign"]["title"] == before["campaign"]["title"]
    assert [s["id"] for one in reader.steps() for s in one["steps"]] == ["b1"]


def test_the_worktree_is_read_while_it_exists(campaign):
    saved(campaign)
    ((folder, _),) = reader.Registry().load()
    assert folder == campaign.dir.resolve()


def test_a_copy_plays_without_its_line_in_the_registry(campaign):
    saved(campaign)
    shutil.rmtree(campaign.dir)
    shutil.rmtree(reader.state.registry())
    assert reader.replay("alpha", "b1")["step"]["id"] == "b1"


def test_a_copy_with_an_old_manifest_is_not_a_campaign_that_runs(campaign):
    (campaign.dir / "campaign.yaml").write_text("title: A\nstatus: running\n")
    saved(campaign)
    assert reader.replay("alpha", "b1")["campaign"]["running"]
    shutil.rmtree(campaign.dir)
    now = reader.replay("alpha", "b1")
    assert not now["campaign"]["running"] and not now["campaigns"][0]["running"]
    assert now["campaign"]["closed"] is None  # and it does not wait for a test: nothing says its status


def test_a_campaign_with_no_worktree_and_no_copy_is_not_shown(campaign):
    saved(campaign)
    shutil.rmtree(campaign.dir)
    shutil.rmtree(reader.state.recordings())
    assert reader.Registry().load() == [] and reader.replay("alpha", "b1") is None


# The notes of the agent

def note(campaign, text, t=None, **fields):
    with (campaign.dir / "logs/notes.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"t": t or time.time(), "agent": "claude", "text": text, "phase": "a", **fields}, ensure_ascii=False) + "\n")


def test_a_note_comes_in_the_next_look_and_only_then(campaign):
    campaign.step()
    view = reader.View()
    assert view.snapshot()["notes"] == []
    note(campaign, "Não cabe: 128k.", t=10.0)
    kind, change = view.poll()
    assert (kind, change["notes"]) == ("update", [{"t": 10.0, "agent": "claude", "text": "Não cabe: 128k.", "phase": "a", "at": None}])
    assert "notes" not in (view.poll() or (None, {}))[1]
    note(campaign, "It runs again.", t=20.0)
    assert [n["text"] for n in view.poll()[1]["notes"]] == ["Não cabe: 128k.", "It runs again."]
    assert [n["t"] for n in view.snapshot()["notes"]] == [10.0, 20.0]


def test_a_note_shows_no_folder_and_a_broken_one_is_left_out(campaign):
    campaign.step()
    note(campaign, "The log is /Users/someone/work/a.log now. " + "x" * 400)
    for broken in ({"text": None}, {"text": " "}, {"t": "now"}, {"t": float("inf")}):
        note(campaign, **{"text": "Broken.", **broken})
    note(campaign, "No agent.", agent=None, phase=7)
    first, last = reader.View().snapshot()["notes"]
    assert first["text"].startswith("The log is a.log now.") and len(first["text"]) == reader.NOTE_MAX
    assert (last["agent"], last["phase"]) == (None, None)


TARGETS = [{"kind": "question", "id": 12, "step": "b1", "started": 5.0}, {"kind": "chart", "id": "writing", "t": 9.0, "step": "b1", "started": 5.0},
           {"kind": "phase", "id": "a"}, {"kind": "part", "id": "test"}, {"kind": "part", "id": "timer"}]


@pytest.mark.parametrize("at", TARGETS)
def test_a_note_keeps_its_target(campaign, at):
    campaign.step()
    note(campaign, "Look.", at={**at, "more": "x"})
    assert reader.View().snapshot()["notes"][0]["at"] == at  # and no other field


@pytest.mark.parametrize("at", [
    7, [], {}, {"kind": "word", "id": "x"}, {"kind": ["part"], "id": "test"}, {**TARGETS[0], "id": "12"}, {**TARGETS[0], "id": True}, {**TARGETS[0], "id": 0},
    {**TARGETS[0], "started": None}, {**TARGETS[0], "step": 3}, {**TARGETS[1], "id": "power"}, {**TARGETS[1], "t": "9"}, {"kind": "phase", "id": 7},
    {"kind": "phase", "id": "x" * 400}, {"kind": "part", "id": "charts"}, {"kind": "part", "id": "result"}, {"kind": "part", "id": ["test"]}])
def test_a_wrong_target_does_not_lose_the_note(campaign, at):
    campaign.step()
    note(campaign, "Look.", at=at)
    [found] = reader.View().snapshot()["notes"]
    assert (found["text"], found["at"]) == ("Look.", None)


def test_the_page_knows_each_chart_that_the_command_writes():
    """rig.py and reader.py run apart, so each one has the names. Both read the names of the elements from note_targets.py."""
    source = (Path(reader.__file__).parents[1] / "rig.py").read_text()
    assert re.search(r"^CHARTS = (\(.*?\))", source, re.M)[1].replace('"', "'") == repr(reader.NOTE_CHARTS)


def test_the_notes_change_with_the_campaign_and_a_recording_has_them(campaign, tmp_path):
    campaign.finished("b0", 100)
    note(campaign, "The note of alpha.")
    beta = Campaign(tmp_path, "beta")
    beta.finished("b0", 100)
    assert [n["text"] for n in reader.View("alpha").snapshot()["notes"]] == ["The note of alpha."]
    assert reader.View("beta").snapshot()["notes"] == [] == reader.campaign_state("beta")["notes"]
    assert [n["text"] for n in reader.campaign_state("alpha")["notes"]] == ["The note of alpha."]
    recordings.save(campaign.dir)
    shutil.rmtree(campaign.dir)
    assert [n["text"] for n in reader.View("alpha").snapshot()["notes"]] == ["The note of alpha."]


def test_a_view_that_follows_the_live_campaign_takes_its_notes(campaign, tmp_path):
    campaign.step()
    note(campaign, "The note of alpha.")
    view = reader.View()
    campaign.state.end_runner("done")
    Campaign(tmp_path, "beta").step()
    kind, data = view.poll()
    assert kind == "snapshot" and data["campaign"]["id"] == "beta" and data["notes"] == []


def test_the_page_gets_the_last_notes_of_a_long_campaign(campaign):
    campaign.step()
    for i in range(reader.NOTES_KEEP + 5):
        note(campaign, f"Note {i}.", t=float(i + 1))
    found = reader.View().snapshot()["notes"]
    assert len(found) == reader.NOTES_KEEP and found[-1]["text"] == f"Note {reader.NOTES_KEEP + 4}."


def test_a_deleted_note_goes_away_from_an_open_page(campaign):
    """`rig notes --delete` writes another file."""
    for i, text in enumerate(("First.", "Wrong.")):
        note(campaign, text, t=10.0 + i)
    view, path = reader.View(), campaign.dir / "logs/notes.jsonl"
    for left in (["First."], []):
        new = path.with_name("new")
        new.write_text("".join(line for line in path.read_text().splitlines(keepends=True) if json.loads(line)["text"] in left))
        new.replace(path)
        assert [n["text"] for n in view.poll()[1]["notes"]] == left


# The keys

TOKEN = "ghp" + "_" + "a1B2c3D4" * 5  # invented, and in two parts for the secret scan


def in_parts(kind, text, size=7):
    return [(kind, text[i:i + size]) for i in range(0, len(text), size)]


def test_a_key_in_the_live_text_never_goes_out(campaign):
    campaign.step(files=TEXTS, started=time.time() - 60)
    write(campaign, 1, ("start", None))
    view = reader.View()
    data = json.loads(json.dumps(view.snapshot()))
    for row in [*in_parts("think", f"The key is {TOKEN}"), *in_parts("answer", f"Use {TOKEN}."), ("answer", f" Or {TOKEN}"), ("end", True)]:
        write(campaign, 1, row)
        kind, change = view.poll() or (None, None)
        assert "ghp" not in json.dumps(change)
        data = applied(data, kind, change) if kind else data
    live = data["step"]["live"]
    assert (live["thinking"], live["answer"], live["ended"]) == ("The key is [hidden]", "Use [hidden]. Or [hidden]", True)
    assert live["chars"] == [len(live["thinking"]), len(live["answer"])]
    assert reader.View().snapshot()["step"]["live"] == live


def test_a_key_in_the_text_of_a_recording_never_goes_out(campaign):
    rows = [*in_parts("think", f"The key is {TOKEN}"), *in_parts("answer", f"Use {TOKEN}")]
    spoken(campaign, (1, 110, *((i + 1, *row) for i, row in enumerate(rows)), (30, "end", True)), (2, 150, *((i, *row) for i, row in enumerate(rows, 1))))
    answers(campaign, 1)
    for one in reader.texts("alpha", "b1", 0)["tries"]:  # the second has no end
        assert ["".join(row[2] for row in one["rows"] if row[1] == part) for part in (0, 1)] == ["The key is [hidden]", "Use [hidden]"]
        assert [row[0] for row in one["rows"]] == sorted(row[0] for row in one["rows"])
    assert reader.question("alpha", "b1", 1)["thinking"] == "The key is [hidden]"


@pytest.mark.parametrize("short", [lambda text: reader.cut(text, 30), lambda text: reader.short({"question": 1, "name": "x" * 90 + " " + text})["name"][91:]])
def test_a_key_is_hidden_before_a_text_is_cut(short):
    """The part of a key that stays after the cut can be too short for the filter."""
    assert short(f"The key: {TOKEN} is here") == "The key: [hidden] is here"


def test_an_old_note_with_private_data_hides_it(campaign):
    """`rig note` refuses it now. A question of a test keeps an invented address."""
    note(campaign, "The rig is 10.0.0.7, of ana@example.com.")
    assert [n["text"] for n in reader.View().snapshot()["notes"]] == ["The rig is [hidden], of [hidden]."]
    assert reader.cut("The server is 10.0.0.7.") == "The server is 10.0.0.7."
