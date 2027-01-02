#!/usr/bin/env python3
"""Serve the live page of the campaigns: http://mac-studio:4003/. Python 3.9 (the rig's) and no dependency.

usage: server.py [--host ADDRESS] [--port N] [--hosts FILE] [--visitors-port N] [--keys FILE] [--catalog URL]

--host   default 0.0.0.0, so the local network and the tailnet can open the page
--port   default 4003
--hosts  more names that a browser can use for this Mac, one on each line (default ~/.config/rig-live/hosts)
--visitors-port  also open the door for visitors, on 127.0.0.1 only. There, each request needs a key. Default: no door
--keys   the keys of the visitors, "<key> <name>" on each line (default ~/.config/rig-live/keys). share.py writes it
--catalog  the published list of the campaigns, for the next ones (default: the site of the repository). "" reads none

GET /                                     the page
GET /format.js, /motion.js, /enter.js, /talk.js, /replay.js, /pause.js, /check.js, /scene.js, /cost.js, /speed.js, /profile.js, /predictions.js, /result.js, /guide.js, /agent.js, /temml.min.js   its other scripts
GET /atkinson-next.woff2, /atkinson-mono.woff2  its fonts
GET /api/events[?campaign=ID]             server-sent events: a snapshot, then an update for each change or alive
GET /api/steps                            the steps that have data
GET /api/state?campaign=ID                the campaign and its steps now, for a page that shows a recording
GET /api/replay?campaign=ID&step=ID       one step in the format of a snapshot
GET /api/question?campaign=ID&step=ID&question=N   the texts of one question of a quality test and of its answer
GET /api/texts?campaign=ID&step=ID&t=SECONDS   a part of the live text of a recording, from the answer of this time
GET /api/sensors?campaign=ID&step=ID      the sensors of the Mac from the start of one step
GET /health                               ok

It hides the keys and the private data of this Mac in all the data that it sends (tools/bench/secret_filter.py).
It reads the files of the campaigns, and writes only what it read from the recordings, in ~/.cache/rig-live.
It sends no request to the model server, and with no browser it reads no file and does not use
the network. The formats are in README.md.
Exit 64: usage; 69: the port is in use.
"""
from __future__ import annotations

import argparse
import base64
import errno
import hashlib
import hmac
import ipaddress
import json
import queue
import re
import select
import signal
import socket
import sys
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Iterator, Optional
from urllib.parse import parse_qs, urlsplit

import reader
from catalog import SITE, Catalog
from secret_filter import hide  # reader.py makes the import possible from a checkout

HERE = Path(__file__).resolve().parent
NAMES = {"mac-studio", "macstudio.local", "localhost"}
SCRIPTS = {"/format.js", "/motion.js", "/enter.js", "/talk.js", "/replay.js", "/pause.js", "/check.js", "/scene.js", "/cost.js", "/speed.js", "/profile.js", "/predictions.js", "/result.js", "/guide.js", "/agent.js", "/temml.min.js"}
FONTS = {"/atkinson-next.woff2", "/atkinson-mono.woff2"}
POLL_S = 1.0
WAKE_S = 5.0   # how often a quiet connection looks if its browser is gone
ALIVE_S = 15.0
BROWSERS = 16
VISITORS = 8     # of the 16, so the owner always has a place
COOKIE = "rig_live"
QUEUE = 50     # events that wait for one browser
TURN_S = 30.0  # how long a recording waits for the ones before it


class Busy(Exception):
    """Too many recordings wait to be read."""


def log(text: str) -> None:
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}", file=sys.stderr, flush=True)


def allowed(host: Optional[str], hosts: Path) -> bool:
    """A page of another site can point its own name to this Mac (DNS rebinding), so an unknown name gets nothing."""
    name = re.sub(r":\d+$", "", (host or "").strip().lower())
    try:
        ipaddress.ip_address(name[1:-1] if name.startswith("[") and name.endswith("]") else name)
        return True
    except ValueError:
        pass
    name = name.rstrip(".")
    if not name or name in NAMES:
        return bool(name)
    try:
        return name in {line.strip().lower().rstrip(".") for line in hosts.read_text().splitlines() if not line.startswith("#")}
    except OSError:
        return False


