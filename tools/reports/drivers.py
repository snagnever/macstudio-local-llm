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

import charts
import page as page_frame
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
SPEED_NOTE = """<p class="s-note"><b>Speed.</b> Each number has its context and the engine version that ran. The campaigns did not use one protocol, so compare two rows only when they cite the same source. "not recorded" means that no campaign measured the slot. A report with no prefill column is cited with the request records beside it: the prefill is their <code>prompt_tps</code> in the cold scenario.</p>
"""
QUALITY_NOTE = """<p class="s-note"><b>Quality.</b> Each table compares the slots of one driver. The drivers do not have the same measures and did not run at the same thinking effort. "not run" is a test that the slot did not take.</p>
"""
COLOR_NOTE = """<p class="s-note"><b>Names and colors.</b> A slot has a letter: o, c, u or uc. It has the same color in every card, table and chart. In a line chart it also has its own mark shape. The charts of a driver compare its own slots. Only the area "Side by side" puts slots of different drivers together.</p>
"""
SPEED_CHART_NOTE = """<p class="s-note">One line per slot and engine version. A dashed line ran on another engine version than the slot has now. Each line names its engine version and its thinking effort. Compare two lines only when their rows in the table cite the same source.</p>
"""
PARTS_NOTE = "The track of each group is the total of that group."
SIZE_NOTE = "Full color: wired memory after the load, with the engine version. Light: the weight files on disk. Stripes: the part of the disk that is the n-gram table."
TAGS = (("daily", "daily driver"), ("not_installed", "not installed"), ("no_safety", "no safety"))
TAG_CLASS = {"daily driver": "daily", "not installed": "away", "no safety": "unsafe"}
# The facts that a driver states once when every slot has the same value.
SHARED = ("Engine", "Thinking effort", "Sampling", "Context", "Draft")
PARTS = (("slots", "Slots"), ("size", "Size"), ("speed", "Speed"), ("quality", "Quality"), ("links", "Links and sources"))
SPEED_CHARTS = (("Decode", "tok/s", "decode_tps"), ("Cold first token", "s", "cold_ttft_s"), ("Cold prefill", "tok/s", "prefill_tps"))
INTERVAL = re.compile(r"([\d.]+) \(([\d.]+)[–-]([\d.]+)\)")
# The tokens and the base classes of reports/qwen4-rig-card.html.
# Slot colors: --k0 is a neutral for the reference slot, then --s1, --s2 and --s3. These four pass the palette check of
# every pair in both themes, for a reader with or without color blindness. Do not add a fifth hue: use a shape or a label.
CSS = """:root{
  color-scheme: light;
  --plane:#f9f9f7; --surface:#fcfcfb; --surface-2:#f3f2ee;
  --ink:#0b0b0b; --ink-2:#52514e; --muted:#6b6a65;
  --grid:#e1e0d9; --baseline:#c3c2b7; --border:rgba(11,11,11,0.10);
  --accent:#2a78d6; --accent-soft:rgba(42,120,214,0.16);
  --s1:#2a78d6; --s2:#eb6834; --s3:#1baf7a; --s4:#eda100; --s5:#e87ba4; --s6:#7c5cd6;
  --k0:#76746d; --k:var(--k0);
  --good:#0aac23; --warn:#fbb315; --crit:#dc3c3d; --crit-ink:#b3261e; --warn-ink:#7a5200;
  --mono:"JetBrains Mono", ui-monospace, "SF Mono", Menlo, monospace;
  --sans: system-ui, -apple-system, "Segoe UI", sans-serif;
}
@media (prefers-color-scheme: dark){
  :root:not([data-theme="light"]){
    color-scheme: dark;
    --plane:#0d0d0d; --surface:#1a1a19; --surface-2:#232321;
    --ink:#ffffff; --ink-2:#c3c2b7; --muted:#9a988f;
    --grid:#2c2c2a; --baseline:#383835; --border:rgba(255,255,255,0.10);
    --accent:#3987e5; --accent-soft:rgba(57,135,229,0.22);
    --s1:#3987e5; --s2:#d95926; --s3:#199e70; --s4:#c98500; --s5:#d55181; --s6:#9277e6;
    --k0:#c3c2b7; --crit-ink:#f39a9a; --warn-ink:#f1c45b;
  }
}
:root[data-theme="dark"]{
  color-scheme: dark;
  --plane:#0d0d0d; --surface:#1a1a19; --surface-2:#232321;
  --ink:#ffffff; --ink-2:#c3c2b7; --muted:#9a988f;
  --grid:#2c2c2a; --baseline:#383835; --border:rgba(255,255,255,0.10);
  --accent:#3987e5; --accent-soft:rgba(57,135,229,0.22);
  --s1:#3987e5; --s2:#d95926; --s3:#199e70; --s4:#c98500; --s5:#d55181; --s6:#9277e6;
  --k0:#c3c2b7; --crit-ink:#f39a9a; --warn-ink:#f1c45b;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
html,body{margin:0}
body{background:var(--plane); color:var(--ink); font-family:var(--sans); line-height:1.5; -webkit-font-smoothing:antialiased}
a{color:var(--accent)}
code{font-family:var(--mono); font-size:0.88em; background:var(--surface-2); padding:1px 5px; border-radius:4px; overflow-wrap:anywhere}
.wrap{max-width:1120px; margin:0 auto; padding:32px 16px 64px}
header.top{display:flex; gap:20px; align-items:flex-start; justify-content:space-between}
header.top>div{min-width:0}
h1{font-size:2rem; line-height:1.15; letter-spacing:-0.025em; margin:0; text-wrap:balance; max-width:22ch}
.sub{color:var(--ink-2); max-width:62ch; margin:10px 0 0; font-size:1.02rem}
.eyebrow{font-family:var(--mono); font-size:0.72rem; letter-spacing:0.14em; text-transform:uppercase; color:var(--muted); margin:0 0 8px}
button.theme{flex:none; font-family:var(--mono); font-size:0.74rem; color:var(--ink-2); background:var(--surface); border:1px solid var(--border); border-radius:7px; padding:7px 12px; cursor:pointer}
button.theme:focus-visible,a:focus-visible,summary:focus-visible{outline:2px solid var(--accent); outline-offset:2px; border-radius:4px}
.wrap .model-effort{font-size:0.86rem; color:var(--ink-2); max-width:none; margin:18px 0 0; padding:10px 14px; background:var(--surface); border:1px solid var(--border); border-left:3px solid var(--accent); border-radius:0 8px 8px 0}

nav.toc{position:sticky; top:0; z-index:5; display:flex; flex-wrap:wrap; gap:2px 4px; margin:18px -8px 0; padding:8px; background:color-mix(in srgb,var(--plane) 88%,transparent); backdrop-filter:blur(10px); -webkit-backdrop-filter:blur(10px); border-bottom:1px solid var(--border)}
nav.toc a{font-size:0.82rem; color:var(--ink-2); text-decoration:none; padding:4px 11px; border-radius:999px}
nav.toc a:hover{background:var(--surface-2); color:var(--ink)}

section.block{margin-top:44px; scroll-margin-top:56px}
h2.sec{font-size:1.4rem; margin:0 0 6px; letter-spacing:-0.02em; text-wrap:balance}
.block h3{font-size:1.02rem; margin:30px 0 10px; letter-spacing:-0.01em; scroll-margin-top:56px; padding-top:14px; border-top:1px solid var(--border)}
.block h4{font-size:0.86rem; margin:16px 0 6px}
.jump{margin:0; font-size:0.82rem; color:var(--muted)}
.jump a{color:var(--ink-2)}
.s-note{color:var(--ink-2); font-size:0.9rem; margin:0 0 12px; max-width:86ch}
.s-note b{color:var(--ink)}
.foot-note{color:var(--muted); font-size:0.8rem; margin:10px 0 0; max-width:86ch}
.foot-note.lead{margin:10px 0}
ul.legend.sides{flex-direction:column; gap:6px; margin:10px 0 4px}
td.num small{display:block; font-family:var(--sans); font-size:0.74rem; color:var(--muted); font-weight:400}
.block h4.run{font-size:0.95rem; margin:26px 0 6px; padding-top:16px; border-top:1px solid var(--border)}
footer{margin-top:44px; color:var(--muted); font-size:0.8rem}

.k0{--k:var(--k0)} .k1{--k:var(--s1)} .k2{--k:var(--s2)} .k3{--k:var(--s3)} .kr{--k:var(--k0)}
.slot{display:inline-flex; align-items:center; gap:6px; font-size:0.8rem; font-weight:500; color:var(--ink); white-space:nowrap}
.slot i{flex:none; width:10px; height:10px; border-radius:3px; background:var(--k)}
.slot.kr i{background:none; border:2px solid var(--k); border-radius:50%}
.slot b{font-family:var(--mono); font-weight:600}
.slot small{font-weight:400; color:var(--muted); font-size:1em}
.chip{font-family:var(--mono); font-size:0.7rem; background:var(--surface); border:1px solid var(--border); border-radius:999px; padding:2px 9px; color:var(--ink); white-space:nowrap}
.chip.daily{background:var(--ink); color:var(--plane); border-color:var(--ink)}
.chip.daily::before{content:"\\2605  "}
.chip.unsafe{border-color:var(--crit); color:var(--crit-ink)}
.chip.unsafe::before{content:"\\26A0\\FE0E  "}
.chip.away{border-color:var(--warn); color:var(--warn-ink)}
.chip.away::before{content:"\\25CB  "}
.na{color:var(--muted); font-style:italic; font-family:var(--sans)}

.matrix{display:grid; grid-template-columns:minmax(110px,0.62fr) repeat(var(--cols),minmax(0,1fr)); gap:8px; margin-top:14px}
.m-head{padding:2px 2px 4px; font-size:0.78rem; color:var(--ink-2)}
.m-head p{margin:5px 0 0; line-height:1.35}
.m-driver{padding:8px 2px; font-weight:600; font-size:0.92rem; line-height:1.25; overflow-wrap:anywhere}
.m-driver a{color:inherit; text-decoration:none}
.m-driver a:hover{text-decoration:underline}
.m-driver small{display:block; margin-top:4px; font-weight:400; font-size:0.76rem; color:var(--muted)}
.cell{display:flex; flex-direction:column; align-items:flex-start; gap:5px; min-width:0; padding:10px 11px; background:var(--surface); border:1px solid var(--border); border-top:3px solid var(--k); border-radius:8px; font-size:0.78rem; color:var(--ink-2); line-height:1.35}
.cell>.slot{display:none}
.cell-name{font-weight:600; font-size:0.88rem; line-height:1.25; color:var(--ink); text-decoration:none}
.cell-name:hover{text-decoration:underline}
.cell .meta{color:var(--muted); font-size:0.74rem}
.cell.empty,.card.empty{background:repeating-linear-gradient(135deg,transparent 0 7px,var(--surface-2) 7px 8.5px); border-style:dashed; border-color:var(--baseline)}
.cell.empty{border-top-width:1px}
.cell.empty>b{font-family:var(--mono); font-size:0.68rem; letter-spacing:0.1em; text-transform:uppercase; color:var(--muted)}
.cell.empty a{color:inherit; text-decoration:none}
.cell.m-rollback{grid-column:2/-1; flex-direction:row; flex-wrap:wrap; align-items:center; gap:4px 14px; border-top-width:1px; border-left:3px solid var(--k)}
.cell.m-rollback>.slot{display:inline-flex}

.common{margin:0 0 10px; padding:12px 14px; background:var(--surface-2); border-radius:8px}
.common>b{font-size:0.8rem}
.cards{display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr)); gap:10px}
.card{min-width:0; padding:12px 14px; background:var(--surface); border:1px solid var(--border); border-left:3px solid var(--k); border-radius:8px; scroll-margin-top:56px}
.card.empty{border-left-style:solid; border-left-color:var(--k)}
.card-top{display:flex; flex-wrap:wrap; align-items:center; gap:6px 10px}
.card h4{margin:0; font-size:0.95rem}
.card .gap{margin:8px 0 0; font-size:0.86rem; color:var(--ink-2)}
dl.kv{display:grid; grid-template-columns:max-content minmax(0,1fr); gap:5px 14px; margin:10px 0 0; font-size:0.84rem}
dl.kv dt{color:var(--muted); font-size:0.76rem; padding-top:2px}
dl.kv dd{margin:0; min-width:0; overflow-wrap:anywhere}
.note{margin:10px 0 0; padding:7px 10px; background:var(--surface-2); border-radius:6px; font-size:0.82rem; color:var(--ink-2)}
.card.empty .note{background:var(--surface)}

.tbl-scroll{overflow-x:auto; margin-top:12px; border:1px solid var(--border); border-radius:10px; background:var(--surface)}
table{border-collapse:collapse; width:100%; min-width:660px; font-size:0.84rem}
td.txt{min-width:32ch}
th,td{padding:7px 11px; text-align:left; vertical-align:top; line-height:1.4}
thead th{font-size:0.72rem; letter-spacing:0.03em; color:var(--muted); font-weight:500; border-bottom:1px solid var(--border); vertical-align:bottom}
thead th small{display:block; margin-top:3px; font-size:1em; letter-spacing:0; white-space:normal; min-width:14ch}
tbody tr+tr td,tbody tr+tr th{border-top:1px solid var(--border)}
.num{text-align:right; font-family:var(--mono); font-variant-numeric:tabular-nums; white-space:nowrap}
thead th.num{font-family:var(--sans); white-space:normal}
tr.grp th{background:var(--surface-2); font-size:0.84rem; font-weight:600; color:var(--ink)}
tr.grp th .slot{margin-right:10px}
tr.old td{color:var(--ink-2)}
tr.part td{color:var(--ink-2); font-size:0.92em}
tr.part td.txt{padding-left:26px}
td.src{white-space:nowrap}
td.src a{display:inline-block; min-width:1.8em; margin-right:2px; padding:1px 5px; text-align:center; font-family:var(--mono); font-size:0.74rem; text-decoration:none; background:var(--surface-2); border:1px solid var(--border); border-radius:5px}
td.src a:hover{border-color:var(--accent)}
.links,.sources{margin:8px 0 0; padding-left:22px; color:var(--ink-2); font-size:0.86rem; display:grid; gap:6px}
.links li,.sources li{min-width:0; overflow-wrap:anywhere}
.sources{font-size:0.8rem}
.charts+.legend,.legend+.charts{margin-top:12px}
@media (max-width:860px){
  .matrix{grid-template-columns:1fr}
  .m-corner{display:none}
  .m-driver{margin-top:12px; padding-bottom:0}
  .cell>.slot{display:inline-flex}
  .cell.m-rollback{grid-column:auto}
  h1{font-size:1.6rem}
}
@media print{nav.toc{position:static} button.theme{display:none}}
""" + charts.CSS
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
        for run, about in (driver.get("runs") or {}).items():
            # `packs` names the pack of a slot that ran another pack than it has today, for the "Full stack" section.
            out += [f"{name} run {run!r}: no weights {pack!r} in the catalog" for pack in (about.get("packs") or {}).values() if pack not in catalog["weights"]]
            out += [f"{name} run {run!r}: packs need {k}" for k in ("engine", "effort") if about.get("packs") and not about.get(k)]
        for row in driver["quality"]:
            where = f"{name} quality {row.get('measure')!r}"
            out += [f"{where}: has no {k}" for k in ("measure", "sources") if not row.get(k)]
            run = row.get("run")
            if run is not None and not (driver.get("runs") or {}).get(run, {}).get("title"):
                out.append(f"{where}: no run {run!r} with a title in the runs of the driver")
            # The rows of one run have the same slots, so each of its tables and charts has every value. The main run has
            # every slot that is installed. A slot that is not installed took the tests of an earlier run only.
            needed = set(run_kinds(driver, data, run)) | ({k for k, s in slots.items() if s.get("weights") and not s.get("not_installed")} if run is None else set())
            out += [f"{where}: has no value for {k}" for k in data["drivers"]["kinds"] if k in needed and row.get(k) in (None, "")]
            out += [f"{where}: has a value for {k}, a slot with no weights" for k in data["drivers"]["kinds"]
                    if k in row and not (slots.get(k) or {}).get("weights")]
            out += missing(where, row.get("sources") or [], root)
            total = row.get("of")
            if total is not None:
                counts = [float(n[0]) for n in (re.match(r"\d+(\.\d+)?", str(row.get(k, ""))) for k in slots) if n]
                if not isinstance(total, (int, float)) or any(c > total for c in counts):
                    out.append(f"{where}: of must be a number that is not less than a count")
            out += part_problems(where, row, slots)
    return out + compare_problems(data, root)


