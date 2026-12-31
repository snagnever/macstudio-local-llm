# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Write the common frame of every public page: the site bar, the metadata, the cover, the title and the contents.

usage: uv run tools/reports/page.py            write the frame of the pages that pages.yaml lists
       uv run tools/reports/page.py --check    exit 1 if a page is stale, or if pages.yaml and reports/ do not match
       uv run tools/reports/page.py --cards    draw the social images that are missing or old; this needs Google Chrome

Data: tools/reports/pages.yaml.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import html
import json
import re
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

import covers
import stack

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = HERE / "pages.yaml"
INDEX = "index.html"
TEMPLATES = {"opencode-metrics.template.html": "opencode-metrics.html"}  # a template takes the frame of its page
CATEGORIES = {"speed": "engines and speed", "compare": "model comparison", "memory": "weights and memory",
              "agents": "agents and harnesses", "reference": "reference"}
# The index is not in pages.yaml, because it is the list of what is there. It has metadata and a social image like a page.
INDEX_ENTRY = {"category": "reference", "composition": 1, "seed": "index", "title": "Local models on one Mac Studio",
               "summary": "Tests of open models on an M4 Max with 128 GB: speed, answer quality, memory and coding agents."}
CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
CARDS = "assets/cards"
COVERS = "assets/covers"
LIMITS = {"title": 70, "summary": 200}
TOC_LIMIT = 26
REQUIRED = ("frame", "category", "title", "summary", "date")
OPTIONAL = ("composition", "seed", "other_title", "pinned", "historical", "card", "built_by", "toc", "bar_css")
COMPOSITIONS = 5
LOGO = ('<svg viewBox="5 17 118 118" aria-hidden="true"><path fill="#236bd4" d="M31 38c-12 0-23 13-23 24v24c0 11 8 19 18 21v3c0 3 2 5 5 5h9c3 0 '
        '5-2 5-5v-2h38v2c0 3 2 5 5 5h9c3 0 5-2 5-5v-3c10-2 18-10 18-21V62c0-11-11-24-23-24v6c5 2 9 6 11 11 1 4-2 6-7 6H27c-5 0-8-2-7-6 2-5 '
        '6-9 11-11z"/><path d="m43 74 13 9-13 9m25 0h17" fill="none" stroke="#fff" stroke-width="12" stroke-linecap="round" '
        'stroke-linejoin="round"/></svg>')
THEME = '<script>document.documentElement.classList.add("js");try{const t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t}catch(e){}</script>'
THEME_BUTTON = '<button class="pg-theme" type="button">Dark theme</button>'
CONTENT = re.compile(r"<(div|header|main|nav|section|h1|p)\b", re.I)


