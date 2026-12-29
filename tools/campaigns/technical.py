"""The technical details of the live page of the rig, from tools/reports/stacks.yaml: the computer, the engines and the packs of
the official slots. A slot has the name that its server reports, such as `flashnext-concise`."""

from __future__ import annotations

from pathlib import Path

import yaml

SOURCE = "tools/reports/stacks.yaml"


def _plain(value: object) -> str | None:
    return None if value is None else str(value).replace("`", "")


def _slot(slot: dict, catalog: dict) -> dict:
    pack = catalog["weights"][slot["weights"]]
    model = catalog["models"][pack["arch"]]
    draft, lora = pack.get("draft"), slot.get("lora")
    return {
        "name": _plain(slot["name"]),
        "base": model["name"], "base_repo": model["repo"], "maker": model["maker"], "tune": pack["tune"],
        "total": model["total"], "active": model.get("active"), "extra": model.get("extra"), "layers": model.get("layers"),
        "experts": model.get("experts"), "experts_active": model.get("experts_active"),
        "context": model.get("context"), "license": model.get("license"),
        "repo": pack["repo"], "rev": pack.get("rev"), "quant": _plain(pack["quant"]),
        "draft": _plain(catalog["draft"].get(draft, draft)), "lora": _plain(catalog["lora"].get(lora, lora)),
        "disk": pack["disk"], "ngram": pack.get("ngram"),
        "memory": pack["memory"] if isinstance(pack["memory"], dict) else {},
        "effort": _plain(slot["effort"]["value"]), "sampling": _plain(slot["sampling"]["value"]),
    }


def technical(root: Path) -> dict | None:
    """None when the repository has no catalog. A slot that names an unknown pack is a KeyError with its name."""
    path = root / SOURCE
    if not path.exists():
        return None
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    catalog = data["catalog"]
    slots = {f"{driver['id']}-{name.replace('_', '-')}": _slot(slot, catalog)
             for driver in data["drivers"]["list"] for name, slot in driver["slots"].items() if "weights" in slot}
    return {"computer": catalog.get("computer") or {}, "engines": catalog.get("engines") or {}, "models": slots}