def count_of(value) -> float | None:
    """The number at the start of a value: 9 for "9, and 3 empty answers". None for a value with no count, such as "not run"."""
    found = re.match(r"\d+(\.\d+)?", str(value))
    return float(found[0]) if found else None


def part_problems(where: str, row: dict, slots: dict) -> list[str]:
    """`parts` names the benchmarks of a measure. Their totals and their counts must add up to the totals and counts of the measure."""
    parts = row.get("parts")
    if parts is None:
        return []
    if not isinstance(row.get("of"), (int, float)):
        return [f"{where}: parts need of"]
    out = [f"{where}: a part has no {k}" for p in parts for k in ("name", "of") if not p.get(k)]
    if out:
        return out
    if sum(p["of"] for p in parts) != row["of"]:
        out.append(f"{where}: the totals of the parts do not add up to of")
    for k in slots:
        total, counts = count_of(row.get(k, "")), [count_of(p.get(k, "")) for p in parts]
        if total is None and any(c is not None for c in counts):
            out.append(f"{where}: the parts have a count for {k}, and the measure has none")
        if total is not None and (None in counts or sum(counts) != total):
            out.append(f"{where}: the parts of {k} do not add up to {num(row[k])}")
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


def pack_of(slot: dict, driver: dict, catalog: dict) -> tuple[dict, str, float | None]:
    """The pack of a slot, its engine version, and the memory of the pack on that version."""
    pack, engine = catalog["weights"][slot["weights"]], slot.get("engine", driver["engine"])
    # The memory changes with the engine version, so the value of another version is not the value of this slot.
    return pack, engine, pack["memory"].get(engine) if isinstance(pack["memory"], dict) else None


