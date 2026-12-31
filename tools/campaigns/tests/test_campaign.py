import json
import subprocess
from datetime import date
from pathlib import Path

import pytest
import yaml

import campaign

TODAY = date(2026, 12, 26)
MANIFEST = """\
id: c1
title: "T: one"
status: running
track: runtime
topics: [speed]
created: '2026-12-01'
started: '2026-12-02'
question: Does it work?
models: [m1, m2]  # keep this comment
links:
  plans:
  - plan.md
notes: 'line one
  line two'
"""
BACKLOG = """\
ideas:
- id: idea-a
  title: Idea A
  track: runtime
  topics: [speed]
  created: '2026-12-01'
  question: 'A: yes?'
  models:
  - m1
  references:
  - https://example.com/a
  notes: Note of A
- id: idea-b
  title: Idea B
  track: harness
  topics: [speed]
  created: '2026-12-01'
  question: B?
"""
WEIGHTS = """\
# a comment
state\tsince\tpath\trepository\trevision\tquant\tGB\tcampaign\treason
testing\t2026-12-02\tp/one.gguf\tr\tv\tq\t1\tc1\tarm A
testing\t2026-12-02\tp/other.gguf\tr\tv\tq\t1\tc2\tarm B
keep\t2026-12-02\tp/kept.gguf\tr\tv\tq\t1\tc1\tslot
"""


@pytest.fixture
def repo(tmp_path):
    cdir = tmp_path / "bench" / "c1"
    (cdir / "results").mkdir(parents=True)
    (cdir / "plan.md").write_text("plan\n")
    (cdir / "campaign.yaml").write_text(MANIFEST)
    (tmp_path / "bench" / "backlog.yaml").write_text(BACKLOG)
    (tmp_path / "reports").mkdir()
    weights = tmp_path / "tools" / "scripts" / "rig-weights.tsv"
    weights.parent.mkdir(parents=True)
    weights.write_text(WEIGHTS)
    return tmp_path


def run(root: Path, *args: str) -> int:
    return campaign.main(["--repo-root", str(root), *args], today=TODAY)


def manifest(root: Path, cid: str = "c1") -> dict:
    return yaml.safe_load((root / "bench" / cid / "campaign.yaml").read_text())


def ideas(root: Path) -> list[str]:
    return [i["id"] for i in yaml.safe_load((root / "bench" / "backlog.yaml").read_text())["ideas"]]


def board(root: Path) -> dict:
    data = json.loads((root / "reports" / "campaigns.json").read_text())
    return {c["id"]: c["status"] for c in data["campaigns"] + data["backlog"]}


def snapshot(root: Path) -> dict:
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def add_result(root: Path, **record) -> None:
    (root / "bench" / "c1" / "results" / "r.jsonl").write_text(json.dumps(record) + "\n")


def commit(root: Path, monkeypatch, when: str) -> None:
    for key in ("GIT_AUTHOR_DATE", "GIT_COMMITTER_DATE"):
        monkeypatch.setenv(key, when)
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com",
           "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
    for args in (["init", "-q"], ["add", "."], ["commit", "-qm", "x"]):
        subprocess.run([*git, *args], check=True)


WAITS = "waiting_for: [user]\nnext_step: Approve it\n"


# --- set_field ---

def test_set_field_replaces_a_value_and_keeps_the_other_lines():
    out = campaign.set_field(MANIFEST, "status", "blocked")
    assert out == MANIFEST.replace("status: running", "status: blocked")


def test_set_field_replaces_a_value_that_uses_more_than_one_line():
    out = campaign.set_field(MANIFEST, "notes", "short")
    assert yaml.safe_load(out)["notes"] == "short"
    assert "line two" not in out


def test_set_field_inserts_a_missing_field_in_the_order_of_the_schema():
    out = campaign.set_field(MANIFEST, "finished", "2026-12-20")
    assert "started: '2026-12-02'\nfinished: '2026-12-20'\nquestion:" in out


@pytest.mark.parametrize("value", ["a: b # c", "it's \\1 \\g<0>", "não é 100%", "two\nlines"])
def test_set_field_keeps_special_characters(value):
    assert yaml.safe_load(campaign.set_field(MANIFEST, "verdict", value))["verdict"] == value


