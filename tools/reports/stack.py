# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Write the "Full stack" section and the thinking-effort line of every report.

usage: uv run tools/reports/stack.py            write both blocks in the pages that stacks.yaml lists
       uv run tools/reports/stack.py --check    exit 1 if a page is stale, or if a page of reports/ is not listed

Data: tools/reports/stacks.yaml. Each block sits between HTML comments, so the script can run again after a renderer
wrote the page. The section goes at the end of the document, before the footer. The effort line goes after the page
header. A value that no record states is written as "not recorded", never guessed.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = HERE / "stacks.yaml"
COLUMNS = ("weights", "quant", "lora", "draft", "engine", "effort")
TEXT = {
    "en": {"title": "Full stack of every model on this page", "model": "Model", "weights": "Weights and revision",
           "quant": "Quantization", "lora": "LoRA or adapter", "draft": "Draft or MTP", "engine": "Engine and version",
           "effort": "Thinking effort", "effort_line": "Thinking effort", "link": "Full stack", "sampling": "Sampling",
           "tools": "Agents and tools", "machine": "Machine", "note": "Note"},
    "pt": {"title": "Stack completa dos modelos desta página", "model": "Modelo", "weights": "Pesos e revisão",
           "quant": "Quantização", "lora": "LoRA ou adaptador", "draft": "Draft ou MTP", "engine": "Engine e versão",
           "effort": "Thinking effort", "effort_line": "Thinking effort", "link": "Stack completa",
           "sampling": "Sampling", "tools": "Agentes e ferramentas", "machine": "Máquina", "note": "Nota"},
}
CSS = """<style>
#model-stack{grid-column:1/-1;width:100%;max-width:1120px;margin:48px auto 0;padding:24px 0 0;border-top:1px solid color-mix(in srgb,currentColor 18%,transparent);text-align:left}
#model-stack.pad{padding-inline:max(4vw,16px)}
#model-stack h2{font-size:22px;line-height:1.25;margin:0 0 12px}
#model-stack table{border-collapse:collapse;width:100%;font-size:14px;line-height:1.45;table-layout:auto;display:table;min-width:0;white-space:normal}
#model-stack th,#model-stack td{text-align:left;vertical-align:top;padding:8px 8px;border:0;border-top:1px solid color-mix(in srgb,currentColor 14%,transparent);overflow-wrap:break-word;white-space:normal;background:none;position:static;font-family:inherit;font-size:14px;letter-spacing:0;text-transform:none;color:inherit}
#model-stack thead th{border-top:0;font-weight:600;font-size:13px}
.model-effort a{color:inherit;text-decoration:underline}
#model-stack tbody th{font-weight:650;min-width:8em}
#model-stack p{font-size:14px;line-height:1.5;margin:12px 0 0;max-width:75ch}
#model-stack code,.model-effort code{font:.92em ui-monospace,Menlo,monospace;background:none;padding:0;border:0;overflow-wrap:anywhere;white-space:normal}
.model-effort{font-size:15px;line-height:1.5;max-width:75ch;margin:12px 0 20px;padding:8px 12px;border-left:3px solid currentColor}
.model-effort.pad{margin-inline:max(4vw,16px)}
@media(max-width:860px){#model-stack table,#model-stack tbody,#model-stack tr,#model-stack th,#model-stack td{display:block}#model-stack thead{display:none}
#model-stack tr{padding:10px 0;border-top:1px solid color-mix(in srgb,currentColor 18%,transparent)}#model-stack tbody th,#model-stack td{border:0;padding:2px 0}
#model-stack td::before{content:attr(data-l) ": ";font-weight:600}}
</style>"""


