"""The arms, the two-session probe and the rules of the decision. No model and no rig."""
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

CAMPAIGN = Path(__file__).resolve().parents[1]
SCRIPTS = CAMPAIGN / "scripts"
REPO = CAMPAIGN.parents[1]
sys.path.insert(0, str(SCRIPTS))
import decide  # noqa: E402

K128, K256 = 131072, 262144


# --- run-arm.sh and the queues ---

def arm(*args, **env):
    clean = {k: v for k, v in os.environ.items() if k != "DECODE_GAP"}
    return subprocess.run(["bash", str(SCRIPTS / "run-arm.sh"), *map(str, args)], capture_output=True, text=True,
                          env={**clean, **env})


def plan(*args, **env):
    done = arm(*args, "--print", **env)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_only_the_binary_differs_between_the_versions():
    old, new = plan("fn1c", "1.8.2", "speed", K128, 1), plan("fn1c", "1.9.2", "speed", K128, 1)
    assert old["server"][0].endswith("splash-v1.8.2/bin/splash") and new["server"][0].endswith("splash-v1.9.2/bin/splash")
    assert old["server"][1:] == new["server"][1:] and old["run"] == new["run"]
    assert (old["expect_version"], new["expect_version"]) == ("1.8.2", "1.9.2")


@pytest.mark.parametrize("name", ["fn1c", "fn3uc", "qw1c", "qw3uc"])
def test_an_arm_has_its_own_address_and_no_vision(name):
    p = plan(name, "1.8.2", "speed", K128, 1, FLASHNEXT_PORT="8585", QWEN4_SPLASH_PORT="8585", FLASHNEXT_CONTEXT="512k")
    server = p["server"]
    assert server[server.index("--port") + 1] == "8591" == str(p["port"])
    assert server[server.index("--host") + 1] == "127.0.0.1"
    assert server[server.index("--max-context") + 1] == "262144"
    assert "--language-only" in server and "--mmproj" not in server
    assert p["model_id"] in server
    assert ("--lora" in server) == (name in ("fn3uc", "qw3uc"))


def test_the_decode_gap_is_only_for_two_sessions_on_the_new_version():
    p = plan("fn1c", "1.9.2", "sessions", K128, 1, DECODE_GAP="5000")
    assert p["server"][-2:] == ["--decode-gap", "5000"] and p["name"] == "fn1c-s192-sessions-131072-gap5000-b1"
    assert arm("fn1c", "1.8.2", "sessions", K128, 1, "--print", DECODE_GAP="5000").returncode == 64
    assert arm("fn1c", "1.9.2", "speed", K128, 1, "--print", DECODE_GAP="5000").returncode == 64


@pytest.mark.parametrize("args", [("nope", "1.8.2", "speed", K128, 1), ("fn1c", "1.9.1", "speed", K128, 1),
                                  ("fn1c", "1.8.2", "nope", K128, 1), ("fn1c", "1.8.2", "speed", "128k", 1), ("fn1c",)])
def test_usage(args):
    assert arm(*args).returncode == 64


@pytest.mark.parametrize("name", ["fn1c", "fn3uc", "qw0o", "qw1c", "qw3uc"])
def test_the_image_check_starts_the_server_of_the_slot(name):
    p = plan(name, "1.9.2", "vision", K256, 1)
    server = p["server"]
    assert "--mmproj" in server and "--language-only" not in server and "--revision" not in server
    assert server[server.index("--port") + 1] == "8591" and "vision_probe.py" in p["run"]


def test_every_queue_line_names_a_run_once():
    names = []
    for queue in ("smoke", "a", "c-flashnext", "c-qwen4", "switch"):
        for line in (SCRIPTS / f"queue-{queue}.txt").read_text().splitlines():
            if line.startswith("#"):
                continue
            command = line.split(None, 2)[2].replace("chosen", "1.9.2")
            done = subprocess.run(["bash", "-c", f"{command} --print"], cwd=CAMPAIGN, capture_output=True, text=True)
            assert done.returncode == 0, f"{line}: {done.stderr}"
            names.append(json.loads(done.stdout)["name"])
    assert len(names) == len(set(names)) == 1 + 12 + 9 + 18 + 10


