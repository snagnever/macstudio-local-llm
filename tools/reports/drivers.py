# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Write reports/official-drivers.html and the tables of docs/official-drivers.md from the `drivers` block of stacks.yaml.

usage: uv run tools/reports/drivers.py            write the page, and the tables between the `drivers:` markers
       uv run tools/reports/drivers.py --check    exit 1 if the page or the document is stale

Data: tools/reports/stacks.yaml. stack.py writes the "Full stack" section of the page from the same block.
A slot names a pack of `catalog.weights`, so its repository, revision, quantization, size and memory are written once.
A value that no record states is written as "not recorded", never guessed.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

import stack

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = HERE / "stacks.yaml"
MANIFEST = ROOT / "tools/scripts/rig-drivers/manifest.tsv"
DOC = ROOT / "docs/official-drivers.md"
PAGE = "official-drivers.html"
GITHUB = "https://github.com/snagnever/macstudio-local-llm/blob/main/"
SLOT_HEAD = ["Slot", "Model and version", "Quantization", "Engine", "Disk", "Memory"]
KIND_HEAD = ["Slot", "Content", "Number before 2026-12-25"]
SPEED_HEAD = ["Slot", "Context", "Cold prefill", "Cold first token", "Decode", "Engine and effort", "Source"]
MEASURE = ("context", "prefill_tps", "cold_ttft_s", "decode_tps", "engine", "effort", "source")
NO_RECORD = "not recorded"
SPEED_NOTE = """<p class="s-note">Each number has its context and the engine version that ran. The campaigns did not use one protocol, so compare two rows only when they cite the same source. "not recorded" means that no campaign measured the slot. A report with no prefill column is cited with the request records beside it: the prefill is their <code>prompt_tps</code> in the cold scenario.</p>
"""
OLD_NOTE = """\n<p class="foot-note">The numbers and the nicknames are from 2026-12-25. A campaign or a report from before that day uses the old numbers.</p>"""
QUALITY_NOTE = """<p class="s-note">Each table compares the slots of one driver. The drivers do not have the same measures and did not run at the same thinking effort. "not run" is a test that the slot did not take.</p>
"""
# The tokens and the base classes of reports/qwen4-rig-card.html.
CSS = """:root{
  color-scheme: light;
  --plane:#f9f9f7; --surface:#fcfcfb; --surface-2:#f3f2ee;
  --ink:#0b0b0b; --ink-2:#52514e; --muted:#898781;
  --grid:#e1e0d9; --baseline:#c3c2b7; --border:rgba(11,11,11,0.10);
  --accent:#2a78d6; --accent-soft:rgba(42,120,214,0.16);
  --s1:#2a78d6; --s2:#eb6834; --s3:#1baf7a; --s4:#eda100; --s5:#e87ba4; --s6:#7c5cd6;
  --good:#0aac23; --warn:#fbb315; --crit:#dc3c3d;
  --mono:"JetBrains Mono", ui-monospace, "SF Mono", Menlo, monospace;
  --sans: system-ui, -apple-system, "Segoe UI", sans-serif;
}
@media (prefers-color-scheme: dark){
  :root:not([data-theme="light"]){
    color-scheme: dark;
    --plane:#0d0d0d; --surface:#1a1a19; --surface-2:#232321;
    --ink:#ffffff; --ink-2:#c3c2b7; --muted:#898781;
    --grid:#2c2c2a; --baseline:#383835; --border:rgba(255,255,255,0.10);
    --accent:#3987e5; --accent-soft:rgba(57,135,229,0.22);
    --s1:#3987e5; --s2:#d95926; --s3:#199e70; --s4:#c98500; --s5:#d55181; --s6:#9277e6;
  }
}
:root[data-theme="dark"]{
  color-scheme: dark;
  --plane:#0d0d0d; --surface:#1a1a19; --surface-2:#232321;
  --ink:#ffffff; --ink-2:#c3c2b7; --muted:#898781;
  --grid:#2c2c2a; --baseline:#383835; --border:rgba(255,255,255,0.10);
  --accent:#3987e5; --accent-soft:rgba(57,135,229,0.22);
  --s1:#3987e5; --s2:#d95926; --s3:#199e70; --s4:#c98500; --s5:#d55181; --s6:#9277e6;
}
*{box-sizing:border-box}
html,body{margin:0}
body{background:var(--plane); color:var(--ink); font-family:var(--sans); line-height:1.5; -webkit-font-smoothing:antialiased}
a{color:var(--accent)}
code{font-family:var(--mono); font-size:0.88em; background:var(--surface-2); padding:1px 5px; border-radius:4px}
.wrap{max-width:1080px; margin:0 auto; padding:32px 16px 64px}
header.top{display:flex; gap:20px; align-items:flex-start; justify-content:space-between}
header.top>div{min-width:0}
h1{font-size:2rem; line-height:1.15; letter-spacing:-0.025em; margin:0; text-wrap:balance; max-width:22ch}
.sub{color:var(--ink-2); max-width:62ch; margin:10px 0 0; font-size:1.02rem}
.eyebrow{font-family:var(--mono); font-size:0.72rem; letter-spacing:0.14em; text-transform:uppercase; color:var(--muted); margin:0 0 8px}
.chips{display:flex; flex-wrap:wrap; gap:6px 8px; margin-top:16px}
.chip{font-family:var(--mono); font-size:0.74rem; background:var(--surface); border:1px solid var(--border); border-radius:999px; padding:3px 10px; color:var(--ink)}
.chip .lab{color:var(--muted)}
button.theme{flex:none; font-family:var(--mono); font-size:0.74rem; color:var(--ink-2); background:var(--surface); border:1px solid var(--border); border-radius:7px; padding:7px 12px; cursor:pointer}
button.theme:focus-visible,a:focus-visible,summary:focus-visible{outline:2px solid var(--accent); outline-offset:2px; border-radius:4px}

section.block{margin-top:44px; scroll-margin-top:12px}
h2.sec{font-size:1.25rem; margin:0 0 6px; letter-spacing:-0.015em; text-wrap:balance}
.block h3{font-size:1rem; margin:20px 0 6px; letter-spacing:-0.01em}
.s-note{color:var(--ink-2); font-size:0.95rem; margin:0 0 14px; max-width:78ch}
.foot-note{color:var(--muted); font-size:0.8rem; margin:10px 0 0; max-width:86ch}
.tbl-scroll{overflow-x:auto; border:1px solid var(--border); border-radius:10px; background:var(--surface)}
table{border-collapse:collapse; width:100%; font-size:0.85rem}
th,td{padding:8px 11px; text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap}
th{font-size:0.72rem; letter-spacing:0.03em; color:var(--muted); font-weight:500; border-bottom:1px solid var(--border); background:var(--surface)}
td{font-family:var(--mono); font-size:0.82rem}
td:first-child,th:first-child{text-align:left; font-family:var(--sans)}
tbody tr+tr td{border-top:1px solid var(--border)}
table.txt td,table.txt th{text-align:left}
table.txt td{font-family:var(--sans); white-space:normal; vertical-align:top; line-height:1.4; font-size:0.86rem}
footer{margin-top:44px; color:var(--muted); font-size:0.8rem}
table:has(th:nth-child(4)){min-width:860px}
td code,.detail code{overflow-wrap:anywhere}
td .chip{display:inline-block; margin:4px 4px 0 0; font-size:0.7rem}
.detail,.links{margin:14px 0 0; padding-left:18px; color:var(--ink-2); font-size:0.88rem; display:grid; gap:8px}
.detail li,.links li{min-width:0; overflow-wrap:anywhere}
.detail b{color:var(--ink)}
.block h3{margin-top:24px}
"""
THEME = """<script>
(function(){
  var root=document.documentElement,btn=document.getElementById('themeBtn'),modes=['auto','light','dark'],i=0;
  btn.addEventListener('click',function(){i=(i+1)%3;if(i)root.setAttribute('data-theme',modes[i]);else root.removeAttribute('data-theme');btn.textContent='theme: '+modes[i]});
})();
</script>"""


