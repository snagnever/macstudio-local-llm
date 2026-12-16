#!/usr/bin/env python3
"""Stage P (user request, 2026-12-15): the per-language candidate order of the Longtail-SWE sample. Python 3.9.

usage: longtail_sample.py <dataset dir> [--out FILE]
  <dataset dir> holds one folder per task with its task.toml (harbor datasets download of longtail-swe 1.1.0).
  Keeps the tasks of split "hard", drops the excluded languages (Elixir, Julia: they fail under Rosetta), and
  orders the tasks of each language by md5('42' || instance_id), ascending. The quota of each language is fixed
  below. The output JSON holds {"quotas", "excluded_languages", "order": {language: [instance_id, ...]}}.
The triage (oracle) walks each language's order until the quota is full; longtail_triage.py does that.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

QUOTAS = {"Scala": 7, "F#": 6, "Dart": 6, "Haskell": 6, "R": 5, "Swift": 5, "Clojure": 5, "Lua": 5,
          "OCaml": 5, "Kotlin": 5, "Erlang": 5}
EXCLUDED = ("Elixir", "Julia")
SEED = "42"


def metadata(toml_text):
    """The [metadata] string fields of a task.toml (tomllib is not in Python 3.9)."""
    m = re.search(r"^\[metadata\]\s*$(.*?)(?=^\[|\Z)", toml_text, re.M | re.S)
    if not m:
        return {}
    return dict(re.findall(r'^(\w+)\s*=\s*"([^"]*)"\s*$', m.group(1), re.M))


def order_key(instance_id):
    return hashlib.md5((SEED + instance_id).encode()).hexdigest()


def build(dataset):
    by_lang = {}
    for toml in sorted(Path(dataset).glob("*/task.toml")):
        md = metadata(toml.read_text())
        if md.get("split") != "hard" or md.get("language") in EXCLUDED:
            continue
        by_lang.setdefault(md["language"], []).append(md["instance_id"])
    unknown = sorted(set(by_lang) - set(QUOTAS))
    if unknown:
        raise SystemExit(f"longtail_sample: languages without a quota: {unknown}")
    order = {lang: sorted(ids, key=order_key) for lang, ids in sorted(by_lang.items())}
    return {"seed": SEED, "quotas": QUOTAS, "excluded_languages": list(EXCLUDED),
            "n_candidates": sum(len(v) for v in order.values()), "order": order}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    res = build(a.dataset)
    text = json.dumps(res, indent=1)
    if a.out:
        Path(a.out).write_text(text + "\n")
    for lang, ids in res["order"].items():
        print(f"{lang}: {len(ids)} candidates, quota {res['quotas'][lang]}", file=sys.stderr)
    print(f"total candidates: {res['n_candidates']}", file=sys.stderr)
    if not a.out:
        print(text)


if __name__ == "__main__":
    main()
