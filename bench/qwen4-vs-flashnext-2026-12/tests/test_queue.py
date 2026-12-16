import re
import signal
import subprocess
import time

import pytest

from qf_helpers import BENCH, SCRIPTS, Queue, clean_env

REPO = BENCH.parent
# Scripts other agents are writing at the same time as the queue: allowed to be missing for now.
BEING_WRITTEN = {"run-arm.sh", "swap_cost.sh", "ptbr_probe.py", "ferry_probe.py", "repo_qa.py", "specialist.py",
                 "vision_probe.py", "serve-vision.sh", "matrix_usage.py", "vision_fixtures.py", "page_check.py",
                 "blind_pairs.py"}

THREE = ["# comment", "p1 one echo one", "p1 two echo two", "p2 three echo three"]


def test_dry_run_lists_pending_and_finished(tmp_path):
    q = Queue(tmp_path, THREE)
    (q.logs / "done").mkdir(parents=True)
    (q.logs / "done" / "p1-two").write_text("0\n")
    r = q.run("--dry-run")
    assert r.returncode == 0, r.stderr
    assert r.stdout.splitlines() == ["pending p1 one echo one", "finished p1 two echo two", "pending p2 three echo three"]
    assert q.called("stop") == []  # a dry run touches nothing


def test_queue_continues_after_failed_line(tmp_path):
    q = Queue(tmp_path, ["p1 bad echo oops; exit 3", "p1 good echo fine"])
    r = q.run()
    assert r.stdout.splitlines()[-1] == "QUEUE: done", r.stdout + r.stderr
    assert q.mark("p1-bad") == "3" and q.mark("p1-good") == "0"
    assert (q.logs / "lines" / "p1-bad.log").read_text().strip() == "oops"
    assert len(q.called("gate")) == 1 and len(q.called("start")) == 1
    # a second start finds every marker and runs nothing
    assert q.run().stdout.splitlines()[-1] == "QUEUE: done"
    assert (q.logs / "lines" / "p1-good.log").read_text().strip() == "fine"


def test_command_runs_in_campaign_dir_with_stdin_closed(tmp_path):
    q = Queue(tmp_path, ["p1 env pwd; test -d scripts && echo has-scripts; cat | wc -c; echo $CAMPAIGN"])
    q.run()
    out = (q.logs / "lines" / "p1-env.log").read_text().split()
    assert out[0].endswith("qwen4-vs-flashnext-2026-12") and "has-scripts" in out and "0" in out


def test_stop_file_ends_after_current_line(tmp_path):
    q = Queue(tmp_path, [f'p1 a touch "{tmp_path}/logs/STOP"', "p1 b echo never"])
    r = q.run()
    assert r.stdout.splitlines()[-1] == "QUEUE: stopped" and r.returncode == 75
    assert [p.name for p in (q.logs / "done").iterdir()] == ["p1-a"]
    assert len(q.called("start")) == 1
    (q.logs / "STOP").unlink()
    assert q.run().stdout.splitlines()[-1] == "QUEUE: done"
    assert q.mark("p1-b") == "0"


def test_user_server_back_on_signal(tmp_path):
    q = Queue(tmp_path, [f'p1 long sleep 300 & echo $! > "{tmp_path}/child"; wait'])
    p = subprocess.Popen(q.cmd(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=q.env())
    for _ in range(100):
        if (tmp_path / "child").exists() and (tmp_path / "child").read_text().strip():
            break
        time.sleep(0.1)
    p.send_signal(signal.SIGTERM)
    out, _ = p.communicate(timeout=20)
    assert out.splitlines()[-1] == "QUEUE: stopped" and p.returncode == 75
    assert len(q.called("start")) == 1
    assert not list((q.logs / "done").iterdir())
    child = (tmp_path / "child").read_text().strip()
    assert subprocess.run(["kill", "-0", child], capture_output=True).returncode != 0


def test_guard_failure_stops_before_line(tmp_path):
    q = Queue(tmp_path, THREE)
    (tmp_path / "guard.sh").write_text("echo 'snapshot changed'; exit 1\n")
    r = q.run()
    assert r.stdout.splitlines()[-1] == "QUEUE: stopped"
    assert not list((q.logs / "lines").iterdir()) and not list((q.logs / "done").iterdir())
    assert len(q.called("start")) == 1


def test_bad_queue_file_is_refused_before_anything_starts(tmp_path):
    for lines in (["p1 only-two"], ["p1 a echo 1", "p1 a echo 2"]):
        q = Queue(tmp_path, lines)
        r = q.run()
        assert r.returncode == 65 and q.called("stop") == []


def referenced_paths(cmd):
    """Files a queue command names: scripts/<x> (campaign folder) and anything under bench/ (repo root)."""
    found = []
    for tok in re.findall(r"[\w$./{}-]*scripts/[\w.-]+\.(?:sh|py)", cmd):
        if "bench/" in tok:
            found.append((tok, REPO / tok[tok.index("bench/"):]))
        else:
            found.append((tok, SCRIPTS / tok.split("scripts/")[1]))
    for tok in re.findall(r"bench/[\w./-]+\.(?:sh|py)", cmd):
        if "/scripts/" not in tok:
            found.append((tok, REPO / tok))
    return found


def queue_lines(path):
    out = []
    for raw in path.read_text().splitlines():
        if raw.strip() and not raw.lstrip().startswith("#"):
            phase, ident, cmd = raw.split(None, 2)
            out.append((phase, ident, cmd))
    return out


QUEUE_FILES = sorted(SCRIPTS.glob("queue-*.txt"))


def test_queue_files_exist():
    assert [p.name for p in QUEUE_FILES] == [f"queue-{c}.txt" for c in "abcdelmnop"] + ["queue-p2.txt"]  # l, m, n, o, p, p2: stages added by the user (2026-12-09, 2026-12-13, 2026-12-14, 2026-12-15, 2026-12-15, 2026-12-16)


@pytest.mark.parametrize("path", QUEUE_FILES, ids=lambda p: p.name)
def test_queue_files_parse(path):
    lines = queue_lines(path)
    assert lines, "empty queue file"
    keys = [f"{p}-{i}" for p, i, _ in lines]
    assert len(keys) == len(set(keys)), "duplicate ids"
    for phase, ident, cmd in lines:
        assert re.fullmatch(r"[a-z0-9]+", phase) and re.fullmatch(r"[A-Za-z0-9._-]+", ident), (phase, ident)
        for tok, target in referenced_paths(cmd):
            if target.exists():
                continue
            assert target.name in BEING_WRITTEN and target.parent == SCRIPTS, f"{phase}-{ident}: {tok} does not exist"
    r = subprocess.run(["bash", str(SCRIPTS / "queue.sh"), "--dry-run", str(path)], capture_output=True, text=True,
                       env=clean_env({"LOGS_DIR": "/nonexistent-logs"}))
    assert r.returncode == 0, r.stderr
    assert len(r.stdout.splitlines()) == len(lines)


def test_referenced_paths_detects_missing_script():
    assert referenced_paths("bash scripts/nope.sh x")[0][1] == SCRIPTS / "nope.sh"
    assert "nope.sh" not in BEING_WRITTEN
