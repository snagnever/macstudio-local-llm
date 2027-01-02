"""Find the keys and the private data in a text that leaves the rig, and hide them. Python 3.9 (the rig's) and no dependency.

The live page sends its data through hide(), and `rig note` refuses a text when find() names something. It knows three things:
- The form of the keys that have a fixed start, such as `ghp_`. The list is from the default rules of gitleaks 8.30.1, for the services that
  this project can use. It is less strict than gitleaks, so that a key that was cut is found too.
- The value of each key in KEY_FILES. The link of a visitor has 48 hexadecimal characters, so only its value tells it from a hash.
- The value of the private data of this Mac: the name of the tailnet, its addresses, the e-mail address of git and the home folder.

strict=True is for a short note. It also finds, by their form, each long hexadecimal value, internal address, e-mail address, home folder and name
of a tailnet. That is wrong for the questions of a test, which have invented ones.

It does not know a key with no fixed start that is not in KEY_FILES, such as the password of the router panel: this user cannot read its file.
It does not know the name of a person or of a place.

hide() is for one text, and hide_json() for data. A private key has lines, so hide_json() looks for it in each text, before the JSON. The other
things have no quote and no backslash, so it finds them in the JSON, which is much faster, and the JSON stays good.
"""
from __future__ import annotations

import json
import os
import re
import socket
import time
from pathlib import Path
from typing import Iterator, Optional

HIDDEN = "[hidden]"
KEY_FILES = (".config/rig-live/keys", ".config/rig-panel/panel.key", ".config/llm-router/client.key", ".cache/huggingface/token")  # in the home folder
HOSTS, GIT = ".config/rig-live/hosts", (".gitconfig", ".config/git/config")  # the names of this Mac on the tailnet, and the e-mail address
LOOK_S = 1  # how long the values of this Mac hold before the next look at the files
VALUE_MIN = 16  # a shorter value in a key file can be a usual word

