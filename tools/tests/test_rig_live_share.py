"""share.py: the links of the visitors and the switch of the Funnel. The Tailscale here is a fake that keeps its state in a file."""
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
LIVE = TOOLS / "scripts/rig-live"
sys.path[:0] = [str(LIVE), str(TOOLS / "bench"), str(Path(__file__).parent)]
import server  # noqa: E402

NAME = "mac-studio.example-net.ts.net"
TAILSCALE = f"""#!{sys.executable}
import json, os, pathlib, sys
home, args = pathlib.Path(os.environ["HOME"]), sys.argv[1:]
file = home / "serve.json"
data = json.loads(file.read_text()) if file.exists() else {{}}
with (home / "calls").open("a") as f: f.write(" ".join(args) + "\\n")
if args[0] == "status": print(json.dumps({{"Self": {{"DNSName": "Mac-Studio.example-net.ts.net."}}}}))
elif args[:2] == ["funnel", "status"]: print(json.dumps(data))
elif (home / "refuses").exists(): sys.exit("Funnel is not enabled on your tailnet")
elif args == ["funnel", "--https=443", "off"]:
    for part, key in (("TCP", "443"), ("Web", "{NAME}:443"), ("AllowFunnel", "{NAME}:443")): data.get(part, {{}}).pop(key, None)
    file.write_text(json.dumps(data))
elif args[:3] == ["funnel", "--bg", "--https=443"]:
    data.setdefault("TCP", {{}})["443"] = {{"HTTPS": True}}
    data.setdefault("Web", {{}})["{NAME}:443"] = {{"Handlers": {{"/": {{"Proxy": args[3]}}}}}}
    data.setdefault("AllowFunnel", {{}})["{NAME}:443"] = True
    file.write_text(json.dumps(data))
else: sys.exit("unknown: " + " ".join(args))
"""
OTHER = {"TCP": {"4001": {"HTTPS": True}}, "Web": {f"{NAME}:4001": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:4000"}}}}}


@pytest.fixture
def home(tmp_path):
    (tmp_path / "tailscale").write_text(TAILSCALE)
    (tmp_path / "tailscale").chmod(0o755)
    (tmp_path / "serve.json").write_text(json.dumps(OTHER))
    (tmp_path / ".config/rig-live").mkdir(parents=True)
    (tmp_path / ".config/rig-live/hosts").write_text(f"{NAME}\n")
    return tmp_path


@pytest.fixture
def door(home, monkeypatch):
    monkeypatch.setenv("BENCH_REGISTRY", str(home / "registry"))
    owner = server.Server(("127.0.0.1", 0), home / ".config/rig-live/hosts")
    door = server.Visitors(("127.0.0.1", 0), owner, keys(home))
    for httpd in (owner, door):
        threading.Thread(target=httpd.serve_forever, args=(0.05,), daemon=True).start()
    yield f"http://127.0.0.1:{door.server_address[1]}"
    for httpd in (door, owner):
        httpd.shutdown()
        httpd.server_close()


def keys(home):
    return home / ".config/rig-live/keys"


def serve(home):
    return json.loads((home / "serve.json").read_text())


def calls(home):
    return [c for c in (home / "calls").read_text().splitlines() if not c.startswith("status") and "status --json" not in c]


def share(home, *args, door="http://127.0.0.1:9", **env):
    return subprocess.run([sys.executable, str(LIVE / "share.py"), *args], capture_output=True, text=True, timeout=30, env={
        "PATH": os.environ["PATH"], "HOME": str(home), "LIVE_TAILSCALE": str(home / "tailscale"), "LIVE_DOOR": door,
        "BENCH_HOLD_FILE": str(home / "hold.json"), **env})


def test_add_makes_a_link_with_a_key_of_its_own(home):
    ana, bia = share(home, "add", "ana"), share(home, "add", "bia")
    links = [re.search(rf"https://{re.escape(NAME)}/\?key=([\w-]{{40,}})\n", done.stdout)[1] for done in (ana, bia)]
    assert links[0] != links[1]
    assert server.names_of(keys(home)) == {links[0]: "ana", links[1]: "bia"}
    assert keys(home).stat().st_mode & 0o777 == 0o600


def test_add_again_gives_the_same_link(home):
    assert share(home, "add", "ana").stdout == share(home, "add", "ana").stdout
    assert len(server.names_of(keys(home))) == 1


@pytest.mark.parametrize("name", ["", "a b", "a\nb", "#x", "x" * 41])
def test_a_name_that_breaks_the_file_is_refused(home, name):
    assert share(home, "add", name).returncode == 64 and not keys(home).exists()


def test_remove_cuts_one_person_and_keeps_the_notes(home):
    share(home, "add", "ana")
    share(home, "add", "bia")
    keys(home).write_text("# my note\n" + keys(home).read_text())
    assert share(home, "remove", "ana").returncode == 0
    assert list(server.names_of(keys(home)).values()) == ["bia"] and keys(home).read_text().startswith("# my note\n")
    assert keys(home).stat().st_mode & 0o777 == 0o600
    assert share(home, "remove", "ana").returncode == 1


def test_status_has_the_names_and_no_key(home):
    share(home, "add", "ana")
    done = share(home, "status")
    key, = server.names_of(keys(home))
    assert done.returncode == 0 and "ana" in done.stdout and "off" in done.stdout and key not in done.stdout


def test_on_and_off_change_only_the_port_of_the_door(home, door):
    share(home, "add", "ana")
    done = share(home, "on", door=door)
    assert done.returncode == 0, done.stderr
    assert serve(home)["Web"][f"{NAME}:443"] == {"Handlers": {"/": {"Proxy": door}}}
    assert "is on" in share(home, "status", door=door).stdout
    assert share(home, "off", door=door).returncode == 0
    assert serve(home) == {**OTHER, "AllowFunnel": {}}
    assert "is off" in share(home, "status", door=door).stdout


def test_on_needs_a_link(home, door):
    done = share(home, "on", door=door)
    assert done.returncode == 1 and "add" in done.stderr and serve(home) == OTHER


def test_on_needs_a_door_that_runs(home):
    share(home, "add", "ana")
    done = share(home, "on")
    assert done.returncode == 69 and serve(home) == OTHER


def test_on_refuses_a_door_that_opens_without_a_key(home, door, monkeypatch):
    share(home, "add", "ana")
    monkeypatch.setattr(server.Handler, "may_enter", lambda self: True)
    done = share(home, "on", door=door)
    assert done.returncode == 69 and "without a key" in done.stderr and serve(home) == OTHER


def test_on_finds_a_page_that_does_not_know_the_public_name(home, door):
    share(home, "add", "ana")
    (home / ".config/rig-live/hosts").write_text("")
    done = share(home, "on", door=door)
    assert done.returncode == 69 and "hosts" in done.stderr and serve(home) == OTHER


def test_another_service_on_the_public_port_stays(home, door):
    share(home, "add", "ana")
    mine = {"TCP": {"443": {"HTTPS": True}}, "Web": {f"{NAME}:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:3000"}}}}}
    (home / "serve.json").write_text(json.dumps(mine))
    assert share(home, "on", door=door).returncode == 1
    assert share(home, "off", door=door).returncode == 1
    assert serve(home) == mine


def test_a_tailscale_that_refuses_is_an_error(home, door):
    share(home, "add", "ana")
    (home / "refuses").touch()
    done = share(home, "on", door=door)
    assert done.returncode == 69 and "not enabled" in done.stderr


def test_off_when_it_is_off_calls_nothing(home):
    assert share(home, "off").returncode == 0
    assert calls(home) == []


def test_on_warns_when_a_campaign_holds_the_rig(home, door):
    share(home, "add", "ana")
    (home / "hold.json").write_text(json.dumps({"campaign": "speed-2026", "since": "today"}))
    done = share(home, "on", door=door)
    assert done.returncode == 0 and "speed-2026" in done.stderr


@pytest.mark.parametrize("args", [(), ("x",), ("add",), ("on", "x")])
def test_a_wrong_command(home, args):
    assert share(home, *args).returncode == 64


@pytest.mark.mac
def test_the_python_of_macos_runs_it(home):
    done = subprocess.run(["/usr/bin/python3", str(LIVE / "share.py"), "add", "ana"], capture_output=True, text=True, timeout=30,
                          env={"PATH": os.environ["PATH"], "HOME": str(home), "LIVE_TAILSCALE": str(home / "tailscale")})
    assert done.returncode == 0, done.stderr
