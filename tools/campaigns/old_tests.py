"""Find, in the campaigns that wait and in the ideas, a test that another one replaced.

A plan copies the text of a test, so it keeps the old rule when the standard changes. The list is the key `replaced` of the
tests in tools/reports/atlas/rig.yaml. `old_tests` of a manifest or an idea has the reason to keep one.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from schema import WAITS, Issue

ATLAS = "tools/reports/atlas/rig.yaml"
GUIDE = "docs/rig-tests.md"
TEXTS = ("question", "next_step", "notes")


def replaced_tests(repo_root: Path) -> dict[str, dict]:
    """The `replaced` block of each test that has one, by the id of the test."""
    path = repo_root / ATLAS
    if not path.is_file():
        return {}
    return {t["id"]: t["replaced"] for t in yaml.safe_load(path.read_text(encoding="utf-8"))["tests"] if t.get("replaced")}


def mentions(text: str, old: dict[str, dict]) -> dict[str, int]:
    """The replaced tests that the text has, each with the number of its first line."""
    out = {}
    for test, block in old.items():
        if match := re.search(block["words"], text, re.I):
            out[test] = text.count("\n", 0, match.start()) + 1
    return out


def check(where: str, data: dict, sources: list[tuple[str, str]], old: dict[str, dict]) -> list[Issue]:
    """One warning for each replaced test. `sources` has a text and the format of its place, with {} for the line."""
    kept = data.get("old_tests") or {}
    if not isinstance(kept, dict):
        return [Issue("error", f"{where}: old_tests", "must be a mapping of a replaced test to the reason to keep it")]
    issues = []
    for test, reason in kept.items():
        if test not in old:
            issues.append(Issue("error", f"{where}: old_tests", f"{test!r} is not a replaced test of {ATLAS}"))
        elif not isinstance(reason, str) or not reason.strip():
            issues.append(Issue("error", f"{where}: old_tests", f"{test} needs a reason"))
    seen = set(kept)
    for place, text in sources:
        for test, line in mentions(text, old).items():
            if test not in seen:
                seen.add(test)
                issues.append(Issue("warning", place.format(line), f"uses {test}, which {old[test]['by']} replaced on {old[test]['since']}. "
                                    f"Choose the test in {GUIDE}, or write the reason to keep it in old_tests"))
    return issues


def _fields(where: str, data: dict) -> list[tuple[str, str]]:
    return [(f"{where}: {key}", data[key]) for key in TEXTS if isinstance(data.get(key), str)]


def check_campaign(folder: Path, data: dict, old: dict[str, dict]) -> list[Issue]:
    """Only before the start: a rule does not change after the first result."""
    if not old or data.get("status") not in WAITS:
        return []
    links = data.get("links")
    plans = (links.get("plans") if isinstance(links, dict) else None) or []
    files = [folder / name for name in plans if isinstance(name, str)]
    files += [p for p in sorted((folder / "scripts").rglob("*")) if "__pycache__" not in p.parts]
    base = f"bench/{folder.name}"
    sources = [(f"{base}/{p.relative_to(folder).as_posix()}:{{}}", p.read_text(encoding="utf-8", errors="replace"))
               for p in files if p.is_file()]
    where = f"{base}/campaign.yaml"
    return check(where, data, sources + _fields(where, data), old)


def check_idea(where: str, data: dict, old: dict[str, dict]) -> list[Issue]:
    where = f"{where}: {data.get('id')}"
    return check(where, data, _fields(where, data), old) if old else []