# --- idea ---

def test_idea_adds_an_item_to_the_backlog_and_updates_the_board(repo):
    assert run(repo, "idea", "idea-c", "--title", "Idea C", "--track", "runtime", "--topics", "speed",
               "--question", "C: why?", "--models", "m1", "m2", "--notes", "N") == 0
    text = (repo / "bench" / "backlog.yaml").read_text()
    assert text.startswith(BACKLOG)
    item = yaml.safe_load(text)["ideas"][-1]
    assert item == {"id": "idea-c", "title": "Idea C", "track": "runtime", "topics": ["speed"], "created": "2026-12-26",
                    "question": "C: why?", "models": ["m1", "m2"], "notes": "N"}
    assert board(repo)["idea-c"] == "idea"


def test_idea_starts_an_empty_backlog(repo):
    (repo / "bench" / "backlog.yaml").write_text("ideas: []\n")
    assert run(repo, "idea", "idea-c", "--title", "C", "--track", "runtime", "--topics", "speed", "--question", "C?") == 0
    assert ideas(repo) == ["idea-c"]


def test_idea_with_the_id_of_a_campaign_changes_nothing(repo, capsys):
    before = snapshot(repo)
    assert run(repo, "idea", "c1", "--title", "C", "--track", "runtime", "--topics", "speed", "--question", "C?") == 1
    assert snapshot(repo) == before
    assert "duplicate id" in capsys.readouterr().err


# --- new ---

def test_new_creates_the_directory_the_plan_and_the_manifest(repo):
    assert run(repo, "new", "c2-2026-12", "--title", "Two", "--track", "harness", "--topics", "speed",
               "--question", "Q?", "--models", "m1", "--machine", "rig") == 0
    data = manifest(repo, "c2-2026-12")
    assert (data["id"], data["status"], data["created"]) == ("c2-2026-12", "proposed", "2026-12-26")
    assert data["links"]["plans"] == ["plan.md"]
    assert data["machine"] == "rig"
    assert (data["waiting_for"], data["next_step"]) == (["scripts"], "Write the plan and the scripts")
    plan = (repo / "bench" / "c2-2026-12" / "plan.md").read_text()
    assert plan.startswith("> Current status: see [campaign.yaml](campaign.yaml).\n")
    assert "`rig hold c2-2026-12`" in plan and "`rig release c2-2026-12`" in plan
    assert board(repo)["c2-2026-12"] == "proposed"


def test_new_takes_what_the_campaign_waits_for(repo):
    assert run(repo, "new", "c2", "--title", "T", "--track", "runtime", "--topics", "speed", "--question", "Q?",
               "--waiting-for", "user", "install", "--next-step", "Approve the download") == 0
    assert manifest(repo, "c2")["waiting_for"] == ["user", "install"]
    assert manifest(repo, "c2")["next_step"] == "Approve the download"


def test_new_from_an_idea_copies_its_fields_and_removes_only_that_idea(repo):
    assert run(repo, "new", "a-2026-12", "--from-idea", "idea-a") == 0
    data = manifest(repo, "a-2026-12")
    assert data["title"] == "Idea A"
    assert data["question"] == "A: yes?"
    assert data["models"] == ["m1"]
    assert data["notes"] == "Note of A"
    assert data["links"]["references"] == ["https://example.com/a"]
    assert data["created"] == "2026-12-26"
    assert ideas(repo) == ["idea-b"]


def test_new_with_the_id_of_an_idea_uses_that_idea(repo):
    assert run(repo, "new", "idea-b", "--title", "Better title") == 0
    assert manifest(repo, "idea-b")["title"] == "Better title"
    assert manifest(repo, "idea-b")["track"] == "harness"
    assert ideas(repo) == ["idea-a"]


def test_new_from_the_only_idea_leaves_an_empty_valid_backlog(repo):
    (repo / "bench" / "backlog.yaml").write_text(BACKLOG.split("- id: idea-b")[0])
    assert run(repo, "new", "a-2026-12", "--from-idea", "idea-a") == 0
    assert ideas(repo) == []


