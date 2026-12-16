# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6"]
# ///
"""Validate campaign manifests and generate reports/campaigns.json and campaigns.html."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from index import build_index, dump_json, render_html  # noqa: E402
from load import load_all  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="validate and compare outputs with disk; write nothing")
    parser.add_argument("--repo-root", type=Path, default=HERE.parents[1])
    args = parser.parse_args(argv)
    root: Path = args.repo_root

    campaigns, backlog, issues = load_all(root)
    for issue in issues:
        print(issue, file=sys.stderr)
    if any(i.level == "error" for i in issues):
        return 1

    index = build_index(campaigns, backlog)
    template = (HERE / "template.html").read_text(encoding="utf-8")
    outputs = {
        root / "reports" / "campaigns.json": dump_json(index),
        root / "reports" / "campaigns.html": render_html(index, template),
    }

    if args.check:
        stale = [p for p, text in outputs.items()
                 if not p.is_file() or p.read_text(encoding="utf-8") != text]
        for path in stale:
            print(f"error: {path.name} is missing or out of date; "
                  "run: uv run tools/campaigns/build.py", file=sys.stderr)
        return 2 if stale else 0

    for path, text in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    print(f"{len(campaigns)} campaigns, {len(backlog)} ideas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
