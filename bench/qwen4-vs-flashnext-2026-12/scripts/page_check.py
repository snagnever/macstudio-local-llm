"""Open a generated page in headless Chrome, check its rubric, and take 4 frames.

usage: page_check.py <file> --rubric <task.md> --out D [--static]

Approach (stdlib only, no DevTools socket): the Chrome binary in $SVGBENCH_CHROME runs five times as a
one-shot process on file://<file>:
  1. --dump-dom --virtual-time-budget=4000 --enable-logging=stderr --v=0: stdout is the DOM after the page's
     scripts ran for 4 virtual seconds; stderr carries the console lines. CONSOLE lines that are ERROR level
     or mention "Uncaught", "...Error" or a failed resource load become `console_errors` (headless Chrome
     logs these at INFO level, so the message is matched too; a bare console.error("text") is not caught).
  2. --screenshot with --virtual-time-budget of 0 (flag omitted), 1000, 2000 and 4000 ms:
     frame-0.png, frame-1000.png, frame-2000.png, frame-4000.png.
WebGL runs on SwiftShader (--use-angle=swiftshader --enable-unsafe-swiftshader), so a headless host without
a GPU still draws Three.js.
Rubric items (tasks/*.md, `## Rubrica`): `selector: <css>` matches an element (comma lists, tag, #id, .class,
[attr], [attr=v], [attr*=v]); `text: <s>` appears, case-insensitive, in the DOM text or script source;
`canvas: true` a <canvas> exists; `no-external: true` no src/href/url()/import/fetch reaches an http(s) or
protocol-relative URL (xmlns and <a href> do not count).
--static skips Chrome and checks the file's own source (used by the tests); no frames are written then.
check.json: {"file", "task", "chrome", "console_errors", "rubric": [{"item", "result": pass|fail}], "frames"}.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import sys
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from specialist import parse_task  # noqa: E402

CHROME = os.environ.get("SVGBENCH_CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
FRAME_MS = (0, 1000, 2000, 4000)
WINDOW = "1280,800"
CHROME_TIMEOUT_S = 90
GL_FLAGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
# Chrome keeps its sandboxes on. Each run gets a throwaway profile, and the page is opened from its own empty
# temp dir, so a generated page cannot read the results next to it through file://.
BASE_FLAGS = ["--headless=new", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
              "--force-device-scale-factor=1", f"--window-size={WINDOW}", *GL_FLAGS]
# Chrome logs console.error and uncaught exceptions at INFO level in headless mode, so match the message too.
CONSOLE_ERROR = re.compile(r":ERROR:CONSOLE|CONSOLE.*(?:Uncaught|Error\b|Failed to load resource)")
EXTERNAL = [
    re.compile(r"""<(?!a[\s>])[^>]*\b(?:src|href|data)\s*=\s*["']?\s*(?:https?:)?//""", re.I),
    re.compile(r"""url\(\s*["']?\s*(?:https?:)?//""", re.I),
    re.compile(r"""@import\s+["']?\s*(?:https?:)?//""", re.I),
    re.compile(r"""\bfrom\s*["']\s*https?://""", re.I),
    re.compile(r"""\bimport\s*\(?\s*["']\s*https?://""", re.I),
    re.compile(r"""\bfetch\s*\(\s*["']\s*(?:https?:)?//""", re.I),
]


class _Doc(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.elements: list[tuple[str, dict]] = []
        self.text: list[str] = []

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag.lower(), {k.lower(): (v or "") for k, v in attrs}))

    def handle_data(self, data):
        self.text.append(data)


def parse_dom(html: str) -> _Doc:
    doc = _Doc()
    doc.feed(html)
    return doc


