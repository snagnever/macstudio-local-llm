"""The installer of the live page. No test uses the launchd of this Mac: LIVE_INSTALL_TEST prints the launchctl commands and does not
run them, and LIVE_LAUNCHCTL is a fake that keeps its state in the temporary home folder."""
import json
import os
import plistlib
import shutil
import signal
import socket
import subprocess
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from fakes import fake

SRC = Path(__file__).resolve().parents[1] / "scripts/rig-live"
FILES = {"server.py", "reader.py", "catalog.py", "note_targets.py", "scenarios.py", "state.py", "queue_file.py", "stats.py", "energy.py", "secret_filter.py", "index.html", "format.js", "motion.js", "enter.js", "talk.js", "replay.js", "pause.js", "check.js", "scene.js", "cost.js", "speed.js", "profile.js", "predictions.js", "result.js", "guide.js", "agent.js", "temml.min.js",
         "temml.LICENSE", "run-live.sh", "atkinson-next.woff2", "atkinson-next.LICENSE", "atkinson-mono.woff2", "atkinson-mono.LICENSE"}
# `loaded` is the service in launchd. A test makes the other files: `refuse-new` refuses each version that is not the earlier one,
# `refuse-all` refuses every version, `no-bootout` keeps the service, `bootout-error` stops it and reports an error, `slow-bootstrap`
# starts the service and returns 1 s later, and `on-bootout` is a script that runs after the stop.
LAUNCHCTL = """#!/bin/sh
cd "$HOME" || exit 1
case "$1" in
  print) test -e loaded ;;
  bootout)
    test ! -e no-bootout || exit 5
    rm loaded || exit 3
    test ! -e on-bootout || sh ./on-bootout
    test ! -e bootout-error || exit 36 ;;
  bootstrap)
    test ! -e loaded && test ! -e refuse-all || exit 5
    test ! -e refuse-new || grep -q '^earlier$' .local/opt/rig-live/reader.py || exit 5
    cp "$3" loaded
    test ! -e slow-bootstrap || sleep 1 ;;
esac
"""


@pytest.fixture
def home(tmp_path):
    (tmp_path / "bin").mkdir()
    fake(tmp_path / "bin/tailscale", """#!/bin/sh\necho '{"Self": {"DNSName": "Mac-Studio.example-net.ts.net."}}'\n""")
    fake(tmp_path / "bin/launchctl", LAUNCHCTL)
    yield tmp_path
    for folder in (tmp_path / ".local/opt", tmp_path / "Library/LaunchAgents"):
        if folder.exists():
            folder.chmod(0o755)


def environment(home, tailscale="bin/tailscale", **more):
    return {"PATH": os.environ["PATH"], "HOME": str(home), "LIVE_INSTALL_TEST": "1", "LIVE_TAILSCALE": str(home / tailscale),
            "LIVE_LAUNCHCTL": str(home / "bin/launchctl"), **more}


def install(home, *args, source=SRC, **more):
    return subprocess.run(["bash", str(source / "install.sh"), *args], env=environment(home, **more), capture_output=True, text=True,
                          timeout=60)


def paths(home):
    return (home / ".local/opt/rig-live", home / ".config/rig-live/hosts", home / "Library/LaunchAgents/local.rig-live.plist")


def test_print_changes_nothing(home):
    before = sorted(home.rglob("*"))
    done = install(home, "--print")
    assert done.returncode == 0, done.stderr
    assert sorted(home.rglob("*")) == before
    for word in (*FILES, "hosts", "local.rig-live.plist", "launchctl bootstrap"):
        assert word in done.stdout


def test_the_install_has_the_files_and_the_service(home):
    done = install(home)
    root, hosts, plist = paths(home)
    assert done.returncode == 0, done.stderr
    assert {p.name for p in root.iterdir()} == FILES
    service = plistlib.loads(plist.read_bytes())
    assert service["Label"] == "local.rig-live" and service["ProgramArguments"] == ["/bin/bash", str(root / "run-live.sh"), "service"]
    assert (service["ProcessType"], service["LowPriorityIO"], service["RunAtLoad"], service["KeepAlive"]) == ("Background", True, True, True)
    assert hosts.read_text().splitlines()[-1] == "mac-studio.example-net.ts.net"
    assert "example-net" not in done.stdout + done.stderr


def test_a_second_install_updates_the_files_and_keeps_the_names(home):
    install(home)
    root, hosts, _ = paths(home)
    (root / "reader.py").write_text("old")
    hosts.write_text("mine\n")
    assert install(home).returncode == 0
    assert (root / "reader.py").read_text() == (SRC / "reader.py").read_text() and hosts.read_text() == "mine\n"