def names_of(keys: Path) -> dict[str, str]:
    """{key: name of the visitor}. A file that is not there or not readable has no key, so the door stays closed."""
    try:
        return dict(re.findall(r"^([A-Za-z0-9_-]{20,}) +(\S+) *$", keys.read_text(encoding="utf-8"), re.M))
    except (OSError, ValueError):
        return {}


class Client:
    """The events that wait for one browser."""

    def __init__(self, local: bool, visitor: bool = False):
        self.local, self.visitor, self.closed, self.events = local, visitor, False, queue.Queue(maxsize=QUEUE)

    def put(self, text: str) -> None:
        try:
            self.events.put_nowait(text)
        except queue.Full:  # it connects again and gets a snapshot
            self.closed = True


class Feed:
    def __init__(self, campaign: Optional[str]):
        self.view, self.clients, self.error = reader.View(campaign), [], ""


def safe_json(data: object) -> str:
    """The only way for the data to leave the service: with no key and no private data in it."""
    return hide(json.dumps(data))


def event(kind: str, data: dict, local: bool) -> str:
    return f"event: {kind}\ndata: {safe_json({**data, 'local': local} if kind == 'snapshot' else data)}\n\n"


class Hub:
    """One view for each campaign that a browser looks at. One thread reads the files for all of them."""

    def __init__(self) -> None:
        self.lock, self.feeds = threading.Lock(), {}
        self.busy = threading.Event()  # a browser is here
        self.ended = False
        self.thread = threading.Thread(target=self.run, name="reader", daemon=True)
        self.thread.start()

    def end(self) -> None:
        self.ended = True
        self.busy.set()
        self.thread.join(timeout=5)
        with self.lock:
            for feed in self.feeds.values():
                for client in feed.clients:
                    client.closed = True

    def join(self, campaign: Optional[str], local: bool, visitor: bool = False) -> Optional[Client]:
        with self.lock:
            here = [client.visitor for feed in self.feeds.values() for client in feed.clients]
            if len(here) >= BROWSERS or (visitor and sum(here) >= VISITORS):
                return None
            feed = self.feeds.get(campaign) or Feed(campaign)
            client = Client(local, visitor)
            client.put(event("snapshot", feed.view.snapshot(), local))
            self.feeds[campaign] = feed
            feed.clients.append(client)
            self.busy.set()
            return client

    def leave(self, campaign: Optional[str], client: Client) -> None:
        with self.lock:
            feed = self.feeds[campaign]
            feed.clients.remove(client)
            if not feed.clients:
                del self.feeds[campaign]
            if not self.feeds:
                self.busy.clear()

    def run(self) -> None:
        while not self.ended:
            self.busy.wait()
            if self.ended:
                return
            time.sleep(POLL_S)
            reader.catalog.refresh()
            with self.lock:
                for feed in self.feeds.values():
                    try:
                        change = feed.view.poll()
                        texts = {local: event(*change, local) for local in {c.local for c in feed.clients}} if change else {}
                        feed.error = ""
                    except Exception as error:  # the next look can work
                        if repr(error) != feed.error:
                            feed.error = repr(error)
                            log(f"the files are not read: {feed.error}")
                        continue
                    for client in feed.clients if change else ():
                        client.put(texts[client.local])


