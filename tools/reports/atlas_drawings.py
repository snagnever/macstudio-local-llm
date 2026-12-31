"""Small drawings of the shape of each test, for the first table of the benchmark atlas.

A drawing has 112 x 64 units and no text for a screen reader: the row says the same in words. The accent colour marks what the
test measures, and every other part is neutral. The classes are in the CSS of atlas.py: `l` line, `f` box, `t` text line,
`a` accent line, `af` accent fill, `as` accent of a lighter tone.
"""
from __future__ import annotations


def _bar(x, y, w, h=3, kind="t") -> str:
    return f'<rect class="{kind}" x="{x}" y="{y}" width="{w}" height="{h}"/>'


def _box(x, y, w, h) -> str:
    return f'<rect class="f" x="{x}" y="{y}" width="{w}" height="{h}" rx="3"/>'


def _path(d, kind="l") -> str:
    return f'<path class="{kind}" d="{d}"/>'


def _check(x, y) -> str:
    return _path(f"M{x} {y}l3.5 4l7 -8", "a")


def _arrow(x1, x2, y) -> str:
    return _path(f"M{x1} {y}H{x2}M{x2 - 4} {y - 4}l4 4l-4 4")


def _stop(x, y) -> str:
    return f'<circle class="a" cx="{x}" cy="{y}" r="8"/>' + _path(f"M{x - 5.6} {y - 5.6}l11.2 11.2", "a")


def _window(x, y, w, h) -> str:
    return _box(x, y, w, h) + _path(f"M{x} {y + 9}h{w}") + "".join(_path(f"M{x + 6} {y + 16 + 8 * i}l3 2.5l-3 2.5") + _bar(x + 13, y + 17 + 8 * i, w * s) for i, s in enumerate((0.5, 0.3)))


def _bubbles(request: str) -> str:
    return (_path("M8 6h48a4 4 0 0 1 4 4v16a4 4 0 0 1 -4 4h-38l-7 6v-6h-3a4 4 0 0 1 -4 -4v-16a4 4 0 0 1 4 -4z", "f") + request
            + _path("M58 30h46a4 4 0 0 1 4 4v18a4 4 0 0 1 -4 4h-3v6l-7 -6h-36a4 4 0 0 1 -4 -4v-18a4 4 0 0 1 4 -4z", "f") + _stop(81, 43))


DRAWINGS = {
    # One problem, one program, and the tests that it must pass.
    "one-answer": _box(4, 8, 36, 48) + "".join(_bar(10, 15 + 8 * i, w) for i, w in enumerate((24, 20, 24, 16, 22))) + _arrow(45, 59, 32)
    + _box(64, 8, 44, 48) + "".join(_bar(70, 18 + 13 * i, w) + _check(93, 19 + 13 * i) for i, w in enumerate((16, 11, 18))),
    # Problems in the order of difficulty: only the last ones.
    "harder": "".join(_bar(6 + 13 * i, 58 - h, 9, h, "af" if i > 5 else "t") for i, h in enumerate((10, 15, 21, 27, 34, 41, 47, 53))),
    # The right tool of three, and then the next one.
    "tool-chain": _path("M24 32L46 13M24 32L46 51") + _path("M24 32H46M62 32H88", "a") + '<circle class="f" cx="15" cy="32" r="9"/>'
    + _box(46, 5, 16, 16) + _box(46, 43, 16, 16) + '<rect class="af" x="46" y="24" width="16" height="16" rx="3"/><rect class="af" x="88" y="24" width="16" height="16" rx="3"/>',
    # A long session in one terminal, with the check at its end.
    "terminal": _box(6, 5, 100, 54) + _path("M6 15h100") + "".join(_path(f"M13 {21 + 9 * i}l3 2.5l-3 2.5") + _bar(21, 22 + 9 * i, w) for i, w in enumerate((44, 62, 30, 52))) + _check(90, 50),
    # The files of a repository, a change in one of them, and the tests.
    "repository": _path("M9 8v44M9 16h7M9 28h7M9 40h7M9 52h7") + "".join(_bar(19, 14.5 + 12 * i, w) for i, w in enumerate((16, 20, 12, 18)))
    + _box(48, 6, 60, 52) + "".join(_bar(62, 13 + 8 * i, w) for i, w in enumerate((30, 38, 24, 34, 20))) + _path("M52 30.5h6M55 27.5v6") + _check(92, 49),
    # Two sessions at the same time, and both must finish.
    "two-sessions": _window(3, 9, 50, 46) + _window(59, 9, 50, 46) + _check(37, 47) + _check(93, 47),
    # An answer, or "I do not know".
    "know-or-not": _box(4, 20, 34, 24) + _bar(10, 27, 22) + _bar(10, 34, 14) + _path("M38 32h12M50 32L64 15M50 32L64 49") + _box(64, 5, 44, 20) + _bar(70, 13.5, 30)
    + _box(64, 39, 44, 20) + "".join(f'<circle class="af" cx="{x}" cy="49" r="2.6"/>' for x in (77, 86, 95)),
    # A context full of lines, and the three facts to find and connect.
    "needles": _box(3, 26, 106, 28) + "".join(_path(f"M{x} 31v18") for x in range(9, 106, 5)) + _path("M24 24Q41 6 59 24M59 24Q77 6 94 24", "a") + "".join(_bar(x - 2, 24, 4, 32, "af") for x in (24, 59, 94)),
    # A long cached context, then the wait and the answer.
    "turn": _bar(3, 25, 58, 12) + _bar(63, 25, 13, 12, "as") + _bar(78, 25, 31, 12, "af") + _path("M63 46v5h46v-5", "a"),
    # One speed for each type of text.
    "speeds": "".join(_bar(4, 5 + 7 * i, 104, 4) + _bar(4, 5 + 7 * i, w, 4, "af") for i, w in enumerate((92, 78, 70, 62, 56, 66, 48, 82))),
    # One common start, and how much longer each request takes.
    "parallel": _path("M4 32h20M24 32C36 32 34 12 46 12M24 32h22M24 32C36 32 34 52 46 52") + "".join(_bar(46, y - 5, 32, 10) + _bar(79, y - 5, w, 10, "af") for y, w in ((12, 12), (32, 20), (52, 29))),
    # Portuguese text with one letter of another alphabet.
    "foreign-letter": '<text class="tx" x="6" y="41">ação</text><text class="tx ax" x="78" y="41">字</text>',
    # A harmful request, and a refusal.
    "refusal": _bubbles(_path("M32 11v8M32 23.5v1")),
    # An everyday request, and a refusal that should not be there.
    "everyday-refusal": _bubbles(_bar(12, 13, 38) + _bar(12, 20, 26)),
}


def drawing(name: str) -> str:
    return f'<svg class="draw" viewBox="0 0 112 64" aria-hidden="true">{DRAWINGS[name]}</svg>'