def load(path: Path = DATA) -> dict:
    """The data file. A page with no seed gets its name, so its cover stays the same."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    for name, p in data["pages"].items():
        p["date"] = str(p.get("date") or "")
        p["seed"] = p.get("seed") or name.removesuffix(".html")
    return data


def next_composition(category: str, pages: dict) -> int:
    """The composition after the one of the newest page of the category."""
    used = [(p["date"], p["composition"]) for p in pages.values() if p.get("category") == category and p.get("composition")]
    return max(used, key=lambda x: x[0])[1] % COMPOSITIONS + 1 if used else 1


def data_problems(data: dict, reports: Path) -> list[str]:
    """Pages of reports/ with no entry, entries with no page, and wrong or missing fields."""
    pages = data["pages"]
    names = {p.name for p in reports.glob("*.html")} - {INDEX, *TEMPLATES}
    out = [] if data["site"].get("authors") else ["site: has no authors"]
    out += [f"{n}: add it to {DATA.name}" for n in sorted(names - set(pages))]
    out += [f"{n}: in {DATA.name}, not in reports/" for n in sorted(set(pages) - names) if not pages[n].get("built_by")]
    for name, p in pages.items():
        out += [f"{name}: has no {k}" for k in REQUIRED if not p.get(k)]
        out += [f"{name}: unknown field {k!r}" for k in p if k not in REQUIRED + OPTIONAL]
        out += [f"{name}: {k} has {len(p[k])} characters, the limit is {n}" for k, n in LIMITS.items() if p.get(k) and len(p[k]) > n]
        if p.get("category") and p["category"] not in CATEGORIES:
            out.append(f"{name}: unknown category {p['category']!r}")
        elif not p.get("composition"):
            out.append(f"{name}: use composition: {next_composition(p.get('category'), pages)}, the next one of {p.get('category')}")
        elif p["composition"] not in range(1, COMPOSITIONS + 1):
            out.append(f"{name}: composition {p['composition']} is not from 1 to {COMPOSITIONS}")
        if p.get("frame") and p["frame"] not in ("full", "bar"):
            out.append(f"{name}: unknown frame {p['frame']!r}")
        if p["date"] and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])", p["date"]):
            out.append(f"{name}: date {p['date']!r} is not YYYY-MM-DD")
        if p.get("card") and not (reports / p["card"]).is_file():
            out.append(f"{name}: no file {p['card']}")
        if p.get("frame") == "full" and p.get("other_title"):
            out.append(f"{name}: other_title is only for a bar page, the frame writes the title of a full page")
    for d in data["demos"]:
        if not d.get("shot"):
            out.append(f"{d['href']}: has no shot")
        elif not (ROOT / d["shot"]).is_file():
            out.append(f"{d['href']}: no file {d['shot']}")
    return out


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def unbroken(title: str) -> str:
    """A title as HTML, in which a name such as Qwen4-35B-A3B stays on one line."""
    return re.sub(r"\S*\w-\w\S*", r'<span class="nb">\g<0></span>', esc(title))


def js(name: str) -> str:
    """A script of this folder without its first comment, to write inside a page."""
    text = re.sub(r"^//.*\n", "", (HERE / name).read_text(encoding="utf-8"))
    return f"<script>\n{text.strip()}\n</script>"


def css(name: str) -> str:
    """A style sheet of this folder without its comments, to write inside a page."""
    return re.sub(r"/\*.*?\*/\s*", "", (HERE / name).read_text(encoding="utf-8"), flags=re.S).strip()


def block(name: str, content: str) -> str:
    return f"<!-- {name}:start (tools/reports/page.py) -->\n{content}\n<!-- {name}:end -->\n"


def strip(doc: str) -> str:
    """The page without the blocks of this script: exactly what the author or the renderer wrote."""
    return re.sub(r"<!-- (page-[a-z]+):start.*?<!-- \1:end -->\n", "", doc, flags=re.S)


def mask(doc: str) -> str:
    """The page with spaces in place of the scripts, the styles and the comments, which can hold a tag as text."""
    return re.sub(r"<(script|style)\b.*?</\1>|<!--.*?-->", lambda m: " " * len(m.group(0)), doc, flags=re.S | re.I)


def card_path(name: str, p: dict) -> str:
    return p.get("card") or f"{CARDS}/{name.removesuffix('.html')}.png"


def entry_of(name: str, data: dict) -> dict:
    return INDEX_ENTRY if name == INDEX else data["pages"][name]


def metadata(name: str, data: dict) -> list[tuple[str, str]]:
    """The name and the value of each metadata tag of a page, in order."""
    p, url = entry_of(name, data), data["site"]["url"]
    return [("description", p["summary"]), ("og:title", p["title"]), ("og:description", p["summary"]), ("og:type", "website" if name == INDEX else "article"),
            ("og:url", url if name == INDEX else url + name), ("og:image", url + card_path(name, p)), ("og:image:width", "1200"), ("og:image:height", "630"),
            ("twitter:card", "summary_large_image")]


def meta_tags(tags: list[tuple[str, str]]) -> str:
    return "\n".join(f'<meta {"property" if k.startswith("og:") else "name"}="{k}" content="{esc(v)}">' for k, v in tags)


def site_bar(button: str = "", link: str = f'<a class="pg-all" href="{INDEX}">All reports</a>') -> str:
    return (f'<div class="pg-top"><div class="pg-wrap"><a class="pg-home" href="{INDEX}">{LOGO}Mac Studio Local LLM</a>'
            f'{link}{button}</div></div>')


def sections(doc: str) -> list[tuple[dict[str, str], str]]:
    """The attributes and the heading of each top-level section, without the one that stack.py writes."""
    doc = re.sub(r"<!-- stack:start.*?<!-- stack:end -->\n", "", strip(doc), flags=re.S)
    masked, depth, out = mask(doc), 0, []
    for tag in re.finditer(r"<(/?)section\b([^>]*)>", masked, re.I):
        depth += -1 if tag.group(1) else 1
        if depth == 1 and not tag.group(1):
            heading = re.search(r"<h2[^>]*>(.*?)</h2>", masked[tag.end():], re.S)
            text = re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", "", heading.group(1)))) if heading else "with no heading"
            out.append((dict(re.findall(r'([\w-]+)="([^"]*)"', tag.group(2))), text))
    return out


def toc(doc: str, stacked: bool) -> list[tuple[str, str]]:
    """The id and the short name of each part of a full page."""
    parts = [(a.get("id", ""), html.unescape(a.get("data-toc", ""))) for a, _ in sections(doc)]
    return parts + ([("model-stack", "Full stack")] if stacked else [])


def external(doc: str) -> list[str]:
    """The addresses of other sites that a page needs for its look: style sheets, scripts, images and fonts."""
    doc = re.sub(r"<!--.*?-->", "", doc, flags=re.S)
    tags = re.findall(r"""<(?:link|script|img|source|iframe)\b[^>]*?\b(?:href|src)=["']((?:https?:)?//[^"']+)""", doc, re.I)
    styles = "".join(re.findall(r"<style\b[^>]*>(.*?)</style>", doc, re.S | re.I))
    return tags + re.findall(r"""(?:url\(\s*|@import\s+)["']?((?:https?:)?//[^"')\s]+)""", styles, re.I)


def title_problems(doc: str, name: str, p: dict) -> list[str]:
    """A bar page writes its own <h1>, which must say what the index says. other_title is the reason of an exception."""
    heading = re.search(r"<h1\b[^>]*>(.*?)</h1>", re.sub(r"<svg\b.*?</svg>", "", mask(strip(doc)), flags=re.S | re.I), re.S | re.I)
    if not heading:
        return []
    shown = re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", "", heading.group(1)))).strip()
    if shown == p["title"]:
        return [f"{name}: remove other_title, the page has the title of pages.yaml"] if p.get("other_title") else []
    return [] if p.get("other_title") else [f"{name}: the page has the title {shown!r}, and pages.yaml has {p['title']!r}"]


def frame_problems(doc: str, name: str, data: dict) -> list[str]:
    """What the author of a page must change: one title for a bar page, and the parts of the page standard for a full page."""
    if data["pages"][name]["frame"] != "full":
        return title_problems(doc, name, data["pages"][name])
    doc = re.sub(r"<!-- (stack|effort):start.*?<!-- \1:end -->\n", "", strip(doc), flags=re.S)
    masked, out, seen = mask(doc), [], set()
    # A <title> inside an SVG is the hint of a mark, not the title of the page.
    outside = re.sub(r"<svg\b.*?</svg>", "", masked, flags=re.S | re.I)
    out += [f"{name}: remove <{tag}>, the frame writes it" for tag in ("title", "h1", "header") if re.search(rf"<{tag}\b", outside, re.I)]
    if "</main>" not in masked:
        out.append(f"{name}: has no </main>")
    if data["pages"][name].get("toc") is not False:
        for attributes, heading in sections(doc):
            out += [f"{name}: section {heading!r} has no {k}" for k in ("id", "data-toc") if not attributes.get(k)]
            short = html.unescape(attributes.get("data-toc", ""))
            if len(short) > TOC_LIMIT:
                out.append(f"{name}: section {heading!r}: data-toc has {len(short)} characters, the limit is {TOC_LIMIT}")
            if attributes.get("id") in seen:
                out.append(f"{name}: two sections have the id {attributes['id']!r}")
            seen.add(attributes.get("id") or object())
    if not data["pages"][name].get("built_by"):
        out += [f"{name}: asks another site for {address}" for address in external(doc)]
    return out


def long_date(date: str) -> str:
    day = datetime.date.fromisoformat(date)
    return f"{day.day} {day:%B} {day.year}"


def when(p: dict) -> str:
    """The date of a page. A page that a build writes changes with its data, so its first date says nothing."""
    return "Updated with every change" if p.get("built_by") else long_date(p["date"])


def byline(p: dict, authors: list[str]) -> str:
    """The authors, the date and the category, below the title of a full page."""
    date, names = when(p), " and ".join(f"<b>{esc(a)}</b>" for a in authors)
    return f'<p class="pg-meta">By {names}, {date[0].lower() + date[1:]}, {CATEGORIES[p["category"]]}</p>'


def inks(category: str) -> str:
    """The colours of a category in a full page: the ink of the title, and the ground of the cover for the subject of a table."""
    title, ground = covers.TITLE[category], [theme[0] for theme in covers.INK[category]]
    return f":root{{--title-ink:light-dark({title[0]},{title[1]});--ground:light-dark({ground[0]},{ground[1]})}}"


def full_top(p: dict, parts: list[tuple[str, str]], authors: list[str]) -> str:
    """The site bar, the cover, the title on its plate and the contents. It opens .pg-body, which page-end closes."""
    contents = ""
    if len(parts) > 2 and p.get("toc") is not False:
        links = "".join(f'<a href="#{key}">{esc(short)}</a>' for key, short in parts)
        contents = (f'\n<nav class="pg-toc" aria-label="On this page"><div class="pg-tabs"></div><button class="pg-now" type="button" aria-expanded="false" '
                    f'aria-controls="pg-contents"><b>{esc(parts[0][1])}</b><small>1 of {len(parts)}</small><i></i></button>'
                    f'<div class="pg-list" id="pg-contents">{links}</div></nav>')
    return (site_bar(THEME_BUTTON)
            + f'\n<div class="pg-cover" aria-hidden="true">{covers.svg(p["category"], p["composition"], p["seed"], "inline")}</div>'
            + f'\n<div class="pg-wrap pg-head"><div class="pg-plate"><h1>{unbroken(p["title"])}</h1>'
            + f'{byline(p, authors)}</div></div>'
            + f'\n<div class="pg-wrap pg-body{" has-toc" if contents else ""}">{contents}')


def render(doc: str, name: str, data: dict, stacked: bool) -> str:
    """The page with its frame. stacked: stacks.yaml lists the page, so it has a "Full stack" section."""
    doc, p = strip(doc), data["pages"][name]
    masked, full = mask(doc), p["frame"] == "full"
    # The older pages keep the tags that they have, because a script of a closed campaign can write them again. The title and the
    # summary are there twice then: the ones of pages.yaml come first, and a link preview reads the first one.
    # The size of an image belongs to the image of this script only.
    has = set(re.findall(r'<meta\s+(?:name|property)="([^"]+)"', masked)) - {"description", "og:title", "og:description"}
    tags = [(k, v) for k, v in metadata(name, data) if k not in has and not (k.startswith("og:image:") and "og:image" in has)]
    style = css("page-bar.css") + ("\n" + css("page.css") + "\n" + inks(p["category"]) if full else p.get("bar_css", ""))
    head = "\n".join([*([f"<title>{esc(p['title'])}</title>"] if full else []), *([meta_tags(tags)] if tags else []),
                      f"<style>{style}</style>", *([THEME] if full else [])])
    at_head = re.search(r"<meta\s+charset[^>]*>", masked, re.I) or re.search(r"</title>", masked, re.I)
    at_body = re.search(r"<body\b[^>]*>", masked, re.I)
    first = CONTENT.search(masked)
    if not at_head or not (at_body or first):
        raise SystemExit(f"page: {name} has no title or no content")
    top = at_body.end() if at_body else first.start()
    start = doc[:at_head.end()] + block("page-head", head) + doc[at_head.end():top]
    if not full:
        return start + block("page-top", site_bar()) + doc[top:]
    end = masked.rfind("</main>") + len("</main>")
    if end < top:
        raise SystemExit(f"page: {name} has no </main>")
    return (start + block("page-top", full_top(p, toc(doc, stacked), data["site"]["authors"])) + doc[top:end]
            + block("page-end", f"</div>\n{js('page.js')}") + doc[end:])


def cover_path(name: str) -> str:
    return f"{COVERS}/{name.removesuffix('.html')}.svg"


def row(name: str, p: dict) -> str:
    """One page in the index. href is the last attribute: the tests of older campaigns look for href="x.html">."""
    label = "<em>historical</em>" if p.get("historical") else ""
    return (f'<a class="row" data-cat="{p["category"]}" href="{name}"><img src="{cover_path(name)}" alt="" loading="lazy" width="1200" height="630">'
            f'<span><b>{esc(p["title"])}</b> <i>{esc(p["summary"])}</i> <small>{when(p)}, {CATEGORIES[p["category"]]}{label}</small></span></a>')


def demo_row(d: dict) -> str:
    """One demo in the index, with its screenshot from bench/. The publish workflow changes ../bench/ to bench/."""
    return (f'<a class="row demo" data-cat="agents" href="{esc(d["href"])}"><img src="../{esc(d["shot"])}" alt="" loading="lazy" width="1280" height="800">'
            f'<span><b>{esc(d["title"])}</b> <i>{esc(d["summary"])}</i></span></a>')


def index_html(data: dict) -> str:
    """The landing page of the site: the pinned pages, the other pages from the newest to the oldest, and the demos."""
    pages = sorted(data["pages"].items())
    pages.sort(key=lambda item: item[1]["date"], reverse=True)
    parts = [("Kept up to date", [row(n, p) for n, p in pages if p.get("pinned")]),
             ("Reports, newest first", [row(n, p) for n, p in pages if not p.get("pinned")]),
             ("Demos that the agents built", [demo_row(d) for d in data["demos"]])]
    buttons = "".join(f'<button type="button" data-filter="{key}" aria-pressed="{"false" if key else "true"}">'
                      f'{covers.sign(key) if key else ""}{text[0].upper() + text[1:]}</button>'
                      for key, text in {"": "all", **CATEGORIES}.items())
    lists = "\n".join(f"<section>\n<h2>{title}</h2>\n" + "\n".join(rows) + "\n</section>" for title, rows in parts if rows)
    style = "\n".join(css(n) for n in ("page-bar.css", "page.css", "page-index.css"))
    return f"""<!doctype html>
<!-- Written by tools/reports/page.py from tools/reports/pages.yaml. Do not edit it by hand. -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mac Studio Local LLM: {esc(INDEX_ENTRY["title"])}</title>
{meta_tags(metadata(INDEX, data))}
<style>{style}</style>
{THEME}
</head>
<body>
{site_bar(THEME_BUTTON, "")}
<div class="hero" aria-hidden="true">{covers.band(230, 16)}{covers.band(130, 8)}</div>
<main class="pg-wrap index">
<div class="plate">
<h1>{esc(INDEX_ENTRY["title"])}</h1>
<p class="lead">{esc(INDEX_ENTRY["summary"])}</p>
</div>
<div class="filters"><input type="search" placeholder="Filter by text" aria-label="Filter by text">{buttons}</div>
<p id="none" role="status" hidden>No work matches the filter.</p>
{lists}
<footer>Code and data: <a href="https://github.com/snagnever/macstudio-local-llm">snagnever/macstudio-local-llm</a></footer>
</main>
{js("page.js")}
{js("page-index.js")}
</body>
</html>
"""


def card_html(name: str, data: dict) -> str:
    """The page that Chrome photographs for the social image."""
    p = entry_of(name, data)
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><title>{esc(p["title"])}</title><style>{css("page-card.css")}</style>'
            f'<body>{covers.svg(p["category"], p["composition"], p["seed"], "light")}<div class="plate"><div class="site">{LOGO}'
            f'Mac Studio Local LLM</div><h1>{unbroken(p["title"])}</h1></div></body></html>\n')