def test_new_without_a_required_field_changes_nothing(repo, capsys):
    before = snapshot(repo)
    assert run(repo, "new", "c2", "--title", "Two") == 1
    assert snapshot(repo) == before
    assert not (repo / "bench" / "c2").exists()
    assert "--track, --topics, --question" in capsys.readouterr().err


@pytest.mark.parametrize("cid", ["../x", "a/b", "Upper", ""])
def test_new_refuses_an_id_that_is_not_a_directory_name(repo, cid):
    before = snapshot(repo)
    assert run(repo, "new", cid, "--title", "T", "--track", "runtime", "--topics", "speed", "--question", "Q?") == 1
    assert snapshot(repo) == before


def test_new_refuses_a_directory_that_exists(repo):
    before = snapshot(repo)
    assert run(repo, "new", "c1", "--title", "T", "--track", "runtime", "--topics", "speed", "--question", "Q?") == 1
    assert snapshot(repo) == before


def test_new_removes_the_new_directory_when_the_build_fails(repo):
    (repo / "bench" / "broken").mkdir()     # no manifest: the build reports an error
    assert run(repo, "new", "c2", "--title", "T", "--track", "runtime", "--topics", "speed", "--question", "Q?") == 1
    assert not (repo / "bench" / "c2").exists()


# --- status ---

def test_status_running_sets_started_when_it_is_empty(repo):
    path = repo / "bench" / "c1" / "campaign.yaml"
    path.write_text(MANIFEST.replace("running", "approved").replace("'2026-12-02'", "null") + WAITS)
    assert run(repo, "status", "c1", "running") == 0
    assert (manifest(repo)["status"], manifest(repo)["started"]) == ("running", "2026-12-26")
    assert board(repo)["c1"] == "running"


def test_status_running_clears_what_the_campaign_waited_for(repo):
    path = repo / "bench" / "c1" / "campaign.yaml"
    path.write_text(MANIFEST.replace("running", "approved") + WAITS)
    assert run(repo, "status", "c1", "running") == 0
    assert (manifest(repo)["waiting_for"], manifest(repo)["next_step"]) == ([], None)


def test_status_running_adds_no_empty_field(repo):
    assert run(repo, "status", "c1", "running") == 0
    assert "waiting_for" not in manifest(repo) and "next_step" not in manifest(repo)


def test_status_blocked_needs_what_the_campaign_waits_for(repo, capsys):
    before = snapshot(repo)
    assert run(repo, "status", "c1", "blocked") == 1
    assert snapshot(repo) == before
    assert "next_step" in capsys.readouterr().err


def test_status_approved_can_wait_for_nothing(repo):
    path = repo / "bench" / "c1" / "campaign.yaml"
    path.write_text(MANIFEST.replace("running", "proposed") + WAITS)
    assert run(repo, "status", "c1", "approved", "--waiting-for", "--next-step", "Run the queue") == 0
    assert (manifest(repo)["waiting_for"], manifest(repo)["next_step"]) == ([], "Run the queue")


def test_status_approved_says_when_the_campaign_still_waits_for_the_user(repo, capsys):
    path = repo / "bench" / "c1" / "campaign.yaml"
    path.write_text(MANIFEST.replace("running", "proposed") + WAITS)
    assert run(repo, "status", "c1", "approved") == 0
    assert "still waits for the user" in capsys.readouterr().out


def test_status_keeps_a_started_date(repo):
    assert run(repo, "status", "c1", "blocked", "--waiting-for", "install", "--next-step", "N") == 0
    assert (manifest(repo)["status"], manifest(repo)["started"]) == ("blocked", "2026-12-02")


def test_status_running_clears_finished_when_a_campaign_opens_again(repo):
    path = repo / "bench" / "c1" / "campaign.yaml"
    path.write_text(MANIFEST.replace("running", "done")
                    .replace("question:", "finished: '2026-12-05'\nverdict: V\nquestion:"))
    assert run(repo, "status", "c1", "running") == 0
    assert manifest(repo)["finished"] is None


@pytest.mark.parametrize("status", ["done", "abandoned"])
def test_status_sends_done_and_abandoned_to_close(repo, capsys, status):
    before = snapshot(repo)
    assert run(repo, "status", "c1", status) == 1
    assert snapshot(repo) == before
    assert "close c1" in capsys.readouterr().err


