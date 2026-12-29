#!/usr/bin/env python3
"""List disk cleanup candidates on this Mac, with codes A (high), M (medium) and N (keep). Read-only.

usage: disk_scan.py [--home DIR] [--repo DIR] [--keep FILE] [--json OUT] [--min-gb 0.1] [--recent-days 14] [--no-proc]

Run it on the machine whose disk you want to clean. From the MacBook, for the rig:
  scp -rq .claude/skills/rig-disk-cleanup mac-studio:/tmp/rdc && ssh mac-studio python3 /tmp/rdc/scripts/disk_scan.py --json /tmp/rdc/scan.json

Candidates: Hugging Face models (both cache layouts), orphan blobs, stalled .incomplete downloads, prefix-cache and
hf-keep entries, Strata, LM Studio and Ollama models, runtimes under ~/.local/opt, the Docker Desktop data, tool
caches (~/.cache/*, ~/Library/Caches/*, Xcode DerivedData), and engine KV caches: the run folders of oMLX and MTPLX in
the repo and all its worktrees, and the default folders of mlx-serve, oMLX and ds4 in the home. Also the recordings of the
live page, ~/.local/share/rig-recordings/<campaign>.
Rules, first match wins:
  N  in the keep file; an official driver (~/rig-drivers and the repositories of its manifest.tsv);
     used by a running process or an open file; named by a launcher in <repo>/tools/scripts or ~/rig-drivers;
     named by a running campaign's folder; a download still writing (.incomplete changed in the last 10 min).
  M  named in <repo>/docs/models (a documented rollback or option); built on this machine (rig-local--);
     changed in the last --recent-days; a runtime; Docker Desktop (delete it from Docker Desktop).
  Engine KV caches have their own rule: N for a live run or a running engine, M in a checkout where a campaign runs
     (delete in a pause of its queue), A for the rest.
  Recordings too: N while the campaign runs or holds the rig, M for the rest, because nothing makes them again.
  A  everything else: no reference outside old campaign results, and it can be downloaded again.
A folder whose files share their sha256 names with another model is flagged as a likely APFS clone (`cp -c`):
deleting it frees little. Codes are numbered by size inside each category; the JSON keeps code -> paths for
disk_delete.py.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rdc  # noqa: E402

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRIVERS_MANIFEST = os.path.join(SKILL_DIR, "../../../tools/scripts/rig-drivers/manifest.tsv")


def candidates(home: str, min_bytes: int) -> list:
    """[{kind, path, paths, size, mtime, tokens, note}] before classification."""
    out = []
    index = rdc.shared_blob_index(home)
    referenced = set()
    for m in rdc.model_dirs(home):
        own, newest, links = rdc.tree(m)
        shared = {t for t in links if t in index}
        referenced |= shared
        size = own + sum(index[t] for t in shared)
        name = os.path.basename(m).split("--", 1)[1]
        org, _, repo = name.partition("--")
        incompletes = []
        for d, _, files in os.walk(m):
            incompletes += [os.path.join(d, f) for f in files if f.endswith(".incomplete")]
        note = "shared layout (hub/blobs)" if shared and not own else ""
        # Normal-layout blobs that no snapshot points to (a removed revision).
        bdir = os.path.join(m, "blobs")
        if os.path.isdir(bdir):
            used = {os.path.realpath(t) for t in links}
            orphan = [os.path.join(bdir, b) for b in os.listdir(bdir)
                      if not b.endswith(".incomplete") and os.path.realpath(os.path.join(bdir, b)) not in used]
            orphan_size = sum(rdc.file_size(p) for p in orphan)
            if orphan_size >= min_bytes:
                out.append(dict(kind="orphan-blobs", path=bdir, paths=orphan, size=orphan_size, mtime=newest,
                                tokens=[], note="blobs of %s that no snapshot uses" % name))
        if size >= min_bytes or incompletes:
            out.append(dict(kind="hf-model", path=m, paths=[m], size=size, mtime=newest,
                            tokens=[org + "/" + repo, name], note=note, incompletes=incompletes,
                            shared=sorted(shared)))
    orphan = sorted(set(index) - referenced)
    osize = sum(index[p] for p in orphan)
    if orphan and osize >= min_bytes:
        out.append(dict(kind="orphan-blobs", path=os.path.join(rdc.hub_dir(home), "blobs"), paths=orphan, size=osize,
                        mtime=max(os.path.getmtime(p) for p in orphan), tokens=[], note="shared blobs no model uses"))
    hub_shas = set()
    for m in rdc.model_dirs(home):
        b = os.path.join(m, "blobs")
        if os.path.isdir(b):
            hub_shas |= {x for x in os.listdir(b) if rdc.HEX64.match(x)}
    hub_shas |= {os.path.basename(p) for p in index}
    groups = [(".cache/local-llms", 2, "cache-entry"), (".cache/hf-keep", 1, "hf-keep"),
              (".lmstudio/models", 2, "lmstudio"), (".local/opt/qwen38", 1, "runtime"), (".local/opt", 1, "runtime"),
              (".cache", 1, "cache"), ("Library/Caches", 1, "cache"), ("Library/Developer/Xcode/DerivedData", 1, "cache")]
    skip = {os.path.join(home, x) for x in (".local/opt/qwen38", ".cache/huggingface", ".cache/local-llms",
                                             ".cache/hf-keep")}
    for rel, depth, kind in groups:
        base = os.path.join(home, rel)
        if not os.path.isdir(base):
            continue
        level = [base]
        for _ in range(depth):
            level = [os.path.join(p, c) for p in level if os.path.isdir(p) for c in sorted(os.listdir(p))]
        for p in level:
            if not os.path.isdir(p) or p in skip:
                continue
            size, newest, _ = rdc.tree(p)
            if size < min_bytes:
                continue
            note = ""
            files = [f for _, _, fs in os.walk(p) for f in fs]
            same = [f for f in files if rdc.HEX64.match(f) and f in hub_shas]
            if same and kind in ("hf-keep", "cache-entry"):
                note = "likely APFS clone of a cached model (%d files share sha256 names): frees little" % len(same)
            base_name = os.path.basename(p)
            # Short cache names (`pip`, `uv`) match any text, so they are not searched in the repo.
            tokens = [] if kind == "cache" and len(base_name) < 6 else [base_name]
            out.append(dict(kind=kind, path=p, paths=[p], size=size, mtime=newest, tokens=tokens, note=note))
    for rel, kind in ((".local/share/strata", "strata"), (".ollama/models", "ollama"),
                      ("Library/Containers/com.docker.docker", "docker")):
        p = os.path.join(home, rel)
        if os.path.isdir(p):
            size, newest, _ = rdc.tree(p)
            if size >= min_bytes:
                out.append(dict(kind=kind, path=p, paths=[p], size=size, mtime=newest,
                                tokens=[os.path.basename(p)], note=""))
    return out


def engine_caches(home: str, repo: str, camps: list, keep: list, cmds: list, opened: set, min_bytes: int) -> list:
    """KV caches of the engines, already classified. One candidate for each engine folder of a campaign and category."""
    groups = {}  # (folder, category, reason) -> cache folders
    for root in (rdc.checkouts(repo) if repo else []):
        busy = any(os.path.realpath(c).startswith(os.path.realpath(root) + "/bench/") for c in camps)
        for engine, sub in (("omlx", "cache"), ("mtplx", "ssd-session-cache")):
            for p in sorted(glob.glob(os.path.join(glob.escape(root), "bench/*/logs", engine, "*", sub))):
                if not rdc.is_engine_cache(p, home) or not os.path.isdir(p):
                    continue
                why = rdc.cache_hold(p, home, keep, cmds, opened)
                cat = "N" if why else "M" if busy else "A"
                why = why or ("a campaign runs in this checkout: delete in a pause of its queue" if busy
                              else "KV cache of finished runs: a new boot writes a new folder")
                groups.setdefault((os.path.dirname(os.path.dirname(p)), cat, why), []).append(p)
    for rel in rdc.HOME_CACHES:
        p = os.path.join(home, rel)
        if os.path.isdir(p) and rdc.is_engine_cache(p, home):
            why = rdc.cache_hold(p, home, keep, cmds, opened)
            groups[(p, "N" if why else "A", why or "KV cache: the engine writes it again")] = [p]
    out = []
    for (folder, cat, why), paths in groups.items():
        trees = [rdc.tree(p) for p in paths]
        size = sum(t[0] for t in trees)
        if size and size >= min_bytes:
            out.append(dict(kind="engine-cache", path=folder, paths=paths, size=size, mtime=max(t[1] for t in trees),
                            tokens=[], note="", refs={}, category=cat, reason=why))
    return out


def recordings(home: str, keep: list, cmds: list, opened: set) -> list:
    """The recordings of the live page, already classified: one for each campaign, with no minimum size. Never A: nothing makes them again."""
    out = []
    for p in sorted(glob.glob(os.path.join(glob.escape(home), rdc.RECORDINGS, "*"))):
        if os.path.islink(p) or not os.path.isdir(p):
            continue
        why = rdc.recording_hold(p, home, keep, cmds, opened)
        cat = "N" if why else "M"
        index = rdc.read_json(os.path.join(home, ".local/state/rig-campaigns", os.path.basename(p) + ".json")).get("state")
        why = why or ("recording of the live page: nothing makes it again; " + (
            "its worktree still has the files, so this frees little" if index and os.path.exists(index) else "this is the only copy"))
        size, newest, _ = rdc.tree(p)
        out.append(dict(kind="recording", path=p, paths=[p], size=size, mtime=newest, tokens=[], note="", refs={}, category=cat,
                        reason=why))
    return out


def references(cands: list, repo: str, camps: list, home: str) -> None:
    """Add c['refs'] = {area: [files]} for areas launcher, active, docs, other."""
    areas = []
    if repo:
        areas += [("launcher", [os.path.join(repo, "tools/scripts")]), ("docs", [os.path.join(repo, "docs/models")]),
                  ("other", [repo])]
    areas.insert(0, ("active", camps))
    areas.insert(0, ("launcher", [os.path.join(home, "rig-drivers")]))
    for c in cands:
        c["refs"] = {}
    seen = set()
    for area, roots in areas:
        for f in rdc.text_files(roots):
            if f in seen:
                continue
            seen.add(f)
            try:
                text = open(f, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            for c in cands:
                if any(t and t in text for t in c["tokens"]):
                    c["refs"].setdefault(area, []).append(os.path.relpath(f, repo) if repo and f.startswith(repo)
                                                         else f)


def classify(cands: list, home: str, keep: list, cmds: list, opened: set, recent_days: int) -> None:
    t = rdc.now()
    for c in cands:
        if c["kind"] in ("engine-cache", "recording"):  # classified before
            continue
        why = rdc.keep_reason(c["path"], home, keep)
        cat = "N" if why else ""
        if not cat:
            use = rdc.in_use(c["path"], cmds, opened)
            if use:
                cat, why = "N", use
        if not cat and c.get("incompletes"):
            fresh = [p for p in c["incompletes"] if t - os.path.getmtime(p) < 600]
            if fresh:
                cat, why = "N", "download still writing (%d .incomplete)" % len(fresh)
        for area, label in (("launcher", "named by a launcher"), ("active", "named by a running campaign")):
            if not cat and c["refs"].get(area):
                cat, why = "N", "%s: %s" % (label, c["refs"][area][0])
        if not cat and c["kind"] == "docker":
            cat, why = "M", "Docker Desktop data: delete it from Docker Desktop, not by hand"
        if not cat and c["refs"].get("docs"):
            cat, why = "M", "documented: %s" % c["refs"]["docs"][0]
        if not cat and c["kind"] == "cache" and t - c["mtime"] >= recent_days * 86400:
            cat, why = "A", "tool cache: the tool rebuilds it when needed"
        if not cat and "rig-local--" in c["path"]:
            cat, why = "M", "built on this machine: deleting it means rebuilding it"
        if not cat and t - c["mtime"] < recent_days * 86400:
            cat, why = "M", "changed %d days ago" % ((t - c["mtime"]) // 86400)
        if not cat and c["kind"] == "runtime":
            cat, why = "M", "runtime: old campaigns need it to reproduce"
        if not cat:
            cat = "A"
            if c["kind"] == "orphan-blobs":
                why = c["note"]
            elif c.get("incompletes"):
                why = "stalled download (.incomplete untouched for 10+ min)"
            else:
                n = len(c["refs"].get("other", []))
                why = "no reference outside old campaigns" + (" (%d old files)" % n if n else " (none at all)")
        if c["note"] and c["note"] not in why:
            why += "; " + c["note"]
        c["category"], c["reason"] = cat, why
    for cat in "AMN":
        group = sorted((c for c in cands if c["category"] == cat), key=lambda c: -c["size"])
        for i, c in enumerate(group, 1):
            c["code"] = "%s%d" % (cat, i)


def render(cands: list, home: str, free: int, total: int, camps: list) -> str:
    title = {"A": "A — high priority", "M": "M — medium priority", "N": "N — keep"}
    lines = ["# Disk cleanup candidates — %s — %s" % (rdc.host(), time.strftime("%Y-%m-%d %H:%M")), "",
             "Free: %s of %s. Running campaigns: %s." % (rdc.gb(free), rdc.gb(total),
                                                          ", ".join(camps) if camps else "none"), ""]
    for cat in "AMN":
        group = [c for c in cands if c["category"] == cat]
        group.sort(key=lambda c: int(c["code"][1:]))
        lines += ["## %s (%s)" % (title[cat], rdc.gb(sum(c["size"] for c in group))), "",
                  "| Code | Size | Item | Last change | Why |", "|---|---:|---|---|---|"]
        for c in group:
            item = c["path"].replace(home, "~")
            if c["kind"] == "orphan-blobs":
                item += " (%d files)" % len(c["paths"])
            elif c["kind"] == "engine-cache" and c["paths"] != [c["path"]]:
                item += " (cache of %d runs)" % len(c["paths"])
            lines.append("| %s | %s | `%s` | %s | %s |" % (c["code"], rdc.gb(c["size"]), item,
                                                         time.strftime("%Y-%m-%d", time.localtime(c["mtime"]))
                                                         if c["mtime"] else "-", c["reason"].replace("|", "/")))
        lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--home", default=os.path.expanduser("~"))
    ap.add_argument("--repo", default=os.environ.get("RIG_REPO",
                                                     os.path.expanduser("~/LocalProjects/macstudio-local-llm")))
    ap.add_argument("--keep", default=os.path.join(SKILL_DIR, "keep.txt"))
    ap.add_argument("--drivers-manifest", default=DRIVERS_MANIFEST, help="manifest.tsv of the official drivers")
    ap.add_argument("--json", default=None)
    ap.add_argument("--min-gb", type=float, default=0.1)
    ap.add_argument("--recent-days", type=int, default=14)
    ap.add_argument("--no-proc", action="store_true", help="skip ps and lsof (tests)")
    a = ap.parse_args(argv)
    home = os.path.abspath(a.home)
    repo = os.path.abspath(a.repo) if a.repo and os.path.isdir(a.repo) else ""
    cmds, opened, camps = rdc.running(a.no_proc)
    cands = candidates(home, int(a.min_gb * 2**30))
    references(cands, repo, camps, home)
    keep = rdc.driver_keep(home, a.drivers_manifest) + rdc.load_keep(a.keep)
    cands += engine_caches(home, repo, camps, keep, cmds, opened, int(a.min_gb * 2**30))
    cands += recordings(home, keep, cmds, opened)
    classify(cands, home, keep, cmds, opened, a.recent_days)
    free, total = rdc.disk_free(home)
    print(render(cands, home, free, total, camps))
    if a.json:
        slim = [{k: c[k] for k in ("code", "category", "kind", "path", "paths", "size", "reason")} for c in cands]
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump({"host": rdc.host(), "home": home, "free": free, "time": time.time(),
                       "candidates": slim}, fh, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
