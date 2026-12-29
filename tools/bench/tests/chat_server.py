"""A small chat server for the tests of the probes. `reply(body)` gives the text of the answer, or an HTTP status to fail with."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class ChatServer:
    def __init__(self, reply, reasoning="thinking"):
        outer = self
        self.bodies = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.bodies.append(body)
                text, status = reply(body), 200
                if isinstance(text, int):
                    status, out = text, {"error": "no: " + body["messages"][0]["content"][:200]}
                elif isinstance(text, dict):
                    out = text
                else:
                    out = {"choices": [{"message": {"content": text, "reasoning_content": reasoning}, "finish_reason": "stop"}],
                           "usage": {"prompt_tokens": len(body["messages"][0]["content"]) // 4, "completion_tokens": 40,
                                     "prompt_tokens_details": {"cached_tokens": 3},
                                     "completion_tokens_details": {"reasoning_tokens": 25}}}
                data = json.dumps(out).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()  # a fast shutdown

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.server.shutdown()
        self.server.server_close()


def run(module, reply, out, *options):
    """(exit code, records, bodies) of one probe against the server."""
    with ChatServer(reply) as server:
        code = module.main(["--base-url", server.url, "--model", "m", "--arm", "a", "--output", str(out), *map(str, options)])
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").split("\n") if line] if out.exists() else []
    return code, rows, server.bodies
