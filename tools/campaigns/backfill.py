#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6"]
# ///
"""Write draft bench/<id>/campaign.yaml files from plan.md, git history and reports/."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from load import campaign_dirs  # noqa: E402

DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")

# (status, regex) in the order they are checked.
STATUS_RULES = [
    ("superseded", re.compile(r"superseded|substituíd", re.I)),
    ("done", re.compile(r"\bclosed\b|concluíd|fechad|executad|\bdone\b", re.I)),
    ("blocked", re.compile(r"bloquead|\bblocked\b", re.I)),
    ("running", re.compile(r"em execução|aberto|aberta|\brunning\b", re.I)),
    ("proposed", re.compile(r"aguarda aprovação|proposto|plano escrito|espera a revisão", re.I)),
    ("approved", re.compile(r"aprovad|na fila|pronto para executar|planejado", re.I)),
]

TRACK_RULES = [
    ("flash-next", ("flashnext", "flash-next", "splash", "swift", "memcap")),
    ("dense-27b", ("27b", "prefix-cache")),
    ("harness", ("harness", "agent", "hermes", "coding-task", "claude-code", "layout-skill")),
    ("runtime", ("stack", "engine", "strata")),
    ("cross-model", ("terminal-bench", "degeneration", "lcb", "phase")),
]


def map_status(line: str | None) -> str:
    if not line:
        return "unknown"
    for status, rx in STATUS_RULES:
        if rx.search(line):
            return status
    return "unknown"


def guess_track(campaign_id: str) -> str:
    cid = campaign_id.lower()
    for track, words in TRACK_RULES:
        if any(w in cid for w in words):
            return track
    return "model-eval"


def _first_heading(path: Path) -> str | None:
    if not path.is_file():
        return None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return None


def _split_title(heading: str) -> tuple[str, str | None]:
    """Return (title without date, first ISO date found in the heading)."""
    m = DATE_RE.search(heading)
    found = m.group(0) if m else None
    title = re.sub(r"\s*\(\s*\d{4}-\d{2}-\d{2}\s*\)", "", heading)
    title = re.sub(r"^\d{4}-\d{2}-\d{2}\s*[—–-]?\s*", "", title)
    title = title.strip().strip("—–-").strip()
    return title, found


def _status_line(plan: Path) -> str | None:
    if not plan.is_file():
        return None
    for line in plan.read_text(encoding="utf-8", errors="replace").splitlines()[:20]:
        if "**Status" in line:
            return line.strip()
    return None


def _git_dates(campaign_dir: Path, repo_root: Path) -> list[str]:
    rel = campaign_dir.resolve().relative_to(repo_root.resolve()).as_posix()
    out = subprocess.run(["git", "-C", str(repo_root), "log", "--format=%as", "--", rel],
                         capture_output=True, text=True).stdout
    return [ln for ln in out.splitlines() if ln.strip()]


def _readme_reports(repo_root: Path, cid: str) -> set[str]:
    readme = repo_root / "reports" / "README.md"
    found: set[str] = set()
    if not readme.is_file():
        return found
    mention = re.compile(rf"bench/{re.escape(cid)}(?![\w.-])")
    for line in readme.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("|") and mention.search(line):
            first_cell = line.split("|")[1]
            found.update(re.findall(r"`([^`/]+\.html)`", first_cell))
    return found


def _reports(repo_root: Path, cid: str) -> list[str]:
    reports = repo_root / "reports"
    if not reports.is_dir():
        return []
    found = set()
    for html in reports.glob("*.html"):
        text = html.read_text(encoding="utf-8", errors="ignore")
        if f"bench/{cid}/" in text or f'bench/{cid}"' in text:
            found.add(html.name)
    found |= {n for n in _readme_reports(repo_root, cid) if (reports / n).is_file()}
    return sorted(found)


def draft_manifest(campaign_dir: Path, repo_root: Path) -> dict:
    cid = campaign_dir.name
    plan = campaign_dir / "plan.md"
    line = _status_line(plan)
    if plan.is_file():
        heading = _first_heading(plan) or cid
    else:
        heading = _first_heading(campaign_dir / "README.md") or cid
    title, title_date = _split_title(heading)

    if cid in ("harness-matrix", "coding-task") or not plan.is_file():
        status = "standing"
    else:
        status = map_status(line)

    commits = _git_dates(campaign_dir, repo_root)  # newest first
    created = title_date or (commits[-1] if commits else date.today().isoformat())
    started = created if status not in ("proposed", "approved", "unknown") else None
    finished = commits[0] if status == "done" and commits else None

    branch = None
    if line:
        m = re.search(r"Branch:? `([^`]+)`", line)
        branch = m.group(1) if m else None

    summary = "results/summary.md" if (campaign_dir / "results" / "summary.md").is_file() else None
    demos_dir = campaign_dir / "demos"
    demos = (sorted(f"demos/{p.name}" for p in demos_dir.iterdir() if p.is_dir())
             if demos_dir.is_dir() else [])

    return {
        "id": cid,
        "title": title,
        "status": status,
        "track": guess_track(cid),
        "topics": [],
        "created": created,
        "started": started,
        "finished": finished,
        "question": None,
        "verdict": None,
        "models": [],
        "runtimes": [],
        "machine": None,
        "metrics": [],
        "links": {
            "plans": sorted(p.name for p in campaign_dir.glob("plan*.md")),
            "summary": summary,
            "reports": _reports(repo_root, cid),
            "demos": demos,
            "prs": [],
            "branch": branch,
            "references": [],
        },
        "depends_on": [],
        "superseded_by": None,
        "parts": [],
        "notes": f"Draft from backfill.py; status line: {line}",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true", help="print manifests, write nothing")
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2],
                    help="repository root (default: this repository)")
    args = ap.parse_args(argv)

    written = 0
    for cdir in campaign_dirs(args.root):
        target = cdir / "campaign.yaml"
        if target.exists():
            continue
        text = yaml.safe_dump(draft_manifest(cdir, args.root), sort_keys=False,
                              allow_unicode=True, width=100)
        if args.dry_run:
            print(f"# {target.relative_to(args.root)}\n{text}")
        else:
            target.write_text(text, encoding="utf-8")
            written += 1
    print("dry run" if args.dry_run else f"wrote {written} manifests", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