def tags_of(slot: dict) -> list[str]:
    return [text for key, text in TAGS if slot.get(key)]


def slot_row(kind: str, slot: dict, driver: dict, data: dict) -> dict:
    catalog, label = data["catalog"], slot_label(kind, data)
    if not slot.get("weights"):
        empty = dict.fromkeys(("quant", "engine", "disk", "memory"), "—")
        return {"slot": label, "model": slot["gap"], **empty, "tags": [], "detail": slot.get("note", "")}
    pack, engine, memory = pack_of(slot, driver, catalog)
    model = f"{slot['name']} · `{slot.get('pack', pack['repo'])}` @ `{pack['rev']}`"
    model += f" ({slot['pack_note']})" if slot.get("pack_note") else ""
    lora = slot.get("lora")
    model += f" + LoRA {catalog['lora'][lora]}" if lora in catalog["lora"] else ""
    sampling = f"sampling {slot['sampling']['value'].rstrip('.')} ({slot['sampling']['origin']})"
    start = [f"no launch command: {slot['not_installed'].rstrip('.')}"] if slot.get("not_installed") else [f"launch `{slot['launch']}`", f"port {slot['port']}"]
    detail = [*start, f"effort {sourced(slot['effort'])}", sampling,
              f"context {driver['context']}", f"draft {catalog['draft'].get(draft_id(slot, catalog), draft_id(slot, catalog))}"]
    detail += [lora] if lora and lora not in catalog["lora"] else []
    return {"slot": label, "model": model, "quant": pack["quant"], "engine": engine, "disk": unit(pack["disk"], "GB"),
            "memory": f"{num(memory)} GB ({engine})" if memory else NO_RECORD, "tags": tags_of(slot),
            "detail": "; ".join(detail) + "." + (f" {slot['note']}" if slot.get("note") else "")}


def slot_rows(driver: dict, data: dict) -> list[dict]:
    """One row per slot, in the order of `kinds`, then the rollback driver."""
    rows = [slot_row(kind, driver["slots"][kind], driver, data) for kind in data["drivers"]["kinds"]]
    return rows + ([slot_row("rollback", driver["rollback"], driver, data)] if driver.get("rollback") else [])


def speed_cells(m: dict) -> dict:
    """The text of a speed measure, in the order of the columns."""
    engine = f"{m['engine']}, effort `{m['effort']}`" + (f", {m['note']}" if m.get("note") else "")
    return {"context": m["context"], "prefill": unit(m["prefill_tps"], "tok/s"), "ttft": unit(m["cold_ttft_s"], "s"),
            "decode": unit(m["decode_tps"], "tok/s"), "engine": engine, "source": ", ".join(sources_of(m))}


def speed_rows(driver: dict, data: dict) -> list[dict]:
    """One row per measure. A pack with no measure gets a row that says so."""
    rows = []
    for kind, slot in packs(driver):
        label = pack_label(kind, slot, data)
        rows += [{"slot": label, **speed_cells(m)} for m in slot.get("speed") or []]
        if not slot.get("speed"):
            rows.append({"slot": label, "context": "—", **dict.fromkeys(("prefill", "ttft", "decode"), NO_RECORD), "engine": "—", "source": "—"})
    return rows


def run_rows(driver: dict, run: str | None = None) -> list[dict]:
    """The measures of one run. A row with no `run` is of the main run: the tests that the slots of today took."""
    return [q for q in driver["quality"] if q.get("run") == run]


def run_kinds(driver: dict, data: dict, run: str | None = None) -> list[str]:
    """The slots that took the tests of a run, in the order of `kinds`: the columns of its table."""
    rows = run_rows(driver, run)
    return [k for k in data["drivers"]["kinds"] if (driver["slots"].get(k) or {}).get("weights") and any(k in q for q in rows)]


