import signal
import subprocess
import time
from collections import Counter

from sp_helpers import Queue, SCRIPTS, clean_env

TWO = ["# comment", "cc1 v178 rc1 131072 1 r1 c", "cc2 mlx rm2 131072 1 r1"]


def plan_lines():
    return [x.split() for x in (SCRIPTS / "queue.txt").read_text().splitlines() if x.strip() and not x.startswith("#")]


def test_queue_dry_run_covers_plan(tmp_path):
    r = subprocess.run(["bash", str(SCRIPTS / "queue.sh"), "--dry-run"], capture_output=True, text=True,
                       env=clean_env({"LOGS_DIR": str(tmp_path)}))
    assert r.returncode == 0, r.stderr
    arms = [x.split()[1:] for x in r.stdout.splitlines() if x.startswith("pending ")]
    assert Counter(a[0] for a in arms) == {"cc1": 12, "cc2": 12, "cc2s": 15, "syn": 15, "long": 4}
    assert arms == plan_lines()
    assert len({tuple(a) for a in arms}) == 58


def test_queue_orders_are_balanced():
    def cells(phase, tag, task=None):
        return [x[1] for x in plan_lines() if x[0] == phase and x[5] == tag and (task is None or x[6] == task)]
    for phase, order in (("cc2", ["v178", "v177", "v150", "mlx"]), ("cc2s", ["v178", "v178c8", "v177", "v150", "mlx"])):
        assert [cells(phase, t) for t in ("r1", "r2", "r3")] == [order, order[::-1], order]
    for task in "cd":
        assert cells("cc1", "r1", task) == ["v178", "v150", "mlx"] and cells("cc1", "r2", task) == ["mlx", "v150", "v178"]


def test_resume_skips_done(tmp_path):
    q = Queue(tmp_path, TWO)
    r = q.run()
    assert r.returncode == 0 and r.stdout.splitlines()[-1] == "QUEUE: done", r.stdout + r.stderr
    assert q.called("arm") == ["arm v178 rc1 131072 --repeat 1 --tag r1 task=c", "arm mlx rm2 131072 --repeat 1 --tag r1 task="]
    assert len(q.called("gate")) == 2  # one per phase
    assert (q.logs / "done" / "cc1-v178-rc1-131072-r1-c").read_text().strip() == "0"
    assert q.run().stdout.splitlines()[-1] == "QUEUE: done"
    assert len(q.called("arm")) == 2


def test_failed_arm_gets_a_marker_and_the_queue_goes_on(tmp_path):
    q = Queue(tmp_path, TWO, arm_body="exit 3")
    assert q.run().stdout.splitlines()[-1] == "QUEUE: done"
    assert len(q.called("arm")) == 2
    assert (q.logs / "done" / "cc2-mlx-rm2-131072-r1").read_text().strip() == "3"


def test_phase_argument_selects_arms(tmp_path):
    q = Queue(tmp_path, TWO)
    q.run("cc2")
    assert [x.split()[1] for x in q.called("arm")] == ["mlx"]


def test_stop_file_ends_after_current_arm(tmp_path):
    q = Queue(tmp_path, TWO, arm_body=f'touch "{tmp_path}/logs/STOP"')
    r = q.run()
    assert len(q.called("arm")) == 1 and r.stdout.splitlines()[-1] == "QUEUE: stopped"
    assert len(q.called("start")) == 1
    assert len(list((q.logs / "done").iterdir())) == 1


def test_guard_failure_stops_before_the_arm(tmp_path):
    q = Queue(tmp_path, TWO)
    (tmp_path / "guard.sh").write_text("echo 'snapshot changed'; exit 1\n")
    r = q.run()
    assert q.called("arm") == [] and r.stdout.splitlines()[-1] == "QUEUE: stopped"
    assert len(q.called("start")) == 1


def test_exit_restores_user_server(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    q = Queue(tmp_path / "a", TWO, arm_body="exit 1")
    q.run()
    assert len(q.called("start")) == 1

    # SIGTERM in the middle of an arm: the arm and its children end, no marker, the server comes back at once.
    q = Queue(tmp_path / "b", TWO, arm_body=f'sleep 300 & echo $! > "{tmp_path}/child"; wait')
    p = subprocess.Popen(q.cmd(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=q.env())
    for _ in range(100):
        if (tmp_path / "child").exists() and (tmp_path / "child").read_text().strip():
            break
        time.sleep(0.1)
    p.send_signal(signal.SIGTERM)
    out, _ = p.communicate(timeout=20)
    assert len(q.called("start")) == 1 and out.splitlines()[-1] == "QUEUE: stopped"
    assert len(q.called("arm")) == 1 and not list((q.logs / "done").iterdir())
    child = (tmp_path / "child").read_text().strip()
    assert subprocess.run(["kill", "-0", child], capture_output=True).returncode != 0
