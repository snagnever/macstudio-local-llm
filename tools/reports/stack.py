# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Write the "Full stack" section and the thinking-effort line of every report.

usage: uv run tools/reports/stack.py            write both blocks in the pages that stacks.yaml lists
       uv run tools/reports/stack.py --check    exit 1 if a page is stale, or if a page of reports/ is not listed

Data: tools/reports/stacks.yaml. Each block sits between HTML comments, so the script can run again after a renderer
wrote the page. The section goes at the end of the document, before the footer. The effort line goes after the page
header, except on a page with `effort_line: false`, whose charts and tables name the effort. A value that no record states is written as "not recorded", never guessed.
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
HOSTED = {"hosted", "hospedado"}
NONE = {"none", "nenhum"}
TEXT = {
    "en": {"title": "Full stack of every model on this page", "packs": "Weights and quantization, with the LoRA and draft if any",
           "tests": "Engine and thinking effort of each test", "effort_line": "Thinking effort", "link": "Full stack",
           "effort": "effort", "no_draft": "no draft", "drafts": "DFlash2 drafts", "sampling": "Sampling",
           "tools": "Agents and tools", "machine": "Machine", "note": "Note", "params": "{total} parameters, {active} active",
           "dense": "{total} parameters, all active", "plus": "plus {extra}", "experts": "{n} experts, {active} active per token",
           "layers": "{n} layers", "context": "{n} native context", "hosted": "Hosted models",
           "hosted_note": "parameters not recorded", "several": "Several of the models above", "draft": "draft", "quant": "quantization",
           "disk": "{gb} GB on disk", "ngram": "{gb} GB of it n-gram table", "memory": "in memory", "no_disk": "size on disk not recorded",
           "no_memory": "memory not recorded", "size": "Size", "size_note": "disk is the weight files, without a separate draft model or "
           "vision projector. Memory is the growth of wired memory from before the server start to the end of the load, before the "
           "first prompt. It includes the draft and the engine buffers, not the conversation or an n-gram table read from the SSD"},
    "pt": {"title": "Stack completa dos modelos desta página", "packs": "Pesos e quantização, com a LoRA e o draft se houver",
           "tests": "Engine e thinking effort de cada teste", "effort_line": "Thinking effort", "link": "Stack completa",
           "effort": "effort", "no_draft": "sem draft", "drafts": "Drafts DFlash2", "sampling": "Sampling",
           "tools": "Agentes e ferramentas", "machine": "Máquina", "note": "Nota", "params": "{total} de parâmetros, {active} ativos",
           "dense": "{total} de parâmetros, todos ativos", "plus": "mais {extra}", "experts": "{n} experts, {active} ativos por token",
           "layers": "{n} camadas", "context": "contexto nativo de {n}", "hosted": "Modelos hospedados",
           "hosted_note": "parâmetros sem registro", "several": "Vários dos modelos acima", "draft": "draft", "quant": "quantização",
           "disk": "{gb} GB em disco", "ngram": "{gb} GB são a tabela n-gram", "memory": "na memória", "no_disk": "tamanho em disco sem registro",
           "no_memory": "memória sem registro", "size": "Tamanho", "size_note": "o disco é a soma dos arquivos de pesos, sem um draft "
           "separado e sem o projetor de visão. A memória é o aumento da memória wired desde antes do início do servidor até o fim da "
           "carga, antes do primeiro prompt. Ela inclui o draft e os buffers do engine, e não inclui a conversa nem uma tabela n-gram "
           "lida do SSD"},
}
CSS = """<style>
#model-stack{grid-column:1/-1;width:100%;max-width:1120px;margin:36px auto 0;padding:16px 0 0;border-top:1px solid color-mix(in srgb,currentColor 18%,transparent);text-align:left}
#model-stack.pad{padding-inline:max(4vw,16px)}
#model-stack h2{font-size:18px;line-height:1.25;margin:0 0 6px}
#model-stack table{border-collapse:collapse;width:100%;table-layout:auto;display:table;min-width:0;white-space:normal}
#model-stack th,#model-stack td{text-align:left;vertical-align:top;padding:5px 12px 5px 0;border:0;border-top:1px solid color-mix(in srgb,currentColor 14%,transparent);overflow-wrap:break-word;white-space:normal;background:none;position:static;font-family:inherit;font-size:12.5px;line-height:1.4;font-weight:400;letter-spacing:0;text-transform:none;color:inherit}
#model-stack thead th{border-top:0;font-weight:600}
#model-stack .arch th{padding-top:9px;border-top-color:color-mix(in srgb,currentColor 40%,transparent)}
#model-stack .arch b{font-size:13.5px}
#model-stack span{display:block}
#model-stack p{font-size:12.5px;line-height:1.5;margin:8px 0 0;max-width:none}
#model-stack a,.model-effort a{color:inherit;text-decoration:underline}
#model-stack code,.model-effort code{font:.92em ui-monospace,Menlo,monospace;background:none;padding:0;border:0;overflow-wrap:anywhere;white-space:normal}
.model-effort{font-size:15px;line-height:1.5;max-width:75ch;margin:12px 0 20px;padding:8px 12px;border-left:3px solid currentColor}
.model-effort.pad{margin-inline:max(4vw,16px)}
@media(min-width:861px){#model-stack .pack td:first-child{width:50%}}
@media(max-width:860px){#model-stack table,#model-stack tbody,#model-stack tr,#model-stack tbody th,#model-stack td{display:block}#model-stack thead{display:none}
#model-stack .pack{padding:6px 0;border-top:1px solid color-mix(in srgb,currentColor 14%,transparent)}#model-stack td{border:0;padding:1px 0}}
</style>"""


