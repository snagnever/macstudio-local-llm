#!/usr/bin/env python3
"""Compare the model weights on the rig with their records. Read-only: it never deletes or changes a file.

usage: rig_weights_check.py [--home DIR] [--weights FILE] [--manifest FILE] [--keep FILE]

Run it on the rig, in a checkout with the current records. From the MacBook:
  ssh vitor@mac-studio 'cd ~/LocalProjects/macstudio-local-llm && python3 tools/scripts/rig_weights_check.py'

The records are rig-weights.tsv and rig-drivers/manifest.tsv. The rules are in AGENTS.md, "Weights on the rig: folders
and record". The report lists: weights on disk with no record, recorded weights that are not on disk, weights marked
can-delete, and the other recorded weights. can-delete is not permission: only the user approves a deletion.

A row covers its path and everything below it, so another quant in a recorded folder shows only as a different size.
Not listed: the models of applications (LM Studio, Chrome, Ollama, the Whisper cache of a project) and the engine KV
caches.
Exit 0: records and disk agree. 1: a weight has no record, or a recorded weight is not on disk. 2: the check could not
run. 3: they agree in the folders that were read, but the check could not read all of them.
Python 3.9, stdlib only: the rig runs it with /usr/bin/python3.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.join(HERE, "../../.claude/skills/rig-disk-cleanup")
sys.path.insert(0, os.path.join(SKILL, "scripts"))
import rdc  # noqa: E402

COLUMNS = ["state", "since", "path", "repository", "revision", "quant", "GB", "campaign", "reason"]
STATES = ("testing", "keep", "can-delete")
DRIVERS = "rig-drivers"
STORES = [DRIVERS, ".cache/huggingface/hub", ".cache/hf-keep", ".cache/local-llms"]
# AGENTS.md allows no weights here, so a weight here has no record.
FORBIDDEN = ["Downloads", "LocalProjects"]
APPLICATIONS = [".lmstudio"]
SKIP = {".git", "node_modules", "__pycache__", ".venv", "venv", "site-packages"}
# Files that a tool downloads for itself inside a project folder: the packages of uv and the models of Whisper.
TOOL_CACHE = re.compile(r"/\.cache/(uv|whisper)$")
WEIGHT = re.compile(r"\.(gguf|safetensors|npz|imatrix|pt|pth)$|^(ngram_table|pytorch_model.*|weight)\.bin$|^imatrix.*\.dat$")
SINGLE = re.compile(r"\.(gguf|npz|imatrix|dat)$")  # one weight for each file; the other formats are one pack per folder
SHARD = re.compile(r"-\d{5}-of-(\d{5})")
# A blob that no snapshot names, or a partial download, has no file name to judge by. This size separates weights from
# tokenizers and configuration files.
UNNAMED_MIN = 50_000_000


class RecordError(Exception):
    pass


def lines(path: str) -> list:
    """[(line number, columns)] without comments and blank lines."""
    try:
        with open(path, encoding="utf-8") as fh:
            return [(n, l.rstrip("\n").split("\t")) for n, l in enumerate(fh, 1) if l.strip() and not l.startswith("#")]
    except OSError as e:
        raise RecordError("cannot read the record: %s" % e)


def load_weights(path: str) -> list:
    rows, seen = [], set()
    data = lines(path)
    if not data or data[0][1] != COLUMNS:
        raise RecordError("%s: the header must be: %s" % (path, " ".join(COLUMNS)))
    for n, cols in data[1:]:
        where = "%s:%d: " % (path, n)
        if len(cols) != len(COLUMNS):
            raise RecordError(where + "%d columns, expected %d" % (len(cols), len(COLUMNS)))
        row = dict(zip(COLUMNS, cols))
        if row["state"] not in STATES:
            raise RecordError(where + "unknown state: " + row["state"])
        p = os.path.normpath(row["path"])
        if not row["path"] or p == "." or os.path.isabs(p) or p.split(os.sep)[0] in ("..", "~"):
            raise RecordError(where + "the path must be relative to the home folder: " + row["path"])
        if p in seen:
            raise RecordError(where + "a second row for " + p)
        seen.add(p)
        rows.append(dict(row, path=p))
    return rows


def load_manifest(path: str) -> list:
    """Paths of the driver files, relative to the home."""
    out = []
    for n, cols in lines(path):
        if len(cols) != 4:
            raise RecordError("%s:%d: %d columns, expected 4" % (path, n, len(cols)))
        out.append(DRIVERS + "/" + cols[0])
    if not out:
        raise RecordError("%s: no driver files" % path)
    return out


def under(path: str, folder: str) -> bool:
    return path == folder or path.startswith(folder.rstrip("/") + "/")


def scan(home: str, extra: list) -> tuple:
    """({real path: names relative to the home}, [what could not be read]). A link and its target are one file."""
    names, problems = {}, []
    real_stores = [os.path.realpath(os.path.join(home, s)) for s in STORES + APPLICATIONS]

    def add(path: str) -> None:
        if os.path.isfile(path):  # False for a broken link
            names.setdefault(os.path.realpath(path), set()).add(os.path.relpath(path, home))

    def failed(e: OSError) -> None:
        if not isinstance(e, FileNotFoundError):
            problems.append("%s: %s" % (os.path.relpath(e.filename, home), e.strerror))

    for rel in STORES + FORBIDDEN + extra:
        top = os.path.join(home, rel)
        if os.path.isfile(top):
            add(top)
            continue
        for d, dirs, files in os.walk(top, onerror=failed):
            if rel in FORBIDDEN:
                dirs[:] = [x for x in dirs if x not in SKIP and not rdc.RUN_CACHE.search(os.path.join(d, x))
                           and not TOOL_CACHE.search(os.path.join(d, x))]
            else:
                for x in dirs:
                    p = os.path.join(d, x)
                    if os.path.islink(p) and not any(under(os.path.realpath(p), s) for s in real_stores):
                        problems.append("%s: a link to %s, which is not scanned" % (os.path.relpath(p, home),
                                                                                   os.path.realpath(p)))
            for f in files:
                add(os.path.join(d, f))
    return names, sorted(set(problems))


def is_weight(names: set, size: int) -> bool:
    # A dataset is not a weight. In the shared layout its blobs are in the same folder as the blobs of the models.
    if any(part.startswith(("datasets--", "spaces--")) for n in names for part in n.split("/")):
        return False
    base = [os.path.basename(n) for n in names]
    named = [b for b in base if not rdc.HEX64.match(b)]
    if any(WEIGHT.search(b) for b in named):
        return True
    return size >= UNNAMED_MIN and (not named or any(b.endswith(".incomplete") for b in named))


def is_kv_cache(path: str) -> bool:
    """True for a KV cache entry of oMLX. It is a .safetensors file, and only its header tells it from a weight."""
    try:
        with open(path, "rb") as fh:
            size = int.from_bytes(fh.read(8), "little")  # the format starts with the size of its JSON header
            return b'"omlx_cache_format_version"' in fh.read(min(size, 1 << 20))
    except OSError:
        return False


def unit(names: set) -> str:
    """The path that a new row would name: the model folder of a hub, a pack folder, or one file."""
    found = []
    for n in names:
        parts = n.split("/")
        model = next((i for i, p in enumerate(parts) if p.startswith("models--")), None)
        if model is not None:
            found.append((0, "/".join(parts[:model + 1])))
        elif SINGLE.search(n) or not WEIGHT.search(parts[-1]):
            found.append((1, SHARD.sub(r"-*-of-\1", n)))
        else:
            found.append((1, os.path.dirname(n)))
    return min(found)[1]


def check(home: str, rows: list, manifest: list, keep: list) -> dict:
    """The report as data. Sizes are allocated bytes."""
    names, problems = scan(home, [r["path"] for r in rows])
    drivers_root = os.path.realpath(os.path.join(home, DRIVERS))
    applications = [os.path.realpath(os.path.join(home, a)) for a in APPLICATIONS]
    ids = {}
    for real in names:
        try:
            st = os.stat(real)
        except OSError:  # deleted during the scan
            continue
        ids[real] = (st.st_dev, st.st_ino)
    driver_ids = {i for real, i in ids.items() if under(real, drivers_root)}
    in_manifest, row_paths = set(manifest), {r["path"] for r in rows}
    sizes, has_driver_link, no_record = {}, set(), {}
    for real in ids:
        own, size = names[real], rdc.file_size(real)
        in_drivers = under(real, drivers_root)
        # The rows that cover this file: its own path or a folder above it.
        covering = {p for p in row_paths if any(under(n, p) for n in own)}
        if not is_weight(own, size) and not covering & own:
            continue
        if any(n.endswith(".safetensors") for n in own) and is_kv_cache(real):
            continue
        if in_drivers or ids[real] in driver_ids:
            has_driver_link |= covering
            if not in_drivers or own & in_manifest:
                continue
            own, covering = {n for n in own if under(n, DRIVERS)} or own, set()
        for p in covering:
            sizes[p] = sizes.get(p, 0) + size
        if not covering and not any(under(real, a) for a in applications):
            u = no_record.setdefault(unit(own), [0, 0])
            u[0] += 1
            u[1] += size
    missing, can_delete, recorded = [], [], []
    for r in rows:
        if r["path"] in sizes:
            r = dict(r, size=sizes[r["path"]], hold=rdc.keep_reason(os.path.join(home, r["path"]), home, keep))
            (can_delete if r["state"] == "can-delete" else recorded).append(r)
        elif r["path"] in has_driver_link:
            missing.append((r["path"], r["state"], "only links to ~/rig-drivers, which need no row"))
        elif os.path.exists(os.path.join(home, r["path"])):
            missing.append((r["path"], r["state"], "the path exists, but it holds no weight file"))
        else:
            missing.append((r["path"], r["state"], "the path does not exist"))
    folders = {}
    for m in manifest:
        total = folders.setdefault(os.path.dirname(m), [0, 0])
        total[0] += not os.path.isfile(os.path.join(home, m))
        total[1] += 1
    missing += [(f, "driver", "%d of %d files of manifest.tsv are missing" % (gone, n))
                for f, (gone, n) in folders.items() if gone]
    return dict(no_record=sorted(((p, n, s) for p, (n, s) in no_record.items()), key=lambda x: (-x[2], x[0])),
                missing=missing, can_delete=can_delete, recorded=recorded, drivers=len(manifest), problems=problems)


def gb(n: int) -> str:
    return "%.2f" % (n / 1e9)  # AGENTS.md: a GB is 1e9 bytes


def table(title: str, head: list, rows: list) -> list:
    out = ["## %s: %d" % (title, len(rows)), ""]
    if rows:
        out += ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
        out += ["| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in rows] + [""]
    return out


def render(r: dict) -> str:
    out = ["# Weights on %s, %s" % (rdc.host(), time.strftime("%Y-%m-%d %H:%M")), "",
           "Paths are relative to the home folder. This program deletes nothing.", ""]
    out += table("On disk, with no record", ["Path", "Files", "GB on disk"],
                 [(p, n, gb(s)) for p, n, s in r["no_record"]])
    out += table("Recorded, not on disk", ["Path", "State", "Why"], r["missing"])
    out += table("Marked can-delete (only the user approves a deletion)",
                 ["Path", "GB on disk", "Reason in the record", "Protection"],
                 [(x["path"], gb(x["size"]), x["reason"],
                   "disk_delete.py refuses it: " + x["hold"] if x["hold"] else "none") for x in r["can_delete"]])
    out += table("Recorded and on disk", ["Path", "State", "GB on disk", "GB in the record", "Campaign"],
                 [(x["path"], x["state"], gb(x["size"]), x["GB"], x["campaign"]) for x in r["recorded"]])
    out += ["Files in the manifest of the official drivers: %d." % r["drivers"]]
    if r["problems"]:
        out += ["", "## Not checked: %d" % len(r["problems"]), ""] + ["- " + p for p in r["problems"]]
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--home", default=os.path.expanduser("~"))
    ap.add_argument("--weights", default=os.path.join(HERE, "rig-weights.tsv"))
    ap.add_argument("--manifest", default=os.path.join(HERE, "rig-drivers/manifest.tsv"))
    ap.add_argument("--keep", default=os.path.join(SKILL, "keep.txt"), help="keep file of the rig-disk-cleanup skill")
    a = ap.parse_args(argv)
    home = os.path.abspath(a.home)
    try:
        rows, manifest = load_weights(a.weights), load_manifest(a.manifest)
        if not os.path.isdir(os.path.join(home, DRIVERS)):
            raise RecordError("%s has no %s folder: run this program on the rig" % (home, DRIVERS))
    except RecordError as e:
        print("rig_weights_check: %s" % e, file=sys.stderr)
        return 2
    report = check(home, rows, manifest, rdc.driver_keep(home, a.manifest) + rdc.load_keep(a.keep))
    print(render(report))
    if report["no_record"] or report["missing"]:
        return 1
    return 3 if report["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