def packs(driver: dict) -> list[tuple[str, dict]]:
    """The slots of a driver that have weights, then its rollback driver."""
    out = [(kind, slot) for kind, slot in driver["slots"].items() if slot.get("weights")]
    return out + ([("rollback", driver["rollback"])] if driver.get("rollback") else [])


def draft_id(slot: dict, catalog: dict) -> str:
    return slot.get("draft") or catalog["weights"].get(slot["weights"], {}).get("draft", NO_RECORD)


def slot_problems(where: str, slot: dict, catalog: dict, root: Path) -> list[str]:
    if not slot.get("weights"):
        return [] if slot.get("gap") else [f"{where}: needs weights or gap"]
    out = []
    if slot["weights"] not in catalog["weights"]:
        out.append(f"{where}: no weights {slot['weights']!r} in the catalog")
    # A name with a space is free text, as in stack.cells: "Kvark LoRA merged into the weights".
    for kind, name in (("lora", slot.get("lora")), ("draft", draft_id(slot, catalog))):
        if name and name not in catalog[kind] and " " not in name:
            out.append(f"{where}: no {kind} {name!r} in the catalog")
    # `not_installed` says where the pack is. It takes the place of the launch command.
    away = slot.get("not_installed")
    out += [f"{where}: has no {k}" for k in (("name",) if away else ("name", "launch", "port")) if not slot.get(k)]
    out += [f"{where}: has not_installed and {k}" for k in ("launch", "port") if away and slot.get(k)]
    for key in ("effort", "sampling"):
        value = slot.get(key)
        if not (isinstance(value, dict) and value.get("value") and value.get("origin")):
            out.append(f"{where}: {key} needs value and origin")
    for m in slot.get("speed") or []:
        out += [f"{where}: speed measure has no {k}" for k in MEASURE if m.get(k) in (None, "")]
        out += missing(where, sources_of(m), root)
    return out


