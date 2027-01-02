"""The HTTP side of the live page, with a real server on a free port."""
import hashlib
import http.client
import json
import os
import re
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
import reader  # noqa: E402
import server  # noqa: E402
from rig_live_campaign import FILES, Campaign, lines  # noqa: E402

SAMPLES = lines("status.jsonl")


@pytest.fixture
def campaign(tmp_path, monkeypatch):
    monkeypatch.setenv("BENCH_REGISTRY", str(tmp_path / "registry"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))  # the real keys of this Mac change no test
    monkeypatch.setattr(reader.secret_filter, "addresses", lambda: set())
    return Campaign(tmp_path).step()


@pytest.fixture
def httpd(campaign, tmp_path, monkeypatch):
    monkeypatch.setattr(server, "POLL_S", 0.05)
    monkeypatch.setattr(server, "WAKE_S", 0.2)
    (tmp_path / "hosts").write_text("# names\nrig.example-net.ts.net\n")
    httpd = server.Server(("127.0.0.1", 0), tmp_path / "hosts")
    threading.Thread(target=httpd.serve_forever, args=(0.05,), daemon=True).start()
    yield httpd
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture
def port(httpd):
    return httpd.server_address[1]


def ask(port, path="/health", method="GET", host="localhost:4003"):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    connection.putrequest(method, path, skip_host=True)
    if host is not None:
        connection.putheader("Host", host)
    connection.endheaders()
    response = connection.getresponse()
    return response, response.read().decode()


class Events:
    def __init__(self, port, query=""):
        self.connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        self.connection.request("GET", f"/api/events{query}", headers={"Host": "localhost"})
        self.response = self.connection.getresponse()

    def next(self):
        name = None
        while True:
            line = self.response.fp.readline().decode().rstrip("\n")
            if line.startswith("event: "):
                name = line[7:]
            elif line.startswith(":"):
                return "comment", None
            elif line.startswith("data: "):
                return name, json.loads(line[6:])

    def close(self):
        self.response.close()
        self.connection.close()


def test_health_and_the_page(port):
    response, body = ask(port)
    assert (response.status, body) == (200, "ok\n")
    response, body = ask(port, "/")
    assert response.status == 200 and response.headers["Content-Type"].startswith("text/html") and "<!doctype html>" in body


@pytest.mark.parametrize("path", ["/x", "/../server.py", "/%2e%2e/server.py", "/server.py", "/index.html", "/api", "/temml.LICENSE", "/atkinson-next.LICENSE", "/x/format.js",
                                  "/x/atkinson-next.woff2"])
def test_another_path_is_not_found(port, path):
    assert ask(port, path)[0].status == 404


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "OPTIONS", "PATCH"])
def test_only_get(port, method):
    assert ask(port, "/", method)[0].status == 405


@pytest.mark.parametrize("host, status", [
    ("evil.example", 403), ("mac-studio.evil.example", 403), (None, 403), ("", 403), ("192.168.1.5:4003", 200), ("[::1]:4003", 200),
    ("mac-studio:4003", 200), ("MacStudio.local", 200), ("rig.example-net.ts.net.:4003", 200), ("# names", 403)])
def test_only_known_hosts(port, host, status):
    assert ask(port, host=host)[0].status == status


def test_the_headers_keep_the_page_closed(port):
    for path in ("/", "/health", "/api/steps", "/x"):
        headers = ask(port, path)[0].headers
        assert headers["Cache-Control"] == "no-store" and headers["X-Content-Type-Options"] == "nosniff"
        assert not [h for h in headers if h.lower().startswith("access-control")]
        assert "Python" not in (headers["Server"] or "")
    policy = ask(port, "/")[0].headers["Content-Security-Policy"]
    assert "default-src 'none'" in policy and "connect-src 'self'" in policy and re.search(r"script-src 'self' 'sha256-[\w+/=]+';", policy)