def code(text: str) -> str:
    """Escape the text and turn `x` into <code>x</code>."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(str(text), quote=False))


def cells(row: dict, catalog: dict) -> dict:
    """The text of each column of a row. `weights` and `draft` can name an entry of the catalog."""
    known = catalog["weights"].get(row["weights"])
    out = {"weights": row["weights"], "quant": row.get("quant", "not recorded")}
    if known:
        rev = f" @ `{known['rev']}`" if known.get("rev") else ", revision not recorded"
        out = {"weights": f"`{known['repo']}`{rev}", "quant": row.get("quant", known["quant"])}
    lora = row.get("lora", "hosted" if row["engine"] == "hosted" else "none")
    out["lora"] = catalog["lora"].get(lora, lora)
    draft = row.get("draft", (known or {}).get("draft", "not recorded"))
    out["draft"] = catalog["draft"].get(draft, draft)
    out["engine"], out["effort"] = str(row["engine"]), str(row["effort"])
    return out


def section(page: dict, catalog: dict) -> str:
    text = TEXT[page.get("lang", "en")]
    head = "".join(f'<th scope="col">{text[c]}</th>' for c in ("model", *COLUMNS))
    body = []
    for row in page["rows"]:
        c = cells(row, catalog)
        body.append(f'<tr><th scope="row">{code(row["model"])}</th>'
                    + "".join(f'<td data-l="{text[k]}">{code(c[k])}</td>' for k in COLUMNS) + "</tr>")
    extra = [("sampling", page.get("sampling")), ("tools", page.get("tools")),
             ("machine", page.get("machine", catalog["machine"])), ("note", page.get("note"))]
    notes = "".join(f"\n<p><b>{text[k]}:</b> {code(v)}</p>" for k, v in extra if v)
    pad = " pad" if page.get("pad") else ""
    return (f'<section class="model-stack{pad}" id="model-stack">\n{CSS}\n<h2>{text["title"]}</h2>\n<table>\n<thead><tr>{head}</tr></thead>\n'
            "<tbody>\n" + "\n".join(body) + f"\n</tbody>\n</table>{notes}\n</section>")


def effort_line(page: dict) -> str:
    text = TEXT[page.get("lang", "en")]
    pad = " pad" if page.get("pad_effort") else ""
    return (f'<p class="model-effort{pad}"><b>{text["effort_line"]}:</b> {code(page["effort"])} '
            f'<a href="#model-stack">{text["link"]}</a></p>')


def block(name: str, content: str) -> str:
    return f"<!-- {name}:start (tools/reports/stack.py) -->\n{content}\n<!-- {name}:end -->\n"


def strip(doc: str) -> str:
    """The page without the two blocks: exactly what the renderer or the author wrote."""
    for name in ("stack", "effort"):
        doc = re.sub(rf"<!-- {name}:start.*?<!-- {name}:end -->\n", "", doc, flags=re.S)
    return doc


def render(doc: str, page: dict, catalog: dict) -> str:
    doc = strip(doc)
    # Look for the anchors in the markup only: a script can hold "</main>" or "<footer" as text.
    masked = re.sub(r"<(script|style)\b.*?</\1>|<!--.*?-->", lambda m: " " * len(m.group(0)), doc, flags=re.S)
    footer, main, body = masked.rfind("<footer"), masked.rfind("</main>"), masked.rfind("</body>")
    end = footer if footer != -1 and (main == -1 or footer < main) else main if main != -1 else footer if footer != -1 else body
    if end == -1:
        raise SystemExit("stack: the page has no <footer>, </main> or </body>")
    doc = doc[:end] + block("stack", section(page, catalog)) + doc[end:]
    # After the page header, or after the first paragraph below the title when the page has no <header>.
    at, mark = masked.find("</header>"), "</header>"
    if at == -1:
        at, mark = masked.find("</p>", max(masked.find("</h1>"), 0)), "</p>"
    if at == -1 or at > end:
        raise SystemExit("stack: no place for the effort line: the page has no </header> and no paragraph after <h1>")
    at += len(mark)
    return doc[:at] + block("effort", effort_line(page)) + doc[at:]


def problems(data: dict, reports: Path) -> list[str]:
    """Pages of reports/ that are neither listed nor excused, and entries with no page or missing fields."""
    pages, excused = data["pages"], data["without_stack"]
    names = {p.name for p in reports.glob("*.html")}
    out = [f"{n}: add it to pages in {DATA.name}, or to without_stack with a reason" for n in sorted(names - set(pages) - set(excused))]
    out += [f"{n}: listed in {DATA.name}, not in reports/" for n in sorted((set(pages) | set(excused)) - names)]
    out += [f"{n}: in pages and in without_stack" for n in sorted(set(pages) & set(excused))]
    out += [f"weights {k}: put quotes around rev" for k, w in data["catalog"]["weights"].items() if not isinstance(w.get("rev", ""), str)]
    for name, page in pages.items():
        if not page.get("effort") or not page.get("rows"):
            out.append(f"{name}: needs effort and rows")
        for row in page.get("rows") or []:
            out += [f"{name}: row {row.get('model')!r} has no {k}" for k in ("model", "weights", "engine", "effort") if not row.get(k)]
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--reports", type=Path, default=ROOT / "reports")
    a = ap.parse_args(argv)
    data = yaml.safe_load(DATA.read_text(encoding="utf-8"))
    errors = problems(data, a.reports)
    if errors:
        print("\n".join(f"error: {e}" for e in errors), file=sys.stderr)
        return 1
    stale = []
    for name, page in data["pages"].items():
        path = a.reports / name
        old = path.read_text(encoding="utf-8")
        new = render(old, page, data["catalog"])
        if new != old:
            stale.append(name)
            if not a.check:
                path.write_text(new, encoding="utf-8")
    if a.check and stale:
        print("\n".join(f"error: {n} is stale; run: uv run tools/reports/stack.py" for n in stale), file=sys.stderr)
        return 1
    print(f"{len(data['pages'])} pages, {len(stale)} {'stale' if a.check else 'updated'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
