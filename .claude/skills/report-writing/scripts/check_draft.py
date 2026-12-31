# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml"]
# ///
"""Two checks of a draft of a page of reports/. See draft-checks.md.

  uv run check_draft.py numbers SOURCES.yaml        each number of the page against the record that it comes from
  uv run check_draft.py changes TODAY REVIEW.yaml   each part that the rewrite changed against the points of the review

No command changes a file. The exit code is 1 when a line is OUT.
"""
import argparse
import ast
import csv
import json
import operator
import re
import statistics
import sys
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from full_review import BLOCKS, HEADINGS, HIDDEN, cut, heading, main_of, parse, title_of  # noqa: E402

REPO = Path(__file__).resolve().parents[4]
SOURCES_FIELDS = {"page", "title", "summary", "numbers"}
ENTRY_FIELDS = {"say", "number", "who", "from", "calc", "nearest", "given"}
# What says which model, test and settings a record is about.
IDENTITY = ("model", "model_id", "pack", "arm", "engine", "runtime", "engine_version", "reasoning_effort", "effort", "benchmark",
            "suite", "harness", "context", "context_target", "task")
ONE_SIDE = ("model", "model_id", "pack", "arm", "engine", "runtime", "reasoning_effort", "effort")  # rows with two of them are two sides
TAKE = {"count": len, "sum": sum, "mean": statistics.fmean, "median": statistics.median, "min": min, "max": max}
MATH = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
SECONDS = {"h": 3600, "min": 60, "s": 1}
DURATION = r"\d+ h \d+ min(?: \d+ s)?|\d+ min \d+ s"
NUMBER = re.compile(rf"(?<![\w.,-])(?:{DURATION}|\d[\d,]*(?:\.\d+)?)(?!\w|\.\d|,\d|-\w)")
MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
SMALL = set("The In On At After With To From For About Over It And But Of By Only All Under Almost Nearly".split())


class Problem(Exception):
    pass


class Wrong(Exception):
    """An entry that the check cannot confirm."""


@dataclass
class Result:
    name: str
    ok: bool | None  # None: a person has to read it
    detail: str = ""
    value: object = None

    def __str__(self):
        mark = "see" if self.ok is None else "ok " if self.ok else "OUT"
        return f"{mark} {self.name}{f': {self.value}' if self.value is not None else ''}{f' — {self.detail}' if self.detail else ''}"


# ---------- the numbers of the page ----------

def tokens(text):
    """The numbers of a text as (start, end, number), with no version, date or name of a model."""
    out = []
    for m in NUMBER.finditer(text):
        shown = m[0].rstrip(",")
        before = re.search(r"([A-Z][\w-]*) $", text[:m.start()])
        named = before and before[1] not in SMALL and (
            re.fullmatch(r"\d+\.\d+", shown) or len(shown) == 1 and re.match(r" [A-Z]", text[m.end():]))
        date = re.fullmatch(r"20[23]\d", shown) or re.match(rf" {MONTH}\b", text[m.end():]) or re.search(rf"\b{MONTH} $", text[:m.start()])
        if not named and not date:
            out.append((m.start(), m.start() + len(shown), shown))
    return out


def regions(source, title=None, summary=None):
    """The parts of the page as (name, text, limit). limit is False for a part where a number needs a source, None for one to read."""
    root = parse(source)
    out = [("title", title or title_of(root), False)]
    if summary:
        out.append(("summary", summary, False))
    lead, sections, after = [], [], False
    for child in main_of(root).children:
        if child.tag in HIDDEN:
            continue
        if child.tag == "section" or child.tag == "footer":
            name = heading(child) or child.attrs.get("id") or child.tag
            after = after or child.tag == "footer" or child.attrs.get("id") in ("numbers", "model-stack") or name == "All the numbers"
            sections.append((name, child.words(), True if after else False if name == "Conclusion" or name.startswith("What I ran into") else None))
        elif child.words():
            lead.append(child.words())
    return out + [("lead", " ".join(lead), False)] + sections


def amount(shown):
    """The value of a number as the page writes it, and how far the record can be from it."""
    if re.fullmatch(DURATION, shown):
        parts = re.findall(r"(\d+) (h|min|s)", shown)
        return sum(int(n) * SECONDS[unit] for n, unit in parts), SECONDS[parts[-1][1]] / 2
    if not re.fullmatch(r"\d[\d,]*(\.\d+)?", shown):
        raise Wrong(f"cannot read the number {shown!r}: write it as on the page, with no unit")
    return float(shown.replace(",", "")), 0.5 * 10 ** -len(shown.partition(".")[2])