def run_ids(driver: dict) -> list[str | None]:
    """The main run first, then the other runs in the order of `runs`."""
    return [r for r in (None, *(driver.get("runs") or {})) if run_rows(driver, r)]


def run_name(kind: str, driver: dict, run: str | None) -> str:
    """The weights of a slot in a run. An earlier run can have another pack of the slot: `names` of the run says which."""
    names = ((driver.get("runs") or {}).get(run) or {}).get("names") or {}
    return names.get(kind, driver["slots"][kind]["name"])


def quality_table(driver: dict, data: dict, run: str | None = None) -> tuple[list[str], list[list[str]]]:
    """Header and rows of one run: one column per slot that took its tests."""
    kinds = run_kinds(driver, data, run)
    head = ["Measure", *(f"{slot_label(k, data)}: {run_name(k, driver, run)}" for k in kinds), "Source"]
    return head, [[q["measure"], *(num(q[k]) for k in kinds), ", ".join(q["sources"])] for q in run_rows(driver, run)]


def md_table(head: list[str], rows: list[list[str]]) -> str:
    lines = [head, *rows]
    text = ["| " + " | ".join(cell.replace("|", "\\|") for cell in line) + " |" for line in lines]
    return "\n".join([text[0], "|" + "---|" * len(head), *text[1:]])


def md_sources(text: str) -> str:
    """Links relative to docs/, where the document is."""
    return ", ".join(s if s == "—" else f"[`{s}`](../{s})" for s in text.split(", "))


def notes(driver: dict, run: str | None = None) -> list[tuple[str, str]]:
    return [(q["measure"], q["note"]) for q in run_rows(driver, run) if q.get("note")]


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
        parts = []
        for run in run_ids(driver):
            head, quality = quality_table(driver, data, run)
            about = driver["runs"][run] if run else {}
            title = f"**{about['title']}.**" + (f" {about['note']}" if about.get("note") else "") + "\n\n" if run else ""
            parts.append(title + md_table(head, [[*row[:-1], md_sources(row[-1])] for row in quality])
                         + "".join(f"\n\n{measure}: {note}" for measure, note in notes(driver, run)))
        out[f"quality-{driver['id']}"] = "\n\n".join(parts)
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


def href(path: str) -> str:
    """A page of reports/ is on the site. Any other file of the repository is on GitHub."""
    return path.removeprefix("reports/") if path.startswith("reports/") else GITHUB + path


def link(path: str, label: str) -> str:
    return f'<a href="{html.escape(href(path))}">{stack.code(label)}</a>'


def muted(text: str) -> str:
    """The HTML of a value. A value that no record has is lighter than a value that a record states."""
    return f'<span class="na">{text}</span>' if text in (NO_RECORD, "not run", "—") else stack.code(text)


def kind_class(kind: str, data: dict) -> str:
    """The class that gives a slot its color. The rollback driver has the neutral color and empty marks."""
    return "kr" if kind == "rollback" else f"k{data['drivers']['kinds'][kind]['n']}"


def chip(kind: str, data: dict, short: bool = False) -> str:
    """The letter and the name of a slot beside its color. `short` leaves the name out, for the row of a chart."""
    if kind == "rollback":
        return '<span class="slot kr"><i></i>Rollback' + ("" if short else " <small>(no slot)</small>") + "</span>"
    k = data["drivers"]["kinds"][kind]
    name = "" if short else f" {stack.code(k['label'])}"
    return f'<span class="slot {kind_class(kind, data)}"><i></i><b>{k["nick"]}</b>{name}</span>'


def letters(text: str, data: dict) -> str:
    """The text with each slot named by its letter only: "slot 1/c" becomes "slot c".

    The data file and docs/official-drivers.md name a slot by number and letter. The page uses the letter alone, because
    the two numbers of a slot, before and after 2026-12-25, are easy to confuse.
    """
    names = {stack.slot_number(k): k["nick"] for k in data["drivers"]["kinds"].values()}
    return re.sub(r"(?<![\w/.-])(" + "|".join(map(re.escape, names)) + r")(?![\w/-])", lambda m: names[m.group(1)], text)


def page_label(kind: str, slot: dict, data: dict) -> str:
    """A slot and its weights in the words of the page, for the text that a pointer shows on a mark."""
    k = data["drivers"]["kinds"].get(kind)
    return (f"Slot {k['nick']} ({k['label']})" if k else "Rollback (no slot)") + f": {slot['name']}"


def number_note(data: dict) -> str:
    """The numbers that other documents give to the slots, so a reader can match them with the letters."""
    kinds = list(data["drivers"]["kinds"].values())
    now = ", ".join(f"{k['nick']} is {k['n']}" for k in kinds)
    old = ", ".join(f"{k['nick']} was {k['old']}" for k in kinds if str(k["old"]) != "none")
    new = ", ".join(k["nick"] for k in kinds if str(k["old"]) == "none")
    return (f'\n<p class="foot-note">This page names a slot by its letter. Other documents add a number. Since 2026-12-25: {now}. '
            f'Before that day: {old}{f", and there was no slot {new}" if new else ""}.</p>')


def tag_chips(slot: dict) -> str:
    return "".join(f' <span class="chip {TAG_CLASS[t]}">{t}</span>' for t in tags_of(slot))


def slot_id(kind: str, driver: dict, data: dict) -> str:
    return f"{driver['id']}-rollback" if kind == "rollback" else f"{driver['id']}-slot-{data['drivers']['kinds'][kind]['nick']}"


def slot_facts(slot: dict, driver: dict, data: dict) -> list[tuple[str, str]]:
    """The facts of a slot that has weights, as (name, text) pairs. The text takes `x` for code."""
    catalog = data["catalog"]
    pack, engine, memory = pack_of(slot, driver, catalog)
    weights = f"`{slot.get('pack', pack['repo'])}` @ `{pack['rev']}`" + (f" ({slot['pack_note']})" if slot.get("pack_note") else "")
    lora, draft, away = slot.get("lora"), draft_id(slot, catalog), slot.get("not_installed")
    disk = unit(pack["disk"], "GB") + (f", {num(pack['ngram'])} GB of it n-gram table" if pack.get("ngram") else "")
    start = [("Launch", f"none: {away.rstrip('.')}")] if away else [("Launch", f"`{slot['launch']}`"), ("Port", str(slot["port"]))]
    return [("Weights", weights), *([("LoRA", catalog["lora"].get(lora, lora))] if lora else []), ("Quantization", pack["quant"]),
            ("Disk", disk), ("Memory after load", f"{num(memory)} GB ({engine})" if memory else NO_RECORD), *start,
            ("Engine", engine), ("Thinking effort", sourced(slot["effort"])),
            ("Sampling", f"{slot['sampling']['value'].rstrip('.')} ({slot['sampling']['origin']})"),
            ("Context", str(driver["context"])), ("Draft", catalog["draft"].get(draft, draft))]


def shared_facts(driver: dict, data: dict) -> dict[str, str]:
    """The facts that every slot with weights has with the same value. The rollback driver states its own."""
    facts = [dict(slot_facts(s, driver, data)) for s in driver["slots"].values() if s.get("weights")]
    return {k: facts[0][k] for k in SHARED if len(facts) > 1 and all(f[k] == facts[0][k] for f in facts)}


def kv(pairs) -> str:
    return '<dl class="kv">' + "".join(f"<dt>{k}</dt><dd>{muted(v)}</dd>" for k, v in pairs) + "</dl>"


