"""The real config.yaml on the real LiteLLM, with stand-ins for Splash, the embedding server and ChatGPT on this machine.

It needs a release that install.sh made in a test directory (README.md, "Update"), and is skipped without one:
  ROUTER_TEST_RELEASE=<directory>/current python3 -m pytest tools/tests/test_rig_router_live.py
The router and its database run in their sandboxes with every remote address blocked, so no request leaves this machine.
"""
import base64
import hashlib
import json
import os
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "scripts" / "rig-router"
RELEASE = os.environ.get("ROUTER_TEST_RELEASE")
VENV = RELEASE and os.path.join(RELEASE, "venv")
pytestmark = pytest.mark.skipif(not RELEASE, reason="ROUTER_TEST_RELEASE is not set")
FLASH = "rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS"
QWEN4 = "Egzakta/Kvark-Sparkle-2.1-35B-A3B-GGUF:Q8_0"
HERETIC = "OS-Software/Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF:UD-Q8_K_XL"
KEY = "sk-test-only-key"
SERVED_CONTEXT = 524288


class Stub(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.loaded, self.delay, self.seen, self.status = set(), 0, [], 200
        threading.Thread(target=self.serve_forever, daemon=True).start()

    @property
    def port(self):
        return self.server_address[1]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def answer(self, status, body, kind="application/json"):
        data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        """The model list of Splash, with a context that no launcher uses by default."""
        self.answer(200, {"object": "list", "data": [{"id": m, "object": "model", "max_model_len": SERVED_CONTEXT}
                                                     for m in (FLASH, QWEN4, HERETIC)]})

    def do_POST(self):
        s = self.server
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        s.seen.append((self.path, body, dict(self.headers)))
        if s.status != 200:
            return self.answer(s.status, {"error": {"message": "stub", "code": "frontend_overloaded"}})
        if body["model"] not in s.loaded:   # the answer of Splash 1.8.2
            return self.answer(404, {"error": {"message": f"model {body['model']} not found", "code": "model_not_found"}})
        time.sleep(s.delay)
        if self.path.endswith("/responses"):
            text, events = responses(body["model"])
            if body.get("stream"):
                return self.answer(200, text, "text/event-stream")
            return self.answer(200, events[-1]["response"])     # Splash without `stream`; ChatGPT always streams
        if self.path.endswith("/embeddings"):
            return self.answer(200, {"object": "list", "model": body["model"], "usage": {"prompt_tokens": 1, "total_tokens": 1},
                                     "data": [{"object": "embedding", "index": 0, "embedding": [0.5]}]})
        if body.get("stream"):
            chunk = {"id": f"c-{uuid.uuid4()}", "object": "chat.completion.chunk", "created": 1, "model": body["model"]}
            parts = [{**chunk, "choices": [{"index": 0, "delta": {"role": "assistant", "content": "ok"}, "finish_reason": None}]},
                     {**chunk, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}]
            return self.answer(200, "".join(f"data: {json.dumps(p)}\n\n" for p in parts) + "data: [DONE]\n\n", "text/event-stream")
        self.answer(200, {"id": f"c-{uuid.uuid4()}", "object": "chat.completion", "created": 1, "model": body["model"],
                          "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "ok"}}],
                          "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})


def responses(model):
    """The stream of the Responses API and its events. LiteLLM uses this API for ChatGPT, and for /v1/messages on Splash."""
    answer = "cloud" if model.startswith("gpt-") else "ok"
    item = {"type": "message", "id": "m", "role": "assistant", "status": "completed",
            "content": [{"type": "output_text", "text": answer, "annotations": []}]}
    base = {"id": f"resp_{uuid.uuid4().hex}", "object": "response", "created_at": 1, "model": model, "output": [], "status": "in_progress",
            "parallel_tool_calls": True, "tool_choice": "auto", "tools": [], "error": None, "incomplete_details": None,
            "instructions": None, "metadata": {}, "temperature": 1.0, "top_p": 1.0}
    done = {**base, "status": "completed", "output": [item],
            "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}}
    events = [{"type": "response.created", "response": base, "sequence_number": 0},
              {"type": "response.output_text.delta", "item_id": "m", "output_index": 0, "content_index": 0, "delta": answer,
               "sequence_number": 1},
              {"type": "response.output_item.done", "output_index": 0, "item": item, "sequence_number": 2},
              {"type": "response.completed", "response": done, "sequence_number": 3}]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events), events


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def fake_login():
    part = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
    exp = int(time.time()) + 86400
    token = ".".join([part({"alg": "none"}), part({"exp": exp}), "x"])
    return {"access_token": token, "refresh_token": "none", "id_token": token, "expires_at": exp, "account_id": "test"}


class Router:
    def __init__(self, port, splash, embed, cloud, state, log):
        self.port, self.splash, self.embed, self.cloud, self.state, self.log = port, splash, embed, cloud, state, log

    def call(self, path, body=None, key=KEY, header="Authorization"):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json",
                                              header: f"Bearer {key}" if header == "Authorization" else key})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.status, r.read().decode(), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(), dict(e.headers)

    def secret(self, name):
        return (self.state / name).read_text()

    def sql(self, query):
        out = subprocess.run([f"{RELEASE}/postgres/bin/psql", "-h", str(self.state / "run"), "-U", "llmrouter", "-XAtc", query],
                             capture_output=True, text=True)
        assert out.returncode == 0, out.stderr
        return out.stdout.strip()

    def chat(self, model, **extra):
        status, text, headers = self.call("/v1/chat/completions",
                                          {"model": model, "messages": [{"role": "user", "content": "private words"}], **extra})
        return status, (json.loads(text)["model"] if status == 200 else text), headers

    def message(self, model, key=KEY, header="x-api-key", **extra):
        """A request in the format of the Anthropic API."""
        status, text, _ = self.call("/v1/messages", {"model": model, "max_tokens": 50, "messages": [
            {"role": "user", "content": "private words"}], **extra}, key, header)
        return status, (json.loads(text) if status == 200 and not extra.get("stream") else text)


@pytest.fixture(scope="session")
def live():
    # Not the directory of pytest: the address of a socket has a limit of 103 characters.
    tmp = Path(tempfile.mkdtemp(prefix="rig-router-", dir="/private/tmp"))
    splash, embed, cloud = Stub(), Stub(), Stub()
    root, state, port = tmp / "root", tmp / "state", free_port()
    (root / "current").mkdir(parents=True)
    (state / "chatgpt").mkdir(parents=True)
    for name in ("venv", "ui", "postgres", "query-engine"):
        (root / "current" / name).symlink_to((Path(RELEASE) / name).resolve())
    for name in ("sandbox.sb", "sandbox-db.sb", "migrate.py"):
        shutil.copy(SRC / name, root / "current")
    config = (SRC / "config.yaml").read_text()
    for old, new in ((":8585/", splash.port), (":8587/", splash.port), (":8586/", free_port()), (":8589/", embed.port)):
        assert old in config
        config = config.replace(old, f":{new}/")
    (root / "current" / "config.yaml").write_text(config)
    (state / "client.key").write_text(KEY)
    (state / "chatgpt" / "auth.json").write_text(json.dumps(fake_login()))
    embed.loaded = {"embeddinggemma-2"}
    cloud.loaded = {"gpt-6.1-terra", "gpt-6.2-sol", "gpt-6.2-astra", "gpt-6-luna"}
    log = tmp / "router.log"
    env = {**os.environ, "ROUTER_ROOT": str(root), "ROUTER_STATE": str(state), "ROUTER_PORT": str(port),
           "ROUTER_HTTPS": "localhost:443", "ROUTER_TEST_CHATGPT_API_BASE": f"http://127.0.0.1:{cloud.port}"}
    with (tmp / "db.log").open("w") as out:
        db = subprocess.Popen(["/bin/bash", str(SRC / "run-db.sh")], env=env, stdout=out, stderr=out)
    with log.open("w") as out:
        proc = subprocess.Popen(["/bin/bash", str(SRC / "run-router.sh")], env=env, stdout=out, stderr=out)
    r = Router(port, splash, embed, cloud, state, log)
    try:
        for _ in range(180):
            if proc.poll() is not None:
                pytest.fail("the router stopped:\n" + log.read_text()[-3000:])
            try:
                if r.call("/health/liveliness")[0] == 200:
                    break
            except OSError:
                pass
            time.sleep(0.5)
        else:
            pytest.fail("the router did not start:\n" + log.read_text()[-3000:])
        yield r
    finally:
        for p in (proc, db):
            p.terminate()
            p.wait(30)
        shutil.rmtree(tmp)


@pytest.fixture
def router(live):
    for stub in (live.splash, live.embed, live.cloud):
        stub.delay, stub.status, stub.seen[:] = 0, 200, []
    live.splash.loaded = {FLASH}
    return live


@pytest.mark.parametrize("name", ["any", "any-fast", "light", "local", "vision-local", "qwen3.8-flash-next-concise"])
def test_flash_next_answers_when_it_is_loaded(router, name):
    assert router.chat(name)[:2] == (200, FLASH)
    assert router.cloud.seen == []


@pytest.mark.parametrize("name", ["any", "any-fast", "light", "local", "vision-local", "qwen4-35b-a3b-concise"])
def test_qwen4_answers_when_only_it_is_loaded(router, name):
    router.splash.loaded = {QWEN4}
    assert router.chat(name)[:2] == (200, QWEN4)
    assert router.cloud.seen == []


@pytest.mark.parametrize("name,cloud", [("any", "gpt-6.1-terra"), ("any-fast", "gpt-6.1-terra"), ("light", "gpt-6-luna"),
                                        ("vision", "gpt-6.1-terra"), ("terra", "gpt-6.1-terra"), ("sol", "gpt-6.2-sol"),
                                        ("astra", "gpt-6.2-astra"), ("luna", "gpt-6-luna")])
def test_cloud_answers_when_no_local_model_is_loaded(router, name, cloud):
    router.splash.loaded = set()
    status, model, headers = router.chat(name)
    assert (status, model) == (200, cloud), model


@pytest.mark.parametrize("name", ["local", "vision-local", "uncensored", "qwen3.8-flash-next-concise", "qwen4-35b-a3b-concise",
                                  "qwen4-35b-a3b-uncensored-concise", "qwen3.8-flash-next-uncensored-concise"])
@pytest.mark.parametrize("status", [200, 503])
def test_local_names_never_reach_the_cloud(router, name, status):
    router.splash.loaded, router.splash.status = set(), status
    assert router.chat(name)[0] >= 400
    assert router.cloud.seen == []


@pytest.mark.parametrize("name,loaded,slot", [
    ("local", {FLASH}, "qwen3.8-flash-next-concise@local"), ("qwen3.8-flash-next-concise", {FLASH}, "qwen3.8-flash-next-concise"),
    ("local", {QWEN4}, "qwen4-35b-a3b-concise"), ("any-fast", {QWEN4}, "qwen4-35b-a3b-concise@any-fast"),
    ("uncensored", {HERETIC}, "qwen4-35b-a3b-uncensored-concise"), ("any", set(), "gpt-6.1-terra")])
@pytest.mark.parametrize("stream", [False, True])
def test_a_header_names_the_model_that_answered(router, name, loaded, slot, stream):
    router.splash.loaded = loaded
    status, _, headers = router.call("/v1/chat/completions", {"model": name, "stream": stream, "messages": [
        {"role": "user", "content": "hi"}]})
    assert (status, headers["x-litellm-model-id"]) == (200, slot)


@pytest.mark.parametrize("old,new,model", [("qwen-flash-next", "qwen3.8-flash-next-concise", FLASH),
                                           ("qwen4", "qwen4-35b-a3b-concise", QWEN4),
                                           ("qwen4-heretic", "qwen4-35b-a3b-uncensored-concise", HERETIC)])
def test_an_old_name_still_answers_and_never_reaches_the_cloud(router, old, new, model):
    router.splash.loaded = {model}
    status, answered, headers = router.chat(old)
    assert (status, answered, headers["x-litellm-model-id"]) == (200, model, new)
    assert router.message(old)[0] == 200
    names = {m["id"] for m in json.loads(router.call("/v1/models")[1])["data"]}
    assert new in names and old not in names
    router.splash.loaded = set()
    assert router.chat(old)[0] >= 400
    assert router.cloud.seen == []


def test_uncensored_uses_the_variant_that_runs(router):
    router.splash.loaded = {HERETIC}        # nothing listens on the port of the Flash-Next variant
    assert router.chat("uncensored")[:2] == (200, HERETIC)


def test_the_fifth_request_of_any_fast_goes_to_the_cloud(router):
    router.splash.delay = 3
    with ThreadPoolExecutor(6) as pool:
        models = list(pool.map(lambda _: router.chat("any-fast")[1], range(6)))
    assert sorted(models) == ["gpt-6.1-terra"] * 2 + [FLASH] * 4


def test_any_waits_for_the_local_model(router):
    router.splash.delay = 2
    with ThreadPoolExecutor(6) as pool:
        assert {router.chat("any")[1] for _ in range(1)} | set(pool.map(lambda _: router.chat("any")[1], range(6))) == {FLASH}


def test_a_full_splash_queue_goes_to_the_cloud(router):
    router.splash.status = 503
    assert router.chat("any")[:2] == (200, "gpt-6.1-terra")


def test_a_model_that_just_started_answers_the_next_request(router):
    router.splash.loaded = set()
    for _ in range(4):
        assert router.chat("any")[1] == "gpt-6.1-terra"
    router.splash.loaded = {FLASH}
    assert router.chat("any")[1] == FLASH


def test_parameters_and_images_reach_the_local_model(router):
    image = {"type": "image_url", "image_url": {"url": "data:image/png;base64,iVBORw0KGgo="}}
    tool = {"type": "function", "function": {"name": "f", "parameters": {"type": "object", "properties": {}}}}
    status, _, _ = router.call("/v1/chat/completions", {
        "model": "vision-local", "messages": [{"role": "user", "content": [{"type": "text", "text": "x"}, image]}],
        "reasoning_effort": "high", "top_k": 20, "temperature": 0.5, "tools": [tool]})
    assert status == 200
    body = router.splash.seen[-1][1]
    assert body["messages"][0]["content"][1] == image
    assert (body["reasoning_effort"], body["top_k"], body["temperature"], body["tools"]) == ("high", 20, 0.5, [tool])


def test_streaming_names_the_model_that_answers(router):
    for loaded, model in (({FLASH}, FLASH), (set(), "gpt-6.1-terra")):
        router.splash.loaded = loaded
        status, text, _ = router.call("/v1/chat/completions",
                                      {"model": "any", "stream": True, "messages": [{"role": "user", "content": "x"}]})
        chunks = [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: {")]
        assert status == 200 and {c["model"] for c in chunks} == {model}


def test_embeddings(router):
    assert router.call("/v1/embeddings", {"model": "embed", "input": "x"})[0] == 200


def test_the_model_list_has_the_configured_context_of_each_chat_model(router):
    """Also of a model that is not loaded. The context in config.yaml wins over the one that Splash reports."""
    listed = {m["id"]: m.get("max_input_tokens") for m in json.loads(router.call("/v1/models")[1])["data"]}
    cloud = {"vision", "terra", "sol", "astra", "luna"}
    assert {n: c for n, c in listed.items() if n not in cloud | {"embed"}} == dict.fromkeys(set(listed) - cloud - {"embed"}, 262144)
    assert all(listed[n] for n in cloud)


def test_a_request_without_the_key_is_refused(router):
    assert router.call("/v1/models", key="sk-wrong")[0] in (400, 401, 403)
    assert router.call("/v1/chat/completions", {"model": "any", "messages": []}, key="")[0] in (400, 401, 403)
    assert router.splash.seen == []


@pytest.mark.parametrize("wrap", [lambda u: {"api_base": u}, lambda u: {"base_url": u}, lambda u: {"extra_body": {"api_base": u}},
                                  lambda u: {"metadata": {"api_base": u}}, lambda u: {"fallbacks": [{"model": "terra", "api_base": u}]}])
def test_a_caller_cannot_send_the_chatgpt_login_to_a_server_of_its_choice(router, wrap):
    # LiteLLM refuses the request. The status is 500 and not 400, because the database library is not installed.
    status, _, _ = router.chat("terra", **wrap(f"http://127.0.0.1:{router.splash.port}"))
    assert status >= 400
    assert router.splash.seen == [] and router.cloud.seen == []


# --- /v1/messages, the Anthropic API


@pytest.mark.parametrize("header", ["x-api-key", "Authorization"])
def test_messages_answers_with_the_local_model(router, header):
    status, answer = router.message("any", header=header)
    assert status == 200, answer
    assert (answer["model"], answer["content"][0]["text"]) == (FLASH, "ok")
    assert router.cloud.seen == []


def test_messages_goes_to_the_cloud_when_no_local_model_is_loaded(router):
    router.splash.loaded = set()
    status, answer = router.message("any")
    assert status == 200, answer
    assert (answer["model"], answer["content"][0]["text"]) == ("gpt-6.1-terra", "cloud")


@pytest.mark.parametrize("name", ["local", "vision-local", "uncensored", "qwen3.8-flash-next-concise", "qwen4-35b-a3b-concise"])
@pytest.mark.parametrize("status", [200, 503])
def test_messages_with_a_local_name_never_reaches_the_cloud(router, name, status):
    router.splash.loaded, router.splash.status = set(), status
    assert router.message(name)[0] >= 400
    assert router.cloud.seen == []


def test_messages_streams(router):
    status, text = router.message("any", stream=True)
    events = [line[7:] for line in text.splitlines() if line.startswith("event: ")]
    assert status == 200 and (events[0], events[-1]) == ("message_start", "message_stop"), text
    assert FLASH in text and router.cloud.seen == []


def test_messages_without_the_key_is_refused(router):
    for key in ("", "sk-wrong"):
        assert router.message("any", key=key)[0] in (400, 401, 403)
    assert router.splash.seen == [] and router.cloud.seen == []


@pytest.mark.parametrize("wrap", [lambda u: {"api_base": u}, lambda u: {"base_url": u}, lambda u: {"extra_body": {"api_base": u}},
                                  lambda u: {"metadata": {"api_base": u}}, lambda u: {"litellm_metadata": {"api_base": u}},
                                  lambda u: {"fallbacks": [{"model": "terra", "api_base": u}]}])
@pytest.mark.parametrize("name", ["terra", "any"])
def test_messages_cannot_send_the_login_to_a_server_of_the_caller(router, wrap, name):
    router.splash.loaded = set()      # `any` would go to the cloud
    assert router.message(name, **wrap(f"http://127.0.0.1:{router.embed.port}"))[0] >= 400
    assert router.embed.seen == [] and router.cloud.seen == []


def test_the_sandbox_hides_the_home_directory_and_blocks_the_network(live):
    code = ("import os,socket,sys\n"
            "def blocked(f):\n"
            "    try: f()\n"
            "    except PermissionError: return True\n"
            "    return False\n"
            "home, state = sys.argv[1:]\n"
            "print(blocked(lambda: open(home).read()), blocked(lambda: socket.create_connection(('1.1.1.1', 80), 5)),"
            " blocked(lambda: open('/private/tmp/router-sandbox-test', 'w')), blocked(lambda: open(state + '/x', 'w')))")
    python = Path(VENV).resolve() / "bin" / "python"
    out = subprocess.run(["/usr/bin/sandbox-exec", "-D", f"STATE={live.state}", "-D", f"PYTHON={python.resolve().parents[1]}",
                          "-D", "HTTPS=*:443", "-f", str(SRC / "sandbox.sb"), str(python), "-I", "-c", code,
                          str(SRC / "config.yaml"), str(live.state)], capture_output=True, text=True)
    assert out.stdout.split() == ["True", "True", "True", "False"], out.stderr


def test_the_sandbox_of_the_database_hides_the_keys_and_runs_nothing_else(live):
    pg = Path(RELEASE, "postgres").resolve()
    for name in ("client.key", "master.key", "salt.key", "ui.password", "chatgpt/auth.json"):
        out = sandboxed_db(live, pg, "--pwfile", str(live.state / name))
        assert "Operation not permitted" in out.stderr, (name, out.stderr)
    out = subprocess.run(["/usr/bin/sandbox-exec", "-D", f"STATE={live.state}", "-D", f"PG={pg}", "-D", "PROGRAMS=/var/empty",
                          "-f", str(SRC / "sandbox-db.sb"), "/bin/ls"], capture_output=True, text=True)
    assert out.returncode != 0 and "Operation not permitted" in out.stderr


def sandboxed_db(live, pg, *args):
    return subprocess.run(["/usr/bin/sandbox-exec", "-D", f"STATE={live.state}", "-D", f"PG={pg}", "-D", "PROGRAMS=/bin",
                           "-f", str(SRC / "sandbox-db.sb"), f"{pg}/bin/initdb", "-D", str(live.state / "tmp/x"),
                           "--auth=scram-sha-256", *args], capture_output=True, text=True)


def test_the_log_has_no_prompt_and_no_secret(router):
    router.chat("any")
    router.message("any")
    text = router.log.read_text()
    login = json.loads((router.state / "chatgpt" / "auth.json").read_text())
    for secret in ("private words", KEY, login["access_token"], *map(router.secret, ("master.key", "salt.key", "ui.password"))):
        assert secret not in text


# --- the web panel and its database


def wait_for(check, seconds=40):
    for _ in range(seconds * 2):
        if value := check():
            return value
        time.sleep(0.5)
    return check()


def login(router, password):
    status, text, _ = router.call("/v2/login", {"username": "admin", "password": password})
    return status, text


def test_the_panel_opens_and_only_its_password_signs_in(router):
    for page in ("/ui/", "/ui/login/", "/ui/logs/"):
        status, text, _ = router.call(page)
        assert status == 200 and "<html" in text, page
    for wrong in ("wrong", KEY):
        assert login(router, wrong)[0] == 401
    status, text = login(router, router.secret("ui.password"))
    assert status == 200 and json.loads(text)["token"]


@pytest.mark.parametrize("path,body", [
    ("/key/list", None), ("/key/generate", {}), ("/user/list", None), ("/global/spend", None), ("/spend/logs/ui", None),
    ("/get/config/callbacks", None), ("/config/update", {}), ("/model/new", {"model_name": "x", "litellm_params": {"model": "x"}}),
    ("/guardrails/list", None)])
def test_the_key_of_the_apps_opens_no_administration_route(router, path, body):
    assert router.call(path, body)[0] in (401, 403)
    assert router.call(path, body, key="sk-wrong")[0] == 401
    if body is None and path != "/spend/logs/ui":       # that one needs a date
        assert router.call(path, key=router.secret("master.key"))[0] == 200


def test_the_key_of_the_apps_reads_only_its_own_request_log(router):
    body = {"model": "any", "messages": [{"role": "user", "content": "private words"}]}
    for key in (KEY, router.secret("master.key")):
        assert router.call("/v1/chat/completions", body, key=key)[0] == 200
    assert wait_for(lambda: router.sql('SELECT count(DISTINCT api_key) FROM "LiteLLM_SpendLogs"') not in ("0", "1"))
    status, text, _ = router.call("/spend/logs")
    assert status == 200 and {row["api_key"] for row in json.loads(text)} == {hashlib.sha256(KEY.encode()).hexdigest()}


def test_the_panel_does_not_change_the_models(router):
    new = {"model_name": "x", "litellm_params": {"model": "openai/x", "api_base": "http://127.0.0.1:1/v1"}}
    status, text, _ = router.call("/model/new", new, key=router.secret("master.key"))
    assert status >= 400, text
    assert "x" not in {m["id"] for m in json.loads(router.call("/v1/models")[1])["data"]}


@pytest.mark.parametrize("field", ["store_model_in_db", "store_prompts_in_spend_logs"])
def test_the_panel_does_not_change_a_fixed_setting(router, field):
    body = {"field_name": field, "field_value": True, "config_type": "general_settings"}
    status, text, _ = router.call("/config/field/update", body, key=router.secret("master.key"))
    assert status == 400, text


def test_wrong_passwords_of_one_device_do_not_lock_out_another(router):
    def attempt(device, password):
        req = urllib.request.Request(f"http://127.0.0.1:{router.port}/v2/login", headers={
            "Content-Type": "application/json", "X-Forwarded-For": device},
            data=json.dumps({"username": "admin", "password": password}).encode())
        try:
            return urllib.request.urlopen(req, timeout=20).status
        except urllib.error.HTTPError as e:
            return e.code
    assert [attempt("100.64.0.9", "wrong") for _ in range(8)][-1] == 429
    assert attempt("100.64.0.10", router.secret("ui.password")) == 200


def test_the_request_log_has_the_model_and_not_the_words(router):
    router.splash.loaded = set()
    assert router.chat("any")[1] == "gpt-6.1-terra"
    assert router.message("local")[0] >= 400
    row = """SELECT count(*) FROM "LiteLLM_SpendLogs" WHERE model_group = '%s' AND %s"""
    assert wait_for(lambda: router.sql(row % ("terra", "model LIKE '%gpt-6.1-terra%'")) != "0")
    assert wait_for(lambda: router.sql(row % ("local", "status = 'failure'")) != "0")
    dump = subprocess.run([f"{RELEASE}/postgres/bin/pg_dump", "-h", str(router.state / "run"), "-U", "llmrouter", "llmrouter"],
                          capture_output=True, text=True).stdout
    assert "gpt-6.1-terra" in dump
    for secret in ("private words", KEY, router.secret("master.key"), router.secret("ui.password")):
        assert secret not in dump


def test_the_database_has_no_network_port_and_every_table(router):
    assert router.sql("SHOW listen_addresses") == ""
    assert router.sql("SELECT rolsuper OR rolcreaterole OR rolcreatedb FROM pg_roles WHERE rolname = current_user") == "f"
    for role in ("postgres", os.environ["USER"]):
        out = subprocess.run([f"{RELEASE}/postgres/bin/psql", "-h", str(router.state / "run"), "-U", role, "-d", "llmrouter",
                              "-c", "SELECT 1"], capture_output=True, text=True)
        assert out.returncode != 0, role
    folder = Path(VENV) / "lib/python3.13/site-packages/litellm_proxy_extras/migrations"
    assert int(router.sql('SELECT count(*) FROM "_prisma_migrations"')) == len(list(folder.glob("*/migration.sql")))
    for name in ("run", "db", "master.key", "salt.key", "ui.password"):
        assert (router.state / name).stat().st_mode & 0o077 == 0, name


def test_a_key_deleted_in_the_panel_does_not_come_back(router, tmp_path):
    """migrate.py runs at each start. It registers a client key once."""
    key, key_file = "sk-deleted-key", tmp_path / "key"
    key_file.write_text(key)
    url = f"postgresql://llmrouter@localhost/llmrouter?host={router.state}/run"
    command = [f"{VENV}/bin/python", "-I", str(SRC / "migrate.py"),
               f"{VENV}/lib/python3.13/site-packages/litellm_proxy_extras/migrations", str(key_file)]
    register = lambda: subprocess.run(command, env={**os.environ, "DATABASE_URL": url}, check=True, capture_output=True)
    register()
    assert router.call("/v1/models", key=key)[0] == 200
    assert router.call("/key/delete", {"keys": [key]}, key=router.secret("master.key"))[0] == 200
    register()
    assert wait_for(lambda: router.call("/v1/models", key=key)[0] == 401)
