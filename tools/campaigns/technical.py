"""The technical details of the live page of the rig, from tools/reports/stacks.yaml: the computer, the engines and the packs of
the official slots. A slot has the name that its server reports, such as `flashnext-concise`."""

from __future__ import annotations

import math
from datetime import date
from pathlib import Path

import yaml

SOURCE = "tools/reports/stacks.yaml"
RATES = ("read", "cached", "write")


def _plain(value: object) -> str | None:
    return None if value is None else str(value).replace("`", "")


def _amount(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0


def _prices(arch: str, model: dict) -> list[dict]:
    """The dated API prices of a model, in US$ for each million tokens, the oldest first."""
    rows = []
    for row in model.get("api") or []:
        try:
            day = date.fromisoformat(str(row.get("as_of"))).isoformat()
        except ValueError:
            raise ValueError(f"api of {arch}: as_of must be a date, such as 2026-12-30: {row}") from None
        if wrong := [rate for rate in RATES if not _amount(row.get(rate))]:
            raise ValueError(f"api of {arch}: {', '.join(wrong)} must be a number, zero or more: {row}")
        if not row.get("provider"):
            raise ValueError(f"api of {arch}: a price needs its provider: {row}")
        similar = row.get("similar") is True
        if similar and not row.get("name"):
            raise ValueError(f"api of {arch}: a similar model needs its name: {row}")
        rows.append({"as_of": day, "provider": row["provider"], **{rate: row[rate] for rate in RATES}, "similar": similar, "name": row.get("name")})
    return sorted(rows, key=lambda row: row["as_of"])


def _energy(price: object) -> dict | None:
    """The default price of the electricity of the rig, in US$ for each kWh. The live page gets no other word of the note."""
    if price is None:
        return None
    if not isinstance(price, dict) or not _amount(price.get("usd_per_kwh")):
        raise ValueError(f"catalog.energy: usd_per_kwh must be a number, zero or more: {price}")
    return {"usd_per_kwh": price["usd_per_kwh"], "without_taxes": "without taxes" in str(price.get("note") or "")}


def _slot(slot: dict, catalog: dict, prices: dict) -> dict:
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
        "api": prices[pack["arch"]],
    }


def technical(root: Path) -> dict | None:
    """None when the repository has no catalog. A slot that names an unknown pack is a KeyError with its name."""
    path = root / SOURCE
    if not path.exists():
        return None
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    catalog = data["catalog"]
    prices = {arch: _prices(arch, model) for arch, model in catalog["models"].items()}
    slots = {f"{driver['id']}-{name.replace('_', '-')}": _slot(slot, catalog, prices)
             for driver in data["drivers"]["list"] for name, slot in driver["slots"].items() if "weights" in slot}
    return {"computer": catalog.get("computer") or {}, "engines": catalog.get("engines") or {}, "models": slots,
            "energy": _energy(catalog.get("energy"))}
