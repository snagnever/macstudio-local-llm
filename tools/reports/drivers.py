# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Write the tables of docs/official-drivers.md from the `drivers` block of tools/reports/stacks.yaml.

usage: uv run tools/reports/drivers.py            write the tables between the `drivers:` markers of the document
       uv run tools/reports/drivers.py --check    exit 1 if the document is stale

A slot names a pack of `catalog.weights`, so its repository, revision, quantization, size and memory are written once.
A value that no record states is written as "not recorded", never guessed.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = HERE / "stacks.yaml"
MANIFEST = ROOT / "tools/scripts/rig-drivers/manifest.tsv"
DOC = ROOT / "docs/official-drivers.md"
SLOT_HEAD = ["Slot", "Model and version", "Quantization", "Engine", "Disk", "Memory"]
SPEED_HEAD = ["Slot", "Context", "Cold prefill", "Cold first token", "Decode", "Engine and effort", "Source"]
MEASURE = ("context", "prefill_tps", "cold_ttft_s", "decode_tps", "engine", "effort", "source")
NO_RECORD = "not recorded"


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
    out += [f"{where}: has no {k}" for k in ("name", "launch", "port") if not slot.get(k)]
    for key in ("effort", "sampling"):
        value = slot.get(key)
        if not (isinstance(value, dict) and value.get("value") and value.get("origin")):
            out.append(f"{where}: {key} needs value and origin")
    for m in slot.get("speed") or []:
        out += [f"{where}: speed measure has no {k}" for k in MEASURE if m.get(k) in (None, "")]
        out += missing(where, [m.get("source")], root)
    return out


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
    """The revisions of the weights, LoRA and draft of every slot and rollback driver."""
    catalog, out = data["catalog"], set()
    for driver in data["drivers"]["list"]:
        for _, slot in packs(driver):
            out.add(catalog["weights"][slot["weights"]]["rev"])
            texts = (catalog["lora"].get(slot.get("lora"), ""), catalog["draft"].get(draft_id(slot, catalog), ""))
            out.update(rev for text in texts for rev in re.findall(r"@ `([0-9a-f]{7,40})`", text))
    return out


def manifest_revisions(path: Path) -> set[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return {line.split("\t")[2] for line in lines if line.strip() and not line.startswith("#")}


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
    return f"{k['n']}. {k['label']}"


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
    detail = [f"launch `{slot['launch']}`", f"port {slot['port']}", f"effort {sourced(slot['effort'])}", sampling,
              f"context {driver['context']}", f"draft {catalog['draft'].get(draft_id(slot, catalog), draft_id(slot, catalog))}"]
    detail += [lora] if lora and lora not in catalog["lora"] else []
    tags = [text for key, text in (("daily", "daily driver"), ("no_safety", "no safety")) if slot.get(key)]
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
        label = slot_label(kind, data)
        for m in slot.get("speed") or []:
            engine = f"{m['engine']}, effort `{m['effort']}`" + (f", {m['note']}" if m.get("note") else "")
            rows.append({"slot": label, "context": m["context"], "prefill": unit(m["prefill_tps"], "tok/s"),
                         "ttft": unit(m["cold_ttft_s"], "s"), "decode": unit(m["decode_tps"], "tok/s"), "engine": engine, "source": m["source"]})
        if not slot.get("speed"):
            rows.append({"slot": label, "context": "—", **dict.fromkeys(("prefill", "ttft", "decode"), NO_RECORD), "engine": "—", "source": "—"})
    return rows


def quality_table(driver: dict, data: dict) -> tuple[list[str], list[list[str]]]:
    """Header and rows: one column per slot that has weights."""
    kinds = [k for k in data["drivers"]["kinds"] if driver["slots"][k].get("weights")]
    head = ["Measure", *(slot_label(k, data) for k in kinds), "Source"]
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


def doc_blocks(data: dict) -> dict[str, str]:
    """The Markdown of each marker of the document."""
    kinds = data["drivers"]["kinds"]
    out = {"kinds": md_table(["Slot", "Purpose"], [[slot_label(k, data), v["purpose"]] for k, v in kinds.items()])}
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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    check = ap.parse_args(argv).check
    data = yaml.safe_load(DATA.read_text(encoding="utf-8"))
    errors = problems(data, ROOT)
    if errors:
        print("\n".join(f"error: {e}" for e in errors), file=sys.stderr)
        return 1
    old = DOC.read_text(encoding="utf-8")
    new = write_doc(old, doc_blocks(data))
    if new != old and check:
        print("error: docs/official-drivers.md is stale; run: uv run tools/reports/drivers.py", file=sys.stderr)
        return 1
    if new != old:
        DOC.write_text(new, encoding="utf-8")
    print(f"docs/official-drivers.md: {'updated' if new != old else 'current'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