class Handler(BaseHTTPRequestHandler):
    timeout = 20  # seconds for one read or one write
    server_version, sys_version = "rig-live", ""

    def log_message(self, *args) -> None:
        pass

    def answer(self, status: int, body: "str | bytes", kind: str = "text/plain; charset=utf-8", **headers) -> None:
        data = body if isinstance(body, bytes) else body.encode()
        self.head(status, kind, {"Content-Length": str(len(data)), **headers})
        if self.command != "HEAD":
            self.wfile.write(data)

    def head(self, status: int, kind: str, headers: dict) -> None:
        self.send_response(status)
        for name, value in {"Content-Type": kind, "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", **headers}.items():
            self.send_header(name, value)
        self.end_headers()

    def refuse(self) -> None:
        self.answer(405, "only GET\n", Allow="GET")

    do_HEAD = do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = refuse

    def do_GET(self) -> None:
        if not allowed(self.headers.get("Host"), self.server.hosts):
            return self.answer(403, "unknown host name. README.md of rig-live says how to add one\n")
        url = urlsplit(self.path)
        query = {name: values[0] for name, values in parse_qs(url.query).items()}
        if self.server.keys and url.path == "/" and self.opens(query.get("key")):
            return self.welcome(query["key"])
        if not self.may_enter():
            return self.answer(403, "This page needs a link with a key. Ask the person who runs it for a new one.\n")
        if url.path in SCRIPTS:
            return self.script(url.path[1:])
        if url.path in FONTS:  # a font changes only with an update of the service, so the browser keeps it for a day
            return self.answer(200, (HERE / url.path[1:]).read_bytes(), "font/woff2", **{"Cache-Control": "max-age=86400"})
        route = {"/": self.page, "/health": self.health, "/api/events": self.events, "/api/steps": self.steps,
                 "/api/state": self.state, "/api/replay": self.replay, "/api/question": self.question, "/api/texts": self.texts,
                 "/api/sensors": self.sensors}.get(url.path)
        if not route:
            return self.answer(404, "not found\n")
        route(query)

    def opens(self, key: Optional[str]) -> bool:
        return any([hmac.compare_digest((key or "").encode(), known.encode()) for known in names_of(self.server.keys)])

    def may_enter(self) -> bool:
        """The page of the owner has no keys. At the door for visitors, the cookie must have a key that is still in the file."""
        if not self.server.keys:
            return True
        found = re.search(rf"(?:^|;)\s*{COOKIE}=([A-Za-z0-9_-]+)\s*(?:;|$)", self.headers.get("Cookie") or "")
        return bool(found) and self.opens(found[1])

    def welcome(self, key: str) -> None:
        """The cookie takes the key, so the key leaves the address and a picture of the browser does not show it."""
        self.answer(303, "", **{"Location": "/", "Referrer-Policy": "no-referrer", "Set-Cookie":
                                f"{COOKIE}={key}; Path=/; Max-Age=31536000; HttpOnly; Secure; SameSite=Lax"})

    def is_local(self) -> bool:
        """The browser runs on this Mac: both ends of the connection have the same address. The proxy of the visitors runs on
        this Mac too, and its browsers do not."""
        return not self.server.keys and self.client_address[0] == self.connection.getsockname()[0]

    def health(self, query: dict) -> None:
        self.answer(200, "ok\n")

    def page(self, query: dict) -> None:
        text = (HERE / "index.html").read_text(encoding="utf-8")
        hashes = " ".join("'sha256-%s'" % base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()
                          for code in re.findall(r"<script>(.*?)</script>", text, re.S))
        self.answer(200, text, "text/html; charset=utf-8", **{
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": f"default-src 'none'; script-src 'self' {hashes}; style-src 'unsafe-inline'; img-src data:; font-src 'self'; "
                                       "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"})

    def script(self, name: str) -> None:
        self.answer(200, (HERE / name).read_text(encoding="utf-8"), "text/javascript; charset=utf-8")

    def steps(self, query: dict) -> None:
        self.answer(200, safe_json(reader.steps()), "application/json")

    def state(self, query: dict) -> None:
        data = reader.campaign_state(query.get("campaign"))
        if data is None:
            return self.answer(404, "no such campaign\n")
        self.answer(200, safe_json(data), "application/json")

    def question(self, query: dict) -> None:
        number = query.get("question", "")
        data = reader.question(query.get("campaign"), query.get("step"), int(number)) if re.fullmatch(r"[0-9]{1,6}", number) else None
        if data is None:
            return self.answer(404, "no such question\n")
        self.answer(200, safe_json(data), "application/json")

    def texts(self, query: dict) -> None:
        t = query.get("t", "")
        data = reader.texts(query.get("campaign"), query.get("step"), float(t)) if re.fullmatch(r"[0-9]{1,12}(\.[0-9]{1,9})?", t) else None
        if data is None:
            return self.answer(404, "no text\n")
        self.answer(200, safe_json(data), "application/json")

    def sensors(self, query: dict) -> None:
        data = reader.sensors(query.get("campaign"), query.get("step"))
        if data is None:
            return self.answer(404, "no sensors\n")
        self.answer(200, safe_json(data), "application/json")

    def replay(self, query: dict) -> None:
        try:
            data = reader.replay(query.get("campaign"), query.get("step"), self.reading)
        except reader.Left:
            return
        except Busy:
            return self.answer(503, "another recording is being read\n", **{"Retry-After": "10"})
        if data is None:
            return self.answer(404, "no such step\n")
        self.answer(200, safe_json({**data, "local": self.is_local()}), "application/json")

    @contextmanager
    def reading(self) -> Iterator[Callable[[], None]]:
        """The files of one recording at a time: it takes some seconds of one core. A browser that left gives its turn to the next one."""
        until = time.monotonic() + TURN_S
        while not self.server.replaying.acquire(timeout=0.1):
            self.stay()
            if time.monotonic() > until:
                raise Busy
        try:
            yield self.stay
        finally:
            self.server.replaying.release()

    def stay(self) -> None:
        if self.gone():
            raise reader.Left

    def events(self, query: dict) -> None:
        campaign = query.get("campaign")
        client = self.server.hub.join(campaign, self.is_local(), visitor=bool(self.server.keys))
        if not client:
            return self.answer(503, f"{VISITORS if self.server.keys else BROWSERS} pages are open\n", **{"Retry-After": "30"})
        try:
            self.head(200, "text/event-stream", {})
            quiet = time.monotonic()
            while not client.closed and self.may_enter():  # a key that is removed also ends the open pages
                try:
                    text = client.events.get(timeout=WAKE_S)
                except queue.Empty:
                    if self.gone():
                        return
                    if time.monotonic() - quiet < ALIVE_S:
                        continue
                    text = event("alive", {"now": time.time()}, False)  # the page sees a connection that died in silence
                self.wfile.write(text.encode())
                quiet = time.monotonic()
        finally:
            self.server.hub.leave(campaign, client)

    def gone(self) -> bool:
        ready, _, _ = select.select([self.connection], [], [], 0)
        try:
            return bool(ready) and not self.connection.recv(1, socket.MSG_PEEK)
        except ConnectionError:
            return True