def sources_of(measure: dict) -> list[str]:
    """The sources of a speed measure: one path, or the report and the records that hold a value the report lacks."""
    source = measure.get("source") or []
    return [source] if isinstance(source, str) else list(source)


def missing(where: str, sources: list, root: Path) -> list[str]:
    return [f"{where}: {s} does not exist" for s in sources if s and not (root / s.split("#")[0]).exists()]


def problems(data: dict, root: Path) -> list[str]:
    """Names that are not in the catalog, slots with neither weights nor a gap, and values without a source."""
    catalog, out = data["catalog"], []
    for driver in data["drivers"]["list"]:
        name, slots = driver["id"], driver["slots"]
        if driver["arch"] not in catalog["models"]:
            out.append(f"{name}: no model {driver['arch']!r} in the catalog")
        out += [f"{name}: slot {k!r} is not in kinds" for k in slots if k not in data["drivers"]["kinds"]]
        for kind in data["drivers"]["kinds"]:
            out += slot_problems(f"{name} {kind}", slots.get(kind) or {}, catalog, root)
        if driver.get("rollback"):
            out += slot_problems(f"{name} rollback", driver["rollback"], catalog, root)
        for row in driver["quality"]:
            where = f"{name} quality {row.get('measure')!r}"
            out += [f"{where}: has no {k}" for k in ("measure", "sources") if not row.get(k)]
            out += [f"{where}: has no value for {k}" for k, s in slots.items() if s.get("weights") and row.get(k) in (None, "")]
            out += missing(where, row.get("sources") or [], root)
    return out


def cited_revisions(data: dict) -> set[str]:
    """The revisions of the weights, LoRA and draft of every slot and rollback driver that is in ~/rig-drivers/."""
    catalog, out = data["catalog"], set()
    for driver in data["drivers"]["list"]:
        for _, slot in packs(driver):
            if slot.get("not_installed"):
                continue
            out.add(catalog["weights"][slot["weights"]]["rev"])
            texts = (catalog["lora"].get(slot.get("lora"), ""), catalog["draft"].get(draft_id(slot, catalog), ""))
            out.update(rev for text in texts for rev in re.findall(r"@ `([0-9a-f]{7,40})`", text))
    return out