# --- decide.py ---

def record(scenario, context=K128, ttft=1000.0, decode=100.0, version="1.8.2", **more):
    return {"scenario": scenario, "context_target": context, "arm": "fn1c", "runtime_revision": version, "ttft_ms": ttft,
            "decode_tps": decode, "finish_reason": "stop", "error": None, "correct": True, "prompt_tokens": context - 5000,
            "cached_tokens": 0 if scenario == "cold" else context - 6000,
            "cache_hit_ratio": 0.0 if scenario == "cold" else 0.99, "ram_peak_gb": 81.0, "swap_delta_gb": 0.0, **more}


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def boot(results, version, number, context=K128, name="fn1c", scale=1.0, **more):
    dotted = {"s182": "1.8.2", "s192": "1.9.2"}[version]
    rows = [record(s, context, (158000 if s == "cold" else 1500) * scale, 119 / scale, dotted, **more)
            for s in ("cold", "identical", "append", "tool_turn")]
    write(results / f"{name}-{version}-speed-{context}-b{number}.jsonl", rows)


def sessions(results, version, gap, ttft, overlap=True, rounds=8):
    rows = [{"role": "prime", "round": 1, "error": None}]
    for n in range(1, rounds + 1):
        rows.append({"role": "writer", "round": n, "error": None, "max_gap_beside_ms": 400.0})
        rows.append({"role": "reader", "round": n, "error": None, "ttft_ms": ttft, "overlap": overlap, "cache_hit_ratio": 0.99})
    write(results / f"fn1c-{version}-sessions-{K128}{f'-gap{gap}' if gap else ''}-b1.jsonl", rows)


def tools(results, wrong=0):
    write(results / f"fn1c-s192-tools-{K256}-b1.jsonl",
          [{"record_type": "verdict", "correct": n >= wrong, "session_id": f"s{n}"} for n in range(20)])


@pytest.fixture
def results(tmp_path):
    out = tmp_path / "results"
    for number, noise in enumerate((1.0, 1.01, 0.99), 1):
        boot(out, "s182", number, scale=noise)
        boot(out, "s192", number, scale=noise)
    boot(out, "s182", 1, K256)
    boot(out, "s192", 1, K256)
    sessions(out, "s182", None, 1000)
    sessions(out, "s192", 500, 1050)
    sessions(out, "s192", 5000, 1000)
    tools(out)
    return out


def result(results, rule):
    return next(v for k, v in decide.part_a(results)["rules"].items() if k.startswith(rule))["result"]


def test_everything_passes(results):
    out = decide.part_a(results)
    assert out["verdict"] == "PASS" and out["flashnext_version"] == "1.9.2" and out["decode_gap"] == 500
    assert "LOSS" not in out["check_256k"]


def test_a_slower_version_fails_and_part_c_stays_on_the_old_one(results):
    for number, noise in enumerate((1.0, 1.01, 0.99), 1):
        boot(results, "s192", number, scale=1.08 * noise)
    out = decide.part_a(results)
    assert out["verdict"] == "FAIL" and out["flashnext_version"] == "1.8.2"
    assert [result(results, r) for r in ("Turn", "Decode", "Prefill")] == ["FAIL"] * 3


def test_starts_that_differ_are_inconclusive(results):
    boot(results, "s192", 2, scale=1.2)
    assert result(results, "Turn") == "INCONCLUSIVE"
    assert decide.part_a(results)["flashnext_version"] == "1.8.2"


def test_a_missing_start_is_no_data(results):
    (results / f"fn1c-s192-speed-{K128}-b3.jsonl").unlink()
    assert result(results, "Turn") == "NO DATA"
    assert decide.part_a(results)["verdict"] == "INCONCLUSIVE"


def test_an_empty_folder_does_not_pass(tmp_path):
    out = decide.part_a(tmp_path)
    assert out["verdict"] == "INCONCLUSIVE" and {r["result"] for r in out["rules"].values()} == {"NO DATA"}