def code(text: str) -> str:
    """Escape the text and turn `x` into <code>x</code>."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(str(text), quote=False))


def cells(row: dict, catalog: dict) -> dict:
    """The text of each value of a row. `weights`, `lora` and `draft` can name an entry of the catalog."""
    known = catalog["weights"].get(row["weights"])
    out = {"weights": row["weights"], "quant": row.get("quant", "not recorded")}
    if known:
        rev = f" @ `{known['rev']}`" if known.get("rev") else ", revision not recorded"
        out = {"weights": f"{known['tune']}: `{known['repo']}`{rev}", "quant": row.get("quant", known["quant"])}
    lora = row.get("lora", "hosted" if row["engine"] in HOSTED else "none")
    out["lora"] = catalog["lora"].get(lora, lora)
    draft = row.get("draft", (known or {}).get("draft", "not recorded"))
    out["draft"] = catalog["draft"].get(draft, draft)
    out["engine"], out["effort"] = str(row["engine"]), str(row["effort"])
    return out


def size(row: dict, page: dict, catalog: dict) -> str:
    """Size of a pack on disk and in memory. Memory names its engine version, because it changes with the version."""
    lang = page.get("lang", "en")
    text = TEXT[lang]
    pack = {**catalog["weights"].get(row["weights"], {}), **{k: row[k] for k in ("disk", "ngram", "memory") if k in row}}

    def gb(value: float) -> str:
        return f"{value:.1f}".replace(".", "," if lang == "pt" else ".")

    disk, memory = pack.get("disk"), pack.get("memory")
    out = text["no_disk"]
    if isinstance(disk, (int, float)):
        out = text["disk"].format(gb=gb(disk)) + (f" ({text['ngram'].format(gb=gb(pack['ngram']))})" if pack.get("ngram") else "")
    if not isinstance(memory, dict):
        return f"{out} · {text['no_memory']}"
    ran = " ; ".join(str(r["engine"]) for r in page["rows"] if r["weights"] == row["weights"])

    def used(engine: str) -> bool:
        name, version = engine.rsplit(" ", 1)
        return name in ran and re.search(rf"(?<![\w.]){re.escape(version)}(?![\w.]*\w)", ran) is not None

    shown = {e: v for e, v in memory.items() if used(e)} or memory
    return f"{out} · {text['memory']} " + ", ".join(f"{gb(v)} GB ({e})" for e, v in shown.items())


def archs(row: dict, catalog: dict) -> list[str]:
    """The ids of catalog.models that a row runs. A hosted model has none."""
    known = catalog["weights"].get(row["weights"])
    arch = row.get("arch", (known or {}).get("arch", []))
    return [arch] if isinstance(arch, str) else arch


def model_facts(model: dict, text: dict) -> str:
    """Parameters, experts, layers and context of a model, as its maker states them."""
    active = model.get("active")
    facts = [(text["params"] if active else text["dense"]).format(total=model["total"], active=active)]
    if model.get("extra"):
        facts[0] += ", " + text["plus"].format(extra=model["extra"])
    if model.get("experts"):
        facts.append("MoE, " + text["experts"].format(n=model["experts"], active=model["experts_active"]))
    else:
        facts.append(model["kind"])
    note = f" ({model['layers_note']})" if model.get("layers_note") else ""
    facts += [text["layers"].format(n=model["layers"]) + note, text["context"].format(n=model["context"]), model["license"]]
    return " · ".join(str(f) for f in facts if f)


def section(page: dict, catalog: dict) -> str:
    """One heading per model with its parameters, one row per pack below it, one line per test in the row."""
    text = TEXT[page.get("lang", "en")]
    groups: dict[str, dict] = {}
    several: dict = {}
    drafts: list[str] = []
    for row in page["rows"]:
        c, ids = cells(row, catalog), archs(row, catalog)
        for arch in ids or ["hosted"]:
            groups.setdefault(arch, {})
        draft = c["draft"]
        if draft.startswith("DFlash2, `"):  # name each draft repository once, below the table
            if draft[9:] not in drafts:
                drafts.append(draft[9:])
            draft = "DFlash2"
        detail = [] if c["quant"] in HOSTED else [f"{text['quant']} {c['quant']}" if c["quant"].startswith("not ") else c["quant"]]
        detail += [c["lora"]] if c["lora"] not in NONE | HOSTED else []
        if draft in NONE:
            detail.append(text["no_draft"])
        elif draft not in HOSTED:
            detail.append(f"{text['draft']} {draft}" if draft.startswith("not ") else draft)
        packs = several if len(ids) > 1 else groups[(ids or ["hosted"])[0]]
        engine = "" if c["engine"] in HOSTED | NONE else f"{c['engine']}, "
        effort = "" if c["effort"] in NONE else f"{text['effort']} {c['effort']}"
        run = ": ".join(x for x in (f"<b>{code(row['model'])}</b>", code((engine + effort).removesuffix(", "))) if x)
        sized = "" if c["engine"] in HOSTED else size(row, page, catalog)
        packs.setdefault((c["weights"], " · ".join(detail), sized), []).append(run)
    body = []

    def add(head: str, packs: dict) -> None:
        body.append(f'<tr class="arch"><th colspan="2" scope="rowgroup">{head}</th></tr>')
        for (weights, detail, sized), runs in packs.items():
            body.append(f'<tr class="pack"><td>{code(weights)}' + "".join(f"<span>{code(d)}</span>" for d in (detail, sized) if d) + "</td><td>"
                        + "".join(f"<span>{r}</span>" for r in runs) + "</td></tr>")

    for arch, packs in groups.items():
        if arch != "hosted":
            m = catalog["models"][arch]
            add(f'<b><a href="https://huggingface.co/{m["repo"]}">{code(m["name"])}</a></b> ({code(m["maker"])}): {code(model_facts(m, text))}', packs)
    if several:
        add(f"<b>{text['several']}</b>", several)
    if "hosted" in groups:
        add(f"<b>{text['hosted']}</b>: {text['hosted_note']}", groups["hosted"])
    local = any(row["engine"] not in HOSTED for row in page["rows"])
    extra = [("size", text["size_note"] if local else None), ("drafts", "; ".join(drafts)), ("sampling", page.get("sampling")), ("tools", page.get("tools")),
             ("machine", page.get("machine", catalog["machine"])), ("note", page.get("note"))]
    notes = " ".join(f"<b>{text[k]}:</b> {code(str(v).rstrip('.'))}." for k, v in extra if v)
    pad = " pad" if page.get("pad") else ""
    return (f'<section class="model-stack{pad}" id="model-stack">\n{CSS}\n<h2>{text["title"]}</h2>\n<table>\n'
            f'<thead><tr><th scope="col">{text["packs"]}</th><th scope="col">{text["tests"]}</th></tr></thead>\n'
            "<tbody>\n" + "\n".join(body) + f"\n</tbody>\n</table>\n<p>{notes}</p>\n</section>")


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
    # Look for the anchors in the markup only: a script can hold "</main>" or "<footer" as text. The blocks of page.py
    # are the frame, not the page, so they hold no anchor either.
    masked = re.sub(r"<!-- (page-[a-z]+):start.*?<!-- \1:end -->|<(script|style)\b.*?</\2>|<!--.*?-->", lambda m: " " * len(m.group(0)), doc, flags=re.S)
    footer, main, body = masked.rfind("<footer"), masked.rfind("</main>"), masked.rfind("</body>")
    end = footer if footer != -1 and (main == -1 or footer < main) else main if main != -1 else footer if footer != -1 else body
    if end == -1:
        raise SystemExit("stack: the page has no <footer>, </main> or </body>")
    doc = doc[:end] + block("stack", section(page, catalog)) + doc[end:]
    if page.get("effort_line") is False:  # the labels of the charts and the tables of the page name the effort
        return doc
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
    pages, excused, absent_ok = data["pages"], data["without_stack"], data.get("not_tracked") or {}
    lists = [set(pages), set(excused), set(absent_ok)]
    names = {p.name for p in reports.glob("*.html")}
    out = [f"{n}: add it to pages in {DATA.name}, or to without_stack with a reason" for n in sorted(names.difference(*lists))]
    out += [f"{n}: listed in {DATA.name}, not in reports/" for n in sorted((set(pages) | set(excused)) - names)]
    out += [f"{n}: in more than one list" for n in sorted(set().union(*lists)) if sum(n in x for x in lists) > 1]
    out += [f"weights {k}: put quotes around rev" for k, w in data["catalog"]["weights"].items() if not isinstance(w.get("rev", ""), str)]
    models = data["catalog"].get("models", {})
    for key, w in data["catalog"]["weights"].items():
        out += [f"weights {key}: has no {k}" for k in ("tune", "arch") if not w.get(k)]
        disk, memory = w.get("disk"), w.get("memory")
        if disk != "not recorded" and not isinstance(disk, (int, float)):
            out.append(f"weights {key}: has no disk, the GB of the weight files or 'not recorded'")
        if memory != "not recorded" and not (isinstance(memory, dict) and memory and all(isinstance(v, (int, float)) for v in memory.values())):
            out.append(f"weights {key}: has no memory, the GB per engine version or 'not recorded'")
    for key, m in models.items():
        need = ("name", "repo", "maker", "total", "layers", "context", "license") + (("active", "experts_active") if m.get("experts") else ("kind",))
        out += [f"models {key}: has no {k}" for k in need if not m.get(k)]
    for name, page in pages.items():
        for row in page.get("rows") or []:
            ids = archs(row, data["catalog"]) if row.get("weights") else []
            out += [f"{name}: row {row.get('model')!r}: no model {i!r} in the catalog" for i in ids if i not in models]
            if not ids and row.get("engine") not in HOSTED:
                out.append(f"{name}: row {row.get('model')!r} needs arch, an id of catalog.models")
        no_line = page.get("effort_line") is False
        if not (page.get("effort") or no_line) or not page.get("rows"):
            out.append(f"{name}: needs effort and rows")
        if page.get("effort") and no_line:
            out.append(f"{name}: has effort_line: false, so remove its effort")
        for row in page.get("rows") or []:
            out += [f"{name}: row {row.get('model')!r} has no {k}" for k in ("model", "weights", "engine", "effort") if not row.get(k)]
    return out


def slot_number(kind: dict) -> str:
    """The number and the letter of a slot, as in "3/uc": the name that docs/official-drivers.md uses."""
    return f"{kind['n']}/{kind['nick']}"


def driver_field(field: dict, style: bool) -> str:
    """A value of a slot, with its origin when the launcher does not set it."""
    value, origin = str(field["value"]).rstrip("."), field["origin"]
    return (f"`{value}`" if style and value != "not recorded" else value) + ("" if origin == "launcher" else f", {origin}")


def driver_groups(name: str, values: list[tuple[str, str]]) -> str:
    """One sentence for a driver: the value once when every slot has it, else the slots of each value."""
    groups: dict[str, list[str]] = {}
    for who, value in values:
        groups.setdefault(value, []).append(who)
    if len(groups) == 1:
        return f"{name}: {next(iter(groups))} in every slot."
    return f"{name}: " + "; ".join(f"{' and '.join(who)}: {value}" for value, who in groups.items()) + "."


def driver_page(drivers: dict) -> dict:
    """The effort line, the sampling and the rows of a page that shows every slot of the `drivers` block."""
    rows, efforts, samplings = [], [], []
    for driver in drivers["list"]:
        # A page names a slot by its letter only. The number and the letter together are the form of the documents.
        slots = [(f"slot {k['nick']}", f" ({k['label']})", driver["slots"][kind]) for kind, k in drivers["kinds"].items()]
        slots += [("rollback driver", " (no slot)", driver["rollback"])] if driver.get("rollback") else []
        slots = [s for s in slots if s[2].get("weights")]
        effort_of, sampling_of = [], []
        for short, label, slot in slots:
            engine, effort = slot.get("engine", driver["engine"]), driver_field(slot["effort"], True)
            # The name of the slot says which weights run: "Flash-Next" alone is a family, not a pack.
            who = f"{short} ({slot['name']})"
            effort_of.append((who, effort))
            if slot.get("sampling"):
                sampling_of.append((who, driver_field(slot["sampling"], False)))
            base = {"weights": slot["weights"], **({"lora": slot["lora"]} if slot.get("lora") else {})}
            rows.append({"model": f"{driver['name']}, {short}{label}: {slot['name']}", **base, "engine": engine, "effort": effort})
            others: dict[tuple, list[str]] = {}  # measures at another engine version or effort than the ones of the slot
            for m in slot.get("speed") or []:
                if (m["engine"], m["effort"]) != (engine, slot["effort"]["value"]):
                    others.setdefault((m["engine"], m["effort"]), []).append(m["context"])
            for (e, level), contexts in others.items():
                series = contexts[0] if len(contexts) == 1 else f"{', '.join(contexts[:-1])} and {contexts[-1]}"
                rows.append({"model": f"{driver['name']}, {short}: {slot['name']}, speed at {series}", **base, "engine": e, "effort": f"`{level}`"})
        # An earlier run can have another pack of a slot than the slot has today. That pack is in the stack too.
        for run in (driver.get("runs") or {}).values():
            for kind, pack in (run.get("packs") or {}).items():
                names = run.get("names") or {}
                rows.append({"model": f"{driver['name']}, slot {drivers['kinds'][kind]['nick']} in an earlier run: {names.get(kind, pack)}",
                             "weights": pack, "engine": run["engine"], "effort": f"`{run['effort']}`"})
        efforts.append(driver_groups(driver["name"], effort_of))
        samplings += [driver_groups(driver["name"], sampling_of)] if sampling_of else []
    return {"effort": " ".join(efforts), **({"sampling": " ".join(samplings)} if samplings else {}), "rows": rows}


def load(path: Path = DATA) -> dict:
    """The data file. A page with `rows: drivers` gets its effort and rows from the `drivers` block."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    for name, page in data["pages"].items():
        if page.get("rows") == "drivers":
            data["pages"][name] = {**driver_page(data["drivers"]), **{k: v for k, v in page.items() if k != "rows"}}
    return data


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--reports", type=Path, default=ROOT / "reports")
    a = ap.parse_args(argv)
    data = load()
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