def test_the_scripts_of_the_page(port):
    for name in ("format.js", "motion.js", "enter.js", "talk.js", "replay.js", "pause.js", "check.js", "scene.js", "cost.js", "speed.js", "profile.js", "predictions.js", "result.js", "guide.js", "agent.js", "temml.min.js"):
        response, body = ask(port, f"/{name}")
        assert response.status == 200 and response.headers["Content-Type"] == "text/javascript; charset=utf-8"
        assert body == (LIVE / name).read_text(encoding="utf-8")
    assert re.search(r"script-src 'self' 'sha256-", ask(port, "/")[0].headers["Content-Security-Policy"])


def test_the_fonts_of_the_page(port):
    for name in ("atkinson-next.woff2", "atkinson-mono.woff2"):
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        connection.request("GET", f"/{name}", headers={"Host": "localhost:4003"})
        response = connection.getresponse()
        body = response.read()
        assert response.status == 200 and response.headers["Content-Type"] == "font/woff2"
        assert body == (LIVE / name).read_bytes() and body[:4] == b"wOF2"
        assert response.headers["Cache-Control"] == "max-age=86400" and response.headers["X-Content-Type-Options"] == "nosniff"
    assert "font-src 'self'" in ask(port, "/")[0].headers["Content-Security-Policy"]


def test_the_fonts_are_the_files_that_the_readme_records():
    readme = (LIVE / "README.md").read_text(encoding="utf-8")
    for path in sorted(server.FONTS):
        recorded = re.search(r"`%s` \| .*?SHA-256 `([0-9a-f]{64})`" % re.escape(path[1:]), readme)
        assert recorded and hashlib.sha256((LIVE / path[1:]).read_bytes()).hexdigest() == recorded[1], path


def test_the_page_asks_only_for_the_fonts_that_the_service_has():
    asked = set(re.findall(r"url\((/[\w.-]+\.woff2)\)", (LIVE / "index.html").read_text(encoding="utf-8")))
    assert asked and asked == server.FONTS


def test_a_new_sample_reaches_the_browser(port, campaign):
    events = Events(port)
    assert events.response.headers["Content-Type"] == "text/event-stream"
    kind, data = events.next()
    assert kind == "snapshot" and data["local"] is True and data["campaign"]["id"] == "alpha"
    campaign.add("engine_status", {**SAMPLES[0], "t": time.time()})
    kind, data = events.next()
    assert kind == "update" and len(data["step"]["add"]["speed"]) == 1
    events.close()


def test_two_browsers_get_the_same_change(port, campaign):
    both = [Events(port), Events(port, "?campaign=alpha"), Events(port)]
    for events in both:
        events.next()
    campaign.add("engine_status", {**SAMPLES[0], "t": time.time()})
    assert len({json.dumps(e.next()[1]["step"]) for e in both}) == 1


def test_an_unknown_campaign_shows_nothing(port):
    assert Events(port, "?campaign=../alpha").next()[1]["campaign"] is None


def test_the_seventeenth_browser_waits_for_a_place(port):
    all_events = [Events(port) for _ in range(16)]
    assert Events(port).response.status == 503
    all_events[0].close()
    end = time.time() + 5
    while (late := Events(port)).response.status == 503 and time.time() < end:
        time.sleep(0.05)
    assert late.response.status == 200


def test_without_a_browser_no_file_is_read(port, monkeypatch):
    reads = []
    real = reader.Tail.read
    monkeypatch.setattr(reader.Tail, "read", lambda self: reads.append(1) or real(self))
    time.sleep(0.4)
    assert not reads
    events = Events(port)
    events.next()
    assert reads
    events.close()
    time.sleep(1)
    count = len(reads)
    time.sleep(0.4)
    assert len(reads) == count


def test_a_browser_that_does_not_read_is_closed(httpd, port, monkeypatch):
    monkeypatch.setattr(server, "QUEUE", 3)
    slow = Events(port)
    slow.next()
    client = next(iter(httpd.hub.feeds.values())).clients[0]
    for _ in range(4):
        client.put("x" * 10)
    assert client.closed