def html_cell(kind: str, slot: dict, driver: dict, data: dict) -> str:
    """A slot in the overview: what runs there in a few lines, or why it is empty."""
    cls, anchor = kind_class(kind, data), slot_id(kind, driver, data)
    extra = " m-rollback" if kind == "rollback" else ""
    if not slot.get("weights"):
        return f'<div class="cell empty {cls}">{chip(kind, data)}<b>Empty</b><a href="#{anchor}">{stack.code(slot["gap"])}</a></div>'
    pack, engine, memory = pack_of(slot, driver, data["catalog"])
    size = f"{unit(pack['disk'], 'GB')} on disk · " + (f"{num(memory)} GB in memory" if memory else f"memory {NO_RECORD}")
    where = "not installed" if slot.get("not_installed") else f"port {slot['port']}"
    effort = slot["effort"]["value"]
    meta = f"{engine} · {where} · effort " + (effort if effort == NO_RECORD else f"`{effort}`")
    return (f'<div class="cell {cls}{extra}">{chip(kind, data)}<a class="cell-name" href="#{anchor}">{stack.code(slot["name"])}</a>'
            f'{tag_chips(slot).strip()}<span>{stack.code(pack["quant"])}</span><span>{stack.code(size)}</span>'
            f'<span class="meta">{stack.code(meta)}</span></div>')


def html_matrix(data: dict) -> str:
    """One row per driver and one column per slot. The column heads say what each slot is for."""
    info = data["drivers"]
    heads = "".join(f'<div class="m-head {kind_class(k, data)}">{chip(k, data)}<p>{stack.code(v["purpose"])}</p></div>'
                    for k, v in info["kinds"].items())
    rows = []
    for d in info["list"]:
        rows.append(f'<div class="m-driver"><a href="#{d["id"]}">{stack.code(d["name"])}</a><small>{stack.code(d["engine"])}</small></div>')
        rows += [html_cell(k, d["slots"][k], d, data) for k in info["kinds"]]
        rows += [html_cell("rollback", d["rollback"], d, data)] if d.get("rollback") else []
    return f'<div class="matrix" style="--cols:{len(info["kinds"])}">\n<div class="m-corner"></div>{heads}\n' + "\n".join(rows) + "\n</div>"


def html_card(kind: str, slot: dict, driver: dict, data: dict, shared: dict) -> str:
    """Every fact of a slot. A fact that the driver states once for every slot is not repeated."""
    cls, anchor, top = kind_class(kind, data), slot_id(kind, driver, data), chip(kind, data)
    note = f'\n<p class="note">{stack.code(slot["note"])}</p>' if slot.get("note") else ""
    if not slot.get("weights"):
        return (f'<article class="card empty {cls}" id="{anchor}">\n<div class="card-top">{top}<span class="chip">empty</span></div>\n'
                f'<p class="gap">{stack.code(slot["gap"])}</p>{note}\n</article>')
    pairs = [(k, v) for k, v in slot_facts(slot, driver, data) if kind == "rollback" or k not in shared]
    return (f'<article class="card {cls}" id="{anchor}">\n<div class="card-top">{top}<h4>{stack.code(slot["name"])}</h4>{tag_chips(slot)}</div>\n'
            f"{kv(pairs)}{note}\n</article>")


def ram_gb(data: dict) -> float | None:
    """The memory of the machine, from the text of the catalog."""
    found = re.search(r"(\d+) GB", data["catalog"]["machine"])
    return float(found.group(1)) if found else None


def size_chart(driver: dict, data: dict) -> str:
    """Two bars per pack on one scale of GB: the memory after the load, and the disk with its n-gram table."""
    rows, ram = [], ram_gb(data)
    for kind, slot in packs(driver):
        pack, engine, memory = pack_of(slot, driver, data["catalog"])
        cls, who = kind_class(kind, data), page_label(kind, slot, data)
        disk, ngram = pack["disk"], pack.get("ngram") or 0
        text = f"{num(memory)} GB ({engine})" if memory else NO_RECORD
        rows.append({"label": f"{chip(kind, data, short=True)} memory", "cls": cls, "segs": [(memory, "")] if memory else [], "text": text,
                     "tip": f"{who}. Memory after load: {text}"})
        known = isinstance(disk, (int, float))
        part = f", {num(ngram)} GB of it n-gram table" if ngram else ""
        rows.append({"label": "disk", "cls": cls, "segs": [(disk - ngram, "soft"), (ngram, "soft hatch")] if known else [], "text": unit(disk, "GB"),
                     "tip": f"{who}. Disk: {unit(disk, 'GB')}{part}"})
    top = max([ram or 0] + [v for r in rows for v in [sum(s[0] for s in r["segs"])]])
    ref = (ram, f"{num(ram)} GB of RAM") if ram else None
    return charts.bars("Memory after load and size on disk, GB", rows, top or 1, sub=SIZE_NOTE, ref=ref, marks=[(0, "0")])


def number(value) -> float | None:
    """The number of a record. "770 to 772" gives the middle of the two. Text gives nothing."""
    text = str(value).strip()
    if not re.fullmatch(r"\d+(\.\d+)?( to \d+(\.\d+)?)?", text):
        return None
    found = [float(x) for x in text.split(" to ")]
    return sum(found) / len(found)


def context_k(text) -> float | None:
    found = re.fullmatch(r"(\d+(?:\.\d+)?)K", str(text))
    return float(found.group(1)) if found else None


def speed_series(driver: dict, data: dict) -> list[dict]:
    """One series per slot, engine version and thinking effort, because two of them are not one protocol."""
    out = []
    for kind, slot in packs(driver):
        now, groups = slot.get("engine", driver["engine"]), {}
        for m in slot.get("speed") or []:
            groups.setdefault((m["engine"], str(m["effort"])), []).append(m)
        n = None if kind == "rollback" else data["drivers"]["kinds"][kind]["n"]
        for (engine, effort), measures in groups.items():
            old = engine != now
            run = f"{engine}, effort `{effort}`" + (", an earlier version" if old else "")
            out.append({"cls": kind_class(kind, data), "shape": charts.SHAPES[(n or 0) % len(charts.SHAPES)], "hollow": n is None, "old": old,
                        "name": f"{chip(kind, data)}&nbsp; {stack.code(run)}", "who": page_label(kind, slot, data),
                        "run": f"{engine}, effort {effort}", "measures": measures})
    return out


def speed_charts(driver: dict, data: dict) -> str:
    """Decode, first token and prefill against the context. The table below has the same numbers."""
    series = speed_series(driver, data)
    xs = sorted({(context_k(m["context"]), str(m["context"])) for s in series for m in s["measures"] if context_k(m["context"]) is not None})
    if not xs:
        return ""
    figures = []
    for title, name, key in SPEED_CHARTS:
        drawn = []
        for s in series:
            points = [(context_k(m["context"]), number(m[key]), f"{s['who']}, {m['context']}: {unit(m[key], name)} ({s['run']})") for m in s["measures"]]
            points = sorted(p for p in points if p[0] is not None and p[1] is not None)
            drawn += [{**s, "points": points}] if points else []
        figures.append(charts.lines(title, name, xs, drawn))
    return SPEED_CHART_NOTE + '<div class="charts">\n' + "\n".join(figures) + "\n</div>\n" + charts.legend(series)


