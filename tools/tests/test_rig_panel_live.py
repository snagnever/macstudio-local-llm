"""The model panel with the real llama-swap and fake model servers, on free ports. It loads no model.

PANEL_TEST_BIN=<path of llama-swap> uvx --with pytest --with pyyaml pytest tools/tests/test_rig_panel_live.py
"""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
import yaml

SRC = Path(__file__).resolve().parents[1] / "scripts" / "rig-panel"
BIN = os.environ.get("PANEL_TEST_BIN")
pytestmark = pytest.mark.skipif(not BIN, reason="PANEL_TEST_BIN is not set")
KEY = "sk-test"
# In place of Splash: it takes 1 s to be ready and 2 s to stop, has no page at /, answers 403 to a name other than
# mac-studio and the loopback address, and writes each start and end to a file.
SERVER = '''
import http.server, json, signal, sys, threading, time
name, port, log = sys.argv[1], int(sys.argv[2]), sys.argv[3]
start = time.time()
if len(sys.argv) > 4: start = 0
def note(what):
    with open(log, "a") as f: f.write(f"{what} {name}\\n")
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def answer(self):
        ready, host = time.time() - start > 1, self.headers["Host"].split(":")[0]
        status = 403 if host not in ("127.0.0.1", "mac-studio") else 503 if not ready else 404 if self.path.split("?")[0] == "/" else 200
        if self.path.startswith("/v1/models/") and self.path != f"/v1/models/{name}": status = 404
        body = json.dumps({"model": name, "key": self.headers["Authorization"]}).encode()
        self.send_response(status); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self): self.answer()
    def do_POST(self): self.rfile.read(int(self.headers["Content-Length"])); self.answer()
server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
def stop(*_):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    def end():
        time.sleep(2); note("end"); server.shutdown()
    threading.Thread(target=end).start()
signal.signal(signal.SIGTERM, stop)
note("start"); server.serve_forever()
'''


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def panel(tmp_path):
    home, root, state, log = tmp_path, tmp_path / "root", tmp_path / "state", tmp_path / "events"
    for folder in (root, state, home / "rig-drivers"):
        folder.mkdir()
    text = (SRC / "config.yaml").read_text()
    ports = {p: str(free_port()) for p in sorted(set(re.findall(r"proxy: http://127\.0\.0\.1:(\d+)", text)))}
    (root / "config.yaml").write_text(re.sub(r"(proxy: http://127\.0\.0\.1:)(\d+)", lambda m: m[1] + ports[m[2]], text))
    (home / "server.py").write_text(SERVER)
    for driver, prefix in (("flashnext", "flashnext"), ("qwen4-35b", "qwen4"), ("nemochonk", "nemochonk")):
        cases = "".join(f"{prefix}-{slot}) port={ports[port]} ;; " for slot, port in slots(prefix))
        (home / "rig-drivers" / f"serve-{driver}.sh").write_text(
            f'name={prefix}-$1; case $name in {cases} esac\n[[ ! -e "$HOME/refuse" ]] || {{ echo refused >&2; exit 69; }}\n'
            f'exec "{sys.executable}" "$HOME/server.py" $name $port "{log}"\n')
    shutil.copy(BIN, root / "llama-swap")
    digest = hashlib.sha256(KEY.encode()).hexdigest()
    install = (SRC / "install.sh").read_text()
    grants = re.search(r"grants: (\[.*\])", install)[0]
    (state / "auth.yaml").write_text(f"keys:\n  - name: panel\n    key: sha256:{digest}\n    {grants}\n")
    port = free_port()
    env = {"HOME": str(home), "PATH": os.environ["PATH"], "PANEL_ROOT": str(root), "PANEL_STATE": str(state),
           "PANEL_PORT": str(port), "SECRET_OF_THE_CALLER": "x"}
    process = subprocess.Popen(["/bin/bash", str(SRC / "run-panel.sh")], env=env)

    def call(path, method="GET", body=None, key=KEY, timeout=30, **headers):
        request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method, headers=headers,
                                         data=None if body is None else json.dumps(body).encode())
        if key:
            request.add_header("Authorization", f"Bearer {key}")
        try:
            with urllib.request.urlopen(request, timeout=timeout) as answer:
                return answer.status, answer.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode()
    call.events = lambda: log.read_text().split("\n")[:-1] if log.exists() else []
    # What the Load button sends. Splash has no page there (--no-webui): the answer is 404 after the model is ready.
    call.load = lambda name: call(f"/upstream/{name}/", Host="mac-studio:4002")
    call.running = lambda: [m["model"] for m in json.loads(call("/running")[1])["running"]]
    call.process, call.home, call.ports, call.log, call.port = process, home, ports, log, port
    for _ in range(100):
        try:
            if call("/health", key=None)[0] == 200:
                break
        except OSError:
            time.sleep(0.1)
    yield call
    if process.poll() is None:
        process.terminate()
        process.wait(20)