def test_an_error_while_reading_does_not_end_the_service(port, campaign, monkeypatch, capfd):
    events = Events(port)
    events.next()
    real, fail = reader.View.poll, [True]
    monkeypatch.setattr(reader.View, "poll", lambda self: 1 / 0 if fail[0] else real(self))
    time.sleep(0.4)
    fail[0] = False
    campaign.add("engine_status", {**SAMPLES[0], "t": time.time()})
    assert events.next()[0] == "update"
    assert capfd.readouterr().err.count("ZeroDivisionError") == 1


def test_steps_and_replay(port, campaign):
    campaign.real()
    assert json.loads(ask(port, "/api/steps")[1])[0]["steps"][0]["id"] == "b1"
    response, body = ask(port, "/api/replay?campaign=alpha&step=b1")
    data = json.loads(body)
    assert response.status == 200 and data["local"] is True and len(data["step"]["requests"]) == 13
    for query in ("", "?campaign=alpha", "?campaign=alpha&step=x", "?campaign=..&step=b1"):
        assert ask(port, f"/api/replay{query}")[0].status == 404


def a_recording(campaign):
    campaign.real()
    campaign.state.end_step("b1", 0)


def test_a_browser_that_left_gets_no_reading(port, httpd, campaign, monkeypatch):
    a_recording(campaign)
    read, real = [], reader.opened
    monkeypatch.setattr(reader, "opened", lambda *a: read.append(1) or real(*a))
    with httpd.replaying:  # another recording is being read
        with socket.create_connection(("127.0.0.1", port)) as left:
            left.sendall(b"GET /api/replay?campaign=alpha&step=b1 HTTP/1.1\r\nHost: localhost\r\n\r\n")
            time.sleep(0.2)
        time.sleep(0.5)
    time.sleep(0.2)
    assert not read
    assert ask(port, "/api/replay?campaign=alpha&step=b1")[0].status == 200 and read


def test_a_browser_that_leaves_ends_its_reading(port, httpd, campaign, monkeypatch):
    a_recording(campaign)
    started, ended = threading.Event(), threading.Event()

    def long(folder, step, look):
        started.set()
        try:
            for _ in range(500):
                look()
                time.sleep(0.01)
        finally:
            ended.set()
        pytest.fail("it read on")
    monkeypatch.setattr(reader, "opened", long)
    with socket.create_connection(("127.0.0.1", port)) as left:
        left.sendall(b"GET /api/replay?campaign=alpha&step=b1 HTTP/1.1\r\nHost: localhost\r\n\r\n")
        assert started.wait(2) and not ended.is_set()
    assert ended.wait(1) and httpd.replaying.acquire(timeout=1)
    httpd.replaying.release()


def test_a_stored_recording_does_not_wait_for_another_one(port, httpd, campaign):
    a_recording(campaign)
    ask(port, "/api/replay?campaign=alpha&step=b1")
    with httpd.replaying:
        assert ask(port, "/api/replay?campaign=alpha&step=b1")[0].status == 200


def test_a_recording_that_waits_too_long(port, httpd, campaign, monkeypatch):
    monkeypatch.setattr(server, "TURN_S", 0.3)
    a_recording(campaign)
    with httpd.replaying:
        assert ask(port, "/api/replay?campaign=alpha&step=b1")[0].status == 503
    assert ask(port, "/api/replay?campaign=alpha&step=b1")[0].status == 200


def test_the_state_of_a_campaign(port, campaign):
    response, body = ask(port, "/api/state?campaign=alpha")
    assert response.status == 200 and response.getheader("Content-Type") == "application/json"
    assert json.loads(body)["campaign"]["id"] == "alpha" and "step" not in json.loads(body)
    for query in ("", "?campaign=x", "?campaign=.."):
        assert ask(port, f"/api/state{query}")[0].status == 404


def test_one_question(port, campaign):
    folder = campaign.dir / "logs/b1-answers"
    folder.mkdir()
    (folder / "gpqa.jsonl").write_text(json.dumps({"question_num": 2, "raw_response": "<b>B</b>", "expected_answer": "C"}) + "\n")
    campaign.step(run="b1")
    response, body = ask(port, "/api/question?campaign=alpha&step=b1&question=2")
    assert response.status == 200 and response.getheader("Content-Type") == "application/json"
    assert (json.loads(body)["answer"], json.loads(body)["expected"]) == ("<b>B</b>", "C")
    for query in ("", "?campaign=alpha&step=b1", "?campaign=alpha&step=b1&question=x", "?campaign=alpha&step=b1&question=3"):
        assert ask(port, f"/api/question{query}")[0].status == 404