def driver_sources(driver: dict) -> list[str]:
    """The sources of the speed and quality numbers of a driver, each one once, in the order of the page."""
    out = [s for _, slot in packs(driver) for m in slot.get("speed") or [] for s in sources_of(m)]
    return list(dict.fromkeys(out + [s for q in driver["quality"] for s in q["sources"]]))


def ref_links(paths: list[str], refs: dict[str, int]) -> str:
    """The numbers of the sources of a row. Each number opens the file; the list below the tables has the paths."""
    return " ".join(f'<a href="{html.escape(href(p))}" title="{html.escape(p)}" aria-label="Source {refs[p]}: {html.escape(p)}">{refs[p]}</a>' for p in paths)


def table(head: str, body: list[str]) -> str:
    return f'<div class="tbl-scroll"><table>\n<thead><tr>{head}</tr></thead>\n<tbody>\n' + "\n".join(body) + "\n</tbody>\n</table></div>"


def html_speed_table(driver: dict, data: dict, refs: dict[str, int]) -> str:
    """One group of rows per slot. A row of another engine version than the slot has now is lighter."""
    head = "".join(f'<th scope="col"{" class=" + chr(34) + "num" + chr(34) if i < 4 else ""}>{h}</th>' for i, h in enumerate(SPEED_HEAD[1:]))
    body = []
    for kind, slot in packs(driver):
        now = slot.get("engine", driver["engine"])
        body.append(f'<tr class="grp"><th colspan="{len(SPEED_HEAD) - 1}" scope="rowgroup">{chip(kind, data)}{stack.code(slot["name"])}</th></tr>')
        for m in slot.get("speed") or []:
            c = speed_cells(m)
            body.append(f'<tr{" class=" + chr(34) + "old" + chr(34) if m["engine"] != now else ""}>'
                        + "".join(f'<td class="num">{muted(c[k])}</td>' for k in ("context", "prefill", "ttft", "decode"))
                        + f'<td class="txt">{stack.code(c["engine"])}</td><td class="src">{ref_links(sources_of(m), refs)}</td></tr>')
        if not slot.get("speed"):
            body.append(f'<tr><td colspan="{len(SPEED_HEAD) - 1}">{muted(NO_RECORD)}</td></tr>')
    return table(head, body)


def measured(driver: dict, data: dict) -> list[str]:
    """The slots of a driver that have weights, in the order of `kinds`: the columns of its quality table."""
    return [k for k in data["drivers"]["kinds"] if driver["slots"][k].get("weights")]


def part_rows(q: dict, total: dict[str, dict], who: dict[str, dict]) -> list[dict]:
    """The rows of a measure that has `parts`: the total, then each benchmark below its name.

    Each group is a count of its own total, so each row has its own `top` and the scale of the chart ends in "all".
    """
    out = [{"group": "Total", "note": f"of {num(q['of'])}"}] + [{**r, "top": q["of"]} for r in total.values()]
    for part in q["parts"]:
        out.append({"group": part["name"], "note": f"of {num(part['of'])}"})
        for k in total:
            value = part.get(k, q[k])  # a slot with no count, such as "not run", has the words of the measure in each part
            text, count = num(value), count_of(value) if k in part else None
            lead = re.match(r"\d+(\.\d+)?", text)
            tip = f"{part['name']}, {who[k]['name']}: {text}" + (f" of {num(part['of'])}" if count is not None else "")
            text = f"{lead[0]}*" if lead and lead[0] != text else text  # the words are below the title, as for the total
            out.append({"label": who[k]["label"], "cls": who[k]["cls"], "text": text, "top": part["of"], "tip": tip,
                        "segs": [(count, "")] if count is not None else []})
    return out


def slot_who(driver: dict, data: dict, kinds: list[str]) -> dict[str, dict]:
    """How a chart names each slot of one driver: the label of its row, its color, its full name and its short name."""
    return {k: {"label": chip(k, data, short=True), "cls": kind_class(k, data), "name": page_label(k, driver["slots"][k], data),
                "short": data["drivers"]["kinds"][k]["nick"], "ref": f"slot {data['drivers']['kinds'][k]['nick']}"} for k in kinds}


def quality_chart(q: dict, driver: dict, data: dict) -> str:
    """The chart of one measure of a driver, with one row per slot that has a value."""
    return measure_chart(q, slot_who(driver, data, [k for k in measured(driver, data) if k in q]))


def measure_chart(q: dict, who: dict[str, dict]) -> str:
    """The chart of one measure, chosen by the form of its values. A measure with no numbers to draw has no chart.

    `who` names each side of the measure (slot_who). A ratio with an interval is a point with its interval against the line
    at 1. A count with `of` is a bar against that total. Values with one unit, such as minutes, are bars against the largest one.
    """
    values = {k: num(q[k]) for k in who}
    rows = {k: {"label": w["label"], "cls": w["cls"], "text": values[k], "tip": f"{w['name']}: {values[k]}"} for k, w in who.items()}
    spans = {k: INTERVAL.fullmatch(v) for k, v in values.items()}
    if any(spans.values()):
        for k, found in spans.items():
            rows[k].update({"value": float(found[1]), "low": float(found[2]), "high": float(found[3])} if found else {"value": number(values[k])})
        base = next((who[k]["ref"] for k in who if values[k] == "1"), "reference")
        return charts.intervals(q["measure"], list(rows.values()), ref_name=base)
    if q.get("of"):
        more = []  # a bar ends in one number: the words that a record adds to its count go below the title
        for k in who:
            count = re.match(r"\d+(\.\d+)?", values[k])
            rows[k]["segs"] = [(float(count[0]), "")] if count else []
            if count and count[0] != values[k]:
                rows[k]["text"] = f"{count[0]}*"
                more.append(f"{who[k]['short']}: {values[k]}")
        sub = "* " + "; ".join(more) if more else ""
        if q.get("parts"):
            return charts.bars(q["measure"], part_rows(q, rows, who), q["of"], sub=" ".join(x for x in (PARTS_NOTE, sub) if x),
                               marks=[(0, "0"), (q["of"], "all")], meter=True)
        return charts.bars(q["measure"], list(rows.values()), q["of"], sub=sub, marks=[(0, "0"), (q["of"], num(q["of"]))], meter=True)
    units = {k: re.fullmatch(r"(\d+(?:\.\d+)?) ([A-Za-z/%]+)", v) for k, v in values.items()}
    if any(units.values()) and len({u[2] for u in units.values() if u}) == 1 and all(u or values[k] in charts.NA for k, u in units.items()):
        for k, found in units.items():
            rows[k]["segs"] = [(float(found[1]), "")] if found else []
        return charts.bars(q["measure"], list(rows.values()), max(float(u[1]) for u in units.values() if u))
    return ""


def html_quality(driver: dict, data: dict, refs: dict[str, int]) -> str:
    """One block per run: the charts of its measures, then the table with every value and its source, then the notes.

    The main run has no title. Another run has its title and its note, and it names the pack of a slot when the pack is not
    the one of today.
    """
    if not driver["quality"]:
        return f"<p>{muted(NO_RECORD)}</p>"
    key = '<ul class="legend">\n' + "\n".join(f"<li>{chip(k, data)}<span>{stack.code(driver['slots'][k]['name'])}</span></li>"
                                             for k in measured(driver, data)) + "\n</ul>"
    return key + "".join("\n" + html_run(driver, data, refs, run) for run in run_ids(driver))