@pytest.mark.parametrize("change", [{"correct": False}, {"error": "http_500", "finish_reason": None}, {"cache_hit_ratio": 0.5}])
def test_validity(results, change):
    boot(results, "s192", 1, **change)
    assert result(results, "Validity") == "FAIL"


def test_memory(results):
    boot(results, "s192", 1, K256, ram_peak_gb=82.0)
    assert result(results, "Memory") == "PASS"
    boot(results, "s192", 1, K256, ram_peak_gb=82.1)
    assert result(results, "Memory") == "FAIL"
    boot(results, "s192", 1, K256, swap_delta_gb=0.6)
    assert result(results, "Memory") == "FAIL"


def test_two_sessions(results):
    sessions(results, "s192", 500, 5000)
    out = decide.part_a(results)
    assert out["decode_gap"] == 5000 and out["verdict"] == "PASS"
    sessions(results, "s192", 5000, 1200)
    assert result(results, "Two sessions") == "FAIL"
    sessions(results, "s192", 5000, 1000, overlap=False)
    assert result(results, "Two sessions") == "NO DATA"


def test_tool_calls(results):
    tools(results, wrong=1)
    assert result(results, "Tool calls") == "PASS"
    tools(results, wrong=2)
    assert result(results, "Tool calls") == "FAIL"


@pytest.mark.parametrize("content,want", [("I am done.", "PASS"), ("", "FAIL"), (None, "FAIL")])
def test_a_turn_with_thinking_only_fails(results, content, want):
    tools(results, wrong=1)
    with (results / f"fn1c-s192-tools-{K256}-b1.jsonl").open("a") as f:
        f.write(json.dumps({"record_type": "tool_turn", "tool_name": None, "session_id": "s0", "turn": 2}) + "\n")
    if content is not None:
        write(results.parent / "logs/tool-loop/s0-turn2-fail.json", [{"message": {"content": content, "reasoning_content": "x"}}])
    assert result(results, "Tool calls") == want


def test_the_check_at_256k_shows_a_large_loss(results):
    boot(results, "s192", 1, K256, scale=1.2)
    out = decide.part_a(results)
    assert "LOSS ABOVE 15%" in out["check_256k"] and out["verdict"] == "PASS"


def test_smoke(tmp_path):
    assert decide.smoke(tmp_path) == ["no smoke record"]
    boot(tmp_path, "s192", 0, 32768)
    assert decide.smoke(tmp_path) == [] and decide.boots(tmp_path, "fn1c", "s192", 32768) == []
    boot(tmp_path, "s192", 0, 32768, cached_tokens=0, prompt_tokens=30)
    assert len(decide.smoke(tmp_path)) == 2


def images(folder, name, right=10, error=None):
    rows = [{"kind": "receipt", "id": f"r{n}", "correct": n < right, "wrong": [] if n < right else ["total"],
             "error": error if n >= right else None} for n in range(10)]
    write(folder / f"{name}-s192-vision-{K256}-b1.jsonl", rows)


def ready_to_switch(folder):
    for name in ("fn1c", "fn3uc", "qw0o", "qw1c", "qw3uc"):
        images(folder, name)
    for n in (1, 2, 3):
        boot(folder, "s182", n, K128, name="qw1c")
        boot(folder, "s192", n, K128, name="qw1c", scale=1.0 + n / 50)
    write(folder / f"qw1c-s192-tools-{K256}-b1.jsonl", [{"record_type": "verdict", "correct": n > 0} for n in range(20)])


def test_the_switch_needs_every_rule_of_the_driver(tmp_path):
    ready_to_switch(tmp_path)
    versions = {k: v["version"] for k, v in decide.switch(tmp_path).items()}
    assert versions == {"flashnext": "1.9.2", "qwen4": "1.9.2"}
    images(tmp_path, "fn3uc", right=9, error="HTTP 500")  # an error blocks, also with 9 right answers
    images(tmp_path, "qw0o", right=9)
    assert {k: v["version"] for k, v in decide.switch(tmp_path).items()} == {"flashnext": "1.8.2", "qwen4": "1.9.2"}


