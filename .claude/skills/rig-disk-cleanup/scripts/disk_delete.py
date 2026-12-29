#!/usr/bin/env python3
"""Delete the candidates a scan listed, by code. Dry run unless --do. Python 3.9, stdlib only.

usage: disk_delete.py --scan scan.json CODE [CODE ...] [--do] [--max-age-h 6] [--keep FILE] [--home DIR] [--no-proc]

Checks again before each deletion, and refuses the code when one fails:
  * the scan is from this host and younger than --max-age-h;
  * the code is A or M (never N), the path still exists, and it is under ~/.cache, ~/.local/share, ~/.local/opt,
    ~/.lmstudio or ~/.ollama (Docker Desktop data is never deleted here); an engine cache must instead be a run's
    cache folder (bench/<campaign>/logs/{omlx,mtplx}/<run>/) or a default engine cache in the home, and not live;
    a recording must be of a campaign that does not run and does not hold the rig;
  * the path is not in the keep file, not an official driver (rig-drivers/manifest.tsv), and no running process
    or open file uses it now.
A Hugging Face model in the shared layout also loses the hub/blobs files that only it uses, with their .refs and
.lock files. Prints the free space before and after.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rdc  # noqa: E402

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRIVERS_MANIFEST = os.path.join(SKILL_DIR, "../../../tools/scripts/rig-drivers/manifest.tsv")


def check(c: dict, home: str, keep: list, cmds: list, opened: set) -> str:
    """Empty string when the candidate may be deleted, else the reason it may not. `home` is the real home
    (--home), never the scan file's field."""
    if c["category"] == "N":
        return "category N (keep)"
    if c["kind"] == "docker":
        return "Docker Desktop data: use Docker Desktop (Troubleshoot > Clean / Purge data)"
    if c["kind"] == "engine-cache":
        for p in c["paths"]:
            if not rdc.is_engine_cache(p, home):
                return "not an engine cache folder: " + p
            why = rdc.cache_hold(p, home, keep, cmds, opened) if os.path.isdir(p) else ""
            if why:
                return "%s (%s)" % (why, p)
        return "" if any(os.path.isdir(p) for p in c["paths"]) else "already gone"
    if c["kind"] == "recording":
        if os.path.dirname(os.path.realpath(c["path"])) != os.path.join(os.path.realpath(home), rdc.RECORDINGS):
            return "not the recording of a campaign: " + c["path"]
        return rdc.recording_hold(c["path"], home, keep, cmds, opened) if os.path.isdir(c["path"]) else "already gone"
    roots = [os.path.join(os.path.realpath(home), r) + "/" for r in rdc.DELETE_ROOTS]
    for p in [c["path"]] + c["paths"]:
        if not any(os.path.realpath(p).startswith(r) for r in roots):
            return "outside the allowed roots: " + p
    if c["kind"] != "orphan-blobs" and not os.path.lexists(c["path"]):
        return "already gone"
    why = rdc.keep_reason(c["path"], home, keep)
    if why:
        return "keep list: " + why
    use = rdc.in_use(c["path"], cmds, opened)
    if use:
        return use
    return ""


def remove(path: str) -> None:
    if os.path.islink(path) or os.path.isfile(path):
        os.unlink(path)
    elif os.path.isdir(path):
        shutil.rmtree(path)


def plan(c: dict, home: str) -> list:
    """Paths to delete for one candidate."""
    if c["kind"] == "orphan-blobs":
        paths = [p for p in c["paths"] if os.path.lexists(p)]
        return paths + [p + ext for p in paths for ext in (".refs", ".lock") if os.path.lexists(p + ext)]
    if c["kind"] == "engine-cache":
        paths = [p for p in c["paths"] if os.path.isdir(p)]
        # The engine expects its default folder: empty it instead of removing it.
        return [os.path.join(p, x) for p in paths for x in sorted(os.listdir(p))] if c["path"] in paths else paths
    paths = [c["path"]]
    if c["kind"] == "hf-model":
        for b in sorted(rdc.exclusive_shared_blobs([c["path"]], home)):
            paths += [b] + [b + ext for ext in (".refs", ".lock") if os.path.lexists(b + ext)]
    return paths


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scan", required=True)
    ap.add_argument("codes", nargs="+")
    ap.add_argument("--do", action="store_true", help="delete; without it, only print the plan")
    ap.add_argument("--max-age-h", type=float, default=6)
    ap.add_argument("--keep", default=os.path.join(SKILL_DIR, "keep.txt"))
    ap.add_argument("--drivers-manifest", default=DRIVERS_MANIFEST, help="manifest.tsv of the official drivers")
    ap.add_argument("--home", default=os.path.expanduser("~"), help="real home; the scan must match it")
    ap.add_argument("--no-proc", action="store_true", help="skip ps and lsof (tests)")
    a = ap.parse_args(argv)
    scan = json.load(open(a.scan, encoding="utf-8"))
    home = os.path.abspath(a.home)
    if os.path.realpath(scan["home"]) != os.path.realpath(home):
        print("refused: scan home %s is not %s" % (scan["home"], home))
        return 2
    if scan["host"] != rdc.host():
        print("refused: scan is from %s, this is %s" % (scan["host"], rdc.host()))
        return 2
    age_h = (rdc.now() - scan["time"]) / 3600
    if age_h > a.max_age_h:
        print("refused: scan is %.1f h old (limit %.1f h); scan again" % (age_h, a.max_age_h))
        return 2
    by_code = {c["code"]: c for c in scan["candidates"]}
    unknown = [x for x in a.codes if x not in by_code]
    if unknown:
        print("refused: unknown codes " + " ".join(unknown))
        return 2
    keep = rdc.driver_keep(home, a.drivers_manifest) + rdc.load_keep(a.keep)
    cmds, opened, _ = rdc.running(a.no_proc)
    free0, _ = rdc.disk_free(home)
    print("free before: " + rdc.gb(free0))
    rc, planned = 0, 0
    for code in a.codes:
        c = by_code[code]
        why = check(c, home, keep, cmds, opened)
        if why:
            print("%s SKIP %s — %s" % (code, c["path"].replace(home, "~"), why))
            rc = 1
            continue
        paths = plan(c, home)
        # Bytes the paths hold themselves: a shared-layout model counts only the blobs no other model uses.
        size = sum(rdc.tree(p)[0] for p in paths)
        planned += size
        print("%s %s %s (%s, %d paths)" % (code, "DELETE" if a.do else "would delete",
                                           c["path"].replace(home, "~"), rdc.gb(size), len(paths)))
        if a.do:
            for p in paths:
                remove(p)
    if not a.do:
        print("dry run: would free about %s; free would be about %s (APFS clones can free less)"
              % (rdc.gb(planned), rdc.gb(free0 + planned)))
        return rc
    free1, _ = rdc.disk_free(home)
    print("free after: %s (%+.1f GB)" % (rdc.gb(free1), (free1 - free0) / 2**30))
    return rc


if __name__ == "__main__":
    sys.exit(main())
