"""Stage L: scripts/run-lora.sh (the pt-BR probe with and without the language LoRA on llama.cpp)."""
import json
import socket
import subprocess
from pathlib import Path

import pytest
from qf_helpers import HERE, SCRIPTS, run_script

LLAMA = Path.home() / ".local/opt/qwen38/llama-b11609/llama-server"
LORA_REV = "b34eb577a3a488f593a992c8f7a2f82cbf940a67"

FAKE_SERVER = r'''#!/usr/bin/env python3
"""A fake llama-server: /health, /lora-adapters (GET, POST) and /v1/chat/completions. Logs each chat to $FAKE_LOG
with the adapter scale at that moment."""
import json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
args = sys.argv[1:]
if "--version" in args:
    print("version: 11609 (fake)"); sys.exit(0)
port = int(args[args.index("--port") + 1])
assert "--lora-init-without-apply" in args
state = {"scale": 0.0}
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, obj):
        b = json.dumps(obj).encode(); self.send_response(200)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/health": return self.send({"status": "ok"})
        if self.path == "/lora-adapters": return self.send([{"id": 0, "path": "x.gguf", "scale": state["scale"]}])
        self.send_response(404); self.end_headers()
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/lora-adapters":
            if not os.environ.get("FAKE_IGNORE_SCALE"):
                state["scale"] = float(body[0]["scale"])
            return self.send({"success": True})
        with open(os.environ["FAKE_LOG"], "a") as f:
            f.write(json.dumps({"scale": state["scale"]}) + "\n")
        text = "Texto em português." if state["scale"] else "Texto com 中文 no meio."
        return self.send({"choices": [{"message": {"content": text}, "finish_reason": "stop"}],
                          "usage": {"completion_tokens": 5}})
HTTPServer(("127.0.0.1", port), H).serve_forever()
'''


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def lora_print(arm, *extra, env=None):
    return run_script("run-lora.sh", arm, "--print", *extra, extra_env=env or {})


def test_print_q8h_command_and_abba_order():
    r = lora_print("q8h")
    assert r.returncode == 0, r.stderr
    server = r.stdout.splitlines()[0]
    assert "llama-b11609/llama-server" in server
    assert "UD-Q8_K_XL/" in server and "-00001-of-" in server
    assert f"snapshots/{LORA_REV}/qwen4-35b-a3b-multilingual-fix.gguf" in server
    assert "--lora-init-without-apply" in server
    assert '{"reasoning_effort":"high"}' in server
    for flag in ("--temp 1.0", "--top-p 0.95", "--top-k 20", "--min-p 0", "--presence-penalty 0",
                 "--frequency-penalty 0", "--repeat-penalty 1.0", "-c 65536", "--port 8585"):
        assert flag in server, flag
    assert r.stdout.splitlines()[1] == "order: off:1 on:1 on:2 off:2 off:3 on:3"


@pytest.mark.parametrize("arm,folder", [("q6h", "UD-Q6_K_XL/"), ("sph", "Kvark-Sparkle-2.1-35B-A3B-Q8_0-00001-of-")])
def test_print_other_arms(arm, folder):
    r = lora_print(arm, "--reps", "2")
    assert r.returncode == 0, r.stderr
    assert folder in r.stdout and '"reasoning_effort":"high"' in r.stdout
    assert r.stdout.splitlines()[1] == "order: off:1 on:1 on:2 off:2"


@pytest.mark.parametrize("args", [("k2k",), ("lqh",), ("",), ("q8h", "--reps", "x"), ("q8h", "--bogus")])
def test_bad_usage_exits_64(args):
    assert run_script("run-lora.sh", *args).returncode == 64


@pytest.mark.skipif(not LLAMA.exists(), reason="llama.cpp b11609 is only on the rig")
def test_server_flags_exist_in_the_b11609_help():
    help_text = subprocess.run([str(LLAMA), "--help"], capture_output=True, text=True).stdout
    server = lora_print("q8h").stdout.splitlines()[0]
    flags = [t for t in server.split() if t.startswith("-") and not t.lstrip("-").replace(".", "").isdigit()]
    for flag in flags:
        assert flag in help_text, flag