DIGIT = r"(?=[\w-]*\d)"  # a key has one, and a name such as sk-loading-spinner-container has none
# The lines of a private key. In JSON, a new line is \n, and JSON inside JSON has more backslashes. The last one: a part of a text can end there.
BODY = r"(?:[A-Za-z0-9+/=\s]|\\+(?:[nrt\s]|\Z))*"
# The lines before them, such as "DEK-Info: ...", of a key with a password and of a PGP key. A part of a text can end in a name.
HEADERS = r"(?:(?:\s|\\+[nrt])*[A-Za-z][A-Za-z0-9-]{0,40}(?::(?:[^\n\\]|\\+(?![nrt\\]))*|\Z))*"
END = r"(?:-----END[ A-Z0-9_]{0,100}-{0,5}|-----EN?|-{0,5})"  # also a part of it, for a Stream
# (name, its fixed starts, all of the key). `in` finds the start, which is much faster than one expression for all of them.
RULES = [(name, starts.split(), re.compile(pattern, re.A)) for name, starts, pattern in (
    ("an API key (sk-)", "sk-", rf"sk-{DIGIT}[\w-]{{20,}}"),
    ("a GitHub token", "ghp_ gho_ ghu_ ghs_ ghr_", r"gh[pousr]_[A-Za-z0-9]{20,}"),
    ("a GitHub token", "github_pat_", r"github_pat_\w{20,}"),
    ("a GitLab token", "glpat- gldt- glrt- glptt-", rf"gl(?:pat|dt|rt|ptt)-{DIGIT}[\w.-]{{20,}}"),
    ("a Hugging Face token", "hf_ api_org_", r"(?:hf|api_org)_[A-Za-z0-9]{25,}"),
    ("an AWS key", "AKIA ASIA ABIA ACCA", r"A(?:KI|SI|BI|CC)A[A-Z2-7]{16}(?![A-Za-z0-9])"),
    ("a Google key", "AIza", r"AIza[\w-]{30,}"),
    ("a Slack token", "xoxb- xoxp- xoxa- xoxr- xoxs- xoxo- xoxe- xoxe. xapp-", rf"(?:xox[a-z][.-]|xapp-){DIGIT}[\w.-]{{16,}}"),
    ("an npm token", "npm_", r"npm_[A-Za-z0-9]{30,}"),
    ("a PyPI token", "pypi-AgE", r"pypi-AgE[\w-]{30,}"),
    ("a Stripe key", "sk_live_ sk_test_ rk_live_ rk_test_", r"[sr]k_(?:live|test)_[A-Za-z0-9]{10,}"),
    ("a Tailscale key", "tskey-", rf"tskey-{DIGIT}[\w-]{{20,}}"),
    ("a Groq key", "gsk_", r"gsk_[A-Za-z0-9]{30,}"),
    ("an xAI key", "xai-", r"xai-[A-Za-z0-9]{30,}"),
    ("a Perplexity key", "pplx-", r"pplx-[A-Za-z0-9]{30,}"),
    ("a Notion token", "ntn_", r"ntn_[A-Za-z0-9]{30,}"),
    ("a Linear key", "lin_api_", r"lin_api_[A-Za-z0-9]{30,}"),
    ("a DigitalOcean token", "dop_v1_ doo_v1_ dor_v1_", r"do[opr]_v1_[a-f0-9]{30,}"),
    ("a SendGrid key", "SG.", r"SG\.[\w-]{16,}\.[\w-]{16,}"),
    ("a Vault token", "hvs. hvb.", r"hv[sb]\.[\w-]{40,}"),
    ("a signed token (JWT)", "eyJ", r"eyJ[\w-]{10,}\.eyJ[\w-]{10,}(?:\.[\w-]*)?"),
    ("a token after Bearer", "Bearer bearer", r"[Bb]earer\s+(?=[\w.~+/-]*\d)[\w.~+/=-]{20,}"),
    ("a private key", "-----BEGIN", rf"-----BEGIN[ A-Z0-9_-]{{0,100}}PRIVATE KEY(?: BLOCK)?-----{HEADERS}{BODY}{END}"),
)]
START = re.compile(r"(?:^|[^A-Za-z0-9]|\\[bfnrt]|\\u[0-9a-f]{4})\Z")  # what can be before a key. The last two: an escape of JSON
LONGER = re.compile(r"[.-]?[A-Za-z0-9_]")  # after a private value, it makes another one: 192.168.0.1 is not in 192.168.0.12
BYTE = r"(?:25[0-5]|2[0-4]\d|1?\d?\d)"
STRICT = [(name, re.compile(pattern, re.A)) for name, pattern in (  # only for a plain text
    ("a long hexadecimal value", r"(?<![A-Za-z0-9])(?=[0-9]*[a-fA-F])(?=[a-fA-F]*[0-9])[0-9a-fA-F]{24,}(?![A-Za-z0-9])"),
    ("the name of a tailnet", r"(?<![\w.-])(?:[\w-]+\.)+ts\.net(?![.-]?\w)"),
    ("an internal address", rf"(?<![\w.])(?:10\.{BYTE}|192\.168|172\.(?:1[6-9]|2\d|3[01])|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.{BYTE}\.{BYTE}(?![.-]?\w)"),
    ("an internal address", r"(?<![\w:])f[cd][0-9a-f]{2}:[0-9a-f:]{2,}"),
    ("an e-mail address", r"(?<![\w.+-])[\w.+-]+@(?:[\w-]+\.)+[A-Za-z]{2,}(?![.-]?\w)"),
    ("a home folder, which has the name of a person", r"(?<![\w.~-])/(?:Users|home)/(?!Shared\b)[^\s/\"'`,;:)]+(?:/[^\s\"'`,;:)]*)?"),
)]
STARTS = sorted({start for _, starts, _ in RULES for start in starts})
# The end of a text that can be a part of a key: a start with what follows it, or only a part of a start (PARTS).
OPEN = re.compile(r"(?:(?<![A-Za-z0-9])|(?<=\\[bfnrt])|(?<=\\u[0-9a-f]{4}))(?:-----BEGIN[ A-Z0-9_-]*|[Bb]earer\s+[\w.~+/=-]*|"
                  rf"(?:{'|'.join(map(re.escape, STARTS))})[\w.~+/=-]*)\Z", re.A)
PARTS = {start[:n] for start in STARTS for n in range(1, len(start))}

_read: dict[Path, tuple] = {}  # file -> (its state, its text)
_known: tuple = (0.0, None, {}, {}, set(), 0, ())  # (when to look again, the home folder, and what values() gives)


def read(path: Path) -> str:
    """The text of a file, read again only when it changed. A file that is not there or not readable has no text."""
    try:
        info = path.stat()
        mark = (info.st_ino, info.st_size, info.st_mtime_ns)
        if _read.get(path, (None,))[0] != mark:
            _read[path] = mark, path.read_text(encoding="utf-8")
        return _read[path][1]
    except (OSError, ValueError):
        return ""


def addresses() -> set[str]:
    """The addresses of this Mac on the tailnet and on the local network. To connect a UDP socket sends nothing: it only chooses the address."""
    found = set()
    for target in ("100.100.100.100", "192.0.2.1"):  # Tailscale, and a network that does not exist
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as one:
                one.connect((target, 9))
                found.add(one.getsockname()[0])
        except OSError:
            continue
    return {address for address in found if not address.startswith(("127.", "0."))}


