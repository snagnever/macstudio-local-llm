#!/usr/bin/env python3
"""Fail when a campaign uses a script of another campaign (AGENTS.md, "Campaigns are self-contained").

The check reads the paths that the .py and .sh files of each campaign name. Comments and docstrings do not count. A path
to the results of another campaign is allowed. A path to its directory alone is not: name the folder that you read.
It cannot see a path that is built at run time, such as "bench/$CAMPAIGN/scripts".

campaign_exceptions.txt lists the uses that are older than the rule. The list only shrinks.

usage: self_contained.py
"""
import io
import re
import subprocess
import sys
import tokenize
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXCEPTIONS = Path(__file__).with_name("campaign_exceptions.txt")
NOT_CODE = {"logs", "demos", "results", "fixtures", "claude-tasks"}  # outputs, and sample repositories for the agents
TAIL = r"(?P<tail>(?:/[\w.*-]+)*)"
JOIN = re.compile(r"""["']\s*/\s*["']""")  # "a" / "b" in Python is a/b
OUTSIDE = re.compile(r"""(?P<joined>[\w)\]]\s*/\s*["']|\$\{?\w+\}?/|\.\./)?(?<![\w.-])"""
                     r"(?P<top>reports|docs|fixes|tools)(?![\w-])" + TAIL)


def tracked(repo: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=repo, check=True, capture_output=True, text=True).stdout
    return [f for f in out.split("\0") if f]


def python_code(text: str) -> str:
    """The text without its comments and docstrings."""
    lines = text.splitlines(keepends=True)
    drop = []
    at_start = True  # a string that starts a statement is a docstring
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT or (tok.type == tokenize.STRING and at_start):
                drop.append((tok.start, tok.end))
            if tok.type in (tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT):
                at_start = True
            elif tok.type not in (tokenize.NL, tokenize.COMMENT):
                at_start = False
    except (tokenize.TokenError, SyntaxError):
        return text
    for (row, col), (end_row, end_col) in reversed(drop):
        lines[row - 1:end_row] = [lines[row - 1][:col] + lines[end_row - 1][end_col:]]
    return "".join(lines)


def code(path: Path) -> str:
    text = path.read_text(errors="replace")
    if path.suffix == ".py":
        return JOIN.sub("/", python_code(text))
    return re.sub(r"(?m)(^|\s)#.*$", "", text)


def references(repo: Path) -> dict[str, set[str]]:
    """For each campaign, the paths of the repository outside its own directory that its code names."""
    files = [f for f in tracked(repo) if f.startswith("bench/") and f.count("/") > 1]
    campaigns = {f.split("/")[1] for f in files}
    names = "|".join(re.escape(c) for c in sorted(campaigns, key=len, reverse=True))
    other = re.compile(r"""(?P<joined>(?:\bbench|\.\.|\$\{?BENCH\}?)/|[\w)\]]\s*/\s*["'])?(?<![\w.-])"""
                       rf"(?P<campaign>{names})(?![\w-]|\.\w)" + TAIL)
    found = defaultdict(set)
    for f in files:
        own = f.split("/")[1]
        if not f.endswith((".py", ".sh")) or NOT_CODE & set(f.split("/")[2:]):
            continue
        text = code(repo / f)
        for m in other.finditer(text):
            if m["campaign"] != own and (m["joined"] or m["tail"]):
                found[own].add(f"bench/{m['campaign']}{m['tail']}".rstrip("."))
        for m in OUTSIDE.finditer(text):
            if m["joined"] or m["tail"]:
                found[own].add(f"{m['top']}{m['tail']}".rstrip("."))
    return found


def executables(refs: dict[str, set[str]]) -> set[tuple[str, str]]:
    """The references to a script of another campaign, or to its directory alone."""
    def is_script(path: str) -> bool:
        inside = path.split("/")[2:]
        return not inside or inside[0] in ("scripts", "tests") or path.endswith((".sh", ".py"))
    return {(c, p) for c, paths in refs.items() for p in paths if p.startswith("bench/") and is_script(p)}


def check(repo: Path, exceptions: Path) -> int:
    lines = exceptions.read_text().splitlines()
    allowed = {tuple(line.split()) for line in lines if line.strip() and not line.startswith("#")}
    used = executables(references(repo))
    for campaign, path in sorted(used - allowed):
        print(f"error: {campaign} {path}")
    if used - allowed:
        print("A campaign cannot use a script of another campaign. Move the script to tools/, or name the results/ "
              'folder that you read. See AGENTS.md, "Campaigns are self-contained".')
    for campaign, path in sorted(allowed - used):
        print(f"error: nothing uses this exception, remove it from {exceptions.name}: {campaign} {path}")
    print(f"{len(used)} uses of another campaign's scripts, {len(used - allowed)} new")
    return 1 if used != allowed else 0


if __name__ == "__main__":
    sys.exit(check(REPO, EXCEPTIONS))
