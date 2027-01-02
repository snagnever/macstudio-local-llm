"""The door for visitors of the live page: a second port where each request needs a key."""
import http.client
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
LIVE = TOOLS / "scripts/rig-live"
sys.path[:0] = [str(LIVE), str(TOOLS / "bench"), str(Path(__file__).parent)]
import server  # noqa: E402
from rig_live_campaign import Campaign  # noqa: E402

ANA, BIA = "a" * 48, "b" * 48


@pytest.fixture
def campaign(tmp_path, monkeypatch):
    monkeypatch.setenv("BENCH_REGISTRY", str(tmp_path / "registry"))
    return Campaign(tmp_path).step()


@pytest.fixture
def keys(tmp_path):
    path = tmp_path / "keys"
    path.write_text(f"# keys\n{ANA} ana\n{BIA} bia\n")
    return path


@pytest.fixture
def both(campaign, keys, tmp_path, monkeypatch):
    """The page of the owner and the door of the visitors, with one hub."""
    monkeypatch.setattr(server, "POLL_S", 0.05)
    monkeypatch.setattr(server, "WAKE_S", 0.2)
    (tmp_path / "hosts").write_text("rig.example-net.ts.net\n")
    owner = server.Server(("127.0.0.1", 0), tmp_path / "hosts")
    door = server.Visitors(("127.0.0.1", 0), owner, keys)
    for httpd in (owner, door):
        threading.Thread(target=httpd.serve_forever, args=(0.05,), daemon=True).start()
    yield owner.server_address[1], door.server_address[1]
    for httpd in (door, owner):
        httpd.shutdown()
        httpd.server_close()


@pytest.fixture
def door(both):
    return both[1]


def ask(port, path="/", cookie=None, method="GET", host="rig.example-net.ts.net", read=True):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    connection.request(method, path, headers={"Host": host, **({"Cookie": cookie} if cookie else {})})
    response = connection.getresponse()
    return response, response.read().decode() if read else connection


def stream(port, key=None):
    return ask(port, "/api/events", f"rig_live={key}" if key else None, read=False)[0]


def close(response):
    response.close()


PATHS = ["/", "/health", "/format.js", "/motion.js", "/enter.js", "/talk.js", "/replay.js", "/pause.js", "/check.js", "/scene.js", "/cost.js", "/speed.js", "/profile.js", "/predictions.js", "/result.js", "/guide.js", "/agent.js", "/api/events", "/api/steps", "/api/state?campaign=alpha", "/api/replay?campaign=alpha&step=b1",
         "/api/question?campaign=alpha&step=b1&question=1", "/api/sensors?campaign=alpha&step=b1", "/api/texts?campaign=alpha&step=b1&t=1", "/x"]


@pytest.mark.parametrize("path", PATHS)
def test_without_a_key_a_visitor_gets_nothing(door, path):
    response, body = ask(door, path)
    assert response.status == 403 and "alpha" not in body and "Set-Cookie" not in response.headers


@pytest.mark.parametrize("cookie", ["rig_live=", "rig_live=" + "c" * 48, "rig_live=" + ANA[:-1], "rig_live=ana", "other=" + ANA,
                                    "xrig_live=" + ANA, "rig_live=\xe9" + "a" * 47])
def test_a_wrong_key_opens_nothing(door, cookie):
    assert ask(door, "/api/steps", cookie)[0].status == 403


def test_the_link_gives_a_cookie_and_leaves_the_address(door):
    response, _ = ask(door, f"/?key={ANA}")
    assert response.status == 303 and response.headers["Location"] == "/"
    cookie = response.headers["Set-Cookie"]
    assert cookie.startswith(f"rig_live={ANA};")
    for word in ("HttpOnly", "Secure", "SameSite=Lax", "Path=/", "Max-Age="):
        assert word in cookie
    assert response.headers["Referrer-Policy"] == "no-referrer" and response.headers["Cache-Control"] == "no-store"


def test_a_link_with_a_wrong_key_gives_no_cookie(door):
    response, _ = ask(door, "/?key=" + "c" * 48)
    assert response.status == 403 and "Set-Cookie" not in response.headers


def test_a_new_link_replaces_the_key_of_the_browser(door):
    response, _ = ask(door, f"/?key={BIA}", f"rig_live={ANA}")
    assert response.status == 303 and f"rig_live={BIA}" in response.headers["Set-Cookie"]