def card_key(name: str, data: dict) -> str:
    return hashlib.sha256(card_html(name, data).encode()).hexdigest()


def card_names(data: dict) -> list[str]:
    """The pages whose image comes from this script: all, but the ones with their own image."""
    return [INDEX, *(n for n, p in data["pages"].items() if not p.get("card"))]


def card_problems(data: dict, reports: Path) -> list[str]:
    """The social images that are missing, that have a wrong size or that show old data. This check needs no browser."""
    index = reports / CARDS / "cards.json"
    keys = json.loads(index.read_text(encoding="utf-8")) if index.exists() else {}
    out = []
    for name in card_names(data):
        path = reports / card_path(name, entry_of(name, data))
        head = path.read_bytes()[:24] if path.exists() else b""
        size = struct.unpack(">II", head[16:24]) if len(head) == 24 else (0, 0)
        problem = (f"has no {path.relative_to(reports)}" if not head else
                   f"{path.relative_to(reports)} is {size[0]} x {size[1]}" if size != (1200, 630) else
                   f"{path.relative_to(reports)} is old" if keys.get(name) != card_key(name, data) else "")
        if problem:
            out.append(f"{name}: {problem}; run: uv run tools/reports/page.py --cards")
    return out


def shoot(chrome: Path, text: str, out: Path, reports: Path) -> None:
    """One social image, with a browser profile of its own that goes away at the end."""
    out.unlink(missing_ok=True)  # an old image in this place would hide a failure of Chrome
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "assets").symlink_to((reports / "assets").resolve())
        page = Path(tmp) / "card.html"
        page.write_text(text, encoding="utf-8")
        subprocess.run([str(chrome), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                        "--window-size=1200,630", "--virtual-time-budget=3000", f"--user-data-dir={tmp}/profile", f"--screenshot={out.resolve()}",
                        page.as_uri()], check=True, capture_output=True, timeout=60)
    if not out.exists():
        raise SystemExit(f"page: Chrome wrote no image for {out}")


