"""Load campaign manifests and the backlog, validate them and cross-check ids."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from old_tests import check_campaign, check_idea, replaced_tests
from schema import CLOSED, WAITS, Issue, normalize, validate_backlog_item, validate_campaign, _iso

BACKLOG_WHERE = "bench/backlog.yaml"


def campaign_dirs(repo_root: Path) -> list[Path]:
    bench = repo_root / "bench"
    if not bench.is_dir():
        return []
    return sorted(p for p in bench.iterdir()
                  if p.is_dir() and not p.name.startswith((".", "_")))


def _read_yaml(path: Path, where: str, issues: list[Issue]):
    """Parse a YAML file; record an error and return None if it is invalid."""
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (yaml.YAMLError, UnicodeDecodeError, ValueError) as exc:
        message = " ".join(str(exc).split())
        issues.append(Issue("error", where, f"invalid YAML: {message}"))
        return None


def _normalize_key(value) -> str:
    return re.sub(r"[-_ .]", "", str(value).lower())


def cross_check(campaigns: list[dict], backlog: list[dict]) -> list[Issue]:
    issues: list[Issue] = []
    seen: dict[str, str] = {}
    for item, where in ([(c, f"bench/{c.get('id')}/campaign.yaml") for c in campaigns]
                        + [(b, BACKLOG_WHERE) for b in backlog]):
        cid = item.get("id")
        if cid is None:
            continue
        if cid in seen:
            issues.append(Issue("error", f"{where}: id",
                                f"duplicate id {cid!r} (also in {seen[cid]})"))
        else:
            seen[cid] = where

    campaign_ids = {c.get("id") for c in campaigns}
    closed = {c.get("id") for c in campaigns if c.get("status") in CLOSED}
    for c in campaigns:
        where = f"bench/{c.get('id')}/campaign.yaml"
        for dep in c.get("depends_on") or []:
            if dep not in campaign_ids:
                issues.append(Issue("error", f"{where}: depends_on",
                                    f"{dep!r} is not a campaign id"))
        if "campaign" in (c.get("waiting_for") or []) and closed.issuperset(c.get("depends_on") or []):
            issues.append(Issue("warning", f"{where}: waiting_for",
                                "every campaign in depends_on is closed; remove 'campaign' and update next_step"))
        target = c.get("superseded_by")
        if target is not None and target not in campaign_ids:
            issues.append(Issue("error", f"{where}: superseded_by",
                                f"{target!r} is not a campaign id"))

    for field in ("models", "runtimes"):
        groups: dict[str, set[str]] = {}
        for item in campaigns + backlog:
            for value in item.get(field) or []:
                groups.setdefault(_normalize_key(value), set()).add(str(value))
        for variants in groups.values():
            if len(variants) > 1:
                issues.append(Issue(
                    "warning", f"bench: {field}",
                    "values differ only by case, hyphen, underscore, space or dot: "
                    + ", ".join(repr(v) for v in sorted(variants))))
    return issues


def check_next(ids, campaigns: list[dict]) -> list[Issue]:
    """The order of the campaigns to run, `next` of the backlog."""
    where = f"{BACKLOG_WHERE}: next"
    if not isinstance(ids, list):
        return [Issue("error", where, "must be a list of campaign ids")]
    status = {c.get("id"): c.get("status") for c in campaigns}
    issues = []
    for i, cid in enumerate(ids):
        if not isinstance(cid, str) or cid not in status:
            issues.append(Issue("error", where, f"{cid!r} is not a campaign id"))
        elif cid in ids[:i]:
            issues.append(Issue("error", where, f"{cid!r} is there twice"))
        elif status[cid] not in WAITS:
            issues.append(Issue("warning", where, f"{cid} is {status[cid]}; remove it from the list"))
    return issues


def next_ids(repo_root: Path) -> list[str]:
    """The ids of `next` in the backlog. load_all() validates them."""
    path = repo_root / "bench" / "backlog.yaml"
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else None
    return list((raw or {}).get("next") or [])


def load_all(repo_root: Path) -> tuple[list[dict], list[dict], list[Issue]]:
    issues: list[Issue] = []
    campaigns: list[dict] = []
    reports_dir = repo_root / "reports"
    old = replaced_tests(repo_root)

    for cdir in campaign_dirs(repo_root):
        where = f"bench/{cdir.name}/campaign.yaml"
        manifest = cdir / "campaign.yaml"
        if not manifest.is_file():
            issues.append(Issue("error", where, "missing campaign.yaml"))
            continue
        raw = _read_yaml(manifest, where, issues)
        if raw is None:
            continue
        if not isinstance(raw, dict):
            issues.append(Issue("error", where, "must be a mapping of fields"))
            continue
        data = normalize(raw)
        issues.extend(validate_campaign(data, cdir, reports_dir, where))
        issues.extend(check_campaign(cdir, data, old))
        campaigns.append(data)

    backlog: list[dict] = []
    backlog_path = repo_root / "bench" / "backlog.yaml"
    if backlog_path.is_file():
        raw = _read_yaml(backlog_path, BACKLOG_WHERE, issues)
        ideas = raw.get("ideas") if isinstance(raw, dict) else None
        if raw is not None and not isinstance(ideas, list):
            issues.append(Issue("error", BACKLOG_WHERE, "must be a mapping with an 'ideas' list"))
            ideas = []
        if isinstance(raw, dict) and raw.get("next") is not None:
            issues.extend(check_next(raw["next"], campaigns))
        for i, item in enumerate(ideas or []):
            where = f"{BACKLOG_WHERE}[{i}]"
            if not isinstance(item, dict):
                issues.append(Issue("error", where, "must be a mapping of fields"))
                continue
            data = _iso(dict(item))
            for key in ("models", "runtimes", "references"):
                if data.get(key) is None:
                    data[key] = []
            if data.get("notes") is None:
                data["notes"] = ""
            issues.extend(validate_backlog_item(data, where))
            issues.extend(check_idea(BACKLOG_WHERE, data, old))
            data["status"] = "idea"
            backlog.append(data)

    issues.extend(cross_check(campaigns, backlog))
    return campaigns, backlog, issues