def private(home: Path) -> dict[str, str]:
    """{value: name} of the private data of this Mac."""
    names = [line.strip().lower().rstrip(".") for line in read(home / HOSTS).splitlines() if "." in line and not line.startswith("#")]
    found = {".".join(name.split(".")[-3:]) if name.endswith(".ts.net") else name: "the name of the tailnet" for name in names}
    found.update(dict.fromkeys(addresses(), "an address of this Mac"))
    for name in GIT:
        found.update(dict.fromkeys(re.findall(r'^\s*email\s*=\s*"?([^\s"]+@[^\s"]+)', read(home / name), re.M), "an e-mail address"))
    if len(home.parts) > 2:
        found[str(home)] = "the home folder"
    return found


def values() -> tuple[dict[str, str], dict[str, str], set[str], int, tuple[str, ...]]:
    """({key of this Mac: name}, {private value: name}, the parts of their start, the length of the longest part, all that a text can have). The
    last two also count the RULES. A Stream needs them for each of 100,000 rows."""
    global _known
    home = os.environ.get("HOME")
    if time.monotonic() >= _known[0] or home != _known[1]:
        first = [line.split()[0] for name in KEY_FILES for line in read(Path.home() / name).splitlines() if line.strip()]
        keys = {word: "a key of this Mac" for word in first if re.fullmatch(rf"[\w.~+/=-]{{{VALUE_MIN},}}", word, re.A)}
        others = private(Path.home())
        parts = {value[:n] for value in (*keys, *others) for n in range(1, len(value))}
        _known = (time.monotonic() + LOOK_S, home, keys, others, parts, max(map(len, parts | PARTS)), (*STARTS, *keys, *others))
    return _known[2:]


def can_start(text: str, at: int) -> bool:
    return bool(START.search(text[max(0, at - 6):at]))


def places(text: str, strict: bool = False) -> Iterator[tuple[int, int, str]]:
    """(start, end, name) of each thing to hide."""
    keys, others, *_ = values()
    for value, name in (*keys.items(), *others.items()):
        at = text.find(value)
        while at >= 0:
            end = at + len(value)
            if value in keys or (can_start(text, at) and not LONGER.match(text, end)):
                yield at, end, name
            at = text.find(value, end)
    for name, pattern in STRICT if strict else ():
        for match in pattern.finditer(text):
            yield match.start(), match.end(), name
    for name, starts, pattern in RULES:
        for start in starts:
            at = text.find(start)
            while at >= 0:
                match = pattern.match(text, at) if can_start(text, at) else None
                if match:
                    yield at, match.end(), name
                at = text.find(start, match.end() if match else at + 1)


def find(text: str, strict: bool = False) -> Optional[str]:
    """The name of the first thing to hide, for a message, or None. The name has no part of the value."""
    first = min(places(text, strict), default=None)
    return first[2] if first else None


def hide(text: str, strict: bool = False) -> str:
    """The text with HIDDEN in the place of each key and of the private data."""
    parts, done = [], 0
    for start, end, _ in sorted(places(text, strict)):
        if start >= done:
            parts += [text[done:start], HIDDEN]
        done = max(done, end)
    return "".join([*parts, text[done:]]) if parts else text


def hide_json(data: object) -> str:
    """The data as JSON, with HIDDEN in the place of each key and of the private data."""
    def each(value: object) -> object:
        if isinstance(value, str):
            return hide(value)
        if isinstance(value, dict):
            return {each(name): each(one) for name, one in value.items()}
        return [each(one) for one in value] if isinstance(value, (list, tuple)) else value

    text = json.dumps(data)
    return hide(json.dumps(each(data)) if "-----BEGIN" in text else text)


class Stream:
    """hide() for a text that comes in parts. An end that can be the start of something to hide waits for the next part. The other text does not wait."""

    def __init__(self) -> None:
        self.waits = ""

    def add(self, text: str) -> str:
        """What can go out now."""
        self.waits = text = self.waits + text
        _, _, parts, longest, all_of_them = values()
        size = cut = len(text)
        for at in range(size - 1, max(-1, size - 1 - longest), -1):
            if text[at].isspace():  # no value has a space
                break
            if text[at:] in parts or (text[at:] in PARTS and can_start(text, at)):
                cut = at
        for value in all_of_them:  # most of the texts have none
            if value in text:
                found = OPEN.search(text)
                cut = min(cut, found.start()) if found else cut
                cut = min([cut, *(start for start, end, _ in places(text) if end >= cut)])  # a key can still grow
                self.waits = text[cut:]
                return hide(text[:cut])
        self.waits = text[cut:]
        return text[:cut]

    def end(self) -> str:
        out, self.waits = self.waits, ""
        return hide(out)