class Web(ThreadingHTTPServer):
    daemon_threads = True
    keys: Optional[Path] = None

    def handle_error(self, request, client_address) -> None:
        error = sys.exc_info()[1]
        if not isinstance(error, (ConnectionError, socket.timeout, TimeoutError)):  # a browser that left is not an error
            log(f"a request failed: {error!r}")


class Server(Web):
    """The page of the owner, on the local network and the tailnet. It needs no key."""

    def __init__(self, address: tuple, hosts: Path):
        super().__init__(address, Handler)
        self.hosts, self.replaying, self.hub = hosts, threading.Lock(), Hub()

    def server_close(self) -> None:
        super().server_close()
        if hasattr(self, "hub"):  # not when the port is in use
            self.hub.end()


class Visitors(Web):
    """The door for people outside of the tailnet: the same page, and each request needs a key."""

    def __init__(self, address: tuple, owner: Server, keys: Path):
        super().__init__(address, Handler)
        self.hosts, self.replaying, self.hub, self.keys = owner.hosts, owner.replaying, owner.hub, keys


def open_door(port: int, owner: Server, keys: Path) -> None:
    """The page of the owner is more important, so a door that does not open does not stop it."""
    try:
        door = Visitors(("127.0.0.1", port), owner, keys)
    except OSError as error:
        return log(f"port {port} does not open ({error.strerror}), so the page has no visitors")
    threading.Thread(target=door.serve_forever, name="visitors", daemon=True).start()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=4003)
    parser.add_argument("--hosts", type=Path, default=Path.home() / ".config/rig-live/hosts")
    parser.add_argument("--visitors-port", type=int)
    parser.add_argument("--keys", type=Path, default=Path.home() / ".config/rig-live/keys")
    parser.add_argument("--catalog", default=SITE)
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return 64 if stop.code else 0
    try:
        server = Server((args.host, args.port), args.hosts)
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        log(f"port {args.port} is in use")
        return 69
    reader.catalog = Catalog(args.catalog, log)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    log(f"start on {args.host}:{args.port}")
    if args.visitors_port:
        open_door(args.visitors_port, server, args.keys)
    try:
        server.serve_forever()
    except (KeyboardInterrupt, SystemExit):
        pass
    log("end")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
