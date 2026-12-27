#!/usr/bin/env python3
"""Share the live page with people outside of the tailnet (README.md). Run it on the rig. Python 3.9 (the rig's) and no dependency.

usage: share.py add <name>      make the link of one person, or show it again. It changes nothing in Tailscale
       share.py remove <name>   cut the access of one person. An open page ends in some seconds
       share.py on              open the door to the internet with Tailscale Funnel. It stays on after a restart
       share.py off             close it. The links stay for the next time
       share.py status          say if it is on, and the names that have a link

A link is a key: a person who gets it from another person can open the page too. The links are in ~/.config/rig-live/keys.
A link has the name of the tailnet, which is private: do not write it in the repository.
Exit 1: refused, stderr says why; 64: usage; 69: the page or Tailscale does not answer as it must.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

import server  # it is beside this file

sys.path.append(str(Path(__file__).resolve().parents[2] / "bench"))
import rig_state  # noqa: E402

KEYS = Path.home() / ".config/rig-live/keys"
DOOR = os.environ.get("LIVE_DOOR", "http://127.0.0.1:4004")
TAILSCALE = os.environ.get("LIVE_TAILSCALE", "/Applications/Tailscale.app/Contents/MacOS/Tailscale")
PORT = "443"  # Funnel permits 443, 8443 and 10000, and only 443 gives a link without a port


class Stop(Exception):
    def __init__(self, code: int, why: str):
        super().__init__(why)
        self.code = code


def tailscale(*args: str) -> dict:
    try:
        return json.loads(subprocess.run([TAILSCALE, *args], check=True, capture_output=True, text=True).stdout)
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        raise Stop(69, f"Tailscale does not answer: {error}")


def public_name() -> str:
    return tailscale("status", "--json", "--peers=false")["Self"]["DNSName"].rstrip(".").lower()


def is_on() -> bool:
    """False when nothing uses the public port. Another service there stays as it is."""
    config = tailscale("funnel", "status", "--json")
    handlers = [web.get("Handlers") for name, web in (config.get("Web") or {}).items() if name.endswith(f":{PORT}")]
    if not handlers and PORT not in (config.get("TCP") or {}):
        return False
    if handlers != [{"/": {"Proxy": DOOR}}]:
        raise Stop(1, f"another service uses port {PORT} of Tailscale. `tailscale funnel status` shows it")
    return any(on for name, on in (config.get("AllowFunnel") or {}).items() if name.endswith(f":{PORT}"))


def funnel(*args: str) -> None:
    """Tailscale speaks to the person here: the first time, it can ask to permit Funnel in the browser."""
    try:
        code = subprocess.run([TAILSCALE, "funnel", *args]).returncode
    except OSError as error:
        raise Stop(69, f"Tailscale does not start: {error}")
    if code:
        raise Stop(69, f"tailscale funnel ended with exit {code}")


def door_status(host: str, key: Optional[str]) -> int:
    request = urllib.request.Request(f"{DOOR}/health", headers={"Host": host, **({"Cookie": f"{server.COOKIE}={key}"} if key else {})})
    try:
        with urllib.request.urlopen(request, timeout=5) as answer:
            return answer.status
    except urllib.error.HTTPError as error:
        return error.code
    except OSError as error:
        raise Stop(69, f"the door for visitors does not answer on {DOOR} ({error}). Install this version of the page: install.sh")


def write(text: str) -> None:
    """The whole file or nothing, and only for the owner."""
    KEYS.parent.mkdir(parents=True, exist_ok=True)
    new = KEYS.with_name("keys.new")
    new.unlink(missing_ok=True)
    with os.fdopen(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as file:
        file.write(text)
    new.replace(KEYS)


def text() -> str:
    return KEYS.read_text(encoding="utf-8") if KEYS.exists() else "# <key> <name>. share.py writes this file. A removed line cuts the access\n"


def add(name: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,39}", name):
        raise Stop(64, "a name has 1 to 40 letters, digits, dots, hyphens and underscores")
    host = public_name()
    key = next((key for key, known in server.names_of(KEYS).items() if known == name), None)
    if not key:
        key, before = secrets.token_hex(24), text()
        write(f"{before}{'' if before.endswith(chr(10)) or not before else chr(10)}{key} {name}\n")
    print(f"https://{host}/?key={key}")


def remove(name: str) -> None:
    gone = {key for key, known in server.names_of(KEYS).items() if known == name}
    if not gone:
        raise Stop(1, f"{name} has no link")
    write("".join(line for line in text().splitlines(keepends=True) if line.split(" ")[0] not in gone))
    print(f"the link of {name} does not work now")


def on() -> None:
    keys, host = list(server.names_of(KEYS)), public_name()
    if not keys:
        raise Stop(1, "nobody has a link. Make one first: share.py add <name>")
    if door_status(host, None) != 403:
        raise Stop(69, f"{DOOR} answers without a key, so it is not the door for visitors. Nothing changed")
    if door_status(host, keys[0]) != 200:
        raise Stop(69, f"the page refuses a good key. Is the name of this Mac on the tailnet in {KEYS.with_name('hosts')}?")
    hold = rig_state.held()
    if hold:
        print(f"share: {hold['campaign']} holds the rig. If it measures speed, turn the sharing off: share.py off", file=sys.stderr)
    if not is_on():
        funnel("--bg", f"--https={PORT}", DOOR)
        if not is_on():
            raise Stop(69, "Tailscale did not open the port. `tailscale funnel status` shows its state")
    print("sharing is on")


def off() -> None:
    if is_on():
        funnel(f"--https={PORT}", "off")
        if is_on():
            raise Stop(69, "Tailscale did not close the port. `tailscale funnel status` shows its state")
    print("sharing is off")


def status() -> None:
    print(f"sharing is {'on' if is_on() else 'off'}")
    print("links: " + (", ".join(server.names_of(KEYS).values()) or "none"))


def main(argv: list[str]) -> int:
    commands = {("add", 1): add, ("remove", 1): remove, ("on", 0): on, ("off", 0): off, ("status", 0): status}
    command = commands.get((argv[0], len(argv) - 1)) if argv else None
    if not command:
        print(__doc__, file=sys.stderr)
        return 64
    try:
        command(*argv[1:])
        return 0
    except Stop as stop:
        print(f"share: {stop}", file=sys.stderr)
        return stop.code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
