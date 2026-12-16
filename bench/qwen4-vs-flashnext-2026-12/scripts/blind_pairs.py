"""Build blind A/B pairs from two arms' specialist results.

usage: blind_pairs.py --a D --b D [--pack-a P] [--pack-b P] --seed 1209 --out results/specialist/pairs
                      --key logs/pairs-key.json

--a and --b are result roots laid out <task>/<pack>-r<n>/ (each run dir holds frame-*.png and check.json from
page_check.py). They may be the same root when --pack-a/--pack-b pick the arms. Runs are paired by task and
rep, in sorted order; a seeded coin (random.Random(seed)) decides which arm is A. Each pair-NN/{A,B}/ gets the
frames and a sanitized check.json (rubric results, console errors, frame names: no arm, pack or model names,
no source paths). Files:
  <out>/index.json           {pair_id: task}
  <out>/verdicts-user.json   {pair_id: ""} template for the user's blind verdicts
  <key>                      {pair_id: {"A": pack, "B": pack, "task": t, "rep": n}} (keep it out of git)
"""
from __future__ import annotations

import argparse
import json
import random
import re
import shutil
import sys
from pathlib import Path

RUN_DIR = re.compile(r"^(?P<pack>.+)-r(?P<rep>\d+)$")
KEEP = ("rubric", "console_errors", "frames")


def collect(root: Path, pack: str | None) -> dict:
    """{(task, rep): (pack, dir)} for the run dirs under root, optionally of one pack."""
    found = {}
    for task_dir in sorted(p for p in Path(root).iterdir() if p.is_dir() and p.name != "pairs"):
        for run in sorted(task_dir.iterdir()):
            m = RUN_DIR.match(run.name)
            if run.is_dir() and m and (pack is None or m.group("pack") == pack):
                found[(task_dir.name, int(m.group("rep")))] = (m.group("pack"), run)
    return found


def scrub(text: str, secrets: list) -> str:
    text = re.sub(r"file://[^\s\"',)]*/", "file:///", text)
    for s in sorted({s for s in secrets if s}, key=len, reverse=True):
        text = text.replace(s, "x")
    return text


def sanitized_check(src: Path, secrets: list) -> dict:
    data = json.loads(src.read_text())
    clean = {k: data[k] for k in KEEP if k in data}
    return json.loads(scrub(json.dumps(clean), secrets))


def copy_side(run: Path, dest: Path, secrets: list) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for frame in sorted(run.glob("frame-*.png")):
        shutil.copyfile(frame, dest / frame.name)
    check = run / "check.json"
    if check.is_file():
        (dest / "check.json").write_text(json.dumps(sanitized_check(check, secrets), indent=1) + "\n")


def build(a: Path, b: Path, pack_a, pack_b, seed: int, out: Path, key_path: Path) -> dict:
    ra, rb = collect(a, pack_a), collect(b, pack_b)
    keys = sorted(set(ra) & set(rb))
    rng = random.Random(seed)
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    key, index = {}, {}
    for n, (task, rep) in enumerate(keys, 1):
        pid = f"pair-{n:02d}"
        (pa, da), (pb, db) = ra[(task, rep)], rb[(task, rep)]
        flip = rng.random() < 0.5
        side = {"A": (pb, db), "B": (pa, da)} if flip else {"A": (pa, da), "B": (pb, db)}
        # Run dir names ("<pack>-r<n>") and source paths must not survive in copied text.
        secrets = [str(da), str(db), str(a), str(b), da.name, db.name]
        for letter, (_, run) in side.items():
            copy_side(run, out / pid / letter, secrets)
        key[pid] = {"A": side["A"][0], "B": side["B"][0], "task": task, "rep": rep}
        index[pid] = task
    (out / "index.json").write_text(json.dumps(index, indent=1) + "\n")
    (out / "verdicts-user.json").write_text(json.dumps({p: "" for p in index}, indent=1) + "\n")
    key_path = Path(key_path)
    key_path.parent.mkdir(parents=True, exist_ok=True)
    key_path.write_text(json.dumps(key, indent=1) + "\n")
    return key


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--a", required=True, type=Path)
    ap.add_argument("--b", required=True, type=Path)
    ap.add_argument("--pack-a")
    ap.add_argument("--pack-b")
    ap.add_argument("--seed", type=int, default=1209)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--key", required=True, type=Path)
    a = ap.parse_args(argv)
    key = build(a.a, a.b, a.pack_a, a.pack_b, a.seed, a.out, a.key)
    print(f"{len(key)} pairs -> {a.out}; key -> {a.key}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
