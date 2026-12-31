import json

import pytest

import index_past
import state

QUEUE = """#: speed | Speed probe
#: speed a1 | Splash 1.8.2
speed a1 bash scripts/run-arm.sh a 1
speed a2 bash scripts/run-arm.sh a 2
check c1 bash scripts/check.sh
speed a3 bash scripts/run-arm.sh a 3
"""


@pytest.fixture
def campaign(tmp_path, monkeypatch):
    """An old campaign: a1 and a2 ran with with_server.py, c1 had no server, and a3 did not run."""
    monkeypatch.setenv("BENCH_REGISTRY", str(tmp_path / "registry"))
    folder = tmp_path / "old"
    for name in ("logs/lines", "logs/done", "results", "scripts"):
        (folder / name).mkdir(parents=True)
    (folder / "campaign.yaml").write_text("title: The old one\n")
    (folder / "scripts/queue.txt").write_text(QUEUE)
    runs = []
    for at, (step, run, code) in enumerate([("speed-a1", "r1", 0), ("speed-a2", "r2", 3)]):
        (folder / f"logs/lines/{step}.log").write_text(
            f">>> 2026-12-26 23:27:41 {run}: starting the server, log in /x\n>>> 2026-12-26 23:29:07 {run}: ready after 86.6 s\n")
        (folder / f"logs/done/{step}").write_text(f"{code}\n")
        (folder / f"results/{run}.jsonl").write_text("{}\n")
        runs += [{"name": run, "wall_start": 1.0, "wall_end": 2.0},  # an earlier try
                 {"name": run, "wall_start": 1000.0 + at * 100, "wall_end": 1050.0 + at * 100, "model_id": "m", "server_command": ["splash", run]}]
    (folder / "logs/r1-status.jsonl").write_text("{}\n")
    (folder / "logs/lines/check-c1.log").write_text("fine\n")
    (folder / "logs/done/check-c1").write_text("0\n")
    (folder / "results/runs.jsonl").write_text("".join(json.dumps(row) + "\n" for row in runs) + "broken")
    return folder


def run(campaign, *more):
    return index_past.main(["--campaign", str(campaign), *more, str(campaign / "scripts/queue.txt")])


def index(campaign):
    return json.loads((campaign / "logs/state.json").read_text())


def test_an_old_campaign_gets_its_index(campaign):
    assert run(campaign) == 0
    found = index(campaign)
    a1, a2, c1, a3 = found["steps"]
    assert (a1["title"], a1["started"], a1["ended"], a1["status"], a1["run"], a1["model_id"]) == ("Splash 1.8.2", 1000.0, 1050.0, "ok", "r1", "m")
    assert a1["server_command"] == ["splash", "r1"]
    assert a1["files"] == {"line_log": "logs/lines/speed-a1.log", "records": "results/r1.jsonl", "engine_status": "logs/r1-status.jsonl"}
    assert (a2["status"], a2["exit_code"]) == ("failed", 3)
    assert (c1["status"], c1["started"], c1["files"]) == ("ok", None, {}) and a3["status"] == "pending"
    assert [p["title"] for p in found["phases"]] == ["Speed probe", None] and found["title"] == "The old one"
    assert found["updated"] == 1150.0 and not state.alive(found)  # it does not come before a newer campaign
    assert [d["campaign"] for d in state.read_all()] == ["old"]


def test_a_second_time_changes_nothing(campaign):
    run(campaign)
    first = index(campaign)
    assert run(campaign) == 0 and index(campaign) == first


def test_an_index_that_exists_keeps_its_steps(campaign):
    one = state.State(campaign)
    one.start_runner("queue", "scripts/queue.txt")
    one.begin_step("speed-a2", "speed", "Mine")
    one.end_step("speed-a2", 0)
    one.end_runner("done")
    before = index(campaign)
    assert run(campaign) == 0
    after, step = index(campaign), lambda d: state.find_step(d, "speed-a2")
    assert step(after)["started"] == step(before)["started"] and step(after)["files"] == {}
    assert state.find_step(after, "speed-a1")["started"] == 1000.0
    assert (after["runner"], after["updated"]) == (before["runner"], before["updated"])


def test_the_titles_can_come_from_a_file(campaign, tmp_path):
    titles = tmp_path / "titles.txt"
    titles.write_text("#: check | The check\n#: speed a2 | Splash 1.9.2\n")
    assert run(campaign, "--titles", str(titles)) == 0
    found = index(campaign)
    assert [p["title"] for p in found["phases"]] == ["Speed probe", "The check"] and found["steps"][1]["title"] == "Splash 1.9.2"
    titles.write_text("Splash 1.9.2\n")
    assert run(campaign, "--titles", str(titles)) == 65


def test_print_writes_nothing(campaign, capsys):
    assert run(campaign, "--print") == 0
    assert json.loads(capsys.readouterr().out)["steps"][0]["run"] == "r1" and not (campaign / "logs/state.json").exists()


def test_a_campaign_that_runs_is_not_changed(campaign):
    state.State(campaign).start_runner("queue", "scripts/queue.txt")
    before = index(campaign)
    assert run(campaign) == 75 and index(campaign) == before


def test_bad_arguments(campaign, tmp_path):
    assert index_past.main([]) == 64 and run(tmp_path / "none") == 64
    (campaign / "scripts/queue.txt").write_text("one two\n")
    assert run(campaign) == 65
