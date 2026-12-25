#!/usr/bin/env python3
"""Check a LiteLLM release before the router uses it. It downloads and compares files; it never runs them.

usage: python3 -I audit.py                the full audit of requirements.lock (about 1 minute; longer when GitHub limits downloads)
       python3 -I audit.py --advisories   only the known vulnerabilities (the weekly check, a few seconds)

Checks:
  1. security advisories of the LiteLLM repository. PyPI and OSV missed the ones of 2026-12-18, so the source is the
     GitHub page of the project.
  2. OSV vulnerabilities and withdrawn (yanked) files for every package of the lock.
  3. each file of the LiteLLM wheels against the source of the same release on GitHub. The malicious release 1.107.0
     had a valid signature, so a signature alone proves nothing.
  4. the files of artifacts.tsv against their publisher, and PostgreSQL against its newest minor version. The signature
     of the LiteLLM image needs cosign (README.md, "Update").
  5. the age of each file: at least 7 days, except the LiteLLM packages, which a security fix may need sooner.
Exit 0: all checks pass; 1: a problem; 2: a check could not run (network, or an answer in an unknown format).
"""
import concurrent.futures
import datetime
import hashlib
import io
import json
import re
import sys
import tarfile
import time
import unicodedata
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

LOCK = Path(__file__).resolve().with_name("requirements.lock")
ARTIFACTS = LOCK.with_name("artifacts.tsv")
REPO = "BerriAI/litellm"
# package -> directory of its source in the repository
OURS = {"litellm": "", "litellm-enterprise": "litellm/enterprise/", "litellm-proxy-extras": "litellm/proxy-extras/"}
WHEEL = re.compile(r"-(cp3\d+-abi3-macosx_\d+_\d+_arm64|cp313-cp313-macosx_\d+_\d+_arm64|py3-none-any)\.whl$")
# files that the build makes, so the repository does not have them at the same path
BUILT = {"litellm_cli/__init__.py": None, "litellm_cli/main.py": "litellm/cli/main.py"}
COMPILED = {"litellm/rust_bridge/_rust.abi3.so"}
MIN_AGE_DAYS = 7
# advisories of these packages do not concern the router: they are not in the lock
OTHER_PACKAGES = {"litellm-proxy", "litellm-js", "litellm-helm"}
# advisories whose version range is wrong, read by hand: id -> reason
REVIEWED = {"GHSA-mpqq-3cc5-fgh2": "fixed in 1.84.4, 1.85.3 and 1.86.3; the range `>= 1.86.0` has no upper limit"}


def get(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "release-audit", "Accept": "application/json", **(headers or {})})
    for wait in (15, 45, None):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read(), r.headers
        except urllib.error.HTTPError as e:
            if e.code not in (429, 502, 503) or wait is None:
                raise
            time.sleep(wait)


def normal(name):
    """The name of a package as PyPI compares it: litellm_proxy, LiteLLM-Proxy[x] and litellm-proxy are one package."""
    return re.sub(r"[-_.]+", "-", re.sub(r"\[.*?\]", "", name.strip())).lower()


def locked(text):
    out = {}
    for block in re.split(r"\n(?=[A-Za-z0-9])", text):
        m = re.match(r"([A-Za-z0-9._-]+)(?:\[.*?\])?==(\S+)", block)
        if m:
            out[normal(m[1])] = (m[2], set(re.findall(r"sha256:([0-9a-f]{64})", block)))
    return out


def version_key(v):
    """An order for the versions LiteLLM uses: 1.2.3.dev1 < 1.2.3rc1 < 1.2.3 < 1.2.3.post1. None: unknown format."""
    m = re.fullmatch(r"v?(\d+(?:\.\d+)*)(?:-stable|-nightly)?(?:[.-]?(dev|a|b|rc|post)[.-]?(\d+))?", v.strip())
    if not m:
        return None
    number = tuple(int(x) for x in m[1].split("."))
    stage = {"dev": 0, "a": 1, "b": 2, "rc": 3, None: 4, "post": 5}[m[2]]
    return number + (0,) * (4 - len(number)), stage, int(m[3] or 0)


def in_range(version, spec):
    """True or False; None when the range has an unknown format."""
    mine = version_key(version)
    for part in spec.split(","):
        m = re.fullmatch(r"\s*(<=|>=|<|>|=)?\s*(\S+)\s*", part)
        other = version_key(m[2]) if m else None
        if other is None or mine is None:
            return None
        if not {"<": mine < other, "<=": mine <= other, ">": mine > other, ">=": mine >= other}.get(m[1], mine == other):
            return False
    return True


