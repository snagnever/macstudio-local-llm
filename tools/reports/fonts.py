# /// script
# requires-python = ">=3.11"
# dependencies = ["fonttools==4.60.1", "brotli==1.1.0"]
# ///
"""Write the two font files of the public pages, from the originals in the Google Fonts repository.

usage: uv run tools/reports/fonts.py    download the originals and write reports/assets/fonts/

Each file keeps only the characters that a page in English needs. Two more changes make the fonts fit the pages:

- Schibsted Grotesk, for the titles, the tables and the charts: its tabular figures also widen the point and the comma, so a
  table shows "9 . 7". Here, only the ten digits have the fixed width.
- Source Serif 4, for the paragraphs: the optical size stays at 18, the size of the text. This makes the file smaller. The name
  "Source" is reserved for the original, so this version has the name "Report Serif".

Run this script only to change a font. The files are in git, and no check runs it.
"""
from __future__ import annotations

import io
import urllib.request
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

OUT = Path(__file__).resolve().parents[2] / "reports/assets/fonts"
COMMIT = "d50d12f162efc7bde4ce60f64b03949c56c9f317"
SOURCE = f"https://raw.githubusercontent.com/google/fonts/{COMMIT}/ofl"
# Latin, the punctuation and currency signs, the arrows, and the signs of the reports: minus, less or equal, tau.
CHARACTERS = [*range(0x20, 0x7F), *range(0xA0, 0x180), 0x2BC, 0x2C6, 0x2DA, 0x2DC, 0x3C4, *range(0x2010, 0x2027), 0x2032, 0x2033, 0x2039,
              0x203A, 0x2044, 0x20AC, 0x2122, *range(0x2190, 0x2194), 0x2212, 0x2248, 0x2260, 0x2264, 0x2265]
DIGITS = "zero one two three four five six seven eight nine".split()


def original(path: str) -> TTFont:
    with urllib.request.urlopen(f"{SOURCE}/{path}", timeout=60) as r:
        return TTFont(io.BytesIO(r.read()))


def digits_only(font: TTFont) -> None:
    """Take every sign that is not a digit out of the tabular figures (the feature tnum)."""
    table = font["GSUB"].table
    lookups = {i for r in table.FeatureList.FeatureRecord if r.FeatureTag == "tnum" for i in r.Feature.LookupListIndex}
    for i in lookups:
        for s in table.LookupList.Lookup[i].SubTable:
            s = getattr(s, "ExtSubTable", s)
            s.mapping = {k: v for k, v in s.mapping.items() if k in DIGITS}
            if len(s.mapping) != 10 or len({font["hmtx"][g][0] for g in s.mapping.values()}) != 1:
                raise SystemExit("fonts: the ten tabular digits do not have one width")


def rename(font: TTFont, name: str) -> None:
    """Change the names of the font, but not the copyright, the trademark and the licence."""
    for r in font["name"].names:
        if r.nameID in (1, 3, 4, 6, 16, 25):
            r.string = name.replace(" ", "") if r.nameID in (3, 6, 25) else name


def write(font: TTFont, limits: dict, file: str) -> None:
    s = subset.Subsetter(subset.Options(layout_features=[*subset.Options().layout_features, "tnum", "pnum", "case"], name_IDs=["*"], notdef_outline=True))
    s.populate(unicodes=CHARACTERS)
    s.subset(font)
    font = instancer.instantiateVariableFont(font, limits)
    font.flavor = "woff2"
    font.save(OUT / file)
    print(f"{file}: {(OUT / file).stat().st_size / 1000:.0f} KB")


def main() -> None:
    sans = original("schibstedgrotesk/SchibstedGrotesk%5Bwght%5D.ttf")
    digits_only(sans)
    write(sans, {"wght": (400, 700)}, "schibsted-grotesk.woff2")
    serif = original("sourceserif4/SourceSerif4%5Bopsz,wght%5D.ttf")
    rename(serif, "Report Serif")
    write(serif, {"opsz": 18, "wght": (400, 700)}, "report-serif.woff2")


if __name__ == "__main__":
    main()