def test_the_texts_of_a_recording(port, campaign):
    campaign.step(files={**FILES, "text": "logs/r-text.jsonl"}, started=100.0)
    rows = [("start", None), ("think", "<b>"), ("end", True)]
    (campaign.dir / "logs/r-text.jsonl").write_text("".join(json.dumps({"t": 110, "question": 1, "kind": k, "value": v}) + "\n" for k, v in rows))
    response, body = ask(port, "/api/texts?campaign=alpha&step=b1&t=110.25")
    assert response.status == 200 and json.loads(body)["tries"][0]["rows"] == [[0, 0, "<b>"]]
    for query in ("", "?campaign=alpha&step=b1", "?campaign=alpha&step=b1&t=x", "?campaign=alpha&step=b1&t=nan", "?campaign=alpha&step=x&t=1", "?campaign=..&step=b1&t=1"):
        assert ask(port, f"/api/texts{query}")[0].status == 404


def test_the_sensors_of_a_step(port, campaign):
    campaign.step(run="b1")
    started = next(s for s in campaign.document()["steps"] if s["id"] == "b1")["started"]
    assert ask(port, "/api/sensors?campaign=alpha&step=b1")[0].status == 404
    (campaign.dir / "logs/queue-sensors.jsonl").write_text(json.dumps({"t": started, "chip_temp_c": 55, "gpu_use": .5}) + "\n")
    response, body = ask(port, "/api/sensors?campaign=alpha&step=b1")
    assert response.status == 200 and json.loads(body) == [[started, 55, 50, None, None, None, None]]
    for query in ("", "?campaign=alpha", "?campaign=alpha&step=x", "?campaign=..&step=b1"):
        assert ask(port, f"/api/sensors{query}")[0].status == 404


def test_the_check_of_one_question(port, campaign):
    row = {"question_num": 1, "correct": False, "raw_response": "x", "grade_reason": 'fail_test0:rc=1: File "/var/folders/x/T/lcb_a.py", line 3',
           "error": "no file '/Users/x/y/a.json'"}
    detail = {"done": 1, "of": 3, "reason": {"kind": "error", "test": 1, "error": "ValueError"}}
    folder = campaign.dir / "logs/b1-answers"
    folder.mkdir()
    (folder / "lcb.jsonl").write_text("".join(json.dumps(r) + "\n" for r in (row, {**row, "question_num": 2, "error": None, "grade_detail": detail})))
    campaign.step(run="b1")
    old, new = (json.loads(ask(port, f"/api/question?campaign=alpha&step=b1&question={n}")[1]) for n in (1, 2))
    assert old["check"] is None and new["check"] == {"question": 2, "state": "wrong", "code": None, **detail}
    assert (old["reason"], old["error"]) == ('fail_test0:rc=1: File "lcb_a.py", line 3', "no file 'a.json'")