def check_advisories(lock):
    problems, count = [], 0
    url = f"https://api.github.com/repos/{REPO}/security-advisories?state=published&per_page=100"
    while url:
        body, headers = get(url)
        for adv in json.loads(body):
            count += 1
            for v in adv["vulnerabilities"]:
                raw = (v.get("package") or {}).get("name") or ""
                name = normal(raw)
                if adv["ghsa_id"] in REVIEWED or name in OTHER_PACKAGES:
                    continue
                if name not in lock:     # every advisory here is about LiteLLM: do not skip a name in silence
                    problems.append(f"{adv['severity']} {adv['ghsa_id']} names the package {raw!r}, read it by hand: "
                                    f"{adv['summary']} {adv['html_url']}")
                    continue
                hit = in_range(lock[name][0], v.get("vulnerable_version_range") or "")
                if hit is not False:
                    how = "affects" if hit else "has a range to read by hand for"
                    problems.append(f"{adv['severity']} {adv['ghsa_id']} {how} {name} {lock[name][0]} "
                                    f"({v.get('vulnerable_version_range')}): {adv['summary']} {adv['html_url']}")
        nxt = re.search(r'<([^>]+)>; rel="next"', headers.get("Link") or "")
        url = nxt[1] if nxt else None
    if count < 50:      # the project had 60 in 2026-12: a short list is a broken answer
        raise ValueError(f"only {count} advisories in the answer of GitHub")
    return f"{count} advisories read", problems


def check_osv(lock):
    names = list(lock)
    query = {"queries": [{"package": {"name": n, "ecosystem": "PyPI"}, "version": lock[n][0]} for n in names]}
    results = json.loads(get("https://api.osv.dev/v1/querybatch", json.dumps(query).encode())[0])["results"]
    if len(results) != len(names):
        raise ValueError("OSV answered for a different number of packages")
    return f"{len(names)} packages checked in OSV", [f"{n} {lock[n][0]}: {v['id']}"
                                                     for n, r in zip(names, results) for v in r.get("vulns", [])]


def check_files(lock):
    now, problems, urls = datetime.datetime.now(datetime.timezone.utc), [], {}
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        pages = pool.map(lambda n: json.loads(get(f"https://pypi.org/pypi/{n}/{lock[n][0]}/json")[0]), lock)
        for name, page in zip(lock, pages):
            files = [u for u in page["urls"] if u["digests"]["sha256"] in lock[name][1]]
            if not files:
                problems.append(f"{name}: PyPI has no file with a hash of the lock")
                continue
            if any(u["yanked"] for u in files):
                problems.append(f"{name}: withdrawn from PyPI")
            age = now - max(datetime.datetime.fromisoformat(u["upload_time_iso_8601"].replace("Z", "+00:00")) for u in files)
            if name in OURS:
                urls[name] = files
                print(f"     {name} {lock[name][0]} is {age.days} days old")
            elif age.days < MIN_AGE_DAYS:
                problems.append(f"{name} {lock[name][0]} is only {age.days} days old")
    return f"{len(lock)} packages checked on PyPI", problems, urls


def compare(wheel, prefix, source, metadata=""):
    """The files of a wheel that differ from the source. `source` maps a path to its SHA-256. `metadata` is the
    .dist-info directory of the wheel; its files come from the build."""
    problems, same, seen = [], 0, set()
    for info in wheel.infolist():
        path = info.filename
        parts = path.rstrip("/").split("/")
        # A name that an installer reads in another way than this script could hide a file.
        if "\\" in path or "\0" in info.orig_filename or any(p in ("", ".", "..") for p in parts):
            problems.append(f"{path!r} is not a plain path")
            continue
        key = unicodedata.normalize("NFC", path.rstrip("/")).casefold()      # the disk of a Mac ignores the case
        if key in seen:
            problems.append(f"{path} is in the wheel two times")
            continue
        seen.add(key)
        if info.is_dir():
            continue
        if metadata and parts[0] == metadata:
            if "/".join(parts[1:]) == "entry_points.txt":
                # each line is empty, a [group], or a command that starts a function of LiteLLM; anything else is reported
                known = r"\s*|\[[A-Za-z0-9_.-]+\]|[A-Za-z0-9_.-]+ *= *litellm(_cli)?(\.[A-Za-z0-9_]+)*:[A-Za-z0-9_]+"
                problems += [f"{path} has the line {line!r}" for line in re.split(r"[\r\n]", wheel.read(info).decode())
                             if not re.fullmatch(known, line, re.A)]
            elif parts[1] not in ("METADATA", "WHEEL", "RECORD", "licenses") and not re.fullmatch(r"sboms/[^/]+\.json", "/".join(parts[1:])):
                problems.append(f"{path} is an unknown metadata file")
            continue
        origin = BUILT.get(path, path) if not prefix else path
        data = wheel.read(info)
        if origin is None:
            if data.strip():
                problems.append(f"{path} is not empty")
        elif path in COMPILED and not prefix:
            print(f"     not comparable, compiled: {path} ({info.file_size // 1_000_000} MB)")
        elif prefix + origin not in source:
            problems.append(f"{path} is not in the source")
        elif source[prefix + origin] != hashlib.sha256(data).hexdigest():
            problems.append(f"{path} differs from the source")
        else:
            same += 1
    return same, problems