def draw_cards(data: dict, reports: Path) -> int:
    """Draw the images that card_problems names, and record what each image shows."""
    names = [e.split(": ", 1)[0] for e in card_problems(data, reports)]
    if names and not CHROME.exists():
        raise SystemExit(f"page: --cards needs Google Chrome in {CHROME}")
    (reports / CARDS).mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda n: shoot(CHROME, card_html(n, data), reports / card_path(n, entry_of(n, data)), reports), names))
    keys = {n: card_key(n, data) for n in card_names(data)}
    (reports / CARDS / "cards.json").write_text(json.dumps(keys, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    return len(names)


def outputs(data: dict, reports: Path) -> dict[Path, str]:
    """Every file that this script writes, with its text."""
    stacked = stack.load()["pages"]
    files = {name: name for name, p in data["pages"].items() if not p.get("built_by")} | TEMPLATES
    out = {reports / file: render((reports / file).read_text(encoding="utf-8"), name, data, name in stacked)
           for file, name in files.items() if (reports / file).exists()}
    out |= {reports / cover_path(name): covers.svg(p["category"], p["composition"], p["seed"], "file") for name, p in data["pages"].items()}
    return out | {reports / INDEX: index_html(data)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--cards", action="store_true")
    ap.add_argument("--reports", type=Path, default=ROOT / "reports")
    a = ap.parse_args(argv)
    data = load()
    errors = data_problems(data, a.reports)
    if errors:
        print("\n".join(f"error: {e}" for e in errors), file=sys.stderr)
        return 1
    errors = [e for name, p in data["pages"].items() if not p.get("built_by")
              for e in frame_problems((a.reports / name).read_text(encoding="utf-8"), name, data)]
    if errors:
        print("\n".join(f"error: {e}" for e in errors), file=sys.stderr)
        return 1
    if a.cards:
        print(f"{draw_cards(data, a.reports)} social images drawn")
    errors = card_problems(data, a.reports)
    files = outputs(data, a.reports)
    stale = {path: text for path, text in files.items() if not path.exists() or path.read_text(encoding="utf-8") != text}
    if a.check:
        errors = [f"{p.relative_to(a.reports)} is stale; run: uv run tools/reports/page.py" for p in stale] + errors
        stale = {}
    for path, text in stale.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    print(f"{len(files)} files, {len(stale)} updated")
    print("".join(f"error: {e}\n" for e in errors), end="", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