def _simple_match(sel: str, tag: str, attrs: dict) -> bool:
    m = re.match(r"^([a-zA-Z][\w-]*|\*)?((?:[#.][\w-]+|\[[^\]]+\])*)$", sel.strip())
    if not m:
        return False
    want_tag, rest = m.group(1), m.group(2)
    if want_tag and want_tag != "*" and want_tag.lower() != tag:
        return False
    for part in re.findall(r"[#.][\w-]+|\[[^\]]+\]", rest):
        if part[0] == "#":
            if attrs.get("id") != part[1:]:
                return False
        elif part[0] == ".":
            if part[1:] not in attrs.get("class", "").split():
                return False
        else:
            am = re.match(r"\[\s*([\w:-]+)\s*(?:([*^$]?=)\s*[\"']?([^\"'\]]*)[\"']?)?\s*\]", part)
            if not am:
                return False
            name, op, val = am.group(1).lower(), am.group(2), am.group(3)
            if name not in attrs:
                return False
            have = attrs[name]
            if op == "=" and have != val:
                return False
            if op == "*=" and val not in have:
                return False
            if op == "^=" and not have.startswith(val):
                return False
            if op == "$=" and not have.endswith(val):
                return False
    return True


def selector_exists(doc: _Doc, selector: str) -> bool:
    sels = [s for s in selector.split(",") if s.strip()]
    return any(_simple_match(s, tag, attrs) for s in sels for tag, attrs in doc.elements)


def has_external(html: str) -> bool:
    return any(p.search(html) for p in EXTERNAL)


def check_rubric(html: str, rubric: list) -> list:
    """[{"item": "kind: value", "result": "pass"|"fail"}] for a DOM serialization (or a file's source)."""
    doc = parse_dom(html)
    text = " ".join(doc.text).lower()
    out = []
    for kind, value in rubric:
        if kind == "selector":
            ok = selector_exists(doc, value)
        elif kind == "text":
            ok = value.lower() in text or value.lower() in html.lower()
        elif kind == "canvas":
            ok = (value.lower() != "true") or any(t == "canvas" for t, _ in doc.elements)
        elif kind == "no-external":
            ok = (value.lower() != "true") or not has_external(html)
        else:
            ok = False
        out.append({"item": f"{kind}: {value}", "result": "pass" if ok else "fail"})
    return out


def console_errors(stderr: str) -> list:
    return [line.strip()[:300] for line in stderr.splitlines() if CONSOLE_ERROR.search(line)]


def _chrome(args: list, capture: bool = False):
    with tempfile.TemporaryDirectory(prefix="page-check-profile-") as profile:
        return subprocess.run([CHROME, *BASE_FLAGS, f"--user-data-dir={profile}", *args], capture_output=True,
                              text=True, timeout=CHROME_TIMEOUT_S, stdin=subprocess.DEVNULL)


def run_chrome(path: Path, out: Path) -> tuple:
    """(dom html, console errors, frame names)."""
    out = Path(out).resolve()
    with tempfile.TemporaryDirectory(prefix="page-check-page-") as tmp:
        page = Path(tmp) / path.name
        shutil.copyfile(path, page, follow_symlinks=False)
        url = "file://" + str(page)
        dump = _chrome(["--dump-dom", "--virtual-time-budget=4000", "--enable-logging=stderr", "--v=0", url])
        frames = []
        for ms in FRAME_MS:
            name = f"frame-{ms}.png"
            budget = [f"--virtual-time-budget={ms}"] if ms else []
            _chrome([*budget, f"--screenshot={out / name}", url])
            if (out / name).is_file():
                frames.append(name)
    return dump.stdout, console_errors(dump.stderr), frames


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", type=Path)
    ap.add_argument("--rubric", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--static", action="store_true", help="check the file source, no Chrome")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    rubric = parse_task(a.rubric)["rubric"]
    if a.static:
        html, errors, frames = a.file.read_text(errors="replace"), [], []
    else:
        try:
            html, errors, frames = run_chrome(a.file, a.out)
        except (OSError, subprocess.TimeoutExpired) as exc:
            print(f"page_check: chrome failed: {exc}", file=sys.stderr)
            return 2
    result = {"file": a.file.name, "task": a.rubric.stem, "chrome": not a.static, "console_errors": errors,
              "rubric": check_rubric(html, rubric), "frames": frames}
    (a.out / "check.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({"passed": sum(r["result"] == "pass" for r in result["rubric"]),
                      "total": len(result["rubric"]), "console_errors": len(errors)}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
