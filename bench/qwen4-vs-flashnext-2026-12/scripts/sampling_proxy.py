#!/usr/bin/env python3
"""Proxy between an agent harness and Splash that removes the sampling fields of the request.

    python3 sampling_proxy.py --listen PORT --upstream http://HOST:PORT --log FILE.jsonl [--host 0.0.0.0]

Splash's --sampling-default only applies to a request that sets no sampling, but harnesses send their own. For every
POST with a JSON body to /v1/chat/completions, /v1/messages or /v1/responses the proxy deletes temperature, top_p,
top_k, min_p, presence_penalty, frequency_penalty and repetition_penalty, so the server defaults of the arm's
provider profile hold. Everything else is forwarded unchanged and the response is streamed back chunk by chunk.

One JSON line per such request goes to --log:
    {"t": epoch, "path": "...", "stripped": {field: value, ...}, "max_tokens": N|null, "reasoning_back": bool}
max_tokens is the cap as sent (max_tokens, max_completion_tokens or max_output_tokens). reasoning_back is true when
an assistant message of the request carries its earlier reasoning back to the server (reasoning_content, reasoning,
or an Anthropic thinking block; a "reasoning" item of a Responses input counts too).

Python 3.9 stdlib only (the rig's python3).
"""
from __future__ import annotations

import argparse
import http.client
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional, Sequence
from urllib.parse import urlsplit

SAMPLING_FIELDS = ("temperature", "top_p", "top_k", "min_p", "presence_penalty", "frequency_penalty",
                   "repetition_penalty")
PATHS = ("/v1/chat/completions", "/v1/messages", "/v1/responses")
CAP_FIELDS = ("max_tokens", "max_completion_tokens", "max_output_tokens")
HOP_HEADERS = {"host", "content-length", "transfer-encoding", "connection", "keep-alive"}


def _has_reasoning(item: Any) -> bool:
    if not isinstance(item, dict):
        return False
    if item.get("type") == "reasoning":
        return True
    if item.get("role") not in (None, "assistant"):
        return False
    if item.get("reasoning_content") or item.get("reasoning"):
        return True
    content = item.get("content")
    if isinstance(content, list):
        return any(isinstance(b, dict) and b.get("type") in ("thinking", "redacted_thinking") for b in content)
    return False


def reasoning_back(body: dict[str, Any]) -> bool:
    for key in ("messages", "input"):
        items = body.get(key)
        if isinstance(items, list) and any(_has_reasoning(m) for m in items):
            return True
    return False


def strip_sampling(body: dict[str, Any]) -> dict[str, Any]:
    """Delete the sampling fields in place; return what was deleted."""
    return {k: body.pop(k) for k in SAMPLING_FIELDS if k in body}


def max_tokens_sent(body: dict[str, Any]) -> Optional[int]:
    for key in CAP_FIELDS:
        if body.get(key) is not None:
            return body[key]
    return None


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr: tuple[str, int], handler: type, upstream: str, log: Path) -> None:
        super().__init__(addr, handler)
        u = urlsplit(upstream)
        self.upstream_host = u.hostname or "127.0.0.1"
        self.upstream_port = u.port or 80
        self.log = Path(log)
        self.lock = threading.Lock()

    def record(self, rec: dict[str, Any]) -> None:
        with self.lock:
            with open(self.log, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec) + "\n")


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: _Server

    def log_message(self, *args: Any) -> None:
        pass

    def _forward(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        path = self.path.split("?", 1)[0]
        if self.command == "POST" and path in PATHS and body:
            try:
                data = json.loads(body.decode("utf-8"))
            except ValueError:
                data = None
            if isinstance(data, dict):
                stripped = strip_sampling(data)
                self.server.record({"t": round(time.time(), 3), "path": path, "stripped": stripped,
                                    "max_tokens": max_tokens_sent(data), "reasoning_back": reasoning_back(data)})
                body = json.dumps(data).encode("utf-8")
        headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP_HEADERS}
        if body:
            headers["Content-Length"] = str(len(body))
        conn = http.client.HTTPConnection(self.server.upstream_host, self.server.upstream_port, timeout=3600)
        try:
            conn.request(self.command, self.path, body=body or None, headers=headers)
            resp = conn.getresponse()
        except OSError as exc:
            self.send_error(502, f"upstream unreachable: {exc}")
            conn.close()
            return
        self.send_response(resp.status)
        has_length = False
        for k, v in resp.getheaders():
            if k.lower() == "content-length":
                has_length = True
            elif k.lower() in HOP_HEADERS:
                continue
            self.send_header(k, v)
        if not has_length:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.end_headers()
        try:
            while True:
                # read1 hands over whatever has arrived, so server-sent events are not held back.
                chunk = resp.read1(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        finally:
            conn.close()

    do_POST = _forward
    do_GET = _forward
    do_PUT = _forward
    do_DELETE = _forward


def make_server(host: str, port: int, upstream: str, log: Path) -> ThreadingHTTPServer:
    return _Server((host, port), _Handler, upstream, log)


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Strip sampling fields from the requests of a harness, and log them.")
    p.add_argument("--listen", type=int, required=True)
    p.add_argument("--upstream", required=True, help="http://HOST:PORT of Splash")
    p.add_argument("--log", required=True, help="JSONL file, one record appended per sampling-bearing request")
    p.add_argument("--host", default="0.0.0.0")
    args = p.parse_args(argv)
    Path(args.log).parent.mkdir(parents=True, exist_ok=True)
    server = make_server(args.host, args.listen, args.upstream, Path(args.log))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