def test_without_tailscale_it_says_how_to_add_a_name(home):
    done = install(home, tailscale="nothing")
    assert done.returncode == 0 and "hosts" in done.stdout and not paths(home)[1].exists()


def test_stop_keeps_the_files(home):
    install(home)
    root, hosts, plist = paths(home)
    assert install(home, "stop", "--print").returncode == 0 and plist.exists()
    assert install(home, "stop").returncode == 0
    assert not plist.exists() and hosts.exists() and {p.name for p in root.iterdir()} == FILES


def test_a_wrong_argument(home):
    assert install(home, "--force").returncode == 64


def test_a_missing_file_stops_the_install(home, tmp_path):
    copy = tmp_path / "copy"
    copy.mkdir()
    (copy / "install.sh").write_text((SRC / "install.sh").read_text())
    done = subprocess.run(["bash", str(copy / "install.sh")], capture_output=True, text=True,
                          env={"PATH": os.environ["PATH"], "HOME": str(home), "LIVE_INSTALL_TEST": "1"})
    assert done.returncode == 66 and not paths(home)[0].exists()


@pytest.mark.parametrize("mode", [[], ["service"]])
def test_the_installed_service_runs_without_the_repository(home, mode):
    install(home)
    root = paths(home)[0]
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    process = subprocess.Popen(["bash", str(root / "run-live.sh"), *mode], cwd="/", stderr=subprocess.DEVNULL,
                               env={"PATH": os.environ["PATH"], "HOME": str(home), "LIVE_PORT": str(port), "LIVE_HOST": "127.0.0.1"})
    try:
        end = time.time() + 20
        while True:
            try:
                answer = urllib.request.urlopen(f"http://localhost:{port}/api/steps", timeout=5).read()
                break
            except OSError:
                assert time.time() < end and process.poll() is None
                time.sleep(0.1)
        assert json.loads(answer) == []
    finally:
        process.terminate()
    assert process.wait(timeout=20) == 0
    log = home / "Library/Logs/rig-live.log"
    assert log.exists() == bool(mode) and (not mode or "start on" in log.read_text())


@pytest.fixture
def page(home):
    """The address of the page. It answers when the fake launchd has the service, and not when `broken-new` exists and the files are new."""
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            up = (home / "loaded").exists() and (is_earlier(home) or not (home / "broken-new").exists())
            self.send_response(200 if up else 503)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield {"LIVE_INSTALL_TEST": "", "LIVE_ADDRESS": f"http://127.0.0.1:{server.server_port}", "LIVE_WAIT": "1"}
    server.shutdown()
    server.server_close()


def is_earlier(home):
    return (paths(home)[0] / "reader.py").read_text() == "earlier\n"


def install_earlier(home):
    """An installed page that runs, with files and a plist that differ from the version of the checkout."""
    install(home)
    root, _, plist = paths(home)
    (root / "reader.py").write_text("earlier\n")
    plist.write_text(plist.read_text().replace("Background", "Standard"))
    shutil.copy(plist, home / "loaded")
    return snapshot(home)


def snapshot(home):
    """Every file of the page, and the service that launchd has. A file that the installer forgets is here too."""
    root, _, plist = paths(home)
    files = [p for folder in (root.parent, plist.parent) for p in folder.rglob("*") if p.is_file()]
    return {str(p.relative_to(home)): p.read_bytes() for p in [*files, home / "loaded"] if p.exists()}


def test_an_update_starts_the_new_version(home, page):
    install_earlier(home)
    done = install(home, **page)
    root, _, plist = paths(home)
    assert done.returncode == 0, done.stderr
    assert not is_earlier(home) and plistlib.loads((home / "loaded").read_bytes())["ProcessType"] == "Background"
    assert {p.name for p in root.parent.iterdir()} == {"rig-live"} and [p.name for p in plist.parent.iterdir()] == [plist.name]


def test_a_copy_that_fails_does_not_stop_the_page(home, page):
    before = install_earlier(home)
    copy = home / "checkout/tools/scripts/rig-live"
    shutil.copytree(SRC, copy)
    (home / "checkout/tools/bench").mkdir()
    for name in ("state.py", "queue_file.py", "stats.py", "energy.py", "secret_filter.py"):
        (home / "checkout/tools/bench" / name).write_text("new")
    (copy / "index.html").chmod(0)
    (home / "on-bootout").write_text("touch was-stopped")
    done = install(home, source=copy, **page)
    assert snapshot(home) == before and not (home / "was-stopped").exists()
    assert done.returncode == 1 and "not changed" in done.stderr


def test_a_plist_that_is_not_valid_does_not_stop_the_page(home, page):
    before = install_earlier(home)
    (home / "on-bootout").write_text("touch was-stopped")
    done = install(home, LIVE_ROOT=str(home / "a&b"), **page)
    assert snapshot(home) == before and not (home / "was-stopped").exists()
    assert done.returncode == 1 and "not changed" in done.stderr