def manifest_revisions(path: Path) -> set[str]:
    """The revisions of the slots. The rows of embed/ are the embedding service, which has no slot."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return {line.split("\t")[2] for line in lines if line.strip() and not line.startswith(("#", "embed/"))}


def num(value) -> str:
    """The digits of the record: 117.0 is written as 117, and text stays as it is."""
    return f"{value:g}" if isinstance(value, float) else str(value)


def unit(value, name: str) -> str:
    return num(value) if value == NO_RECORD else f"{num(value)} {name}"


def sourced(field: dict) -> str:
    """A value with its origin. Only a value that a record states gets the code style."""
    value = field["value"] if field["value"] == NO_RECORD else f"`{field['value']}`"
    return f"{value} ({field['origin']})"


def slot_label(kind: str, data: dict) -> str:
    if kind == "rollback":
        return "Rollback (no slot)"
    k = data["drivers"]["kinds"][kind]
    return f"{stack.slot_number(k)}. {k['label']}"


def pack_label(kind: str, slot: dict, data: dict) -> str:
    """The slot with the name of its weights, for a table that has no model column."""
    return f"{slot_label(kind, data)}: {slot['name']}"


def slot_row(kind: str, slot: dict, driver: dict, data: dict) -> dict:
    catalog, label = data["catalog"], slot_label(kind, data)
    if not slot.get("weights"):
        empty = dict.fromkeys(("quant", "engine", "disk", "memory"), "—")
        return {"slot": label, "model": slot["gap"], **empty, "tags": [], "detail": slot.get("note", "")}
    pack, engine = catalog["weights"][slot["weights"]], slot.get("engine", driver["engine"])
    model = f"{slot['name']} · `{slot.get('pack', pack['repo'])}` @ `{pack['rev']}`"
    model += f" ({slot['pack_note']})" if slot.get("pack_note") else ""
    lora = slot.get("lora")
    model += f" + LoRA {catalog['lora'][lora]}" if lora in catalog["lora"] else ""
    # The memory changes with the engine version, so the value of another version is not the value of this slot.
    memory = pack["memory"].get(engine) if isinstance(pack["memory"], dict) else None
    sampling = f"sampling {slot['sampling']['value'].rstrip('.')} ({slot['sampling']['origin']})"
    start = [f"no launch command: {slot['not_installed'].rstrip('.')}"] if slot.get("not_installed") else [f"launch `{slot['launch']}`", f"port {slot['port']}"]
    detail = [*start, f"effort {sourced(slot['effort'])}", sampling,
              f"context {driver['context']}", f"draft {catalog['draft'].get(draft_id(slot, catalog), draft_id(slot, catalog))}"]
    detail += [lora] if lora and lora not in catalog["lora"] else []
    tags = [text for key, text in (("daily", "daily driver"), ("not_installed", "not installed"), ("no_safety", "no safety")) if slot.get(key)]
    return {"slot": label, "model": model, "quant": pack["quant"], "engine": engine, "disk": unit(pack["disk"], "GB"),
            "memory": f"{num(memory)} GB ({engine})" if memory else NO_RECORD, "tags": tags,
            "detail": "; ".join(detail) + "." + (f" {slot['note']}" if slot.get("note") else "")}


def slot_rows(driver: dict, data: dict) -> list[dict]:
    """One row per slot, in the order of `kinds`, then the rollback driver."""
    rows = [slot_row(kind, driver["slots"][kind], driver, data) for kind in data["drivers"]["kinds"]]
    return rows + ([slot_row("rollback", driver["rollback"], driver, data)] if driver.get("rollback") else [])


def speed_rows(driver: dict, data: dict) -> list[dict]:
    """One row per measure. A pack with no measure gets a row that says so."""
    rows = []
    for kind, slot in packs(driver):
        label = pack_label(kind, slot, data)
        for m in slot.get("speed") or []:
            engine = f"{m['engine']}, effort `{m['effort']}`" + (f", {m['note']}" if m.get("note") else "")
            rows.append({"slot": label, "context": m["context"], "prefill": unit(m["prefill_tps"], "tok/s"),
                         "ttft": unit(m["cold_ttft_s"], "s"), "decode": unit(m["decode_tps"], "tok/s"), "engine": engine, "source": ", ".join(sources_of(m))})
        if not slot.get("speed"):
            rows.append({"slot": label, "context": "—", **dict.fromkeys(("prefill", "ttft", "decode"), NO_RECORD), "engine": "—", "source": "—"})
    return rows


def quality_table(driver: dict, data: dict) -> tuple[list[str], list[list[str]]]:
    """Header and rows: one column per slot that has weights."""
    kinds = [k for k in data["drivers"]["kinds"] if driver["slots"][k].get("weights")]
    head = ["Measure", *(pack_label(k, driver["slots"][k], data) for k in kinds), "Source"]
    return head, [[q["measure"], *(num(q[k]) for k in kinds), ", ".join(q["sources"])] for q in driver["quality"]]


def md_table(head: list[str], rows: list[list[str]]) -> str:
    lines = [head, *rows]
    text = ["| " + " | ".join(cell.replace("|", "\\|") for cell in line) + " |" for line in lines]
    return "\n".join([text[0], "|" + "---|" * len(head), *text[1:]])


def md_sources(text: str) -> str:
    """Links relative to docs/, where the document is."""
    return ", ".join(s if s == "—" else f"[`{s}`](../{s})" for s in text.split(", "))


def notes(driver: dict) -> list[tuple[str, str]]:
    return [(q["measure"], q["note"]) for q in driver["quality"] if q.get("note")]


def kind_rows(data: dict) -> list[list[str]]:
    """The slots with the number that each one had before the user added slot 2/u on 2026-12-25."""
    return [[slot_label(k, data), v["purpose"], str(v["old"])] for k, v in data["drivers"]["kinds"].items()]


def doc_blocks(data: dict) -> dict[str, str]:
    """The Markdown of each marker of the document."""
    out = {"kinds": md_table(KIND_HEAD, kind_rows(data))}
    for driver in data["drivers"]["list"]:
        rows = slot_rows(driver, data)
        table = md_table(SLOT_HEAD, [[r["slot"], r["model"] + (f" ({', '.join(r['tags'])})" if r["tags"] else ""), r["quant"], r["engine"],
                                      r["disk"], r["memory"]] for r in rows])
        names = [f"Slot {r['slot'].split('.')[0]}" if r["slot"][0].isdigit() else "Rollback" for r in rows]
        out[f"slots-{driver['id']}"] = table + "\n\n" + "\n".join(f"- {n}: {r['detail']}" for n, r in zip(names, rows) if r["detail"])
        out[f"speed-{driver['id']}"] = md_table(SPEED_HEAD, [[*list(r.values())[:-1], md_sources(r["source"])] for r in speed_rows(driver, data)])
        head, quality = quality_table(driver, data)
        out[f"quality-{driver['id']}"] = md_table(head, [[*row[:-1], md_sources(row[-1])] for row in quality])
        out[f"quality-{driver['id']}"] += "".join(f"\n\n{measure}: {note}" for measure, note in notes(driver))
    return out


def write_doc(doc: str, blocks: dict[str, str]) -> str:
    """The document with new text between the markers. A missing marker stops the script before it writes a file."""
    for name, text in blocks.items():
        start, end = f"<!-- drivers:{name}:start (tools/reports/drivers.py) -->\n", f"<!-- drivers:{name}:end -->"
        at = doc.find(start)
        stop = doc.find(end, at)
        if at == -1 or stop == -1:
            raise SystemExit(f"error: {DOC.name} has no marker {(start if at == -1 else end).strip()}")
        doc = doc[:at] + start + text + "\n" + doc[stop:]
    return doc


def link(path: str, label: str) -> str:
    """A page of reports/ is on the site. Any other file of the repository is on GitHub."""
    href = path.removeprefix("reports/") if path.startswith("reports/") else GITHUB + path
    return f'<a href="{html.escape(href)}">{stack.code(label)}</a>'


def html_table(head: list[str], rows: list[list[str]]) -> str:
    """The cells of `rows` are HTML."""
    body = "\n".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    return ('<div class="tbl-scroll"><table class="txt">\n<thead><tr>' + "".join(f'<th scope="col">{stack.code(h)}</th>' for h in head)
            + f"</tr></thead>\n<tbody>\n{body}\n</tbody>\n</table></div>")


def html_sources(text: str) -> str:
    return ", ".join(s if s == "—" else link(s, f"`{s}`") for s in text.split(", "))


def block(name: str, title: str, body: str) -> str:
    return f'<section class="block" id="{name}">\n<h2 class="sec">{stack.code(title)}</h2>\n{body}\n</section>'


def html_driver(driver: dict, data: dict) -> str:
    rows = slot_rows(driver, data)
    cells = [[stack.code(r["slot"]), stack.code(r["model"]) + "".join(f' <span class="chip">{t}</span>' for t in r["tags"]),
              *(stack.code(r[k]) for k in ("quant", "engine", "disk", "memory"))] for r in rows]
    detail = "\n".join(f"<li><b>{stack.code(r['slot'])}:</b> {stack.code(r['detail'])}</li>" for r in rows if r["detail"])
    return block(driver["id"], driver["name"], html_table(SLOT_HEAD, cells) + f'\n<ul class="detail">\n{detail}\n</ul>')


def html_page(data: dict) -> str:
    """The page without the two blocks of stack.py."""
    info, machine = data["drivers"], data["catalog"]["machine"]
    speed, quality, links = [], [], []
    for driver in info["list"]:
        name = f"<h3>{stack.code(driver['name'])}</h3>\n"
        rows = [[stack.code(v) for v in list(r.values())[:-1]] + [html_sources(r["source"])] for r in speed_rows(driver, data)]
        speed.append(name + html_table(SPEED_HEAD, rows))
        head, measures = quality_table(driver, data)
        text = "".join(f'\n<p class="foot-note">{stack.code(measure)}: {stack.code(note)}</p>' for measure, note in notes(driver))
        quality.append(name + html_table(head, [[stack.code(v) for v in row[:-1]] + [html_sources(row[-1])] for row in measures]) + text)
        links.append(name + '<ul class="links">\n' + "\n".join(f"<li>{link(x['href'], x['label'])}</li>" for x in driver["links"]) + "\n</ul>")
    kinds = html_table(KIND_HEAD, [[stack.code(cell) for cell in row] for row in kind_rows(data)]) + OLD_NOTE
    about = "Which weights run in each slot of the official drivers, with revision, quantization, engine, size, speed and quality scores."
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Official drivers: the models this Mac Studio serves</title>
<meta name="description" content="{about}">
<meta property="og:title" content="Official drivers: the models this Mac Studio serves">
<meta property="og:description" content="{about}">
<meta property="og:type" content="article">
<meta property="og:url" content="https://snagnever.github.io/macstudio-local-llm/{PAGE}">
<!-- Generated by tools/reports/drivers.py from the drivers block of tools/reports/stacks.yaml. Do not edit by hand. -->
<style>
{CSS}</style>
</head>
<body>
<div class="wrap">
<header class="top">
  <div>
    <p class="eyebrow">{stack.code(machine)} · updated {info["updated"]}</p>
    <h1>Official drivers of the rig</h1>
    <p class="sub">A driver is a main model of this machine. Each driver has four slots, numbered 0 to 3. A slot is one set of weights, or a recorded reason why it is empty. The machine serves one model at a time.</p>
  </div>
  <button class="theme" id="themeBtn" type="button">theme: auto</button>
</header>
<main>
{block("slots", "The four slots", kinds)}
{chr(10).join(html_driver(d, data) for d in info["list"])}
{block("speed", "Speed", SPEED_NOTE + chr(10).join(speed))}
{block("quality", "Quality", QUALITY_NOTE + chr(10).join(quality))}
{block("links", "Reports and model cards", chr(10).join(links))}
</main>
<footer>Results from this rig, not vendor numbers. Updated {info["updated"]}.</footer>
</div>
{THEME}
</body>
</html>
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    check = ap.parse_args(argv).check
    data = stack.load(DATA)
    errors = problems(data, ROOT)
    if errors:
        print("\n".join(f"error: {e}" for e in errors), file=sys.stderr)
        return 1
    page = ROOT / "reports" / PAGE
    files = [("docs/official-drivers.md", DOC, write_doc(DOC.read_text(encoding="utf-8"), doc_blocks(data))),
             (f"reports/{PAGE}", page, stack.render(html_page(data), data["pages"][PAGE], data["catalog"]))]
    stale = [(name, path, new) for name, path, new in files if not path.exists() or path.read_text(encoding="utf-8") != new]
    if check and stale:
        print("\n".join(f"error: {name} is stale; run: uv run tools/reports/drivers.py" for name, _, _ in stale), file=sys.stderr)
        return 1
    for _, path, new in stale:
        path.write_text(new, encoding="utf-8")
    print(f"{len(files)} files, {len(stale)} updated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