def html_run(driver: dict, data: dict, refs: dict[str, int], run: str | None) -> str:
    kinds, rows, about = run_kinds(driver, data, run), run_rows(driver, run), (driver.get("runs") or {}).get(run) or {}
    intro = ""
    if run:
        intro = f'<h4 class="run">{stack.code(about["title"])}</h4>\n' + (f'<p class="s-note">{stack.code(about["note"])}</p>\n' if about.get("note") else "")
    away = [k for k in measured(driver, data) if k not in kinds]
    if away:  # a slot with weights that has no column here
        names = " and ".join(f"slot {data['drivers']['kinds'][k]['nick']}" for k in away)
        intro += f'<p class="foot-note lead">{names[0].upper() + names[1:]} did not take these tests.</p>\n'
    figures = [f for f in (quality_chart(q, driver, data) for q in rows) if f]
    head = ('<th scope="col">Measure</th>'
            + "".join(f'<th scope="col" class="num">{chip(k, data)}<small>{stack.code(run_name(k, driver, run))}</small></th>' for k in kinds)
            + '<th scope="col">Source</th>')
    body = []
    for q in rows:
        body.append(f'<tr><td class="txt">{stack.code(q["measure"])}</td>' + "".join(f'<td class="num">{muted(num(q[k]))}</td>' for k in kinds)
                    + f'<td class="src">{ref_links(q["sources"], refs)}</td></tr>')
        for part in q.get("parts") or []:  # the benchmarks of the measure, below it
            cells = "".join(f'<td class="num">{muted(num(part.get(k, q[k])))}</td>' for k in kinds)
            body.append(f'<tr class="part"><td class="txt">{html.escape(part["name"])}, of {num(part["of"])}</td>{cells}<td class="src"></td></tr>')
    text = "".join(f'\n<p class="foot-note">{stack.code(measure)}: {stack.code(note)}</p>' for measure, note in notes(driver, run))
    return intro + ('<div class="charts">\n' + "\n".join(figures) + "\n</div>\n" if figures else "") + table(head, body) + text


def block(name: str, title: str, body: str) -> str:
    return f'<section class="block" id="{name}">\n<h2 class="sec">{stack.code(title)}</h2>\n{body}\n</section>'


def html_driver(driver: dict, data: dict) -> str:
    """Everything about one driver in one section: slots, size, speed, quality, then links and sources."""
    name, shared = driver["id"], shared_facts(driver, data)
    refs = {path: i for i, path in enumerate(driver_sources(driver), 1)}
    cards = [html_card(k, driver["slots"][k], driver, data, shared) for k in data["drivers"]["kinds"]]
    cards += [html_card("rollback", driver["rollback"], driver, data, shared)] if driver.get("rollback") else []
    common = f'<div class="common"><b>Every slot</b>{kv(shared.items())}</div>\n' if shared else ""
    links = '<ul class="links">\n' + "\n".join(f"<li>{link(x['href'], x['label'])}</li>" for x in driver["links"]) + "\n</ul>"
    if refs:
        links += '\n<h4>Sources of the numbers</h4>\n<ol class="sources">\n' + "\n".join(f"<li>{link(p, f'`{p}`')}</li>" for p in refs) + "\n</ol>"
    bodies = {"slots": common + '<div class="cards">\n' + "\n".join(cards) + "\n</div>", "size": size_chart(driver, data),
              "speed": speed_charts(driver, data) + "\n" + html_speed_table(driver, data, refs), "quality": html_quality(driver, data, refs),
              "links": links}
    jump = '<p class="jump">' + " · ".join(f'<a href="#{name}-{part}">{title}</a>' for part, title in PARTS) + "</p>"
    return block(name, driver["name"], jump + "\n" + "\n".join(f'<h3 id="{name}-{part}">{title}</h3>\n{bodies[part]}' for part, title in PARTS))


SPEED_PARTS = (("decode_tps", "Decode", "tok/s", "higher is faster"), ("cold_ttft_s", "Cold first token", "s", "lower is faster"),
               ("prefill_tps", "Cold prefill", "tok/s", "higher is faster"))


def compare_picks(data: dict) -> dict[str, dict]:
    """The sides of the area that compares slots of different drivers: each one is a slot of a driver, with a short name."""
    out, drivers_by_id = {}, {d["id"]: d for d in data["drivers"]["list"]}
    for key, pick in data["drivers"]["compare"]["picks"].items():
        driver, kind = drivers_by_id[pick["driver"]], pick["slot"]
        slot, k = driver["slots"][kind], data["drivers"]["kinds"][kind]
        pack, engine, memory = pack_of(slot, driver, data["catalog"])
        # The color is the color of the slot, as on the rest of the page. The name of the driver tells two sides apart.
        label = f'<span class="slot {kind_class(kind, data)}"><i></i>{html.escape(pick["name"])} <b>{k["nick"]}</b></span>'
        out[key] = {"label": label, "cls": kind_class(kind, data), "short": f"{pick['name']} {k['nick']}", "ref": f"{pick['name']} {k['nick']}",
                    "name": f"{pick['name']}, slot {k['nick']} ({k['label']}): {slot['name']}", "driver": driver, "slot": slot, "pack": pack,
                    "engine": engine, "memory": memory, "tested": pick.get("tested")}
    return out


def speed_at(side: dict, context: str) -> dict | None:
    """The speed measure of a slot at one context: the one of its engine version of today, else the last one."""
    found = [m for m in side["slot"].get("speed") or [] if m["context"] == context]
    return next((m for m in found if m["engine"] == side["engine"]), found[-1] if found else None)


def compare_sources(data: dict) -> list[str]:
    block, out = data["drivers"]["compare"], []
    for q in block["quality"]:
        out += q["sources"]
    for side in compare_picks(data).values():
        out += sources_of(speed_at(side, block["context"]) or {})
    return list(dict.fromkeys(out))


def compare_problems(data: dict, root: Path) -> list[str]:
    """The area names slots that have weights, and each of its measures has a value for each side."""
    block = data["drivers"].get("compare")
    if not block:
        return []
    out, drivers_by_id = [], {d["id"]: d for d in data["drivers"]["list"]}
    out += [f"compare: has no {k}" for k in ("title", "context", "picks", "quality") if not block.get(k)]
    for key, pick in (block.get("picks") or {}).items():
        slot = (drivers_by_id.get(pick.get("driver")) or {}).get("slots", {}).get(pick.get("slot")) or {}
        out += [f"compare pick {key!r}: has no name"] if not pick.get("name") else []
        out += [f"compare pick {key!r}: no slot with weights for driver {pick.get('driver')!r}, slot {pick.get('slot')!r}"] if not slot.get("weights") else []
    if out:
        return out
    for row in block["quality"]:
        where = f"compare quality {row.get('measure')!r}"
        out += [f"{where}: has no {k}" for k in ("measure", "sources") if not row.get(k)]
        out += [f"{where}: has no value for {k}" for k in block["picks"] if row.get(k) in (None, "")]
        out += missing(where, row.get("sources") or [], root)
        out += part_problems(where, row, block["picks"])
    return out


