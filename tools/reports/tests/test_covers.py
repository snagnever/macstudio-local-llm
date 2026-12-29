import importlib.util
import json
import re
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("report_covers", HERE.parent / "covers.py")
covers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(covers)

# The 25 covers that the user approved in docs/superpowers/specs/2026-12-29-report-page-standard-mockup.html: the random
# numbers of each one, its accent colour and 64 of its cells as [column, row, height, accent].
GOLD = json.loads((HERE / "fixtures/covers.json").read_text(encoding="utf-8"))
MODES = ("inline", "file", "light")


def luminance(colour):
    parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in parts)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    low, high = sorted((luminance(a), luminance(b)))
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("c", GOLD, ids=lambda c: c["seed"])
def test_cover_is_the_approved_one(c):
    random = covers.rng(c["category"] + c["seed"])
    assert [random() for _ in range(12)] == pytest.approx(c["k"], abs=1e-12)
    grid = covers.cells(c["category"], c["composition"], c["seed"])
    assert len(grid) == 34 and all(len(row) == 128 for row in grid)
    assert [list(grid[j][i]) for i, j, *_ in c["cells"]] == [[height, two] for *_, height, two in c["cells"]]
    accent = covers.INK[c["category"]][0][2][c["accent"]]
    assert accent in covers.svg(c["category"], c["composition"], c["seed"], "light")


@pytest.mark.parametrize("c", GOLD, ids=lambda c: c["seed"])
def test_cover_is_small_and_stable(c):
    for mode in MODES:
        first = covers.svg(c["category"], c["composition"], c["seed"], mode)
        assert first == covers.svg(c["category"], c["composition"], c["seed"], mode)
        assert len(first.encode()) <= 40_000


def test_each_mode_has_the_colours_of_its_theme():
    light, dark = covers.INK["speed"]
    inline, file, still = (covers.svg("speed", 1, "a", m) for m in MODES)
    assert f"light-dark({light[0]},{dark[0]})" in inline and "prefers-color-scheme" not in inline
    assert "prefers-color-scheme:dark" in file and dark[1] in file
    assert dark[0] not in still and dark[1] not in still


def test_an_inline_cover_has_no_name_that_another_part_of_the_page_can_use():
    assert not re.search(r"\b(id|class)=|<style", covers.svg("speed", 1, "a", "inline"))


def test_white_text_is_readable_on_the_five_colours():
    assert len(covers.INK) == 5
    assert all(contrast("#ffffff", light[1]) >= 4.6 for light, _dark in covers.INK.values())