def check_source(lock, urls):
    tag, wheels = lock["litellm"][0], {}
    for name in OURS:
        files = [u for u in urls.get(name, []) if WHEEL.search(u["filename"])]
        if len(files) != 1:
            raise ValueError(f"{name}: expected 1 wheel for this Mac, found {[u['filename'] for u in files]}")
        wheels[name] = files[0]["url"]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        archive = pool.submit(get, f"https://api.github.com/repos/{REPO}/tarball/refs/tags/v{tag}")
        data = {name: pool.submit(get, url) for name, url in wheels.items()}
        archive, data = archive.result()[0], {name: d.result()[0] for name, d in data.items()}
    source = {}
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        for member in tar:
            if member.isfile():
                source[member.name.split("/", 1)[1]] = hashlib.sha256(tar.extractfile(member).read()).hexdigest()
    problems, total = [], 0
    for name, prefix in OURS.items():
        if hashlib.sha256(data[name]).hexdigest() not in lock[name][1]:
            problems.append(f"{name}: the downloaded file does not match the lock")
            continue
        metadata = f"{name.replace('-', '_')}-{lock[name][0]}.dist-info"
        same, found = compare(zipfile.ZipFile(io.BytesIO(data[name])), prefix, source, metadata)
        total += same
        problems += [f"{name}: {p}" for p in found]
    return f"{total} files equal to the source of v{tag}", problems


def artifacts(text):
    rows = [line.split("\t") for line in text.splitlines() if line and not line.startswith("#")]
    return {name: {"version": version, "sha256": sha, "url": url} for name, version, sha, url in rows}


def check_postgres(pins):
    mine = pins["postgres"]["version"].split(".")
    page = json.loads(get("https://www.postgresql.org/versions.json")[0])
    major = next(v for v in page if v["major"] == mine[0])
    problems = [] if int(mine[1]) >= int(major["latestMinor"]) else [
        f"PostgreSQL {mine[0]}.{major['latestMinor']} replaces {mine[0]}.{mine[1]}: read https://www.postgresql.org/support/security/"]
    if not major["supported"]:
        problems.append(f"PostgreSQL {mine[0]} gets no more fixes")
    return f"PostgreSQL {mine[0]}.{mine[1]} compared with the newest version", problems


def check_artifacts(lock, pins):
    problems = []
    for name in ("image", "ui-layer", "client-layer"):
        if pins[name]["version"] != lock["litellm"][0]:
            problems.append(f"{name} is of version {pins[name]['version']}, the lock has {lock['litellm'][0]}")
    token = json.loads(get("https://ghcr.io/token?scope=repository:berriai/litellm:pull")[0])["token"]
    kinds = "application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json"
    manifest = lambda ref: get(pins["image"]["url"] + ref, headers={"Authorization": f"Bearer {token}", "Accept": kinds})[0]
    index = manifest("v" + pins["image"]["version"])
    if hashlib.sha256(index).hexdigest() != pins["image"]["sha256"]:
        problems.append("the tag of the image points to another image now")
    index = manifest("sha256:" + pins["image"]["sha256"])
    arm = next(m["digest"] for m in json.loads(index)["manifests"] if m["platform"]["architecture"] == "arm64")
    layers = {layer["digest"] for layer in json.loads(manifest(arm))["layers"]}
    problems += [f"{n} is not in the image" for n in ("ui-layer", "client-layer") if "sha256:" + pins[n]["sha256"] not in layers]
    published = get(pins["query-engine"]["url"] + ".sha256")[0].decode().split()[0]
    if published != pins["query-engine"]["sha256"]:
        problems.append("query-engine differs from the published SHA-256")
    pg = pins["postgres"]
    release = json.loads(get(f"https://api.github.com/repos/theseus-rs/postgresql-binaries/releases/tags/{pg['version']}")[0])
    asset = next(a for a in release["assets"] if a["browser_download_url"] == pg["url"])
    if asset["digest"] != "sha256:" + pg["sha256"]:
        problems.append("postgres differs from the file of the release")
    return f"{len(pins)} pins of artifacts.tsv checked", problems


def main(argv):
    if argv not in ([], ["--advisories"]):
        print(__doc__, file=sys.stderr)
        return 64
    lock = locked(LOCK.read_text())
    pins = artifacts(ARTIFACTS.read_text())
    worst, urls = 0, {}

    def files():
        summary, problems, found = check_files(lock)
        urls.update(found)
        return summary, problems

    checks = [lambda: check_advisories(lock), lambda: check_osv({**lock, "prisma": ("0.11.0", set())}), lambda: check_postgres(pins)]
    if not argv:
        checks += [files, lambda: check_source(lock, urls), lambda: check_artifacts(lock, pins)]
    for check in checks:
        try:
            summary, problems = check()
        except Exception as e:  # any failure means "not checked", never "passed"
            print(f"NOT CHECKED: {type(e).__name__}: {e}")
            worst = worst or 2
            continue
        print(("FAIL " if problems else "ok   ") + summary)
        for p in problems:
            print("     " + p)
        if problems:
            worst = 1
    return worst


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
