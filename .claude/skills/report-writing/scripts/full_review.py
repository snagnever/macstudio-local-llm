# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml"]
# ///
"""The tools of the full review of a page of reports/. See full-review.md.

  uv run full_review.py text PAGE               the title and the text as a reader sees them, for the relevance opinion
  uv run full_review.py check PAGE              the rules of report-writing that a script can measure
  uv run full_review.py build REVIEW.yaml OUT   the folder of the review artifact: the review, the new text and the text of today

PAGE is an HTML page of reports/, or a draft with the same shape. No command changes a page.
"""
import argparse
import html
import re
import shutil
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

import yaml

ASSETS = Path(__file__).resolve().parents[1] / "assets"
EDITOR = Path.home() / ".claude/skills/editable-artifacts/assets"
SITE = "https://snagnever.github.io/macstudio-local-llm/"
VOID = set("area base br col embed hr img input link meta source track wbr".split())
HIDDEN = {"script", "style", "template", "nav", "button"}
HEADINGS = {f"h{i}" for i in range(1, 7)}
BLOCKS = HEADINGS | set("p li tr div section footer details summary figure figcaption table ul ol blockquote pre".split())
TEXT_PARTS = {"h2", "h3", "h4", "p", "ul", "ol", "blockquote"}  # the elements that a person can edit as Markdown
CONTAINERS = {"section", "div", "footer", "details", "figure"}
AREAS = {"structure": ("estrutura", "structure"), "voice": ("voz", "voice"), "relevance": ("relevância", "relevance"),
         "facts": ("dados", "facts")}
WEIGHTS = {"high": ("Muda o que o leitor entende ou decide", "Changes what the reader understands or decides"),
           "medium": ("Atrapalha a leitura", "Gets in the way of the reading"), "low": ("Acabamento", "Finish")}
POINT_FIELDS = {"id", "areas", "weight", "where", "quote", "problem", "change", "ask", "reply"}
REVIEW_FIELDS = {"page", "draft", "lang", "round", "name", "title", "summary", "verdict", "opinion", "my_view", "changes", "meaning", "points"}
# From the tables "Words for the reader" and "Charts" of SKILL.md. A test checks that the skill has each one.
INTERNAL = ["driver", "my model", "our model", "runtime", "slot", "arm", "gate", "verdict", "battery", "agent turn", "agent step",
            "wired memory", "cold first token", "n-gram table", "within noise", "likely real"]
FIRST_PERSON = re.compile(r"\b(I|me|my|mine|we|us|our|ours)\b")
LIMIT_WORDS, LIMIT_TITLE, LIMIT_SUMMARY, LIMIT_PARAGRAPH, LIMIT_COLUMNS = 800, 70, 200, 50, 4


class Problem(Exception):
    pass


# ---------- the page ----------

@dataclass
class Node:
    """An element, or a text when tag is empty. start, inner, close and end are places in the source."""
    tag: str = ""
    attrs: dict = field(default_factory=dict)
    start: int = 0
    inner: int = 0
    close: int = 0
    end: int = 0
    text: str = ""
    children: list = field(default_factory=list)

    def walk(self):
        yield self
        for child in self.children:
            yield from child.walk()

    def find(self, *tags, **attrs):
        return next((n for n in self.walk() if (not tags or n.tag in tags) and all(n.attrs.get(k) == v for k, v in attrs.items())), None)

    def all(self, *tags):
        return [n for n in self.walk() if n.tag in tags]

    def has_class(self, name):
        return name in (self.attrs.get("class") or "").split()

    def words(self):
        """The visible text in one line."""
        def parts(node):
            if node.tag in HIDDEN:
                return ""
            if not node.tag:
                return node.text
            inside = "".join(map(parts, node.children))
            return f" {inside} " if node.tag in BLOCKS | {"small", "td", "th", "br"} else inside
        return " ".join("".join(map(parts, self.children)).split())