def test_no_answer_of_the_service_has_a_key(port, campaign, tmp_path):
    token, link = "ghp" + "_" + "a1B2c3D4" * 5, "0123456789abcdef" * 3  # invented. Only the file tells that the second one is a key
    keys = tmp_path / "home/.config/rig-live/keys"
    keys.parent.mkdir(parents=True)
    keys.write_text(f"{link} ana\n")
    said = f"first\n{token} and {link}."
    campaign.step(title=said, files={**FILES, "text": "logs/r-text.jsonl"}, run="b1", started=100.0)
    folder = campaign.dir / "logs/b1-answers"
    folder.mkdir()
    (folder / "gpqa.jsonl").write_text(json.dumps({"question_num": 1, "raw_response": said, "expected_answer": said, "error": said}) + "\n")
    (campaign.dir / "logs/r-text.jsonl").write_text("".join(json.dumps({"t": 110, "question": 1, "kind": k, "value": v}) + "\n" for k, v in (
        ("start", None), ("think", said), ("answer", said), ("end", True))))
    (campaign.dir / "logs/notes.jsonl").write_text(json.dumps({"t": 10.0, "agent": "claude", "text": said}) + "\n")
    found = [ask(port, f"/api/{path}") for path in ("steps", "state?campaign=alpha", "replay?campaign=alpha&step=b1", "texts?campaign=alpha&step=b1&t=110",
                                                   "question?campaign=alpha&step=b1&question=1")]
    events = Events(port)
    bodies = [body for response, body in found if response.status == 200] + [json.dumps(events.next()[1])]
    (campaign.dir / "logs/notes.jsonl").open("a").write(json.dumps({"t": 20.0, "agent": "claude", "text": f"Again {said}"}) + "\n")
    bodies.append(json.dumps(events.next()[1]))
    events.close()
    assert len(bodies) == 7
    for body in bodies:
        assert "[hidden]" in body and token not in body and link not in body and json.loads(body)


def test_a_number_that_json_does_not_have_is_left_out(port, campaign):
    row = json.loads(json.dumps(SAMPLES[0]))
    row["status"]["metrics"]["prefill_wall_ms"] = float("nan")
    row["status"]["memory_actual"]["current_bytes"] = float("inf")
    campaign.add("engine_status", row)
    body = ask(port, "/api/replay?campaign=alpha&step=b1")[1]
    json.loads(body, parse_constant=lambda name: pytest.fail(name))


def start(*args, python=sys.executable, **env):
    return subprocess.Popen([python, str(LIVE / "server.py"), *map(str, args)], stderr=subprocess.PIPE, text=True,
                            env={**os.environ, **env})


@pytest.fixture
def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.mark.parametrize("python", [sys.executable, pytest.param("/usr/bin/python3", marks=pytest.mark.mac)])
def test_the_program_starts_and_ends(campaign, free_port, python):
    process = start("--host", "127.0.0.1", "--port", free_port, python=python)
    try:
        end = time.time() + 20
        while time.time() < end:
            try:
                assert ask(free_port)[1] == "ok\n"
                break
            except OSError:
                time.sleep(0.1)
        second = start("--host", "127.0.0.1", "--port", free_port)
        assert "in use" in second.communicate(timeout=20)[1] and second.returncode == 69
    finally:
        process.terminate()
    log = process.communicate(timeout=20)[1]
    assert process.returncode == 0 and len(log.splitlines()) == 2


def test_a_wrong_argument(campaign):
    process = start("--nothing")
    process.communicate(timeout=20)
    assert process.returncode == 64


def test_a_quiet_connection_sends_the_time(port, monkeypatch):
    monkeypatch.setattr(server, "ALIVE_S", 0.3)
    events = Events(port)
    assert events.next()[0] == "snapshot"
    found = events.next()
    events.close()
    assert found[0] == "alive" and abs(found[1]["now"] - time.time()) < 5


def test_data_that_json_refuses_does_not_end_the_reader(httpd, monkeypatch):
    client = httpd.hub.join(None, False)
    client.events.get(timeout=5)
    answers = iter([("update", {"now": object()})])
    monkeypatch.setattr(httpd.hub.feeds[None].view, "poll", lambda: next(answers, ("update", {"now": 1})))
    assert '"now": 1' in client.events.get(timeout=5)
    httpd.hub.leave(None, client)


def test_one_error_is_logged_once_beside_a_feed_that_works(httpd, monkeypatch):
    said = []
    monkeypatch.setattr(server, "log", said.append)
    good, bad = httpd.hub.join(None, False), httpd.hub.join("alpha", False)
    monkeypatch.setattr(httpd.hub.feeds["alpha"].view, "poll", lambda: 1 / 0)
    time.sleep(0.5)
    httpd.hub.leave(None, good)
    httpd.hub.leave("alpha", bad)
    assert len(said) == 1 and "ZeroDivisionError" in said[0]
