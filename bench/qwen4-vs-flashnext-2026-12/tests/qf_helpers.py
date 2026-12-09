"""Shared helpers of the qwen4-vs-flashnext-2026-12 tests."""
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
SCRIPTS = HERE / "scripts"
FIXTURES = HERE / "tests" / "fixtures"
BENCH = HERE.parent
RC = BENCH / "qwen38-flashnext-daily-driver-2026-09" / "scripts" / "run-candidate.sh"
RIG_SERVER = BENCH / "harness-delivery-2026-11" / "scripts" / "rig-server.sh"


def clean_env(extra=None):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("QWEN38_", "FLASHNEXT_", "MLX_SERVE_", "OMLX_", "PARALLEL_", "SPLASH_", "RIG_",
                                "CLAUDE", "ANTHROPIC", "http_", "HTTP_"))}
    env.update(extra or {})
    return env


def run_script(name, *args, extra_env=None):
    """Run scripts/<name> (bash for .sh, python3 otherwise) with a clean env."""
    path = SCRIPTS / name
    argv = ["bash", str(path)] if name.endswith(".sh") else ["python3", str(path)]
    return subprocess.run([*argv, *args], capture_output=True, text=True, env=clean_env(extra_env))


# --- queue.sh tests (appended by the queue agent) ---------------------------------------------------------------
class Queue:
    """queue.sh with every part that touches the rig replaced by a recorder. Lines are "<phase> <id> <command>"."""

    def __init__(self, tmp_path, lines):
        self.tmp, self.logs, self.calls = tmp_path, tmp_path / "logs", tmp_path / "calls.txt"
        self.file = tmp_path / "queue.txt"
        self.file.write_text("\n".join(lines) + "\n")
        for name in ("gate", "stop", "start", "guard"):
            (tmp_path / f"{name}.sh").write_text(f'echo "{name}" >> "{self.calls}"\n')

    def env(self):
        sh = {k: f"bash {self.tmp}/{v}.sh" for k, v in
              (("GATE", "gate"), ("STOP_USER", "stop"), ("START_USER", "start"), ("GUARD", "guard"))}
        # PORTS is empty: the tests run on the rig too, where the user's server listens on 8585.
        return clean_env(dict(sh, LOGS_DIR=str(self.logs), GAP_S="0", PORTS=""))

    def cmd(self, *args):
        return ["bash", str(SCRIPTS / "queue.sh"), *args, str(self.file)]

    def run(self, *args):
        return subprocess.run(self.cmd(*args), capture_output=True, text=True, env=self.env(), timeout=60)

    def called(self, what):
        lines = self.calls.read_text().splitlines() if self.calls.exists() else []
        return [x for x in lines if x.split()[0] == what]

    def mark(self, name):
        return (self.logs / "done" / name).read_text().strip()


def run_arm(arm, ctx="32768", extra_env=None, args=()):
    return run_script("run-arm.sh", arm, ctx, *args, "--print", extra_env=extra_env)


def show_arm(arm, ctx="32768", extra_env=None, args=()):
    r = run_arm(arm, ctx, extra_env, args)
    assert r.returncode == 0, r.stderr
    return r.stdout


def run_rc(arm, ctx="32768", extra_env=None):
    return subprocess.run(["bash", str(RC), arm, ctx, "--print"], capture_output=True, text=True,
                          env=clean_env(extra_env))


def rig_server(*args, extra_env=None):
    return subprocess.run(["bash", str(RIG_SERVER), *args], capture_output=True, text=True, env=clean_env(extra_env))


# --- fake OpenAI-compatible server (appended by the tools agent) -------------------------------------------------
class FakeChat:
    """A local /v1/chat/completions server. `reply(body) -> str` gives the content; bodies are kept in .bodies."""

    def __init__(self, reply, reasoning="thinking about it"):
        import http.server
        import json
        import threading
        outer = self
        self.bodies = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.bodies.append(body)
                text = "".join(m["content"] for m in body["messages"])
                payload = json.dumps({"choices": [{"message": {"content": reply(body), "reasoning_content": reasoning},
                                                   "finish_reason": "stop"}],
                                      "usage": {"prompt_tokens": max(1, len(text) // 4), "completion_tokens": 40,
                                                "completion_tokens_details": {"reasoning_tokens": 25}}}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *a):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/v1"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