def test_with_the_cookie_the_page_works(door):
    assert "<!doctype html>" in ask(door, "/", f"x=1; rig_live={ANA}")[1]
    assert ask(door, "/api/steps", f"rig_live={ANA}")[0].status == 200


def test_a_visitor_is_never_local(both):
    """The proxy of the Funnel runs on this Mac, so the two ends of its connection have the same address."""
    owner, door = both
    for port, key, local in ((door, ANA, b'"local": false'), (owner, None, b'"local": true')):
        response = stream(port, key)
        response.fp.readline()
        assert local in response.fp.readline()
        close(response)


def test_the_door_knows_the_same_hosts(door):
    assert ask(door, "/", f"rig_live={ANA}", host="evil.example")[0].status == 403


def test_the_door_only_reads(door):
    assert ask(door, f"/?key={ANA}", method="POST")[0].status == 405


def test_the_owner_needs_no_key(both):
    assert ask(both[0], "/")[0].status == 200


def test_a_removed_key_stops_working_and_its_open_page_ends(door, keys):
    ana, bia = stream(door, ANA), stream(door, BIA)
    keys.write_text(f"{BIA} bia\n")
    assert ask(door, "/", f"rig_live={ANA}")[0].status == 403
    done = threading.Event()
    threading.Thread(target=lambda: (ana.read(), done.set()), daemon=True).start()
    assert done.wait(5)
    assert ask(door, "/", f"rig_live={BIA}")[0].status == 200 and not bia.closed
    close(bia)


@pytest.mark.parametrize("content", [None, b"", b"# " + ANA.encode() + b" ana\n", b"\xff\xfe\n", b"a short\n"])
def test_with_no_good_key_the_door_is_closed(door, keys, content):
    keys.unlink()
    if content is not None:
        keys.write_bytes(content)
    for key in (ANA, "a", ""):
        assert ask(door, "/", f"rig_live={key}")[0].status == 403


def test_visitors_leave_places_for_the_owner(both):
    owner, door = both
    visitors = [stream(door, ANA) for _ in range(8)]
    assert [r.status for r in visitors] == [200] * 8
    assert stream(door, BIA).status == 503
    owners = [stream(owner) for _ in range(8)]
    assert [r.status for r in owners] == [200] * 8
    for response in visitors + owners:
        close(response)


def test_a_visitor_that_leaves_frees_the_place(door):
    visitors = [stream(door, ANA) for _ in range(8)]
    close(visitors[0])
    end = time.time() + 5
    while (late := stream(door, BIA)).status == 503 and time.time() < end:
        time.sleep(0.05)
    assert late.status == 200
    for response in [late, *visitors[1:]]:
        close(response)


def free_ports(count):
    sockets = [socket.create_server(("127.0.0.1", 0)) for _ in range(count)]
    ports = [s.getsockname()[1] for s in sockets]
    for s in sockets:
        s.close()
    return ports


def until_open(port):
    end = time.time() + 20
    while True:
        try:
            return ask(port, "/health", host="localhost")[0].status
        except OSError:
            if time.time() > end:
                raise
            time.sleep(0.1)


def program(*args):
    return subprocess.Popen([sys.executable, str(LIVE / "server.py"), "--host", "127.0.0.1", *map(str, args)], stderr=subprocess.PIPE,
                            text=True)


def test_the_program_opens_the_door_only_when_asked(campaign, keys):
    page, door = free_ports(2)
    process = program("--port", page, "--visitors-port", door, "--keys", keys)
    try:
        assert (until_open(page), until_open(door)) == (200, 403)
        assert ask(door, "/health", f"rig_live={ANA}", host="localhost")[0].status == 200
    finally:
        process.terminate()
        process.communicate(timeout=20)
    assert process.returncode == 0
    process = program("--port", page)
    try:
        assert until_open(page) == 200
        with pytest.raises(OSError):
            ask(door, "/health")
    finally:
        process.terminate()
        process.communicate(timeout=20)


def test_a_door_in_use_does_not_stop_the_page(campaign, keys):
    page, = free_ports(1)
    with socket.create_server(("127.0.0.1", 0)) as other:
        process = program("--port", page, "--visitors-port", other.getsockname()[1], "--keys", keys)
        try:
            assert until_open(page) == 200
        finally:
            process.terminate()
            log = process.communicate(timeout=20)[1]
    assert "no visitors" in log and process.returncode == 0


def test_the_service_opens_the_door_only_on_this_mac():
    assert '--visitors-port "${LIVE_VISITORS_PORT:-4004}"' in (LIVE / "run-live.sh").read_text()