# ---------- the record ----------

def readings(text):
    """The values that a number of a summary can have: 1,656 is English or Portuguese."""
    out = []
    if re.fullmatch(r"\d+(\.\d+)?|[1-9]\d{0,2}(,\d{3})+(\.\d+)?", text):
        out.append(float(text.replace(",", "")))
    if re.fullmatch(r"\d+,\d+|[1-9]\d{0,2}(\.\d{3})+(,\d+)?", text):
        out.append(float(text.replace(".", "").replace(",", ".")))
    return out


def cell(lines, i, source):
    """One cell of a row. The column has to be named: two measures of one row are often close, such as disk and memory."""
    split = lambda row: [c.strip() for c in re.split(r"(?<!\\)\|", row.strip().strip("|"))]
    row, top = split(lines[i]), i
    while top and lines[top - 1].lstrip().startswith("|"):
        top -= 1
    head = split(lines[top])
    column = source.get("column")
    if column not in head:
        raise Wrong(f"{f'no column {column!r}' if column else 'write the column of the measure'}: {' | '.join(h for h in head if h)}")
    if head.count(column) > 1 or len(row) != len(head):
        raise Wrong(f"the row and the header do not match, or two columns have the name {column!r}: use the record behind this table")
    return row[head.index(column)]


def in_line(text, source, single):
    found = [(i, line) for i, line in enumerate(text.splitlines()) if source["line"] in line]
    if len(found) != 1:
        raise Wrong(f"{'no line' if not found else f'{len(found)} lines'} of {source['file']} with {source['line']!r}")
    i, line = found[0]
    about = line = line.strip()
    if line.startswith("|"):
        line = cell(text.splitlines(), i, source)
        about += f" · column {source['column']}: {line}"
    numbers = re.findall(r"\d[\d.,]*\d|\d", line)
    if "value" in source:
        if str(source["value"]) not in numbers or not readings(str(source["value"])):
            raise Wrong(f"{source['value']} is not in: {line}")
        numbers = [str(source["value"])]
    elif not single and len(numbers) != 1:
        raise Wrong(f"write in value which number goes in the calculation: {line}")
    return [v for n in numbers for v in readings(n)], about


def step(data, key):
    try:
        return data[int(key)] if isinstance(data, list) else data[key]
    except (KeyError, IndexError, ValueError, TypeError):
        raise Wrong(f"no {key!r} in the record") from None


def in_json(data, source):
    about = {}
    for key in str(source["at"]).split("."):
        if isinstance(data, dict):
            about.update({k: data[k] for k in IDENTITY if isinstance(data.get(k), (str, int, float))})
        data = step(data, key)
    return data, about


def in_rows(rows, source, parent=None):
    rows = [{**(parent or {}), **r} for r in rows]
    for key, value in (source.get("where") or {}).items():
        rows = [r for r in rows if r.get(key) == value]
    if not rows:
        raise Wrong(f"no row of {source['file']} with {source.get('where')}")
    kinds = {k: sorted({str(r[k]) for r in rows if r.get(k) not in (None, "")}) for k in IDENTITY}
    about = " ".join(f"{k}={', '.join(v)}" for k, v in kinds.items() if v) + f" · {len(rows)} rows"
    mixed = [f"{k}: {', '.join(kinds[k])}" for k in ONE_SIDE if len(kinds[k]) > 1]
    if mixed:
        raise Wrong(f"the rows are of more than one side, so write a where. {'; '.join(mixed)}")
    take = source.get("take", "value")
    values = rows if take == "count" else [step(r, source.get("field")) for r in rows]
    if take == "value" and len(rows) != 1:
        raise Wrong(f"{len(rows)} rows: write take ({', '.join(TAKE)}) or a where with one row")
    if take not in TAKE and take != "value":
        raise Wrong(f"take is one of {', '.join(TAKE)}")
    if take != "count" and not all(isinstance(v, (int, float)) for v in values):
        raise Wrong(f"{source.get('field')} is not a number in every row")
    return values[0] if take == "value" else TAKE[take](values), f"{take} of {source.get('field', 'rows')} · {about}"


