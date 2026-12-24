# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Check the data of the official drivers: the `drivers` block of tools/reports/stacks.yaml.

A slot names a pack of `catalog.weights`, so its repository, revision, quantization, size and memory are written once.
A value that no record states is written as "not recorded", never guessed.
"""
from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = HERE / "stacks.yaml"
MANIFEST = ROOT / "tools/scripts/rig-drivers/manifest.tsv"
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