def test_a_service_that_does_not_start_brings_back_the_earlier_page(home, page):
    before = install_earlier(home)
    (home / "refuse-new").touch()
    done = install(home, **page)
    assert done.returncode == 1
    assert "bootstrap" in done.stderr and "the earlier page runs again" in done.stderr
    assert snapshot(home) == before


def test_a_plist_that_cannot_change_brings_back_the_earlier_page(home, page):
    before = install_earlier(home)
    (home / "on-bootout").write_text("chmod 444 Library/LaunchAgents/local.rig-live.plist; chmod 555 Library/LaunchAgents")
    done = install(home, **page)
    after = snapshot(home)
    assert done.returncode == 1 and "the earlier page runs again" in done.stderr
    assert {name: after.get(name) for name in before} == before


def test_a_new_page_that_does_not_answer_brings_back_the_earlier_page(home, page):
    before = install_earlier(home)
    (home / "broken-new").touch()
    done = install(home, **page)
    assert done.returncode == 69 and "did not answer" in done.stderr and "the earlier page runs again" in done.stderr
    assert snapshot(home) == before


def update_that_waits(home, page, seconds):
    """An update to a version that does not answer. It returns when launchd has the new service."""
    (home / "broken-new").touch()
    process = subprocess.Popen(["bash", str(SRC / "install.sh")], env=environment(home, **{**page, "LIVE_WAIT": seconds}),
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    end = time.time() + 15
    while not (home / "loaded").exists() or "Background" not in (home / "loaded").read_text():
        assert time.time() < end and process.poll() is None
        time.sleep(0.05)
    return process


def test_an_interrupted_wait_brings_back_the_earlier_page(home, page):
    before = install_earlier(home)
    process = update_that_waits(home, page, "20")
    process.send_signal(signal.SIGTERM)
    _, errors = process.communicate(timeout=30)
    assert process.returncode == 1 and "interrupted" in errors and "the earlier page runs again" in errors
    assert snapshot(home) == before


@pytest.mark.parametrize("moment", ["slow-bootstrap", "wait"])
def test_a_lost_connection_does_not_stop_the_recovery(home, page, moment):
    before = install_earlier(home)
    (home / moment).touch()
    process = update_that_waits(home, page, "3")
    process.stdout.close()
    process.stderr.close()
    assert process.wait(timeout=30) in (1, 69)    # 1: the installer wrote a line before the end of the wait
    assert snapshot(home) == before


def test_it_says_when_the_earlier_page_does_not_run_again(home, page):
    before = install_earlier(home)
    (home / "refuse-all").touch()
    done = install(home, **page)
    assert done.returncode == 1 and "the earlier page does not run" in done.stderr
    del before["loaded"]
    assert snapshot(home) == before


def test_a_page_that_was_stopped_before_stays_stopped_after_a_failure(home, page):
    install_earlier(home)
    assert install(home, "stop", **page).returncode == 0
    before = snapshot(home)
    (home / "refuse-new").touch()
    done = install(home, **page)
    assert done.returncode != 0 and "was stopped before" in done.stderr
    assert snapshot(home) == before


@pytest.mark.parametrize("problem, code", [("refuse-all", 1), ("broken-new", 69)])
def test_a_first_install_that_fails_leaves_no_service(home, page, problem, code):
    (home / problem).touch()
    done = install(home, **page)
    assert done.returncode == code and "no earlier version" in done.stderr
    assert snapshot(home) == {} and "example-net" not in done.stdout + done.stderr


def test_a_service_that_does_not_stop_keeps_the_earlier_page(home, page):
    before = install_earlier(home)
    (home / "no-bootout").touch()
    done = install(home, **page)
    assert done.returncode == 1 and "still has" in done.stderr and "the earlier page runs again" in done.stderr
    assert snapshot(home) == before


def test_an_error_of_bootout_is_not_a_failure_when_the_service_stops(home, page):
    install_earlier(home)
    (home / "bootout-error").touch()
    done = install(home, **page)
    assert done.returncode == 0, done.stderr
    assert not is_earlier(home)


def test_stop_says_when_the_service_does_not_stop(home, page):
    before = install_earlier(home)
    (home / "no-bootout").touch()
    done = install(home, "stop", **page)
    assert done.returncode != 0 and "still has" in done.stderr and "stopped." not in done.stdout
    assert snapshot(home) == before


def test_print_changes_nothing_in_a_page_that_runs(home, page):
    before = install_earlier(home)
    done = install(home, "--print", **page)
    assert done.returncode == 0 and "bootout" in done.stdout and "bootstrap" in done.stdout
    assert snapshot(home) == before