class Reader(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.source, self.lines = source, [0]
        for line in source.splitlines(keepends=True):
            self.lines.append(self.lines[-1] + len(line))
        self.root = Node("root", end=len(source))
        self.open = [self.root]
        self.feed(source)
        self.close()

    def place(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag, attrs):
        start = self.place()
        node = Node(tag, dict(attrs), start, start + len(self.get_starttag_text()))
        node.close = node.end = node.inner
        # The end tags that HTML lets a writer leave out, for the elements that the pages use.
        if tag in {"li", "tr", "td", "th", "p"} and self.open[-1].tag == tag:
            self.shut(len(self.open) - 1, start, start)
        self.open[-1].children.append(node)
        if tag not in VOID and not self.get_starttag_text().endswith("/>"):
            self.open.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        for i in range(len(self.open) - 1, 0, -1):
            if self.open[i].tag == tag:
                close = self.place()
                self.shut(i, close, self.source.index(">", close) + 1)
                return

    def shut(self, i, close, end):
        for node in self.open[i:]:
            node.close, node.end = close, end
        del self.open[i:]

    def handle_data(self, data):
        self.open[-1].children.append(Node(text=data, start=self.place()))


def parse(source):
    return Reader(source).root


def main_of(root):
    main = root.find("main")
    if main is None:
        raise Problem("the page has no <main>")
    return main


def title_of(root):
    head = root.find("h1") or root.find("title")
    return head.words() if head else ""


def heading(section):
    head = section.find("h2")
    return head.words() if head else ""


def is_signature(node):
    """The last line of a footer: one paragraph with only the names, in bold."""
    inside = [c for c in node.children if c.tag or c.text.strip()]
    return node.tag == "p" and [c.tag for c in inside] == ["b"] and not inside[0].words().endswith(".")


def reader_text(source):
    """The text for the opinion. The reader of the opinion must not know the authors, so their names stay out."""
    root, out = parse(source), []

    def block(node):
        if node.tag in HIDDEN or node.tag == "h1":
            return
        if node.tag == "footer":
            node.children = [c for c in node.children if not is_signature(c)]
        if node.tag == "details" and "open" not in node.attrs:
            name = node.find("summary")
            out.append(f"[closed section: {name.words() if name else ''}]")
        elif node.tag in HEADINGS:
            out.append(f"\n{'#' * int(node.tag[1])} {node.words()}")
        elif node.tag == "tr":
            out.append(" | ".join(cell.words() for cell in node.children if cell.tag in ("td", "th")))
        elif node.tag == "li":
            out.append(f"- {node.words()}")
        elif node.tag and any(child.tag in BLOCKS for child in node.children):
            for child in node.children:
                block(child)
        elif node.words():
            out.append(node.words())
        elif not node.tag and node.text.strip():
            out.append(" ".join(node.text.split()))
    for child in main_of(root).children:
        block(child)
    return f"# {title_of(root)}\n\n" + "\n".join(line for line in out if line.strip()) + "\n"


# ---------- the measures ----------

@dataclass
class Measure:
    name: str
    value: object
    limit: str
    ok: bool | None  # None: a person has to read it
    detail: str = ""

    def __str__(self):
        mark = "see" if self.ok is None else "ok " if self.ok else "OUT"
        return f"{mark} {self.name}: {self.value} ({self.limit}){f' — {self.detail}' if self.detail else ''}"


def cut(text, size=70):
    return text if len(text) <= size else text[:size].rstrip() + "…"


def numbers(text):
    """The numbers of a text, with no version of a name, such as the 1.5 of "Swift 1.5"."""
    words, out = text.split(), []
    for i, word in enumerate(words):
        named = i > 1 and words[i - 1][:1].isupper() and not re.search(r"[.!?:]$", words[i - 2])
        if re.fullmatch(r"[(]?[\d.,]+%?[),.;:]*", word) and not named:
            out.append(word)
    return out


def measures(source):
    """The rules of SKILL.md that need no judgement. The words of a rule stay in SKILL.md."""
    root = parse(source)
    main, title = main_of(root), title_of(root)
    story = []  # the parts of the page before "All the numbers"
    for child in main.children:
        if child.tag == "section" and (child.attrs.get("id") in ("numbers", "model-stack") or heading(child) == "All the numbers"):
            break
        if child.tag not in HIDDEN | {"footer"}:
            story.append(child)
    sections = [n for n in story if n.tag == "section"]

    def texts(node):
        """Paragraphs, list items and headings. A table and the labels of a chart are not text."""
        if node.tag in HIDDEN | {"table", "svg", "details"}:
            return []
        if node.tag in {"p", "li"} | HEADINGS:
            return [node]
        return [t for child in node.children for t in texts(child)]
    prose = [t for part in story for t in texts(part)]
    lead = [t for part in story if part.tag != "section" for t in texts(part)]

    def paragraphs(node):
        """A list item with a second paragraph has two."""
        inner = [c for c in node.children if c.tag == "p"] if node.tag == "li" else []
        total = len(node.words().split()) - sum(len(p.words().split()) for p in inner)
        return [(total, node.words())] + [(len(p.words().split()), p.words()) for p in inner]
    long = [(n, text) for t in prose if t.tag not in HEADINGS for n, text in paragraphs(t) if n > LIMIT_PARAGRAPH]
    count = sum(len(t.words().split()) for t in prose)
    wide = [t for part in story for t in part.all("table")
            if max((sum(int(c.attrs.get("colspan") or 1) for c in r.children if c.tag in ("td", "th")) for r in t.all("tr")), default=0) > LIMIT_COLUMNS]
    visible = " \n ".join([title] + [part.words() for part in story])
    internal = [f"{w}: “{cut(visible[max(0, m.start() - 25):m.end() + 25].strip(), 80)}”"
                for w in INTERNAL for m in [re.search(rf"\b{re.escape(w)}s?\b", visible, re.I)] if m]
    names = [heading(s) for s in sections]
    last = sections[-1] if sections else None
    ends = bool(last) and heading(last) == "Conclusion"
    steps = ends and any("next step" in h.words().lower() for h in last.all("h3"))
    limits = next((s for s in sections if "can't tell" in heading(s).replace("’", "'")), None)
    items = [c for lst in limits.all("ul", "ol")[:1] for c in lst.children if c.tag == "li"] if limits else []
    figures = [w.strip("(),;:.") for t in lead for w in numbers(t.words())]
    mine = [s for t in prose if t.tag not in HEADINGS for s in re.split(r"(?<=[.!?])\s+", t.words()) if FIRST_PERSON.search(s)]
    return [
        Measure("title", len(title), f"at most {LIMIT_TITLE} characters, no first person", len(title) <= LIMIT_TITLE and not FIRST_PERSON.search(title), title),
        Measure("words", count, f"at most {LIMIT_WORDS}, and less in the table of SKILL.md for one or two results. With the captions", count <= LIMIT_WORDS),
        Measure("lead", len(lead), "at most 4 paragraphs", len(lead) <= 4),
        Measure("lead numbers", len(figures), "at most 5, without the versions", len(figures) <= 5, ", ".join(figures)),
        Measure("paragraphs", len(long), f"none over {LIMIT_PARAGRAPH} words", not long, "; ".join(f"{n} words: “{cut(t)}”" for n, t in long)),
        Measure("tables", len(wide), f"none over {LIMIT_COLUMNS} columns", not wide, "; ".join(cut(t.words()) for t in wide)),
        Measure("conclusion", "yes" if ends else "no", 'the last section before "All the numbers", with "Next steps"', ends and steps,
                "order: " + " / ".join(names)),
        Measure("limits", len(items), "1 to 4 items", 1 <= len(items) <= 4, cut(items[0].words()) if items else 'no section "What I can\'t tell you yet"'),
        Measure("internal words", len(internal), "none", not internal, "; ".join(internal)),
        Measure("first person", len(mine), "to read: each one is a decision, a doubt or a mistake", None, " / ".join(mine)),
    ]


# ---------- the artifact ----------

def replace_all(source, changes):
    """Put each text of changes, (start, end, text), in its place."""
    for start, end, text in sorted(changes, key=lambda c: (c[0], c[1]), reverse=True):
        source = source[:start] + text + source[end:]
    return source


def is_plain(node):
    """An edit writes the element again from Markdown, so its content cannot need a class or an id."""
    return node.tag in TEXT_PARTS and not any(n.attrs.get(a) for n in node.walk() for a in ("class", "id", "data-edit"))


def mark_parts(main):
    """The changes that make each text of the rewrite an editable part: a run of plain elements, or one paragraph with a class."""
    changes, count = [], {}

    def name(place, label):
        count[place] = count.get(place, 0) + 1
        n = count[place]
        return f'data-edit="{place}-{n}" data-label="{html.escape(label, quote=True)}{f" ({n})" if n > 1 else ""}"'

    def visit(node, place, label):
        run = []

        def close():
            if run:
                changes.append((run[0].start, run[0].start, f"<div {name(place, label)}>"))
                changes.append((run[-1].end, run[-1].end, "</div>"))
                run.clear()
        for child in node.children:
            if not child.tag and not child.text.strip():
                continue
            if is_plain(child):
                run.append(child)
                continue
            close()
            if "data-edit" in child.attrs or child.attrs.get("id") == "model-stack":
                continue
            if child.tag == "p":
                changes.append((child.start + 2, child.start + 2, " " + name(place, label)))
            elif child.tag in CONTAINERS:
                own = child.attrs.get("id") if child.tag == "section" else "footer" if child.tag == "footer" else None
                visit(child, own or place, child.attrs.get("data-toc") or (heading(child) if own and child.tag == "section" else "") or
                      ("Footer" if child.tag == "footer" else label))
        close()
    visit(main, "lead", "Lead")
    return changes


def link_changes(main, prefix=""):
    """Links of the page go to the public site. With a prefix, the ids are of the page of today."""
    changes = []
    for node in main.walk():
        tag = None
        for attr in ("href", "id", "aria-labelledby", "aria-controls"):
            value = node.attrs.get(attr)
            if not value:
                continue
            if attr == "href" and not value.startswith("#"):
                new = value if re.match(r"[a-z]+:|//", value) else SITE + value
            else:
                new = "#" + prefix + value[1:] if attr == "href" else prefix + value
            if new != value:
                tag = tag or {}
                tag[attr] = (value, new)
        if tag:
            changes.append((node, tag))
    return changes


def main_html(source, prefix="", edit=False):
    main = main_of(parse(source))
    text = source[main.start:main.end]
    if prefix:  # the scripts of the page belong to the new text
        text = replace_all(source, [(n.start, n.end, "") for n in main.all("script")])
        main = main_of(parse(text))
        text = text[main.start:main.end]
    root = parse(text)
    changes = []
    for node, attrs in link_changes(root, prefix):
        opening = text[node.start:node.inner]
        for attr, (old, new) in attrs.items():
            written = html.escape(new, quote=True)
            opening = re.sub(rf"""(\s{attr}\s*=\s*)("[^"]*"|'[^']*'|[^\s>]+)""", lambda m: f'{m[1]}"{written}"', opening, count=1)
        changes.append((node.start, node.inner, opening))
    text = replace_all(text, changes)
    return replace_all(text, mark_parts(main_of(parse(text)))) if edit else text


def check_review(data, today, draft):
    unknown = set(data) - REVIEW_FIELDS
    if unknown:
        raise Problem(f"review: unknown field {', '.join(sorted(unknown))}")
    missing = {"page", "draft", "name", "title", "summary", "verdict", "opinion", "points"} - {k for k, v in data.items() if v}
    if missing:
        raise Problem(f"review: missing {', '.join(sorted(missing))}")
    if not isinstance(data.get("meaning"), list):
        raise Problem("review: missing meaning, the changes of meaning from the page of today to the draft. [] says that nothing changed")
    for row in data["meaning"]:
        if set(row) - {"today", "now", "why"} or not row.get("why") or not (row.get("today") or row.get("now")):
            raise Problem(f"meaning: each row has why, and today, now or both: {row}")
    request = re.search(r"\{\{.*?(\}\}|$)", " ".join([data["title"], data["summary"], main_of(parse(draft)).words()]))
    if request:
        raise Problem(f"a request is still in the new text: {request[0]}")
    if len(data["summary"]) > LIMIT_SUMMARY:
        raise Problem(f"summary: {len(data['summary'])} characters, at most {LIMIT_SUMMARY}")
    root = parse(today)
    seen, text = set(), f"{title_of(root)} {main_of(root).words()}"
    places = {"title", "summary", "lead", "footer"} | {n.attrs["id"] for n in main_of(parse(draft)).walk() if n.attrs.get("id")}
    for point in data["points"]:
        where = f"point {point.get('id')}"
        for wrong, message in [
            (set(point) - POINT_FIELDS, "unknown field"), ({"id", "areas", "weight", "problem"} - set(point), "missing"),
            (set(point.get("areas") or []) - set(AREAS), "unknown area"), ({point.get("weight")} - set(WEIGHTS), "unknown weight"),
            ({point.get("where") or "lead"} - places, "no such place in the draft:"), ({point.get("id")} & seen, "repeated id"),
        ]:
            if wrong:
                raise Problem(f"{where}: {message} {', '.join(map(str, wrong))}")
        if not point.get("change") and not point.get("ask"):
            raise Problem(f"{where}: write change (what the new text does) or ask (what only the person can answer)")
        quote = " ".join(str(point.get("quote") or "").split())
        if quote and quote not in text:
            raise Problem(f"{where}: the quote is not on the page of today: {quote}")
        seen.add(point["id"])


def esc(text):
    return html.escape("" if text is None else str(text), quote=True)


def lines(text):
    return "".join(f"<p>{esc(p)}</p>" for p in re.split(r"\n\s*\n", str(text).strip()) if p.strip())


def review_html(data, today, draft, opinion, t):
    out = [f'<h1>{esc(data["name"])}</h1><p class="rv-verdict">{esc(data["verdict"])}</p>']
    if data.get("changes"):
        out.append(f'<section><h2>{t("O que mudou na rodada", "What changed in round")} {esc(data.get("round", 1))}</h2><ul>'
                   + "".join(f"<li>{esc(c)}</li>" for c in data["changes"]) + "</ul></section>")

    def point(p):
        areas = ", ".join(t(*AREAS[a]) for a in p["areas"])
        place = f'<a href="#at-{esc(p["where"])}">{t("ver no texto novo", "see it in the new text")}</a>' if p.get("where") else ""
        body = f'<p class="rv-area">{areas} {place}</p>'
        body += f'<blockquote lang="en">{esc(p["quote"])}</blockquote>' if p.get("quote") else ""
        body += f'<p>{esc(p["problem"])}</p>'
        body += f'<p><b>{t("No texto novo:", "In the new text:")}</b> {esc(p["change"])}</p>' if p.get("change") else ""
        body += f'<p class="rv-ask"><b>{t("Pergunta:", "Question:")}</b> {esc(p["ask"])}</p>' if p.get("ask") else ""
        reply = lines(p["reply"]) if p.get("reply") else f'<p>{t("Sem resposta", "No answer")}</p>'
        body += (f'<div class="rv-reply" data-edit="reply-{p["id"]}" data-label="{t("Resposta", "Answer")} {p["id"]}">{reply}</div>')
        return f'<article id="point-{p["id"]}"><b class="rv-n">{p["id"]}</b><div>{body}</div></article>'
    asks = [p for p in data["points"] if p.get("ask")]
    groups = [(t("O que só você pode responder", "What only you can answer"), asks)]
    groups += [(t(*WEIGHTS[w]), [p for p in data["points"] if p["weight"] == w and not p.get("ask") and not p.get("reply")]) for w in WEIGHTS]
    groups += [(t("O que você já respondeu", "What you already answered"), [p for p in data["points"] if p.get("reply") and not p.get("ask")])]
    for name, points in groups:
        if points:
            out.append(f"<section><h2>{esc(name)}</h2>{''.join(map(point, points))}</section>")
    out.append(f'<section><h2>{t("Parecer de relevância", "Relevance opinion")}</h2><p class="rv-area">'
               + t("De um leitor imparcial, que leu só a página de hoje. Está inteiro, como chegou.",
                   "From an impartial reader who read only the page of today. It is whole, as it came.")
               + f'</p><div class="rv-md">{esc(opinion)}</div>'
               + (f'<h3>{t("O que eu acho", "What I think")}</h3>{lines(data["my_view"])}' if data.get("my_view") else "") + "</section>")
    row = lambda r: (f'<td lang="en">{esc(r["today"])}</td>' if r.get("today") else f'<td>{t("(não estava)", "(not there)")}</td>') + (
        f'<td lang="en">{esc(r["now"])}</td>' if r.get("now") else f'<td>{t("(saiu)", "(cut)")}</td>') + f'<td>{esc(r["why"])}</td>'
    out.append(f'<section><h2>{t("O que mudou de sentido", "Changes of meaning")}</h2>'
               + (f'<table><thead><tr><th>{t("No texto de hoje", "In the text of today")}</th><th>{t("No texto novo", "In the new text")}</th>'
                  f'<th>{t("Por quê", "Why")}</th></tr></thead><tbody>{"".join(f"<tr>{row(r)}</tr>" for r in data["meaning"])}</tbody></table>'
                  if data["meaning"] else f'<p>{t("Nada mudou de sentido, fora dos pontos acima.", "Nothing changed in meaning, apart from the points above.")}</p>')
               + "</section>")
    before, after = measures(today), measures(draft_with_title(draft, data["title"]))
    names = {"title": ("Título, em caracteres", "Title, in characters"), "words": ("Palavras antes dos números", "Words before the numbers"),
             "lead": ("Parágrafos da abertura", "Paragraphs of the lead"), "lead numbers": ("Números da abertura", "Numbers of the lead"), "paragraphs": ("Parágrafos longos", "Long paragraphs"),
             "tables": ("Tabelas largas", "Wide tables"), "conclusion": ("Conclusão no fim", "Conclusion at the end"),
             "limits": ("Itens de limites", "Items of limits"), "internal words": ("Palavras internas", "Internal words")}
    value = {"yes": t("sim", "yes"), "no": t("não", "no")}
    cell = lambda m: f'<td class="{"" if m.ok else "rv-bad"}">{esc(value.get(m.value, m.value))}{"" if m.ok else t(" (fora)", " (out)")}</td>'
    rows = "".join(f"<tr><td>{esc(t(*names[a.name]))}</td>{cell(a)}{cell(b)}</tr>" for a, b in zip(before, after) if a.name in names)
    out.append(f'<section><h2>{t("Medidas", "Measures")}</h2><table><thead><tr><th></th><th>{t("Hoje", "Today")}</th>'
               f'<th>{t("Texto novo", "New text")}</th></tr></thead><tbody>{rows}</tbody></table></section>')
    return "".join(out)


def draft_with_title(draft, title):
    head = parse(draft).find("h1")
    return replace_all(draft, [(head.inner, head.close, esc(title))]) if head else draft


def confirm_page(draft, title):
    """The draft as confirm-statements needs it: with the new title, and with no list of contents, which has the old sections."""
    text = draft_with_title(draft, title)
    root = parse(text)
    changes = [(n.start, n.end, "") for n in root.all("nav") if n.has_class("pg-toc")]
    changes += [(n.start, n.inner, text[n.start:n.inner].replace(" has-toc", "")) for n in root.all("div") if n.has_class("has-toc")]
    return replace_all(text, changes)


def marks(data):
    """The numbers of the points beside the place of the new text that they are about."""
    out = {}
    for p in data["points"]:
        if p.get("where"):
            out.setdefault(p["where"], []).append(f'<a href="#point-{p["id"]}">{p["id"]}</a>')
    return {place: f'<span class="rv-marks" id="at-{esc(place)}">{"".join(links)}</span>' for place, links in out.items()}


def with_marks(text, places):
    main = main_of(parse(text))
    changes = []
    for place, mark in places.items():
        if place in ("title", "summary"):
            continue
        node = main if place == "lead" else main.find("footer") if place == "footer" else main.find(id=place)
        # Inside a details, the mark goes before it: a closed one would hide the mark.
        spot = node.start if node.tag not in ("main", "section", "footer", "div") else node.inner
        changes.append((spot, spot, mark))
    return replace_all(text, changes)


def build(review, out, editor=EDITOR):
    review, out, editor = Path(review), Path(out), Path(editor)
    data = yaml.safe_load(review.read_text())
    try:
        today, draft, opinion = ((review.parent / data[k]).read_text() for k in ("page", "draft", "opinion"))
    except (KeyError, OSError) as error:
        raise Problem(f"review: cannot read page, draft or opinion: {error}") from error
    check_review(data, today, draft)
    if not all((editor / f).exists() for f in ("editable.js", "editable.css")):
        raise Problem(f"no editor in {editor}: the skill editable-artifacts has editable.js and editable.css")
    lang = "en" if str(data.get("lang", "pt")).startswith("en") else "pt"
    t = lambda pt, en: pt if lang == "pt" else en
    head = parse(draft).find("head")
    styles = "\n".join(draft[n.start:n.end] for n in head.all("style"))
    places = marks(data)
    new = with_marks(main_html(draft, edit=True), places)
    name = esc(data["name"])
    about = t("Revisão de um relatório: a avaliação, o texto novo, que se edita na página, e o texto de hoje.",
              "Review of a report: the points, the new text, which is edited on the page, and the text of today.")
    page = f"""<!DOCTYPE html>
<html lang="{lang}" data-ed-lang="{lang}">
<head>
<meta charset="utf-8">
<title>{name}</title>
<meta name="claude:search" content="{about}">
<meta name="viewport" content="width=device-width,initial-scale=1">
{styles}
<link rel="stylesheet" href="editable.css">
<style>{(ASSETS / "review.css").read_text()}</style>
<script>document.documentElement.classList.add("js")</script>
</head>
<body>
<nav class="rv-bar" aria-label="{t("Partes da revisão", "Parts of the review")}"><a href="#review">{t("Avaliação", "Review")}</a><a href="#new">{t("Texto novo", "New text")}</a><a href="#today">{t("Texto de hoje", "Text of today")}</a></nav>
<div class="rv rv-pane" id="review">{review_html(data, today, draft, opinion, t)}</div>
<div class="rv-pane" id="new" lang="en"><div class="pg-wrap rv-head">{places.get("title", "")}<h1 data-edit="title" data-label="{t("Título", "Title")}">{esc(data["title"])}</h1>{places.get("summary", "")}<p data-edit="summary" data-label="{t("Resumo do índice", "Summary of the index")}">{esc(data["summary"])}</p></div>
<div class="pg-wrap pg-body">{new}</div></div>
<div class="rv-pane" id="today" lang="en"><div class="pg-wrap rv-head"><h1>{esc(title_of(parse(today)))}</h1></div>
<div class="pg-wrap pg-body">{main_html(today, prefix="today-")}</div></div>
<script src="https://cdn.jsdelivr.net/npm/marked@15.0.12/marked.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/dompurify@3.5.0/dist/purify.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/turndown@7.2.0/dist/turndown.js"></script>
<script src="https://cdn.jsdelivr.net/npm/turndown-plugin-gfm@1.0.2/dist/turndown-plugin-gfm.js"></script>
<script>{(ASSETS / "review.js").read_text()}</script>
<script src="editable.js"></script>
</body>
</html>
"""
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page)
    for file in ("editable.js", "editable.css"):
        shutil.copyfile(editor / file, out / file)
    source = (review.parent / data["page"]).resolve().parent
    (review.parent / "confirm-page.html").write_text(confirm_page(draft, data["title"]))
    for font in set(re.findall(r"url\((assets/fonts/[\w./-]+)\)", styles)):
        for folder in {out.resolve(), review.parent.resolve()} - {source}:
            (folder / font).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / font, folder / font)
    return page


def run():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("text", "check"):
        commands.add_parser(command).add_argument("page", type=Path)
    maker = commands.add_parser("build")
    maker.add_argument("review", type=Path)
    maker.add_argument("out", type=Path)
    maker.add_argument("--editor", type=Path, default=EDITOR, help="the assets folder of the skill editable-artifacts")
    args = parser.parse_args()
    if args.command == "text":
        print(reader_text(args.page.read_text()), end="")
    elif args.command == "check":
        for m in measures(args.page.read_text()):
            print(m)
    else:
        page = build(args.review, args.out, args.editor)
        print(f"{args.out / 'index.html'}: {len(re.findall('data-edit=', page))} parts. Publish the whole folder.")
        data = yaml.safe_load(args.review.read_text())
        new = draft_with_title((args.review.parent / data["draft"]).read_text(), data["title"])
        for m in measures(new):
            if m.ok is False:
                print(m)


if __name__ == "__main__":
    try:
        run()
    except Problem as problem:
        sys.exit(f"error: {problem}")
