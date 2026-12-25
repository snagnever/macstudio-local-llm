"""Stage P, split run (2026-12-16): harbor on the MacBook (longtail_mb.sh), model and guard on the Studio
(run-longtail-split.sh), and queue-p2.txt. The tests replace ssh, harbor and docker with fakes: the fake ssh runs
the command on this machine, so the "Studio" is a temporary folder. Nothing here starts a server or pulls an image."""
import http.server
import json
import os
import subprocess
import threading
import time
from pathlib import Path

import pytest
from qf_helpers import SCRIPTS, clean_env, run_script

JOB = "lt-x-mb"
MODEL = "ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS"
TASKS = ["serverpod__skills-30", "widgrensit__asobi-259", "johnynek__bosatsu-1699"]

FAKE_SSH = r'''#!/usr/bin/env python3
import os, subprocess, sys
a = sys.argv[1:]
down = os.environ.get("FAKE_SSH_DOWN")
if "-O" in a:
    op, sock = a[a.index("-O") + 1], a[a.index("-S") + 1]
    if op == "check":
        sys.exit(0 if os.path.exists(sock) and not (down and os.path.exists(down)) else 255)
    if op == "exit" and os.path.exists(sock):
        os.remove(sock)
    sys.exit(0)
if down and os.path.exists(down):
    sys.exit(255)
if "-M" in a:
    open(a[a.index("-S") + 1], "w").close()
    sys.exit(0)
sys.exit(subprocess.call(["bash", "-c", a[-1]]))
'''

FAKE_HARBOR = r'''#!/bin/bash
[[ "$1" == --version ]] && { echo "${FAKE_HARBOR_VERSION:-0.8.0}"; exit 0; }
echo "$$ $OPENAI_API_BASE $*" >> "$FAKE_LOG"
[[ "${FAKE_IGNORE_INT:-0}" == 1 ]] && trap '' INT
jobs=""; job=""; ids=""
while [[ $# -gt 0 ]]; do
  case "$1" in --jobs-dir) jobs="$2"; shift ;; --job-name) job="$2"; shift ;; -i) ids="$ids ${2#*/}"; shift ;; esac
  shift
done
for t in $ids; do
  mkdir -p "$jobs/$job/${t}__x"
  exc=null
  [[ "$t" == "${FAKE_INFRA:-none}" && "$job" != *-retry ]] && exc='{"exception_type": "EnvironmentStartTimeoutError"}'
  echo "{\"task_name\": \"longtail-swe/$t\", \"exception_info\": $exc}" > "$jobs/$job/${t}__x/result.json"
done
sleep "${FAKE_HARBOR_SLEEP:-0}"
'''

FAKE_DOCKER = '#!/bin/bash\ncase "$1" in info) echo 25769803776 ;; version) echo 29.0 ;; esac\nexit 0\n'


class Tunnel(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = {"/health": {"status": "ok"}, "/v1/models": {"data": [{"id": MODEL}]}}.get(self.path)
        self.send_response(200 if body else 404)
        self.end_headers()
        self.wfile.write(json.dumps(body or {}).encode())

    def log_message(self, *a):
        pass


@pytest.fixture
def rig(tmp_path):
    """A fake Studio campaign folder, fakes on PATH, and an HTTP server on the tunnel port."""
    fakes = tmp_path / "bin"
    fakes.mkdir()
    for name, text in (("ssh", FAKE_SSH), ("harbor", FAKE_HARBOR), ("docker", FAKE_DOCKER)):
        (fakes / name).write_text(text)
        (fakes / name).chmod(0o755)
    camp = tmp_path / "studio"
    rdv = camp / "logs" / "longtail" / "split" / JOB
    rdv.mkdir(parents=True)
    (camp / "results" / "longtail").mkdir(parents=True)
    (camp / "scripts").symlink_to(SCRIPTS)
    (camp / "results" / "longtail" / "smoke.ids").write_text("# comment\n" + "\n".join(TASKS) + "\n")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Tunnel)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    env = clean_env({"PATH": f"{fakes}:{os.environ['PATH']}", "STUDIO_CAMPAIGN": str(camp),
                     "MB_PORT": str(srv.server_address[1]), "MB_JOBS": str(tmp_path / "mbjobs"),
                     "FAKE_LOG": str(tmp_path / "harbor.log"), "MB_POLL_S": "1", "MB_TERM_AFTER_S": "2",
                     "MB_LOST_S": "3", "MB_READY_WAIT_S": "20"})
    yield {"tmp": tmp_path, "camp": camp, "rdv": rdv, "env": env, "log": tmp_path / "harbor.log"}
    srv.shutdown()


