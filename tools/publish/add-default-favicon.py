"""Add the site favicon to assembled pages that do not declare their own."""

import argparse
from html.parser import HTMLParser
import os
from pathlib import Path


class PageMetadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.has_icon = False
        self.title_position = None

    def handle_starttag(self, tag, attrs):
        if tag == "link":
            rel = (dict(attrs).get("rel") or "").lower().split()
            self.has_icon |= "icon" in rel
        elif tag == "title" and self.title_position is None:
            self.title_position = self.getpos()


def apply_favicon(site):
    assets = site / "assets" / "studio-prompt"
    icons = [
        (site / "favicon.ico", ""),
        (assets / "favicon-round-light.svg",
         ' type="image/svg+xml" media="(prefers-color-scheme: light)"'),
        (assets / "favicon-round-dark.svg",
         ' type="image/svg+xml" media="(prefers-color-scheme: dark)"'),
    ]
    for icon, _ in icons:
        if not icon.is_file():
            raise FileNotFoundError(icon)

    pages = sorted(site.glob("*.html")) + sorted((site / "demos").rglob("*.html"))
    updated = 0
    for page in pages:
        source = page.read_bytes().decode("utf-8")
        metadata = PageMetadata()
        metadata.feed(source)
        metadata.close()
        if metadata.has_icon:
            continue
        if metadata.title_position is None:
            raise ValueError(f"Missing title for favicon insertion: {page}")

        line, column = metadata.title_position
        offset = sum(map(len, source.splitlines(keepends=True)[:line - 1])) + column
        tags = [
            f'<link rel="icon" href="{Path(os.path.relpath(icon, page.parent)).as_posix()}"{attributes}>'
            for icon, attributes in icons
        ]
        page.write_bytes((source[:offset] + "\n".join(tags) + "\n" + source[offset:]).encode("utf-8"))
        updated += 1
    print(f"Added the default favicon to {updated} pages")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    apply_favicon(parser.parse_args().site)
