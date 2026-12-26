"""--out-dir puts the two files of a run in the folder of a campaign. Each runner runs against a small server."""
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

RUNNER = Path(__file__).resolve().parents[1]


@pytest.fixture
def server():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            body = json.dumps({"id": "1", "object": "chat.completion", "created": 1, "model": "m", "choices": [
                {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "4"}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}/v1"
    httpd.shutdown()


def run(*args, **env):
    before = set((RUNNER / "benchmarks/runs").glob("*"))
    r = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, env={**os.environ, **env}, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert set((RUNNER / "benchmarks/runs").glob("*")) == before
    return r.stdout


def test_tool_call_bench_writes_and_skips_in_the_folder(server, tmp_path):
    out = tmp_path / "bench/x/results"
    args = [RUNNER / "scripts/tool_call_bench.py", "--suite", "jdhodges", "--model", "m", "--base-url", server,
            "--no-cooldown", "--out-dir", out]
    assert "Carried: 0" in run(*args)
    first = {p.name for p in out.iterdir()}
    assert len(first) == 2 and sum(n.endswith("_summary.json") for n in first) == 1
    assert "Fresh: 0" in run(*args)


def test_bench2_writes_in_the_folder(server, tmp_path):
    """The real command line, with a dataset of one question in place of the download."""
    out = tmp_path / "results"
    script = RUNNER / "scripts/bench2.py"
    source = script.read_text()
    marker = "if __name__ == '__main__':\n"
    assert source.count(marker) == 1
    question = "{'question_num': 1, 'prompt': 'What is 2+2?', 'expected': '4', 'messages': [{'role': 'user', 'content': '2+2?'}]}"
    copy = tmp_path / "bench2.py"
    copy.write_text(source.replace(marker, f"LOADERS['math'] = lambda n: [{question}]\n{marker}")
                    .replace("SCRIPT_DIR = Path(__file__).parent", f"SCRIPT_DIR = Path({str(script.parent)!r})"))
    run(copy, "math", "--examples", 1, "--model", "m", "--out-dir", out, LMSTUDIO_URL=server, PYTHONPATH=str(script.parent))
    assert len(list(out.glob("math_m_*.jsonl"))) == 1 and len(list(out.glob("math_m_*_summary.json"))) == 1