def slots(prefix):
    for name, model in yaml.safe_load((SRC / "config.yaml").read_text())["models"].items():
        if name.startswith(prefix + "-"):
            yield name.removeprefix(prefix + "-"), model["proxy"].rsplit(":", 1)[1]


def test_nothing_runs_until_a_person_loads_a_model(panel):
    assert panel.running() == [] and panel.events() == []


@pytest.mark.parametrize("path", ["/running", "/v1/models", "/upstream/qwen4-concise/", "/api/models/unload", "/logs"])
def test_a_request_without_the_key_is_refused(panel, path):
    for key in (None, "sk-other"):
        assert panel(path, method="POST" if "unload" in path else "GET", key=key)[0] == 401
    assert panel.events() == []


def test_new_key_stops_the_old_one_and_not_the_model(panel):
    panel.load("qwen4-concise")
    state = panel.home / "state"
    subprocess.run(["/bin/bash", str(SRC / "install.sh"), "new-key"], check=True,
                   env={"HOME": str(panel.home), "PATH": os.environ["PATH"], "PANEL_STATE": str(state)})
    for _ in range(40):
        if panel("/running")[0] == 401:
            break
        time.sleep(0.25)
    assert panel("/running")[0] == 401
    status, answer = panel("/running", key=(state / "panel.key").read_text())
    assert status == 200 and "qwen4-concise" in answer and panel.events() == ["start qwen4-concise"]


def test_a_change_of_model_waits_for_the_end_of_the_old_one(panel):
    assert panel.load("flashnext-concise")[0] == 404
    assert panel.running() == ["flashnext-concise"]
    assert panel.load("qwen4-concise")[0] == 404             # the same port
    assert panel.load("nemochonk-uncensored")[0] == 404      # another port
    assert panel.running() == ["nemochonk-uncensored"]
    assert panel.events() == ["start flashnext-concise", "end flashnext-concise", "start qwen4-concise",
                              "end qwen4-concise", "start nemochonk-uncensored"]


def test_unload_stops_the_model(panel):
    panel.load("flashnext-concise")
    assert panel("/api/models/unload/flashnext-concise", method="POST")[0] == 200
    assert panel.running() == [] and panel.events() == ["start flashnext-concise", "end flashnext-concise"]


def test_a_launcher_that_refuses_gives_an_error_and_the_next_try_works(panel):
    (panel.home / "refuse").touch()
    assert panel.load("qwen4-concise")[0] >= 500 and panel.running() == []
    (panel.home / "refuse").unlink()
    panel.load("qwen4-concise")
    assert panel.running() == ["qwen4-concise"]


def test_the_playground_reaches_the_model_without_the_key_of_the_panel(panel):
    body = {"model": "qwen4-concise", "messages": []}
    status, answer = panel("/v1/chat/completions", method="POST", body=body, Host="mac-studio:4002")
    assert (status, json.loads(answer)) == (200, {"model": "qwen4-concise", "key": None})
    # The name of the HTTPS certificate: Splash refuses it, so the panel is published as http://mac-studio:4002.
    assert panel("/v1/chat/completions", method="POST", body=body, Host="mac-studio.example.ts.net:4002")[0] == 403


def test_a_server_from_outside_the_panel_is_never_shown_as_the_model(panel):
    port = panel.ports["8585"]
    outside = subprocess.Popen([sys.executable, str(panel.home / "server.py"), "outside", port, str(panel.log), "ready"])
    launcher = panel.home / "rig-drivers" / "serve-qwen4-35b.sh"
    launcher.write_text("sleep 2; echo 'port in use' >&2; exit 69\n")     # the real one looks for other servers first
    try:
        time.sleep(1)
        assert panel.load("qwen4-concise")[0] >= 500
        assert panel.running() == [] and outside.poll() is None
    finally:
        outside.kill()
        outside.wait()


def test_a_model_that_ends_outside_the_panel_does_not_start_again(panel):
    panel.load("qwen4-concise")
    pid = subprocess.run(["pgrep", "-f", f"{panel.home}/server.py"], capture_output=True, text=True).stdout.split()[0]
    os.kill(int(pid), signal.SIGTERM)
    time.sleep(4)
    assert panel.running() == [] and panel.events() == ["start qwen4-concise", "end qwen4-concise"]


def test_the_end_of_the_panel_ends_the_model(panel):
    panel.load("qwen4-concise")
    panel.process.terminate()
    panel.process.wait(20)
    assert panel.events() == ["start qwen4-concise", "end qwen4-concise"]


