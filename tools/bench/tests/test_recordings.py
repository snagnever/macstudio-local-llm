"""The copy of a campaign that stays after its worktree is gone."""
import json
import os
import shutil

import pytest

import recordings
import state
from test_with_server import args as server_args


@pytest.fixture
def campaign(tmp_path, monkeypatch):
    monkeypatch.setenv("BENCH_REGISTRY", str(tmp_path / "registry"))
    return make(tmp_path / "worktree")


def make(worktree, name="alpha"):
    folder = worktree / "bench" / name
    for sub in ("logs", "results"):
        (folder / sub).mkdir(parents=True)
    (folder / "campaign.yaml").write_text("title: Alpha\nstatus: running\n")
    index = state.State(folder)
    index.start_runner("queue", "queue.txt", lambda d: d["phases"].extend([{"id": "p1"}, {"id": "p2"}]))
    return index


def step(index, name, phase="p1", code=0, text="one\n", **files):
    index.begin_step(name, phase)
    files = {"memory": f"logs/{name}-mem.jsonl", "records": f"results/{name}.jsonl", **files}
    for path in files.values():
        (index.campaign / path).parent.mkdir(parents=True, exist_ok=True)
        (index.campaign / path).write_text(text)
    index.step(name, run=name, files=files)
    if code is not None:
        index.end_step(name, code)


def copy_of(name="alpha"):
    folder = state.recordings() / name
    return folder, json.loads((folder / "logs/state.json").read_text())


def test_the_copy_is_complete_without_the_worktree(campaign, tmp_path):
    step(campaign, "a", text_file="logs/a-text.jsonl")
    assert recordings.save(campaign.campaign) == 1
    shutil.rmtree(tmp_path / "worktree")
    folder, index = copy_of()
    assert folder == tmp_path / "rig-recordings/alpha" and state.valid(index)
    assert (folder / "campaign.yaml").exists()
    (saved,) = index["steps"]
    assert saved["files"].keys() == {"memory", "records", "text_file"}
    assert all((folder / path).read_text() == "one\n" for path in saved["files"].values())


def test_the_default_place_is_outside_of_every_checkout(monkeypatch):
    monkeypatch.delenv("BENCH_REGISTRY", raising=False)
    assert state.recordings() == state.Path.home() / ".local/share/rig-recordings"


@pytest.mark.parametrize("named", [True, False])
def test_the_answers_and_the_questions_of_a_quality_test_go_too(campaign, named):
    """An older index has no `answers`: they are in logs/<run>-answers/."""
    answers = campaign.campaign / "logs/a-answers/lcb_1.jsonl"
    step(campaign, "a", **({"answers": "logs/a-answers/lcb_1.jsonl"} if named else {}))
    answers.parent.mkdir(exist_ok=True)
    answers.write_text("{}\n")
    answers.with_name("lcb_1_questions.json").write_text("[]")
    recordings.save(campaign.campaign)
    folder, _ = copy_of()
    assert {p.name for p in (folder / "logs/a-answers").iterdir()} == {"lcb_1.jsonl", "lcb_1_questions.json"}


def test_the_corrected_grades_go_too(campaign):
    """They come after the end of the campaign, in results/regraded/ (rig-live/reader.py)."""
    step(campaign, "a", records="results/a.jsonl")
    for name in ("results/a.jsonl", "results/regraded/a.jsonl"):
        (campaign.campaign / name).parent.mkdir(parents=True, exist_ok=True)
        (campaign.campaign / name).write_text("{}\n")
    recordings.save(campaign.campaign)
    folder, _ = copy_of()
    assert (folder / "results/regraded/a.jsonl").is_file()


def test_a_step_that_runs_waits_for_its_end(campaign):
    step(campaign, "a")
    step(campaign, "b", phase="p2", code=None)
    assert recordings.save(campaign.campaign) == 1
    folder, index = copy_of()
    assert [s["id"] for s in index["steps"]] == ["a"] and [p["id"] for p in index["phases"]] == ["p1"]
    assert index["current"] is None and not (folder / "logs/b-mem.jsonl").exists()


