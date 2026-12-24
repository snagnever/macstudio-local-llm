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


def packs(driver: dict) -> list[tuple[str, dict]]:
    """The slots of a driver that have weights, then its rollback driver."""
    out = [(kind, slot) for kind, slot in driver["slots"].items() if slot.get("weights")]
    return out + ([("rollback", driver["rollback"])] if driver.get("rollback") else [])


def draft_id(slot: dict, catalog: dict) -> str:
    return slot.get("draft") or catalog["weights"].get(slot["weights"], {}).get("draft", "not recorded")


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
