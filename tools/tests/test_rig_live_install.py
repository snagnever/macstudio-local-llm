"""The installer of the live page. LIVE_INSTALL_TEST prints the launchctl commands and does not run them."""
import json
import os
import plistlib
import socket
import subprocess
import time
import urllib.request
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "scripts/rig-live"
FILES = {"server.py", "reader.py", "state.py", "index.html", "run-live.sh"}


@pytest.fixture
def home(tmp_path):
    (tmp_path / "bin").mkdir()
    tailscale = tmp_path / "bin/tailscale"
    tailscale.write_text("""#!/bin/sh\necho '{"Self": {"DNSName": "Mac-Studio.example-net.ts.net."}}'\n""")
    tailscale.chmod(0o755)
    return tmp_path


def install(home, *args, test="1", tailscale="bin/tailscale"):
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "LIVE_INSTALL_TEST": test, "LIVE_TAILSCALE": str(home / tailscale)}
    return subprocess.run(["bash", str(SRC / "install.sh"), *args], env=env, capture_output=True, text=True, timeout=60)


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