def test_status_superseded_records_the_later_campaign(repo):
    assert run(repo, "new", "c2", "--title", "T", "--track", "runtime", "--topics", "speed", "--question", "Q?") == 0
    assert run(repo, "status", "c1", "superseded", "--superseded-by", "c2") == 0
    assert manifest(repo)["superseded_by"] == "c2"


def test_status_superseded_without_the_later_campaign_changes_nothing(repo):
    before = snapshot(repo)
    assert run(repo, "status", "c1", "superseded") == 1
    assert snapshot(repo) == before


def test_status_of_an_unknown_campaign_is_an_error(repo, capsys):
    assert run(repo, "status", "nope", "running") == 1
    assert "bench/nope/campaign.yaml" in capsys.readouterr().err


# --- close ---

def test_close_sets_the_status_the_verdict_and_the_measures(repo):
    add_result(repo, timestamp="2026-12-10T15:00:00+00:00", wall_s=3600, completion_tokens=7)
    assert run(repo, "close", "c1", "--verdict", "Yes: it works", "--finished", "2026-12-11") == 0
    data = manifest(repo)
    assert (data["status"], data["verdict"]) == ("done", "Yes: it works")
    assert data["finished"] == "2026-12-11"
    assert (data["compute_hours"], data["tokens_out"]) == (1.0, 7)
    assert "waiting_for" not in data
    assert "# keep this comment" in (repo / "bench" / "c1" / "campaign.yaml").read_text()
    assert board(repo)["c1"] == "done"


def test_close_clears_what_the_campaign_waited_for(repo):
    path = repo / "bench" / "c1" / "campaign.yaml"
    path.write_text(MANIFEST.replace("running", "blocked") + WAITS)
    assert run(repo, "close", "c1", "--abandoned", "--verdict", "No time") == 0
    assert (manifest(repo)["waiting_for"], manifest(repo)["next_step"]) == ([], None)


def test_close_without_a_verdict_changes_nothing(repo, capsys):
    add_result(repo, timestamp="2026-12-10T15:00:00+00:00", wall_s=3600)
    before = snapshot(repo)
    assert run(repo, "close", "c1", "--finished", "2026-12-10") == 1
    assert snapshot(repo) == before
    assert "--verdict" in capsys.readouterr().err


def test_close_uses_the_verdict_and_the_date_of_the_manifest(repo):
    path = repo / "bench" / "c1" / "campaign.yaml"
    path.write_text(MANIFEST.replace("question:", "finished: '2026-12-05'\nverdict: Ready\nquestion:"))
    add_result(repo, timestamp="2026-12-10T15:00:00+00:00", wall_s=60)
    assert run(repo, "close", "c1") == 0
    assert (manifest(repo)["verdict"], manifest(repo)["finished"]) == ("Ready", "2026-12-05")


def test_close_without_a_date_shows_the_dates_it_knows_and_changes_nothing(repo, capsys, monkeypatch):
    # The last timestamp can be days before the last run, so the command does not guess.
    add_result(repo, timestamp="2026-12-10T15:00:00+00:00", wall_s=60)
    commit(repo, monkeypatch, "2026-12-15T12:00:00+00:00")
    before = snapshot(repo)
    assert run(repo, "close", "c1", "--verdict", "V") == 1
    assert snapshot(repo) == before
    err = capsys.readouterr().err
    assert "--finished" in err and "2026-12-10" in err and "2026-12-15" in err


def test_close_abandoned_needs_a_verdict_and_no_date(repo):
    assert run(repo, "close", "c1", "--abandoned") == 1
    assert run(repo, "close", "c1", "--abandoned", "--verdict", "No time") == 0
    assert manifest(repo)["status"] == "abandoned"


def test_close_lists_the_weights_in_testing_and_the_empty_fields(repo, capsys):
    assert run(repo, "close", "c1", "--verdict", "V", "--finished", "2026-12-11") == 0
    out = capsys.readouterr().out
    assert "p/one.gguf" in out
    assert "p/other.gguf" not in out and "p/kept.gguf" not in out
    assert "metrics" in out and "links.summary" in out and "links.prs" in out


