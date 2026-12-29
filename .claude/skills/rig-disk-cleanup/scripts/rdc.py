"""Shared code of disk_scan.py and disk_delete.py (rig-disk-cleanup skill). Python 3.9, stdlib only.

A "candidate" is one directory (or file) that can be deleted as a unit: a Hugging Face model folder, a prefix-cache
entry, a runtime under ~/.local/opt, an orphan blob. Hugging Face models on this machine use two layouts:
  * the normal one: models--org--name/blobs/<sha> with snapshots/<rev>/<file> symlinks into it;
  * a shared one: snapshots symlink into ~/.cache/huggingface/hub/blobs/<xx>/<sha>, outside the model folder.
A model in the shared layout looks empty to `du` on its folder. Its real size is the shared blobs it points to.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import socket
import subprocess
import time

HEX64 = re.compile(r"^[0-9a-f]{64}$")
TEXT_EXT = {".sh", ".py", ".json", ".md", ".txt", ".toml", ".yaml", ".yml", ".plist"}
SKIP_DIRS = {".git", "node_modules", "logs", "__pycache__", ".venv", "generated_images"}
# Only these roots may be deleted by disk_delete.py.
DELETE_ROOTS = [".cache", ".local/share", ".local/opt", ".lmstudio", ".ollama", "Library/Caches",
                "Library/Developer/Xcode/DerivedData"]


# KV cache that oMLX (cache) and MTPLX (ssd-session-cache) write for one run of a campaign. The launchers create a new
# run folder on each boot, so the cache of a finished run is never read again. The logs beside it are kept.
RUN_CACHE = re.compile(r"/bench/[^/]+/logs/(omlx|mtplx)/[^/]+/(cache|ssd-session-cache)$")
# Default disk caches of the engines, relative to the home -> pattern of the engine's process.
HOME_CACHES = {
    ".mlx-serve/kv-cache": re.compile(r"(^|[ /])mlx-serve( |$)"),
    ".omlx/cache": re.compile(r"(^|[ /])omlx( |$)"),
    ".ds4/engine-updates-kv": re.compile(r"(^|[ /])ds4[-\w]*( |$)"),
}
LIVE_S = 600  # a run whose cache changed in the last 10 min counts as live
RECORDINGS = ".local/share/rig-recordings"  # tools/bench/recordings.py writes it, and the live page of the rig plays it


def gb(n: int) -> str:
    return "%.1f GB" % (n / 2**30)


def disk_free(home: str) -> tuple:
    st = os.statvfs(home)
    return st.f_bavail * st.f_frsize, st.f_blocks * st.f_frsize


def file_size(path: str) -> int:
    """Allocated bytes of a regular file (st_blocks, so sparse files count what they use)."""
    try:
        st = os.lstat(path)
    except OSError:
        return 0
    return st.st_blocks * 512 if os.path.isfile(path) and not os.path.islink(path) else 0


def tree(path: str) -> tuple:
    """(allocated bytes of regular files, newest mtime, list of symlink targets resolved)."""
    total, newest, links = 0, 0.0, []
    if os.path.isfile(path) and not os.path.islink(path):
        st = os.lstat(path)
        return st.st_blocks * 512, st.st_mtime, []
    for d, dirs, files in os.walk(path):
        for f in files:
            p = os.path.join(d, f)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            newest = max(newest, st.st_mtime)
            if os.path.islink(p):
                links.append(os.path.realpath(p))
            else:
                total += st.st_blocks * 512
    return total, newest, links


def hub_dir(home: str) -> str:
    return os.path.join(home, ".cache/huggingface/hub")


def shared_blob_index(home: str) -> dict:
    """{realpath: bytes} of every file in the shared layout (hub/blobs/**), metadata files excluded."""
    root = os.path.join(hub_dir(home), "blobs")
    out = {}
    for d, _, files in os.walk(root):
        for f in files:
            if f.endswith((".refs", ".lock")):
                continue
            p = os.path.join(d, f)
            out[os.path.realpath(p)] = file_size(p)
    return out


def model_dirs(home: str) -> list:
    hub = hub_dir(home)
    if not os.path.isdir(hub):
        return []
    return sorted(os.path.join(hub, m) for m in os.listdir(hub) if m.startswith(("models--", "datasets--")))


def shared_refs(paths: list, index: dict) -> set:
    """Shared-layout blobs that the symlinks under these paths point to."""
    out = set()
    for p in paths:
        for t in tree(p)[2]:
            if t in index:
                out.add(t)
    return out


def exclusive_shared_blobs(targets: list, home: str, index: dict = None) -> set:
    """Shared-layout blobs that only `targets` point to: safe to delete with them."""
    index = shared_blob_index(home) if index is None else index
    tset = {os.path.realpath(t) for t in targets}
    others = [m for m in model_dirs(home) if os.path.realpath(m) not in tset]
    for extra in (".cache/hf-keep", ".cache/local-llms"):
        p = os.path.join(home, extra)
        if os.path.isdir(p):
            others.append(p)
    return shared_refs(list(tset), index) - shared_refs(others, index)


def host() -> str:
    return socket.gethostname().split(".")[0].lower()


def load_keep(path: str, this_host: str = None) -> list:
    """[(glob relative to home, reason)] from a keep file: `[host:]<glob><TAB><reason>`, # comments.
    A line with `host:` applies only on that host (short hostname, case-insensitive)."""
    out = []
    this_host = (this_host or host()).lower()
    if not path or not os.path.isfile(path):
        return out
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        glob, _, reason = line.partition("\t")
        glob = glob.strip().rstrip("/")
        if ":" in glob:
            only, glob = glob.split(":", 1)
            if only.lower() != this_host:
                continue
        out.append((glob, reason.strip() or "keep list"))
    return out


def driver_keep(home: str, manifest: str = "") -> list:
    """Keep entries of the official drivers: ~/rig-drivers and the cache folder of each repository in the manifest.
    Reads the checkout's manifest and the copy installed in ~/rig-drivers. The cache folders hold the links that the
    launchers load; a repository can also hold other quants, and those are kept with it."""
    out = [("rig-drivers", "official drivers: ~/rig-drivers (docs/official-drivers.md)")]
    repos = set()
    for path in (manifest, os.path.join(home, "rig-drivers/manifest.tsv")):
        if not path or not os.path.isfile(path):
            continue
        for line in open(path, encoding="utf-8"):
            cols = line.rstrip("\n").split("\t")
            if not line.startswith("#") and len(cols) >= 2 and "/" in cols[1]:
                repos.add(cols[1].strip())
    for repo in sorted(repos):
        out.append((".cache/huggingface/hub/models--" + repo.replace("/", "--"),
                    "official driver repository: rig-drivers/manifest.tsv"))
    return out


def keep_reason(path: str, home: str, keep: list):
    rel = os.path.relpath(path, home)
    for glob, reason in keep:
        if fnmatch.fnmatch(rel, glob) or rel.startswith(glob + "/"):
            return reason
    return None


def running(no_proc: bool = False) -> tuple:
    """(process command lines, open file paths, campaign dirs of running queues). Empty when no_proc."""
    if no_proc:
        return [], set(), []
    cmds = subprocess.run(["ps", "-Ao", "pid=,command="], capture_output=True, text=True).stdout.splitlines()
    camp = []
    for line in cmds:
        pid, _, cmd = line.strip().partition(" ")
        if re.search(r"^(caffeinate -i )?bash [^ ]*(queue|campaign|run-queue|chain)[^ /]*\.sh", cmd.strip()):
            out = subprocess.run(["lsof", "-n", "-P", "-w", "-a", "-p", pid, "-d", "cwd", "-Fn"],
                                 capture_output=True, text=True).stdout
            for l in out.splitlines():
                if l.startswith("n") and l[1:] not in camp:
                    camp.append(l[1:])
    # -n -P: no DNS or port-name lookups (without them lsof can take minutes on a laptop).
    lsof = subprocess.run(["lsof", "-n", "-P", "-w", "-b", "-Fn", "-u", os.environ.get("USER", "")],
                          capture_output=True, text=True).stdout
    opened = {l[1:] for l in lsof.splitlines() if l.startswith("n/")}
    return cmds, opened, camp


def in_use(path: str, cmds: list, opened: set) -> str:
    real = os.path.realpath(path)
    for c in cmds:
        if real in c or path in c:
            return "running: " + c.strip()[:80]
    pre = real.rstrip("/") + "/"
    for f in opened:
        if f == real or f.startswith(pre):
            return "open file: " + f[:80]
    return ""


def home_cache(path: str, home: str):
    """Process pattern of the engine when the path is one of HOME_CACHES, else None."""
    for rel, engine in HOME_CACHES.items():
        if os.path.realpath(path) == os.path.join(os.path.realpath(home), rel):
            return engine
    return None


def is_engine_cache(path: str, home: str) -> bool:
    """True for a real folder that is a run cache of a checkout under the home, or one of HOME_CACHES."""
    real = os.path.realpath(path)
    if os.path.islink(path) or not real.startswith(os.path.realpath(home) + "/"):
        return False
    return bool(RUN_CACHE.search(real)) or home_cache(path, home) is not None


def cache_hold(path: str, home: str, keep: list, cmds: list, opened: set) -> str:
    """Why an engine cache must stay (keep file, live run, engine running), or an empty string."""
    why = keep_reason(path, home, keep)
    if why:
        return "keep list: " + why
    engine = home_cache(path, home)
    if engine:
        for c in cmds:
            if engine.search(c.strip().partition(" ")[2]):
                return "engine running: " + c.strip()[:80]
    # The server holds its log open, not the cache files, so look at the whole run folder.
    use = in_use(path if engine else os.path.dirname(path), cmds, opened)
    if use:
        return use
    return "written in the last 10 min" if now() - tree(path)[1] < LIVE_S else ""


def recording_hold(path: str, home: str, keep: list, cmds: list, opened: set) -> str:
    """Why the recording of a campaign (~/.local/share/rig-recordings/<campaign>) must stay, or an empty string."""
    why = keep_reason(path, home, keep)
    if why:
        return "keep list: " + why
    name = os.path.basename(path)
    held = read_json(os.path.join(home, ".local/state/rig-hold.json")).get("campaign")
    if held == name:
        return "the campaign holds the rig"
    for c in cmds:
        if re.search(r"run_queue|with_server", c) and re.search(r"(?<![\w.-])%s(?![\w.-])" % re.escape(name), c):
            return "the campaign runs: " + c.strip()[:80]
    use = in_use(path, cmds, opened)
    if use:
        return use
    return "written in the last 10 min" if now() - tree(path)[1] < LIVE_S else ""


def read_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def checkouts(repo: str) -> list:
    """The repo and all its git worktrees, each once."""
    out = subprocess.run(["git", "-C", repo, "worktree", "list", "--porcelain"], capture_output=True, text=True).stdout
    roots = [repo] + [l[len("worktree "):] for l in out.splitlines() if l.startswith("worktree ")]
    seen, uniq = set(), []
    for r in roots:
        real = os.path.realpath(r)
        if real not in seen and os.path.isdir(real):
            seen.add(real)
            uniq.append(r)
    return uniq


def text_files(roots: list):
    for root in roots:
        if not os.path.isdir(root):
            continue
        for d, dirs, files in os.walk(root):
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
            for f in files:
                if os.path.splitext(f)[1] in TEXT_EXT:
                    p = os.path.join(d, f)
                    try:
                        if os.path.getsize(p) <= 2_000_000:
                            yield p
                    except OSError:
                        pass


def now() -> float:
    return time.time()