def test_the_rig_command_loads_changes_and_unloads_a_model(panel, monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("rig", SRC.parent / "rig.py")
    rig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rig)
    (panel.home / "panel.key").write_text(KEY)
    monkeypatch.setattr(rig, "KEY_FILE", panel.home / "panel.key")
    monkeypatch.setenv("RIG_REPO", str(SRC.parents[2]))
    monkeypatch.setattr(rig, "HOLD_FILE", panel.home / "hold.json")
    monkeypatch.setattr(rig, "PANEL", f"http://127.0.0.1:{panel.port}")
    monkeypatch.setattr(rig, "campaigns", lambda: [])
    monkeypatch.setattr(rig.rig_state, "busy_ports", lambda: [])
    assert rig.main(["load", "flashnext-concise"]) == 0
    assert rig.main(["load", "qwen4-concise", "--yes"]) == 0
    assert panel.running() == ["qwen4-concise"]
    assert rig.main(["list"]) == 0
    assert "* qwen4-concise" in capsys.readouterr().out
    assert rig.main(["unload", "--yes"]) == 0
    assert panel.running() == []
    (panel.home / "refuse").touch()
    assert rig.main(["load", "qwen4-concise"]) == 69
    assert "no model" in capsys.readouterr().err
    # The lock of the panel: rig.py must report it, and not a loaded model.
    (panel.home / "refuse").unlink()
    assert panel("/api/models/pause", method="POST")[0] == 200
    assert rig.main(["load", "qwen4-concise"]) == 69
    assert "paused" in capsys.readouterr().err and panel.running() == []
    assert panel("/api/models/resume", method="POST")[0] == 200


def test_the_rig_command_holds_and_releases_the_real_panel(panel, monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("rig", SRC.parent / "rig.py")
    rig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rig)
    (panel.home / "panel.key").write_text(KEY)
    monkeypatch.setattr(rig, "KEY_FILE", panel.home / "panel.key")
    monkeypatch.setenv("RIG_REPO", str(SRC.parents[2]))
    monkeypatch.setattr(rig, "HOLD_FILE", panel.home / "hold.json")
    monkeypatch.setattr(rig, "PANEL", f"http://127.0.0.1:{panel.port}")
    monkeypatch.setattr(rig, "campaigns", lambda: [])
    monkeypatch.setattr(rig.rig_state, "busy_ports", lambda: [])
    panel.load("flashnext-concise")
    assert rig.main(["hold", "splash-2026-12", "--yes"]) == 0
    assert panel.running() == []
    assert panel.load("qwen4-concise")[0] >= 500 and panel.running() == []      # the Load button of the page
    assert rig.main(["release", "splash-2026-12"]) == 0
    assert rig.main(["load", "qwen4-concise"]) == 0
    assert panel.running() == ["qwen4-concise"]


def test_a_person_borrows_the_rig_from_a_real_queue(panel, monkeypatch, tmp_path):
    """The real queue, the real command and the real panel: pause now, load, resume, and the line runs again."""
    spec = importlib.util.spec_from_file_location("rig", SRC.parent / "rig.py")
    rig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rig)
    (panel.home / "panel.key").write_text(KEY)
    for name, value in (("KEY_FILE", panel.home / "panel.key"), ("HOLD_FILE", panel.home / "hold.json"), ("POLL_S", 0.1),
                        ("PANEL", f"http://127.0.0.1:{panel.port}"), ("campaigns", lambda: []), ("answers", lambda url: True)):
        monkeypatch.setattr(rig, name, value)
    monkeypatch.setattr(rig.rig_state, "busy_ports", lambda: [])
    monkeypatch.setenv("RIG_REPO", str(SRC.parents[2]))
    monkeypatch.setenv("BENCH_REGISTRY", str(tmp_path / "registry"))
    monkeypatch.setenv("BENCH_HOLD_FILE", str(panel.home / "hold.json"))
    campaign = tmp_path / "bench" / "splash-2026-12"
    campaign.mkdir(parents=True)
    (campaign / "queue.txt").write_text("p a echo x >> count; [ -e go ] || sleep 60\n")
    assert rig.main(["hold", "splash-2026-12"]) == 0
    queue = subprocess.Popen([sys.executable, str(SRC.parents[1] / "bench/run_queue.py"), "--campaign", str(campaign),
                              str(campaign / "queue.txt"), "--idle-min", "0", "--gap-s", "0", "--disk-min", "0", "--swap-max", "1000",
                              "--wired-max", "1000"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        end = time.monotonic() + 30
        while not (campaign / "count").exists() and time.monotonic() < end:
            time.sleep(0.1)
        assert rig.main(["load", "qwen4-concise"]) == 75
        assert rig.main(["pause", "--now"]) == 0 and rig.main(["load", "qwen4-concise"]) == 0
        assert panel.running() == ["qwen4-concise"] and queue.poll() is None
        (campaign / "go").touch()
        assert rig.main(["resume", "--yes"]) == 0 and panel.running() == []
        output = queue.communicate(timeout=60)[0]
    finally:
        queue.kill()
    assert queue.returncode == 0 and output.splitlines()[-1] == "QUEUE: done", output
    assert (campaign / "count").read_text() == "x\nx\n"