def test_close_with_a_date_before_the_start_changes_nothing(repo, capsys):
    before = snapshot(repo)
    assert run(repo, "close", "c1", "--verdict", "V", "--finished", "2026-11-01") == 1
    assert snapshot(repo) == before
    assert "is before started" in capsys.readouterr().err


def test_close_asks_for_the_conclusion_of_the_live_page(repo, capsys):
    before = snapshot(repo)
    close = lambda *more: run(repo, "close", "c1", "--verdict", "V", "--finished", "2026-12-29", *more)
    assert close() == 1 and snapshot(repo) == before
    err = capsys.readouterr().err
    assert "--conclusion" in err and "--plain-question" in err
    assert close("--plain-question", "Is it fast?") == 1 and snapshot(repo) == before
    assert "--plain-question" not in capsys.readouterr().err
    assert close("--plain-question", "Is it fast?", "--conclusion", "A" * 241) == 1 and snapshot(repo) == before
    assert close("--plain-question", "Is it fast?", "--conclusion", "Yes: it is.") == 0
    assert (manifest(repo)["plain_question"], manifest(repo)["plain_result"]) == ("Is it fast?", {"answer": "Yes: it is."})


def test_close_keeps_the_conclusion_and_the_numbers_of_the_manifest(repo):
    path = repo / "bench" / "c1" / "campaign.yaml"
    path.write_text(MANIFEST.replace("question:", "plain_question: Is it fast?\nplain_result:\n  answer: Old\n  conditions: One trial\nquestion:", 1))
    assert run(repo, "close", "c1", "--verdict", "V", "--finished", "2026-12-29", "--conclusion", "New") == 0
    assert manifest(repo)["plain_result"] == {"answer": "New", "conditions": "One trial"}
    path.write_text(path.read_text().replace("status: done", "status: running"))
    assert run(repo, "close", "c1") == 0 and manifest(repo)["plain_result"]["answer"] == "New"


# --- stale ---

def test_stale_lists_a_running_campaign_with_no_new_result(repo, capsys):
    add_result(repo, timestamp="2026-12-20T15:00:00+00:00", wall_s=60)
    assert run(repo, "stale") == 0
    out = capsys.readouterr().out
    assert "c1" in out and "2026-12-20" in out and "6 days" in out


def test_stale_leaves_out_a_campaign_with_a_recent_result(repo, capsys):
    add_result(repo, timestamp="2026-12-23T15:00:00+00:00", wall_s=60)   # 3 days: not more than 3
    assert run(repo, "stale") == 0
    assert "c1" not in capsys.readouterr().out
    assert run(repo, "stale", "--days", "2") == 0
    assert "c1" in capsys.readouterr().out


def test_stale_leaves_out_a_campaign_that_is_not_running(repo, capsys):
    path = repo / "bench" / "c1" / "campaign.yaml"
    path.write_text(MANIFEST.replace("status: running", "status: blocked") + WAITS)
    assert run(repo, "stale") == 0
    assert "c1" not in capsys.readouterr().out


def test_stale_uses_the_start_date_when_there_is_no_result(repo, capsys):
    assert run(repo, "stale") == 0
    assert "24 days" in capsys.readouterr().out


def test_stale_ignores_a_timestamp_before_the_start(repo, capsys):
    add_result(repo, wall_start=100.0, wall_end=160.0)      # a clock that does not start in 1970
    assert run(repo, "stale") == 0
    assert "24 days" in capsys.readouterr().out


def test_stale_uses_a_commit_of_results_that_is_later_than_the_last_timestamp(repo, capsys, monkeypatch):
    add_result(repo, timestamp="2026-12-10T15:00:00+00:00", wall_s=60)
    commit(repo, monkeypatch, "2026-12-15T12:00:00+00:00")
    assert run(repo, "stale") == 0
    assert "11 days" in capsys.readouterr().out


def test_stale_writes_nothing(repo):
    before = snapshot(repo)
    assert run(repo, "stale") == 0
    assert snapshot(repo) == before


# --- next, the order of the campaigns to run ---