def test_a_step_that_runs_again_keeps_the_earlier_copy_until_it_ends(campaign):
    step(campaign, "a")
    recordings.save(campaign.campaign)
    step(campaign, "a", code=None, text="again\n")
    recordings.save(campaign.campaign)
    folder, index = copy_of()
    assert index["steps"][0]["status"] == "ok" and (folder / "logs/a-mem.jsonl").read_text() == "one\n"
    campaign.end_step("a", 1)
    recordings.save(campaign.campaign)
    folder, index = copy_of()
    assert index["steps"][0]["status"] == "failed" and (folder / "logs/a-mem.jsonl").read_text() == "again\n"


def test_a_second_worktree_does_not_remove_the_steps_of_the_first(campaign, tmp_path):
    step(campaign, "a")
    recordings.save(campaign.campaign)
    other = make(tmp_path / "other")
    step(other, "b", phase="p2")
    recordings.save(other.campaign)
    folder, index = copy_of()
    assert [s["id"] for s in index["steps"]] == ["a", "b"] and [p["id"] for p in index["phases"]] == ["p1", "p2"]
    assert (folder / "logs/a-mem.jsonl").exists() and (folder / "logs/b-mem.jsonl").exists()


def test_only_a_changed_file_is_copied_again(campaign, monkeypatch):
    step(campaign, "a")
    recordings.save(campaign.campaign)
    copied, real = [], recordings.clone
    monkeypatch.setattr(recordings, "clone", lambda source, target: (copied.append(source.name), real(source, target)))
    recordings.save(campaign.campaign)
    assert copied == []
    (campaign.campaign / "results/a.jsonl").write_text("graded again\n")
    recordings.save(campaign.campaign)
    assert copied == ["a.jsonl"] and (copy_of()[0] / "results/a.jsonl").read_text() == "graded again\n"


def test_a_log_that_is_gone_from_the_worktree_stays_in_the_copy(campaign):
    step(campaign, "a")
    recordings.save(campaign.campaign)
    (campaign.campaign / "logs/a-mem.jsonl").unlink()
    recordings.save(campaign.campaign)
    assert (copy_of()[0] / "logs/a-mem.jsonl").exists()


def test_a_file_outside_of_the_campaign_is_not_copied(campaign, tmp_path):
    (tmp_path / "secret").write_text("no")
    step(campaign, "a")
    campaign.step("a", files={"x": "../../../secret", "y": str(tmp_path / "secret")})
    os.symlink(tmp_path / "secret", campaign.campaign / "logs/link")
    campaign.step("a", files={"z": "logs/link"})
    recordings.save(campaign.campaign)
    assert not [p for p in tmp_path.rglob("*") if "rig-recordings" in p.parts and p.name in ("secret", "link")]


def sensors_of(campaign, name):
    path = state.sensors_path(state.recordings() / "alpha", name)
    return [json.loads(line)["n"] for line in path.read_text().splitlines()] if path.exists() else None


def test_the_copy_has_the_sensors_of_each_step(campaign):
    step(campaign, "a")
    step(campaign, "b")
    for i, name in enumerate("ab", 1):
        campaign.step(name, started=100 * i, ended=100 * i + 50)
    queue = campaign.campaign / state.SENSORS
    queue.write_text("".join(json.dumps({"t": t, "n": n}) + "\n" for n, t in enumerate((99, 100, 150, 151, 220))) + '{"t": 2')
    recordings.save(campaign.campaign)
    assert sensors_of(campaign, "a") == [1, 2] and sensors_of(campaign, "b") == [4]
    queue.write_text("")  # a new queue starts its file again
    recordings.save(campaign.campaign)
    assert sensors_of(campaign, "a") == [1, 2]


def test_a_step_with_a_name_that_is_a_path_has_no_sensors(tmp_path):
    assert state.sensors_path(tmp_path, "../a") is None and state.sensors_path(tmp_path, "a-1.b") is not None


def test_sensors_that_fail_do_not_lose_the_recording(campaign, monkeypatch, capfd):
    def fail(*_):
        raise OSError("full")
    monkeypatch.setattr(recordings, "save_sensors", fail)
    step(campaign, "a")
    assert recordings.save(campaign.campaign) == 1 and copy_of()[1]["steps"] and "the sensors are not in the recording" in capfd.readouterr().err


def test_a_campaign_with_no_step_that_ended_makes_no_copy(campaign):
    assert recordings.save(campaign.campaign) == 0 and not state.recordings().exists()


def test_a_copy_that_fails_does_not_stop_the_caller(campaign, capfd):
    step(campaign, "a")
    state.recordings().write_text("a file where the folder must be")
    recordings.try_save(campaign.campaign)
    assert "the recording is not saved" in capfd.readouterr().err


