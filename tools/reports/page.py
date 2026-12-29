# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Write the common frame of every public page: the site bar, the metadata, the cover, the title and the contents.

usage: uv run tools/reports/page.py            write the frame of the pages that pages.yaml lists
       uv run tools/reports/page.py --check    exit 1 if a page is stale, or if pages.yaml and reports/ do not match

Data: tools/reports/pages.yaml.
"""
from __future__ import annotations

import argparse
import datetime
import html
import re
import sys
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
LIMITS = {"title": 70, "summary": 200}
TOC_LIMIT = 26
REQUIRED = ("frame", "category", "title", "summary", "date")
OPTIONAL = ("composition", "seed", "headline", "pinned", "historical", "card", "built_by", "toc", "bar_css")
COMPOSITIONS = 5
LOGO = ('<svg viewBox="5 17 118 118" aria-hidden="true"><path fill="#236bd4" d="M31 38c-12 0-23 13-23 24v24c0 11 8 19 18 21v3c0 3 2 5 5 5h9c3 0 '
        '5-2 5-5v-2h38v2c0 3 2 5 5 5h9c3 0 5-2 5-5v-3c10-2 18-10 18-21V62c0-11-11-24-23-24v6c5 2 9 6 11 11 1 4-2 6-7 6H27c-5 0-8-2-7-6 2-5 '
        '6-9 11-11z"/><path d="m43 74 13 9-13 9m25 0h17" fill="none" stroke="#fff" stroke-width="12" stroke-linecap="round" '
        'stroke-linejoin="round"/></svg>')
THEME = '<script>document.documentElement.classList.add("js");try{const t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t}catch(e){}</script>'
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
    out = [f"{n}: add it to {DATA.name}" for n in sorted(names - set(pages))]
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
        if p.get("frame") == "full" and not p.get("headline"):
            out.append(f"{name}: a full page needs headline")
        if p.get("frame") == "bar" and p.get("headline"):
            out.append(f"{name}: headline is only for a full page")
    return out


def esc(text: str) -> str:
    return html.escape(text, quote=True)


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
    return p.get("card") or f"assets/cards/{name.removesuffix('.html')}.png"


def metadata(name: str, data: dict) -> list[tuple[str, str]]:
    """The name and the value of each metadata tag of a page, in order."""
    p, url = data["pages"][name], data["site"]["url"]
    return [("description", p["summary"]), ("og:title", p["title"]), ("og:description", p["summary"]), ("og:type", "article"),
            ("og:url", url + name), ("og:image", url + card_path(name, p)), ("og:image:width", "1200"), ("og:image:height", "630"),
            ("twitter:card", "summary_large_image")]


def meta_tags(tags: list[tuple[str, str]]) -> str:
    return "\n".join(f'<meta {"property" if k.startswith("og:") else "name"}="{k}" content="{esc(v)}">' for k, v in tags)


def site_bar(button: str = "") -> str:
    return (f'<div class="pg-top"><div class="pg-wrap"><a class="pg-home" href="{INDEX}">{LOGO}Mac Studio Local LLM</a>'
            f'<a class="pg-all" href="{INDEX}">All reports</a>{button}</div></div>')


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


def frame_problems(doc: str, name: str, data: dict) -> list[str]:
    """What the author of a full page must change: the frame writes the title, and each section needs a short name."""
    if data["pages"][name]["frame"] != "full":
        return []
    doc = re.sub(r"<!-- (stack|effort):start.*?<!-- \1:end -->\n", "", strip(doc), flags=re.S)
    masked, out, seen = mask(doc), [], set()
    out += [f"{name}: remove <{tag}>, the frame writes it" for tag in ("title", "h1", "header") if re.search(rf"<{tag}\b", masked, re.I)]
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


def full_top(p: dict, parts: list[tuple[str, str]]) -> str:
    """The site bar, the cover, the title on its plate and the contents. It opens .pg-body, which page-end closes."""
    contents = ""
    if len(parts) > 2 and p.get("toc") is not False:
        links = "".join(f'<a href="#{key}">{esc(short)}</a>' for key, short in parts)
        contents = (f'\n<div class="pg-toc" style="--cat:{covers.INK[p["category"]][0][1]}"><button class="pg-now" type="button" aria-expanded="false" '
                    f'aria-controls="pg-contents"><b>{esc(parts[0][1])}</b><small>1 of {len(parts)}</small><i></i></button>'
                    f'<nav id="pg-contents" aria-label="On this page">{links}</nav></div>')
    return (site_bar('<button class="pg-theme" type="button">Dark theme</button>')
            + f'\n<div class="pg-cover" aria-hidden="true">{covers.svg(p["category"], p["composition"], p["seed"], "inline")}</div>'
            + f'\n<div class="pg-wrap pg-head"><div class="pg-plate"><h1>{esc(p["headline"])}</h1>'
            + f'<p class="pg-meta">{long_date(p["date"])}, {CATEGORIES[p["category"]]}</p></div></div>'
            + f'\n<div class="pg-wrap pg-body{" has-toc" if contents else ""}">{contents}')


def render(doc: str, name: str, data: dict, stacked: bool) -> str:
    """The page with its frame. stacked: stacks.yaml lists the page, so it has a "Full stack" section."""
    doc, p = strip(doc), data["pages"][name]
    masked, full = mask(doc), p["frame"] == "full"
    # The older pages keep the tags that they have. The size of an image belongs to the image of this script only.
    has = set(re.findall(r'<meta\s+(?:name|property)="([^"]+)"', masked))
    tags = [(k, v) for k, v in metadata(name, data) if k not in has and not (k.startswith("og:image:") and "og:image" in has)]
    style = css("page-bar.css") + ("\n" + css("page.css") if full else p.get("bar_css", ""))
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
    script = re.sub(r"^\s*//.*\n", "", (HERE / "page.js").read_text(encoding="utf-8"), flags=re.M)
    return (start + block("page-top", full_top(p, toc(doc, stacked))) + doc[top:end]
            + block("page-end", f"</div>\n<script>\n{script.strip()}\n</script>") + doc[end:])


def outputs(data: dict, reports: Path) -> dict[Path, str]:
    """Every file that this script writes, with its text."""
    stacked = stack.load()["pages"]
    files = {name: name for name, p in data["pages"].items() if not p.get("built_by")} | TEMPLATES
    return {reports / file: render((reports / file).read_text(encoding="utf-8"), name, data, name in stacked)
            for file, name in files.items() if (reports / file).exists()}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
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
    files = outputs(data, a.reports)
    stale = {path: text for path, text in files.items() if not path.exists() or path.read_text(encoding="utf-8") != text}
    if a.check and stale:
        print("\n".join(f"error: {p.name} is stale; run: uv run tools/reports/page.py" for p in stale), file=sys.stderr)
        return 1
    for path, text in stale.items():
        path.write_text(text, encoding="utf-8")
    print(f"{len(files)} files, {len(stale)} updated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