NEXT = "# The order\nnext:\n  - c0\n  - c1  # soon\n\n"


def following(root: Path) -> list[str]:
    return yaml.safe_load((root / "bench" / "backlog.yaml").read_text())["next"]


@pytest.fixture
def ordered(repo):
    waits = MANIFEST.replace("status: running", "status: proposed\n" + WAITS.rstrip())
    (repo / "bench" / "c1" / "campaign.yaml").write_text(waits)
    (repo / "bench" / "c0").mkdir()
    (repo / "bench" / "c0" / "plan.md").write_text("plan\n")
    (repo / "bench" / "c0" / "campaign.yaml").write_text(waits.replace("id: c1", "id: c0"))
    (repo / "bench" / "backlog.yaml").write_text(NEXT + BACKLOG)
    return repo


def test_a_campaign_that_starts_leaves_the_list(ordered):
    assert run(ordered, "status", "c1", "approved") == 0 and following(ordered) == ["c0", "c1"]
    assert run(ordered, "status", "c1", "running") == 0 and following(ordered) == ["c0"]
    assert (ordered / "bench" / "backlog.yaml").read_text() == NEXT.replace("  - c1  # soon\n", "") + BACKLOG
    assert run(ordered, "close", "c0", "--abandoned", "--verdict", "No") == 0 and following(ordered) == []


def test_the_commands_for_ideas_keep_the_list(ordered):
    new = ["--title", "T", "--track", "runtime", "--topics", "speed", "--question", "Q?"]
    assert run(ordered, "new", "c2", "--from-idea", "idea-a", "--short-title", "Short", "--plain-question", "Is it fast?", "--about", "We measure it.", "--compares", "a on x-1", "a on x-2") == 0
    assert run(ordered, "new", "c3", "--from-idea", "idea-b") == 0
    assert ideas(ordered) == [] and following(ordered) == ["c0", "c1"]
    assert run(ordered, "idea", "idea-c", *new) == 0
    assert ideas(ordered) == ["idea-c"] and following(ordered) == ["c0", "c1"]
    assert manifest(ordered, "c2")["short_title"] == "Short" and "short_title" not in manifest(ordered, "c3")
    assert [manifest(ordered, "c2")[key] for key in ("plain_question", "about")] == ["Is it fast?", "We measure it."] and "about" not in manifest(ordered, "c3")
    assert manifest(ordered, "c2")["compares"] == ["a on x-1", "a on x-2"] and "compares" not in manifest(ordered, "c3")


# --- ready ---

READY_PLAN = "# T\n\n## Execution\n\n- `rig hold c1`, and `hf download r/one --revision v`\n"
READY_MANIFEST = (MANIFEST.replace("running", "proposed").replace("question:", "plain_question: Is it fast?\nabout: Two engines.\nquestion:", 1)
                  + "machine: rig\nwaiting_for: [user]\nnext_step: Approve it\n")


def make_ready(root: Path, text: str = READY_MANIFEST, plan: str = READY_PLAN) -> Path:
    folder = root / "bench" / "c1"
    (folder / "scripts").mkdir(exist_ok=True)
    (folder / "scripts" / "queue.txt").write_text("e1 a true\n")
    (folder / "plan.md").write_text(plan)
    (folder / "campaign.yaml").write_text(text)
    weights = root / "tools" / "scripts" / "rig-weights.tsv"
    weights.write_text(WEIGHTS.replace("p/one.gguf\tr\t", "p/one.gguf\tr/one\t"))
    return folder


def test_ready_says_nothing_is_missing_and_writes_nothing(repo, capsys):
    make_ready(repo)
    before = snapshot(repo)
    assert run(repo, "ready", "c1") == 0
    assert snapshot(repo) == before
    assert "nothing is missing" in capsys.readouterr().out


def test_ready_lists_each_todo_with_its_line(repo, capsys):
    make_ready(repo, plan=READY_PLAN + "- Who: TODO (a session)\n")
    assert run(repo, "ready", "c1") == 1
    assert "plan.md:6: - Who: TODO (a session)" in capsys.readouterr().out