def number_or_none(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return text


def look_up(source, repo, single):
    """The values that the record can mean, and what the record is about."""
    texts = []
    for file in as_list(source["file"]):
        path = Path(repo) / file
        if not path.is_file():
            raise Wrong(f"no file {file}")
        texts.append(path.read_text())
    kind, text = path.suffix, texts[0]
    if len(texts) > 1 and kind != ".jsonl":
        raise Wrong("only .jsonl records can have more than one file")
    if "line" in source:
        values, about = in_line(text, source, single)
    elif kind in (".json", ".jsonl", ".csv"):
        rows, parent = None, {}
        if kind == ".jsonl":
            rows = [json.loads(row) for text in texts for row in text.splitlines() if row.strip()]
        elif kind == ".csv":
            rows = [{k: number_or_none(v) for k, v in r.items()} for r in csv.DictReader(text.splitlines())]
        else:
            rows, parent = in_json(json.loads(text), source) if "at" in source else (json.loads(text), {})
        if isinstance(rows, list):
            value, about = in_rows(rows, source, parent)
        elif "at" in source:
            value, about = rows, " ".join(f"{k}={v}" for k, v in parent.items())
        else:
            raise Wrong("write at, the path of the field in the record")
        values = [value]
    else:
        raise Wrong("write line, the words that only the line of the record has")
    if not all(isinstance(v, (int, float)) for v in values):
        raise Wrong(f"the field is not a number: {cut(str(values[0]))}")
    return values, f"{', '.join(as_list(source['file']))} · {about}"


def calculate(formula, names):
    def value(node):
        if isinstance(node, ast.BinOp) and type(node.op) in MATH:
            return MATH[type(node.op)](value(node.left), value(node.right))
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.Name) and node.id in names:
            return names[node.id]
        raise Wrong(f"calc has only the names of from, numbers and + - * /: {formula}")
    try:
        return value(ast.parse(str(formula), mode="eval").body)
    except (SyntaxError, ZeroDivisionError) as error:
        raise Wrong(f"calc: {error}") from error


# ---------- the check of the numbers ----------

def as_list(value):
    return value if isinstance(value, list) else [value]


def check_entry(entry, repo):
    """What the record says. It raises Wrong when the record does not have the number of the page."""
    shown, margin = amount(str(entry["number"]))
    margin = entry["nearest"] / 2 if entry.get("nearest") else margin
    source = entry["from"]
    single = "file" in source
    sources = {"a": source} if single else source
    plain = single and "calc" not in entry
    if not plain and "calc" not in entry:
        raise Wrong("more than one record needs a calc")
    found = {name: look_up(s, repo, plain) for name, s in sources.items()}
    about = " + ".join(f"{'' if plain else f'{name}={values[0]:g} '}{text}" for name, (values, text) in found.items())
    values = found["a"][0] if plain else [calculate(entry["calc"], {name: v[0] for name, (v, _) in found.items()})]
    if not any(abs(v - shown) <= margin + 1e-9 for v in values):
        raise Wrong(f"the record gives {', '.join(f'{v:g}' for v in values)}. {about}")
    if len(values) > 1:
        about = f"one of {len(values)} numbers there: {', '.join(f'{v:g}' for v in values)} · {about}"
    return about + ("" if plain else f" · {entry['calc']} = {values[0]:g}")


def check_numbers(sources, repo=REPO):
    data = yaml.safe_load(Path(sources).read_text())
    if set(data) - SOURCES_FIELDS or not data.get("page") or not isinstance(data.get("numbers"), list):
        raise Problem(f"{sources}: the fields are page, numbers and, if they are not on the page yet, title and summary")
    for i, entry in enumerate(data["numbers"], 1):
        wrong = set(entry) - ENTRY_FIELDS
        lacks = {"say", "number"} - set(entry) | (set() if entry.get("given") else {"who", "from"} - set(entry))
        if wrong or lacks:
            raise Problem(f"entry {i}: {f'unknown field {sorted(wrong)}' if wrong else f'missing {sorted(lacks)}'}")
    parts = regions((Path(sources).parent / data["page"]).read_text(), data.get("title"), data.get("summary"))
    covered, results = set(), []
    for entry in data["numbers"]:
        shown, about = str(entry["number"]), f"[{entry.get('who') or 'given'}]"
        try:
            for say in as_list(entry["say"]):
                say = " ".join(str(say).split())
                inside = re.search(rf"(?<![\w.,]){re.escape(shown)}(?!\w|[.,]\d)", say)
                if not inside:
                    raise Wrong(f"{shown} is not in the words {say!r}")
                places = [(name, m.start() + inside.start()) for name, text, _ in parts for m in re.finditer(re.escape(say), text)]
                if not places:
                    raise Wrong(f"these words are not on the page: {say!r}")
                covered.update(places)
            detail = entry["given"] if entry.get("given") else check_entry(entry, repo)
            results.append(Result(shown, True, f"“{cut(str(as_list(entry['say'])[0]))}” {about} {detail}"))
        except Wrong as wrong:
            results.append(Result(shown, False, f"“{cut(str(as_list(entry['say'])[0]))}” {about} {wrong}"))
    for name, text, limit in parts:
        if limit is not True:
            results += [Result(f"{shown} ({name})", limit, f"no source: “…{text[max(0, start - 40):end + 30].strip()}…”")
                        for start, end, shown in tokens(text) if (name, start) not in covered]
    return results