def test_the_queue_saves_each_step(rig):
    (rig.tmp / "queue.txt").write_text('p1 a true\np1 b cp "$COPY" seen.json; false\n')
    env = {**rig.env(), "COPY": str(rig.tmp / "rig-recordings/campaign/logs/state.json")}
    rig.env = lambda: env
    r = rig.run("run_queue.py", "--campaign", rig.campaign, rig.tmp / "queue.txt", "--idle-min", 0, "--gap-s", 0, "--disk-min", 0)
    assert r.returncode == 1, r.stderr
    assert [s["id"] for s in json.loads((rig.campaign / "seen.json").read_text())["steps"]] == ["p1-a"]  # before the next line
    index = json.loads((rig.tmp / "rig-recordings/campaign/logs/state.json").read_text())
    assert [(s["id"], s["status"]) for s in index["steps"]] == [("p1-a", "ok"), ("p1-b", "failed")]
    assert index["activity"]["kind"] == "done" and index["runner"]["ended"]
    assert (rig.tmp / "rig-recordings/campaign/logs/lines/p1-b.log").exists()


def test_a_run_without_a_queue_is_saved(rig, port):
    assert rig.run(*server_args(rig, port, "true")).returncode == 0
    folder = rig.tmp / "rig-recordings/campaign"
    assert json.loads((folder / "logs/state.json").read_text())["steps"][0]["id"] == "a" and (folder / "logs/a-mem.jsonl").exists()


def test_the_copy_keeps_the_pauses_of_each_worktree(campaign, tmp_path):
    step(campaign, "a")
    campaign.begin_pause(10.0, "b", False)
    campaign.end_pause()
    recordings.save(campaign.campaign)
    recordings.save(campaign.campaign)      # the same pause is there one time
    other = make(tmp_path / "other")
    step(other, "b")
    other.begin_pause(20.0, "c", True)
    recordings.save(other.campaign)
    other.end_pause()
    recordings.save(other.campaign)         # and it gets its end
    assert [(p["requested"], bool(p["ended"])) for p in copy_of()[1]["pauses"]] == [(10.0, True), (20.0, True)]


def test_a_campaign_with_no_pause_gets_no_list(campaign):
    step(campaign, "a")
    recordings.save(campaign.campaign)
    assert "pauses" not in copy_of()[1]


def test_a_pause_that_is_not_readable_does_not_stop_the_copy(campaign):
    step(campaign, "a")
    campaign.begin_pause(10.0, "b", False)
    campaign.apply(lambda d: d["pauses"].extend(["broken", {"started": None}]))
    assert recordings.save(campaign.campaign) == 1
    assert [p["requested"] for p in copy_of()[1]["pauses"]] == [10.0]


def note(index, t, text):
    with (index.campaign / state.NOTES).open("a", encoding="utf-8") as f:
        f.write(json.dumps({"t": t, "agent": "claude", "text": text, "phase": "p1"}, ensure_ascii=False) + "\n")


def notes_of(name="alpha"):
    return [json.loads(line)["text"] for line in (state.recordings() / name / state.NOTES).read_text(encoding="utf-8").splitlines()]


def test_the_copy_keeps_the_notes_of_the_agent_from_each_worktree(campaign, tmp_path):
    step(campaign, "a")
    note(campaign, 10.0, "Não cabe.")
    recordings.save(campaign.campaign)
    note(campaign, 30.0, "Third.")
    (campaign.campaign / state.NOTES).open("a").write("broken\n[1]\n{}\n")
    recordings.save(campaign.campaign)      # a note is there one time
    other = make(tmp_path / "other")
    step(other, "b")
    note(other, 20.0, "Second.")
    recordings.save(other.campaign)
    assert notes_of() == ["Não cabe.", "Second.", "Third."]


def test_a_campaign_with_no_note_gets_no_file(campaign):
    step(campaign, "a")
    recordings.save(campaign.campaign)
    assert not (copy_of()[0] / state.NOTES).exists()


def test_notes_that_are_not_readable_do_not_stop_the_copy(campaign, capfd):
    step(campaign, "a")
    (campaign.campaign / state.NOTES).mkdir()
    assert recordings.save(campaign.campaign) == 1
    assert "notes" in capfd.readouterr().err
