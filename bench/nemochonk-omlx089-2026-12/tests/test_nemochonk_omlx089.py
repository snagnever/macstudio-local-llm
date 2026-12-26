"""Tests of the nemochonk-omlx089-2026-12 campaign: the two arms, the decode probe, the queue and the rules."""
import http.server
import importlib.util
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
SCRIPTS = HERE / "scripts"
QUEUE = HERE.parent / "qwen4-vs-flashnext-2026-12" / "scripts" / "queue.sh"
DROP = ("QWEN38_", "FLASHNEXT_", "SPLASH_", "QF_", "CLAUDE", "OMLX_", "GUARD_", "ANTHROPIC", "TOOLCALL_", "AB_")


def mod(name):
    spec = importlib.util.spec_from_file_location(f"omlx089_{name}", SCRIPTS / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def sh(path, *args, **extra):
    env = dict({k: v for k, v in os.environ.items() if not k.startswith(DROP)}, **extra)
    return subprocess.run(["bash", str(path), *args], capture_output=True, text=True, env=env)


def jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


# --- arms ---

def command(arm):
    r = sh(SCRIPTS / "run-arm.sh", arm, "131072", "--print")
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_the_arms_differ_only_in_the_version():
    old, new = command("nch"), command("n89")
    assert "omlx-v0.8.8/bin/omlx" in old and "omlx-v0.8.9/bin/omlx" in new and "0.8.8" not in new
    same = lambda s: re.sub(r"\d{8}T\d{6}Z-NH-\d+", "RUN", s).replace("0.8.9", "0.8.8").replace("n89-", "nch-")
    assert same(new) == same(old)
    assert "effort: high" in new and "--top-p 1.0 --top-k 0" in new


def test_an_unknown_arm_exits_64():
    assert sh(SCRIPTS / "run-arm.sh", "ncx", "32768", "--print").returncode == 64


@pytest.mark.parametrize("name,args", [("smoke.sh", []), ("decode-block.sh", ["2"]), ("toolcall.sh", []), ("longctx.sh", [])])
def test_every_wrapper_prints_its_command(name, args):
    r = sh(SCRIPTS / name, "n89", *args, "--print")
    assert r.returncode == 0 and "omlx-v0.8.9" in r.stdout, r.stderr


# --- queue ---

def test_the_queue_parses_and_runs_the_blocks_in_abba_order(tmp_path):
    r = sh(QUEUE, "--dry-run", str(SCRIPTS / "queue.txt"), LOGS_DIR=str(tmp_path), QUEUE_CAMPAIGN_DIR=str(HERE))
    assert r.returncode == 0, r.stderr
    got = re.findall(r"decode-block\.sh (\w+) (\d)", r.stdout)
    assert got == [("nch", "1"), ("n89", "2"), ("n89", "3"), ("nch", "4")]
    assert {a: tuple(int(b) for x, b in got if x == a) for a in ("nch", "n89")} == mod("decide").BLOCKS


# --- decode probe ---

class Fake(http.server.BaseHTTPRequestHandler):
    bodies = []

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Fake.bodies.append(body)
        n = min(body["max_tokens"], 300)
        chunks = [{"choices": [{"delta": {"reasoning_content": "x"}}]}, {"choices": [{"delta": {"content": "y"}, "finish_reason": "stop"}]},
                  {"choices": [], "usage": {"prompt_tokens": 12000, "completion_tokens": n, "prompt_tokens_details": {"cached_tokens": 11900}}}]
        self.send_response(200)
        self.end_headers()
        for c in chunks:
            self.wfile.write(f"data: {json.dumps(c)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")


def test_the_probe_writes_every_request_with_time_and_tokens(tmp_path):
    P = mod("decode_ab")
    Fake.bodies = []
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    out = tmp_path / "n89-2.jsonl"
    try:
        rc = P.main(["--base-url", f"http://127.0.0.1:{server.server_port}/v1", "--model", "m", "--arm", "n89", "--block", "2", "--out", str(out)])
    finally:
        server.shutdown()
    rows = [json.loads(x) for x in out.read_text().splitlines()]
    assert rc == 0
    assert [r["record_type"] for r in rows[:3]] == ["warmup", "calibration", "cold"]
    assert sum(r["record_type"] == "decode" for r in rows) == 2 * 2 * 8
    assert all(r["wall_end"] >= r["wall_start"] and r["prompt_tokens"] and r["completion_tokens"] for r in rows)
    assert all((b["min_p"], b["top_p"], b["top_k"], b["temperature"], b["reasoning_effort"]) == (0.005, 1.0, 0, 1.0, "high") for b in Fake.bodies)


def test_a_failed_request_is_recorded(tmp_path):
    out = tmp_path / "x.jsonl"
    assert mod("decode_ab").main(["--base-url", "http://127.0.0.1:9/v1", "--model", "m", "--arm", "nch", "--block", "1", "--out", str(out)]) == 1
    assert json.loads(out.read_text().splitlines()[0])["error"]


def test_the_contexts_are_fixed_and_do_not_share_a_prefix():
    P = mod("decode_ab")
    a, b = P.context_text(32768, 30.0), P.context_text(131072, 30.0)
    assert a == P.context_text(32768, 30.0) and a.splitlines()[0] != b.splitlines()[0]
    assert len(b.splitlines()) * 30 <= 131072 - 2048


# --- rules ---

def campaign(tmp_path, gain=1.06, cold=136.0, hit=0.99, right=20, longctx=8, wired=71.0, smoke=True):
    R, res = mod("decide"), tmp_path / "results"
    for arm, blocks in R.BLOCKS.items():
        for b in blocks:
            rows = []
            for ctx in R.CONTEXTS:
                rows.append({"record_type": "cold", "context": ctx, "ttft_s": cold if arm == "n89" else 136.0, "error": None})
                for t in range(R.TASKS):
                    for rep in range(R.REPS):
                        tps = (86 + t + rep + b / 4) * (gain if arm == "n89" else 1)
                        rows.append({"record_type": "decode", "context": ctx, "task": f"t{t}", "rep": rep, "completion_tokens": 1001,
                                     "decode_s": 1000 / tps, "prompt_tokens": 1000, "cached_tokens": int(1000 * hit), "error": None})
            jsonl(res / "decode" / f"{arm}-{b}.jsonl", rows)
            jsonl(tmp_path / "logs" / f"{arm}-131072-t1.0-d{b}-mem.jsonl",
                  [{"wired_gb": wired if arm == "n89" else 71.0, "swap_used_gb": 0.0}])
    (res / "smoke-n89.json").write_text(json.dumps({"items": {k: smoke for k in R.LOAD_ITEMS}}))
    jsonl(res / "toolcall" / "n89-fp0.jsonl", [{"record_type": "verdict", "correct": i < right} for i in range(20)])
    for band in (131072, 262144):
        jsonl(res / "longctx" / f"n89-262144-{band}.jsonl", [{"record_type": "longctx", "correct": i < longctx} for i in range(8)])
    return R, tmp_path


@pytest.mark.parametrize("change,verdict", [
    ({}, "adopt"), ({"gain": 1.02}, "keep"), ({"gain": 0.95}, "keep"), ({"cold": 145.0}, "reject"), ({"hit": 0.5}, "reject"),
    ({"right": 18}, "reject"), ({"longctx": 7}, "reject"), ({"wired": 75.0}, "stopped"), ({"wired": 111.0}, "stopped"),
    ({"smoke": False}, "stopped")])
def test_verdicts(tmp_path, change, verdict):
    R, camp = campaign(tmp_path, **change)
    rc = R.main(["final", "--campaign", str(camp)])
    assert json.loads((camp / "results" / "rules.json").read_text())["verdict"] == verdict
    assert rc == (0 if verdict == "adopt" else 1)
    assert verdict in (camp / "results" / "tables.md").read_text()


def test_a_missing_block_gives_no_verdict(tmp_path):
    R, camp = campaign(tmp_path)
    (camp / "results" / "decode" / "n89-3.jsonl").unlink()
    assert R.main(["final", "--campaign", str(camp)]) == 66


def test_a_noisy_gain_does_not_pass(tmp_path):
    """The mean gain is over the limit, but the interval includes 1.0."""
    R, camp = campaign(tmp_path)
    for b, f in ((2, 0.7), (3, 1.5)):
        p = camp / "results" / "decode" / f"n89-{b}.jsonl"
        rows = [json.loads(x) for x in p.read_text().splitlines()]
        jsonl(p, [dict(r, decode_s=r["decode_s"] / f) if "decode_s" in r else r for r in rows])
    got = R.decode_rule(camp)
    assert got["pass"] is False and got["bands"]["131072"]["ci95"][0] < 1.0


def test_a_gain_just_under_the_limit_is_not_rounded_up(tmp_path):
    """The rule compares the full value: 1.02996 rounds to 1.03 and still fails."""
    R, camp = campaign(tmp_path, gain=1.0299)
    got = R.decode_rule(camp)
    assert got["pass"] is False and 1.0295 < got["bands"]["131072"]["ratio"] < 1.03