def test_ready_finds_every_todo_of_a_new_plan(repo, capsys):
    assert run(repo, "new", "c2", "--title", "Two", "--track", "harness", "--topics", "speed", "--question", "Q?", "--machine", "rig") == 0
    assert run(repo, "ready", "c2") == 1
    out = capsys.readouterr().out
    plan = (repo / "bench" / "c2" / "plan.md").read_text()
    assert out.count("plan.md:") == sum("TODO" in line for line in plan.splitlines()) > 10
    assert "plain_question" in out and "about" in out and "scripts/" in out


@pytest.mark.parametrize("old, new, says", [
    ("plain_question: Is it fast?\n", "", "plain_question"),
    ("about: Two engines.\n", "", "about"),
    ("machine: rig\n", "", "machine"),
    ("models: [m1, m2]  # keep this comment\n", "", "models"),
    ("waiting_for: [user]", "waiting_for: [scripts]", "waiting_for has scripts"),
])
def test_ready_lists_the_empty_fields_of_the_manifest(repo, capsys, old, new, says):
    assert old in READY_MANIFEST
    make_ready(repo, READY_MANIFEST.replace(old, new))
    assert run(repo, "ready", "c1") == 1
    assert says in capsys.readouterr().out


@pytest.mark.parametrize("plan, says", [("# T\n\nrig hold c1\n", "Execution"), ("# T\n\n## Execução\n", "rig hold")])
def test_ready_wants_the_steps_that_share_the_rig(repo, capsys, plan, says):
    make_ready(repo, plan=plan)
    assert run(repo, "ready", "c1") == 1
    assert says in capsys.readouterr().out


def test_ready_asks_no_rig_step_of_a_campaign_of_the_client(repo):
    make_ready(repo, READY_MANIFEST.replace("machine: rig", "machine: client").replace("about: Two engines.\n", ""), plan="# T\n")
    assert run(repo, "ready", "c1") == 0


@pytest.mark.parametrize("status, waits, says", [("done", "campaign", "c0 is done"), ("running", "user", "c0 is running")])
def test_ready_compares_the_dependency_with_what_the_campaign_waits_for(repo, capsys, status, waits, says):
    other = repo / "bench" / "c0"
    other.mkdir()
    (other / "campaign.yaml").write_text(MANIFEST.replace("id: c1", "id: c0").replace("running", status))
    make_ready(repo, READY_MANIFEST.replace("[user]", f"[{waits}]") + "depends_on: [c0]\n")
    assert run(repo, "ready", "c1") == 1
    assert says in capsys.readouterr().out


def test_ready_finds_a_download_with_no_record(repo, capsys):
    folder = make_ready(repo)
    (folder / "scripts" / "get.sh").write_text("uvx --from huggingface_hub hf download o/New-Pack --revision x\n")
    assert run(repo, "ready", "c1") == 1
    out = capsys.readouterr().out
    assert "o/New-Pack" in out and "r/one" not in out


def test_ready_accepts_a_download_of_an_official_driver(repo):
    folder = make_ready(repo)
    (folder / "scripts" / "get.sh").write_text("hf download o/Slot\n")
    drivers = repo / "tools" / "scripts" / "rig-drivers" / "manifest.tsv"
    drivers.parent.mkdir()
    drivers.write_text("# comment\na\to/Slot\tfile\n")
    assert run(repo, "ready", "c1") == 0


def test_status_approved_shows_what_is_missing_and_still_writes(repo, capsys):
    make_ready(repo, plan=READY_PLAN + "TODO\n")
    assert run(repo, "status", "c1", "approved", "--waiting-for", "--next-step", "Run the queue") == 0
    assert manifest(repo)["status"] == "approved"
    assert "plan.md:6: TODO" in capsys.readouterr().out


def test_new_plan_has_the_parts_of_a_start(repo):
    assert run(repo, "new", "c2", "--title", "Two", "--track", "harness", "--topics", "speed", "--question", "Q?") == 0
    plan = (repo / "bench" / "c2" / "plan.md").read_text()
    heads = [line[3:] for line in plan.splitlines() if line.startswith("## ")]
    assert heads == ["Arms", "Recommended settings", "Measures", "Reading and rule (fixed before the run)", "Limits of the test",
                     "Approvals", "Execution", "Tasks"]