# ---------- the check of the changes ----------

def parts_of(source):
    """The parts of the page as {id: (name, blocks, ids inside)}. The full stack is left out, because stack.py writes it."""
    out = {"lead": ("lead", [], {"lead"})}

    def blocks(node):
        if node.tag in HIDDEN:
            return []
        if node.tag not in HEADINGS | {"p", "li", "tr", "summary"} and any(c.tag in BLOCKS for c in node.children):
            return [b for c in node.children for b in blocks(c)]
        words = node.words() if node.tag else " ".join(node.text.split())
        return [words] if words else []
    for child in main_of(parse(source)).children:
        if child.attrs.get("id") == "model-stack":
            continue
        own = child.tag in ("section", "footer")
        key = (child.attrs.get("id") or heading(child) or child.tag) if own else "lead"
        name, texts, ids = out.setdefault(key, (heading(child) or key, [], {key}))
        texts += blocks(child)
        ids |= {n.attrs["id"] for n in child.walk() if n.attrs.get("id")}
    return out


def check_changes(today, draft, points, title=None):
    old, new = parts_of(today), parts_of(draft)
    results = []

    def add(name, changed, about):
        ids = ", ".join(f"point {p['id']}" for p in about)
        texts = " / ".join(f"“{cut(c)}”" for c in changed[:3]) + (f" and {len(changed) - 3} more" if len(changed) > 3 else "")
        results.append(Result(name, bool(about), f"{ids or 'changed with no point'}: {texts}"))
    if title and title != title_of(parse(today)):
        add("title", [title], [p for p in points if p.get("where") == "title"])
    for key in [*old, *(k for k in new if k not in old)]:
        name, before, ids = old.get(key) or (new[key][0], [], set())
        after, places = (new[key][1], new[key][2]) if key in new else ([], set())
        changed = [b for b in after if b not in before] + [b for b in before if b not in after]
        if changed:
            quoted = " ".join(before)
            add(name, changed, [p for p in points if (p.get("where") or "lead") in places
                                or key not in new and p.get("quote") and " ".join(str(p["quote"]).split()) in quoted])
    a, b = ([w for _, texts, _ in parts.values() for t in texts for w in t.split()] for parts in (old, new))
    kept = sum(m.size for m in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks())
    return results + [Result("words of today that stay", None, value=f"{100 * kept / len(a):.0f}%" if a else "100%")]


def run():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    numbers = commands.add_parser("numbers")
    numbers.add_argument("sources", type=Path)
    numbers.add_argument("--repo", type=Path, default=REPO, help="the folder that the files of the records start from")
    changes = commands.add_parser("changes")
    changes.add_argument("today", type=Path)
    changes.add_argument("review", type=Path)
    args = parser.parse_args()
    if args.command == "numbers":
        results = check_numbers(args.sources, args.repo)
    else:
        data = yaml.safe_load(args.review.read_text())
        draft = (args.review.parent / data["draft"]).read_text()
        results = check_changes(args.today.read_text(), draft, data.get("points") or [], data.get("title"))
    to_read = {}
    for result in results:
        if args.command == "numbers" and result.ok is None:
            shown, _, place = result.name.partition(" (")
            to_read.setdefault(place[:-1], []).append(shown)
        else:
            print(result)
    for place, shown in to_read.items():
        print(f"see {place}: {len(shown)} numbers with no source — {', '.join(shown)}")
    out = sum(r.ok is False for r in results)
    print(f"{out} OUT, {sum(r.ok is None for r in results)} to read, {sum(r.ok is True for r in results)} ok")
    return 1 if out else 0


if __name__ == "__main__":
    try:
        sys.exit(run())
    except Problem as problem:
        sys.exit(f"error: {problem}")
