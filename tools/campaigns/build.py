# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6"]
# ///
"""Validate the campaign manifests and generate reports/campaigns.json and reports/campaigns.html.

Git does not track the two files. The publish workflow builds them for the site. To read them in a checkout, run this
script first: a copy from an earlier run can be out of date.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.append(str(HERE.parent / "reports"))

import page  # noqa: E402
from index import build_index, dump_json, render_html  # noqa: E402
from load import load_all, next_ids  # noqa: E402
from readiness import read_all  # noqa: E402
from technical import technical  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="validate the manifests and render the page; write nothing")
    parser.add_argument("--repo-root", type=Path, default=HERE.parents[1])
    args = parser.parse_args(argv)
    root: Path = args.repo_root

    campaigns, backlog, issues = load_all(root)
    for issue in issues:
        print(issue, file=sys.stderr)
    if any(i.level == "error" for i in issues):
        return 1

    index = build_index(campaigns, backlog, next_ids(root), read_all(root, campaigns))
    template = (HERE / "template.html").read_text(encoding="utf-8")
    outputs = {
        root / "reports" / "campaigns.json": dump_json({**index, "technical": technical(root)}),  # for the live page only
        root / "reports" / "campaigns.html": page.render(render_html(index, template), "campaigns.html", page.load(), False),
    }

    if args.check:
        return 0

    for path, text in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    names = " and ".join(p.relative_to(root).as_posix() for p in outputs)
    print(f"{len(campaigns)} campaigns, {len(backlog)} ideas: wrote {names}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