def studio_ready(rig):
    """What the Studio side writes before it waits: harbor.args (from run-longtail.sh --args) and ready."""
    r = run_script("run-longtail.sh", "--args", "k2k", JOB, str(rig["camp"] / "results/longtail/smoke.ids"), MODEL,
                   extra_env={"LONGTAIL_JOBS": "__MB_JOBS__"})
    assert r.returncode == 0, r.stderr
    (rig["rdv"] / "harbor.args").write_text(r.stdout)
    (rig["rdv"] / "ready").write_text("ready\n")


def mb(rig, *extra, env=None, wait=True):
    cmd = ["bash", str(SCRIPTS / "longtail_mb.sh"), "studio", JOB, *extra]
    e = {**rig["env"], **(env or {})}
    if wait:
        return subprocess.run(cmd, capture_output=True, text=True, env=e, timeout=120)
    return subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=e)


def wait_for(pred, timeout=30):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if pred():
            return True
        time.sleep(0.2)
    return False


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def test_mb_done_path_with_infra_retry(rig):
    studio_ready(rig)
    r = mb(rig, env={"FAKE_INFRA": TASKS[1]})
    assert r.returncode == 0, r.stdout + r.stderr
    assert (rig["rdv"] / "mb-state").read_text().startswith("done rc=0")
    assert (rig["rdv"] / "hb").exists()
    runs = rig["camp"] / "logs" / "longtail-runs"
    assert sorted(p.name for p in (runs / JOB).iterdir()) == sorted(f"{t}__x" for t in TASKS)
    assert [p.name for p in (runs / f"{JOB}-retry").iterdir()] == [f"{TASKS[1]}__x"]
    calls = rig["log"].read_text().splitlines()
    assert len(calls) == 2
    port = rig["env"]["MB_PORT"]
    assert all(c.split()[1:3] == [f"http://127.0.0.1:{port}/v1", "run"] for c in calls)
    assert f"--jobs-dir {rig['tmp'] / 'mbjobs'}" in calls[0] and "reasoning_effort=xhigh" in calls[0]
    assert f"--job-name {JOB}-retry -i longtail-swe/{TASKS[1]}" in calls[1] and TASKS[0] not in calls[1]


def test_mb_trip_stops_harbor_with_sigterm_fallback(rig):
    studio_ready(rig)
    p = mb(rig, env={"FAKE_IGNORE_INT": "1", "FAKE_HARBOR_SLEEP": "120"}, wait=False)
    assert wait_for(lambda: rig["log"].exists() and rig["log"].read_text().strip())
    pid = int(rig["log"].read_text().split()[0])
    (rig["camp"] / "logs" / "longtail" / f"GUARD-TRIP-{JOB}").write_text("LOW MEMORY\n")
    out, _ = p.communicate(timeout=60)
    assert p.returncode == 3, out
    assert "SIGTERM" in out
    assert (rig["rdv"] / "mb-state").read_text().startswith("stopped the Studio guard tripped")
    assert not alive(pid)
    assert (rig["camp"] / "logs" / "longtail-runs" / JOB).is_dir()  # what existed was copied


def test_mb_abort_stops_harbor(rig):
    studio_ready(rig)
    p = mb(rig, env={"FAKE_HARBOR_SLEEP": "120"}, wait=False)
    assert wait_for(lambda: rig["log"].exists() and rig["log"].read_text().strip())
    pid = int(rig["log"].read_text().split()[0])
    (rig["rdv"] / "abort").write_text("time cap\n")
    out, _ = p.communicate(timeout=60)
    assert p.returncode == 3, out
    assert (rig["rdv"] / "mb-state").read_text().startswith("stopped the Studio wrote abort")
    assert not alive(pid)


def test_mb_lost_studio_stops_harbor(rig):
    studio_ready(rig)
    down = rig["tmp"] / "down"
    p = mb(rig, env={"FAKE_HARBOR_SLEEP": "120", "FAKE_SSH_DOWN": str(down)}, wait=False)
    assert wait_for(lambda: rig["log"].exists() and rig["log"].read_text().strip())
    pid = int(rig["log"].read_text().split()[0])
    down.write_text("")
    out, _ = p.communicate(timeout=60)
    assert p.returncode == 3, out
    assert "did not answer" in out
    assert not alive(pid)


def test_mb_abort_before_ready_exits(rig):
    (rig["rdv"] / "abort").write_text("server smoke failed\n")
    r = mb(rig)
    assert r.returncode == 3 and "abort before ready" in r.stdout
    assert not rig["log"].exists()


def test_mb_refuses_other_harbor_version(rig):
    studio_ready(rig)
    r = mb(rig, env={"FAKE_HARBOR_VERSION": "0.9.1"})
    assert r.returncode == 69 and "harbor 0.8.0 needed" in r.stdout
    assert not rig["log"].exists()