@pytest.mark.parametrize("change", ["slow", "images", "no tools"])
def test_a_failed_rule_keeps_qwen4_on_the_old_version(tmp_path, change):
    ready_to_switch(tmp_path)
    if change == "slow":
        for n in (1, 2, 3):
            boot(tmp_path, "s192", n, K128, name="qw1c", scale=1.2)
    elif change == "images":
        images(tmp_path, "qw3uc", right=8)
    else:
        (tmp_path / f"qw1c-s192-tools-{K256}-b1.jsonl").unlink()
    assert {k: v["version"] for k, v in decide.switch(tmp_path).items()} == {"flashnext": "1.9.2", "qwen4": "1.8.2"}


def test_the_files_of_each_step(results):
    assert decide.main(["part-a", "--results", str(results)]) == 0
    assert json.loads((results / "part-a.json").read_text())["verdict"] == "PASS"
    boot(results, "s182", 1, 32768, name="qw1c")
    assert decide.main(["part-c", "--results", str(results)]) == 0
    text = (results / "part-c.md").read_text()
    assert "| Qwen4 1/c, Kvark Sparkle 2.1 Q8_0 | 1.8.2 | 32K |" in text and "| 1 | yes |" in text


# --- two_sessions.py ---

class Model(BaseHTTPRequestHandler):
    """Streams 30 pieces for the writer and one piece for the reader. It answers requests in parallel."""

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(200)
        self.end_headers()
        if self.path.endswith("tokenize"):
            text = body.get("prompt") or body.get("content")
            self.wfile.write(json.dumps({"tokens": list(range(len(text) // 4))}).encode())
            return
        self.server.bodies.append(body)
        pieces = 30 if body["max_tokens"] > 64 else 1
        for _ in range(pieces):
            time.sleep(0.02)
            self.piece({"choices": [{"delta": {"content": "x"}}]})
        self.piece({"choices": [{"delta": {}, "finish_reason": "length"}],
                    "usage": {"prompt_tokens": 1000, "completion_tokens": pieces, "prompt_tokens_details": {"cached_tokens": 950}}})

    def piece(self, chunk):
        self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
        self.wfile.flush()


def run_sessions(tmp_path, port, *more):
    out = tmp_path / "out.jsonl"
    done = subprocess.run([sys.executable, str(SCRIPTS / "two_sessions.py"), "--base-url", f"http://127.0.0.1:{port}/v1",
                           "--model", "m", "--arm", "fn1c", "--runtime", "splash", "--runtime-revision", "1.9.2",
                           "--model-revision", "r", "--reasoning-effort", "xhigh", "--context", "8192", "--output", str(out),
                           "--rounds", "2", "--lead-s", "0.1", "--pause-s", "0", "--decode-gap", "500", *more],
                          capture_output=True, text=True, timeout=60)
    return done, [json.loads(line) for line in out.read_text().splitlines()]


def test_two_sessions_probe(tmp_path):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    server.bodies = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done, rows = run_sessions(tmp_path, server.server_port)
    finally:
        server.shutdown()
    assert done.returncode == 0, done.stderr
    assert [r["role"] for r in rows] == ["prime", "prime", "writer", "reader", "writer", "reader"]
    readers = [r for r in rows if r["role"] == "reader"]
    assert all(r["overlap"] and 0 < r["ttft_ms"] < 500 and r["cache_hit_ratio"] == 0.95 for r in readers)
    assert all(r["max_gap_beside_ms"] >= 15 for r in rows if r["role"] == "writer")
    assert all(r["wall_start"] < r["wall_end"] and r["prompt_tokens"] == 1000 for r in rows)
    prompts = [json.dumps(b["messages"]) for b in server.bodies]
    assert len(set(prompts)) == 6  # each round is new to the cache


def test_two_sessions_with_a_dead_server(tmp_path):
    class Refuses(Model):
        def do_POST(self):
            if self.path.endswith("tokenize"):
                return super().do_POST()
            self.send_error(507)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Refuses)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done, rows = run_sessions(tmp_path, server.server_port)
    finally:
        server.shutdown()
    assert done.returncode == 3 and len(rows) == 1 and "507" in rows[0]["error"]