def fake_rig(tmp_path, ignore_scale=False):
    binp = tmp_path / "bin"; binp.mkdir()
    (binp / "llama-server").write_text(FAKE_SERVER); (binp / "llama-server").chmod(0o755)
    hub = tmp_path / "hf" / "hub"
    w = hub / "models--unsloth--Qwen4-35B-A3B-GGUF/snapshots/3260a77d6f04ad2a5b227b1915b6a1d148140fad/UD-Q6_K_XL"
    w.mkdir(parents=True); (w / "Qwen4-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf").write_text("w")
    a = hub / f"models--LPFchan--Qwen4-35B-A3B-Multilingual-Fix-LoRA/snapshots/{LORA_REV}"
    a.mkdir(parents=True); (a / "qwen4-35b-a3b-multilingual-fix.gguf").write_text("a")
    sha_a = "ca978112ca1bbdcafac231b39a23dc4da786eff8147c4e72b9807785afee48bb"  # sha256 of "a"
    env = {"LORA_LLAMA_BIN": str(binp), "HF_HOME": str(tmp_path / "hf"), "LORA_PORT": str(free_port()),
           "LORA_BOOT_S": "30", "LORA_WAIT_S": "1", "LORA_SHA_WANT": sha_a, "FAKE_LOG": str(tmp_path / "chats.jsonl")}
    if ignore_scale:
        env["FAKE_IGNORE_SCALE"] = "1"
    return env


def test_runs_each_condition_with_its_scale_and_resumes(tmp_path):
    env = fake_rig(tmp_path)
    out = tmp_path / "out"
    r = run_script("run-lora.sh", "q6h", "--reps", "2", "--out-dir", str(out), extra_env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    for cond, scale in (("off", 0.0), ("on", 1.0)):
        for rep in (1, 2):
            rows = [json.loads(x) for x in (out / f"q6h-{cond}-r{rep}.jsonl").read_text().splitlines()]
            assert len(rows) == 30
            # the fake answers with Han only when the adapter is off
            assert all(("中文" in x["content"]) == (scale == 0.0) for x in rows)
    scales = [json.loads(x)["scale"] for x in Path(env["FAKE_LOG"]).read_text().splitlines()]
    assert scales == [0.0] * 30 + [1.0] * 30 + [1.0] * 30 + [0.0] * 30   # ABBA
    meta = json.loads((out / "q6h-meta.json").read_text())
    assert meta["lora_revision"] == LORA_REV and meta["effort"] == "high" and "11609" in meta["llama_version"]
    # a new start skips the finished runs
    r2 = run_script("run-lora.sh", "q6h", "--reps", "2", "--out-dir", str(out), extra_env=env)
    assert r2.returncode == 0 and r2.stdout.count("skip ") == 4
    assert len(Path(env["FAKE_LOG"]).read_text().splitlines()) == 120


def test_scale_that_does_not_hold_exits_69(tmp_path):
    env = fake_rig(tmp_path, ignore_scale=True)
    r = run_script("run-lora.sh", "q6h", "--reps", "1", "--out-dir", str(tmp_path / "out"), extra_env=env)
    # the first run is "off" (scale 0, which holds); the second asks for 1 and reads 0
    assert r.returncode == 69 and "want 1" in r.stderr


def test_missing_adapter_exits_66(tmp_path):
    env = fake_rig(tmp_path)
    env["HF_HOME"] = str(tmp_path / "empty")
    assert run_script("run-lora.sh", "q6h", extra_env=env).returncode == 66


def test_adapter_with_another_sha_exits_66(tmp_path):
    env = fake_rig(tmp_path)
    env.pop("LORA_SHA_WANT")
    r = run_script("run-lora.sh", "q6h", extra_env=env)
    assert r.returncode == 66 and "SHA-256" in r.stderr


def test_queue_l_runs_download_then_the_chosen_arm():
    lines = [x for x in (SCRIPTS / "queue-l.txt").read_text().splitlines() if x.strip() and not x.startswith("#")]
    assert lines[0].split()[:3] == ["l", "download", "bash"] and "scripts/download.sh" in lines[0]
    assert lines[1].split()[:2] == ["l", "lora-chosen"] and "run-lora.sh" in lines[1]
    assert "results/chosen.json" in lines[1] and "--reps 3" in lines[1]