def test_mb_dry_run_runs_no_harbor(rig):
    r = mb(rig, "--dry-run")
    assert r.returncode == 0, r.stdout + r.stderr
    for s in ("DRY-RUN: ok", "tunnel /health: ok", MODEL, "write and read in the Studio split folder: ok",
              f"--job-name {JOB}", f"--jobs-dir {rig['tmp'] / 'mbjobs'}", "not cached"):
        assert s in r.stdout, s
    assert not rig["log"].exists()
    assert not list((rig["camp"] / "logs" / "longtail" / "split").glob("dry-run-*"))


def studio_wait(rig, extra=None):
    env = {"SPLIT_DIR": str(rig["rdv"].parent), "SPLIT_TRIP": str(rig["tmp"] / "trip"), "SPLIT_POLL_S": "1",
           "SPLIT_START_WAIT_S": "2", "SPLIT_HB_MAX_S": "3", "SPLIT_STOP_WAIT_S": "2", **(extra or {})}
    return run_script("run-longtail-split.sh", "--wait", JOB, "3", extra_env=env)


@pytest.mark.mac
def test_studio_wait_no_heartbeat_aborts(rig):
    (rig["rdv"] / "ready").write_text("")
    r = studio_wait(rig)
    assert r.returncode == 3 and "no heartbeat" in (rig["rdv"] / "abort").read_text()


def test_studio_wait_done(rig):
    (rig["rdv"] / "ready").write_text("")
    (rig["rdv"] / "hb").write_text("")
    (rig["rdv"] / "mb-state").write_text("done rc=0\n")
    r = studio_wait(rig)
    assert r.returncode == 0 and not (rig["rdv"] / "abort").exists()


def test_studio_wait_trip_aborts(rig):
    (rig["rdv"] / "ready").write_text("")
    (rig["rdv"] / "hb").write_text("")
    (rig["tmp"] / "trip").write_text("LOW MEMORY: free 7.9 GB\n")
    r = studio_wait(rig)
    assert r.returncode == 3 and "guard: LOW MEMORY" in (rig["rdv"] / "abort").read_text()


@pytest.mark.mac
def test_studio_wait_stale_heartbeat_aborts(rig):
    (rig["rdv"] / "ready").write_text("")
    hb = rig["rdv"] / "hb"
    hb.write_text("")
    old = time.time() - 60
    os.utime(hb, (old, old))
    r = studio_wait(rig)
    assert r.returncode == 3 and "older than" in (rig["rdv"] / "abort").read_text()


@pytest.mark.mac
def test_studio_and_macbook_together(rig):
    """Both sides at once: the Studio waits, the MacBook runs the fake harbor, copies, and reports done."""
    studio_ready(rig)
    env = clean_env({"SPLIT_DIR": str(rig["rdv"].parent), "SPLIT_TRIP": str(rig["tmp"] / "trip"),
                     "SPLIT_POLL_S": "1", "SPLIT_START_WAIT_S": "30", "SPLIT_HB_MAX_S": "10"})
    studio = subprocess.Popen(["bash", str(SCRIPTS / "run-longtail-split.sh"), "--wait", JOB, "3"],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    r = mb(rig, env={"FAKE_HARBOR_SLEEP": "3"})
    out, _ = studio.communicate(timeout=60)
    assert r.returncode == 0, r.stdout
    assert studio.returncode == 0, out
    assert "MacBook: done rc=0" in out


def test_split_print():
    r = run_script("run-longtail-split.sh", "k2k", "lt-k2k-smoke-mb", str(SCRIPTS.parent / "results/longtail/smoke.ids"),
                   "--print")
    assert r.returncode == 0, r.stderr
    for s in ("ARM_SPLASH_TAG=1.8.2", "run-arm.sh k2k 262144 --tag lt-k2k-smoke-mb", "--inner k2k lt-k2k-smoke-mb",
              "--jobs-dir __MB_JOBS__", "reasoning_effort=xhigh", "-i longtail-swe/johnynek__bosatsu-1699"):
        assert s in r.stdout, s


def test_split_usage():
    assert run_script("run-longtail-split.sh", "q8h", "j", "/nonexistent").returncode == 64
    assert run_script("longtail_mb.sh", "studio").returncode == 64


def test_queue_p2(tmp_path):
    r = run_script("queue.sh", "--dry-run", str(SCRIPTS / "queue-p2.txt"), extra_env={"LOGS_DIR": str(tmp_path)})
    assert r.returncode == 0, r.stderr
    assert r.stdout.split()[:5] == ["pending", "p2", "smoke-k2-mb", "bash", "scripts/run-longtail-split.sh"]
    assert "k2k lt-k2k-smoke-mb results/longtail/smoke.ids" in r.stdout