def html_compare(data: dict) -> str:
    """One area for slots of different drivers: who is compared, quality and thinking, speed, memory, then every number."""
    area, sides = data["drivers"]["compare"], compare_picks(data)
    context = area["context"]
    refs = {path: i for i, path in enumerate(compare_sources(data), 1)}
    who = '<ul class="legend sides">\n' + "\n".join(
        f"<li>{s['label']}<span>{stack.code(s['slot']['name'])} · {stack.code(s['engine'])} · effort {stack.code('`' + str(s['slot']['effort']['value']) + '`')}"
        + (f" · quality tests on {stack.code(s['tested'])}" if s["tested"] else "") + "</span></li>" for s in sides.values()) + "\n</ul>"
    intro = (f'<p class="s-note">{stack.code(area["note"])}</p>\n' if area.get("note") else "") + who
    figures = [f for f in (measure_chart(q, sides) for q in area["quality"]) if f]
    quality = '<div class="charts">\n' + "\n".join(figures) + "\n</div>"

    measures = {k: speed_at(s, context) for k, s in sides.items()}
    said = "; ".join(f"{sides[k]['short']}: {m['engine']}, effort {m['effort']}" for k, m in measures.items() if m)
    speed = []
    for field, title, unit_name, better in SPEED_PARTS:
        rows, values = [], {k: number(m[field]) if m else None for k, m in measures.items()}
        for k, s in sides.items():
            text = f"{num(measures[k][field])} {unit_name}" if values[k] is not None else NO_RECORD
            rows.append({"label": s["label"], "cls": s["cls"], "text": text, "tip": f"{s['name']}: {text}", "segs": [(values[k], "")] if values[k] is not None else []})
        speed.append(charts.bars(f"{title} at {context}, {unit_name} ({better})", rows, max([v for v in values.values() if v] or [1]), sub=said))
    rows, ram = [], ram_gb(data)
    for s in sides.values():
        disk, ngram, memory = s["pack"]["disk"], s["pack"].get("ngram") or 0, s["memory"]
        text = f"{num(memory)} GB ({s['engine']})" if memory else NO_RECORD
        rows.append({"label": f"{s['label']} memory", "cls": s["cls"], "segs": [(memory, "")] if memory else [], "text": text, "tip": f"{s['name']}. Memory after load: {text}"})
        part = f", {num(ngram)} GB of it n-gram table" if ngram else ""
        rows.append({"label": "disk", "cls": s["cls"], "segs": [(disk - ngram, "soft"), (ngram, "soft hatch")], "text": unit(disk, "GB"),
                     "tip": f"{s['name']}. Disk: {unit(disk, 'GB')}{part}"})
    top = max([ram or 0] + [sum(v for v, _ in r["segs"]) for r in rows])
    size = charts.bars("Memory after load and size on disk, GB", rows, top or 1, sub=SIZE_NOTE, ref=(ram, f"{num(ram)} GB of RAM") if ram else None, marks=[(0, "0")])

    head = '<th scope="col">Measure</th>' + "".join(f'<th scope="col" class="num">{s["label"]}<small>{stack.code(s["slot"]["name"])}</small></th>' for s in sides.values()) + '<th scope="col">Source</th>'
    body = []
    for q in area["quality"]:
        body.append(f'<tr><td class="txt">{stack.code(q["measure"])}</td>' + "".join(f'<td class="num">{muted(num(q[k]))}</td>' for k in sides)
                    + f'<td class="src">{ref_links(q["sources"], refs)}</td></tr>')
        for part in q.get("parts") or []:
            cells = "".join(f'<td class="num">{muted(num(part.get(k, q[k])))}</td>' for k in sides)
            body.append(f'<tr class="part"><td class="txt">{html.escape(part["name"])}, of {num(part["of"])}</td>{cells}<td class="src"></td></tr>')
    for field, title, unit_name, _ in SPEED_PARTS:
        cells = "".join(f'<td class="num">{num(m[field])} {unit_name}<small>{html.escape(m["engine"])}, effort {html.escape(str(m["effort"]))}</small></td>' if m
                        else f'<td class="num">{muted(NO_RECORD)}</td>' for m in measures.values())
        paths = list(dict.fromkeys(p for m in measures.values() if m for p in sources_of(m)))
        body.append(f'<tr><td class="txt">{title} at {context}</td>{cells}<td class="src">{ref_links(paths, refs)}</td></tr>')
    stack_link = '<a href="#model-stack" title="The packs are in the section Full stack">stack</a>'
    body.append('<tr><td class="txt">Memory after load</td>' + "".join(
        f'<td class="num">{num(s["memory"])} GB<small>{html.escape(s["engine"])}</small></td>' if s["memory"] else f'<td class="num">{muted(NO_RECORD)}</td>'
        for s in sides.values()) + f'<td class="src">{stack_link}</td></tr>')
    body.append('<tr><td class="txt">Size on disk</td>' + "".join(f'<td class="num">{unit(s["pack"]["disk"], "GB")}</td>' for s in sides.values())
                + f'<td class="src">{stack_link}</td></tr>')
    text = "".join(f'\n<p class="foot-note">{stack.code(q["measure"])}: {stack.code(q["note"])}</p>' for q in area["quality"] if q.get("note"))
    sources = '\n<h4>Sources of the numbers</h4>\n<ol class="sources">\n' + "\n".join(f"<li>{link(p, f'`{p}`')}</li>" for p in refs) + "\n</ol>"
    return block("compare", area["title"], "\n".join([
        intro, '<h3 id="compare-quality">Quality and thinking</h3>', quality, f'<h3 id="compare-speed">Speed at {context}</h3>',
        '<div class="charts">\n' + "\n".join(speed) + "\n</div>", '<h3 id="compare-size">Memory and disk</h3>', size,
        '<h3 id="compare-numbers">Every number</h3>', table(head, body) + text + sources]))


def short_name(driver: dict) -> str:
    """"Flash-Next (Qwen3.8-Flash-Next 125B-A6B)" is "Flash-Next" in the menu."""
    return driver["name"].split(" (")[0]


def html_page(data: dict) -> str:
    """The page without the two blocks of stack.py."""
    info, machine = data["drivers"], data["catalog"]["machine"]
    side = [("compare", "Side by side")] if info.get("compare") else []
    menu = [("slots", "Overview"), *side, *((d["id"], short_name(d)) for d in info["list"]), ("model-stack", "Full stack")]
    toc = '<nav class="toc" aria-label="Sections">' + "".join(f'<a href="#{name}">{stack.code(title)}</a>' for name, title in menu) + "</nav>"
    overview = html_matrix(data) + number_note(data) + "\n<h3>How to read the page</h3>\n" + COLOR_NOTE + SPEED_NOTE + QUALITY_NOTE.rstrip("\n")
    # The notes, the names of the measures and the labels of the links come from the data file, which adds a number to a slot.
    areas = [block("slots", "The four slots of each driver", overview), *([html_compare(data)] if info.get("compare") else []),
             *(html_driver(d, data) for d in info["list"])]
    body = letters("\n".join(areas), data)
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
    <p class="sub">A driver is a main model of this machine. Each driver has four slots: o, c, u and uc. A slot is one set of weights, or a recorded reason why it is empty. The machine serves one model at a time.</p>
  </div>
  <button class="theme" id="themeBtn" type="button">theme: auto</button>
</header>
<main>
{toc}
{body}
</main>
<footer>Results from this rig, not vendor numbers. Updated {info["updated"]}.</footer>
</div>
{THEME}
</body>
</html>
"""


def framed(doc: str) -> str:
    """The page inside the common frame of the public pages."""
    return page_frame.render(doc, PAGE, page_frame.load(), True)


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
             (f"reports/{PAGE}", page, framed(stack.render(html_page(data), data["pages"][PAGE], data["catalog"])))]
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
