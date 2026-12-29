# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Write the common frame of every public page: the site bar, the metadata, the cover, the title and the contents.

usage: uv run tools/reports/page.py            write the frame of the pages that pages.yaml lists
       uv run tools/reports/page.py --check    exit 1 if a page is stale, or if pages.yaml and reports/ do not match

Data: tools/reports/pages.yaml.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = HERE / "pages.yaml"
INDEX = "index.html"
TEMPLATES = {"opencode-metrics.template.html": "opencode-metrics.html"}  # a template takes the frame of its page
CATEGORIES = {"speed": "engines and speed", "compare": "model comparison", "memory": "weights and memory",
              "agents": "agents and harnesses", "reference": "reference"}
LIMITS = {"title": 70, "summary": 200}
REQUIRED = ("frame", "category", "title", "summary", "date")
OPTIONAL = ("composition", "seed", "headline", "pinned", "historical", "card", "built_by", "toc")
COMPOSITIONS = 5


def load(path: Path = DATA) -> dict:
    """The data file. A page with no seed gets its name, so its cover stays the same."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    for name, p in data["pages"].items():
        p["date"] = str(p.get("date") or "")
        p["seed"] = p.get("seed") or name.removesuffix(".html")
    return data


def next_composition(category: str, pages: dict) -> int:
    """The composition after the one of the newest page of the category."""
    used = [(p["date"], p["composition"]) for p in pages.values() if p.get("category") == category and p.get("composition")]
    return max(used, key=lambda x: x[0])[1] % COMPOSITIONS + 1 if used else 1


def data_problems(data: dict, reports: Path) -> list[str]:
    """Pages of reports/ with no entry, entries with no page, and wrong or missing fields."""
    pages = data["pages"]
    names = {p.name for p in reports.glob("*.html")} - {INDEX, *TEMPLATES}
    out = [f"{n}: add it to {DATA.name}" for n in sorted(names - set(pages))]
    out += [f"{n}: in {DATA.name}, not in reports/" for n in sorted(set(pages) - names) if not pages[n].get("built_by")]
    for name, p in pages.items():
        out += [f"{name}: has no {k}" for k in REQUIRED if not p.get(k)]
        out += [f"{name}: unknown field {k!r}" for k in p if k not in REQUIRED + OPTIONAL]
        out += [f"{name}: {k} has {len(p[k])} characters, the limit is {n}" for k, n in LIMITS.items() if p.get(k) and len(p[k]) > n]
        if p.get("category") and p["category"] not in CATEGORIES:
            out.append(f"{name}: unknown category {p['category']!r}")
        elif not p.get("composition"):
            out.append(f"{name}: use composition: {next_composition(p.get('category'), pages)}, the next one of {p.get('category')}")
        elif p["composition"] not in range(1, COMPOSITIONS + 1):
            out.append(f"{name}: composition {p['composition']} is not from 1 to {COMPOSITIONS}")
        if p.get("frame") and p["frame"] not in ("full", "bar"):
            out.append(f"{name}: unknown frame {p['frame']!r}")
        if p["date"] and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])", p["date"]):
            out.append(f"{name}: date {p['date']!r} is not YYYY-MM-DD")
        if p.get("card") and not (reports / p["card"]).is_file():
            out.append(f"{name}: no file {p['card']}")
        if p.get("frame") == "full" and not p.get("headline"):
            out.append(f"{name}: a full page needs headline")
        if p.get("frame") == "bar" and p.get("headline"):
            out.append(f"{name}: headline is only for a full page")
    return out
