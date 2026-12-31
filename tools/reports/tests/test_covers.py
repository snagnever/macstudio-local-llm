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


def test_the_band_has_a_zone_for_each_category_in_the_two_themes():
    assert [zone[0] for zone in covers.ZONES] == list(covers.INK)
    for columns, slant in ((230, 16), (130, 8)):
        out = covers.band(columns, slant)
        assert out == covers.band(columns, slant) and len(out.encode()) <= 60_000
        for light, dark in covers.INK.values():
            assert f"light-dark({light[0]},{dark[0]})" in out and f"light-dark({light[1]},{dark[1]})" in out
        assert not re.search(r"\b(id|class)=|<style", out)


def test_the_zones_of_the_band_cover_each_column_once():
    for row in range(covers.ROWS):
        edges = [covers.zone_edge(i, row, 230, 16) for i in range(6)]
        assert edges[0] == 0 and edges[-1] == 230 and edges == sorted(set(edges))
    assert covers.zone_edge(1, 0, 230, 16) > covers.zone_edge(1, covers.ROWS - 1, 230, 16)


def test_each_category_has_a_sign_with_its_colours_and_a_cell_for_each_place_of_the_grid():
    assert list(covers.SIGNS) == list(covers.INK)
    for category, (_accent, rows) in covers.SIGNS.items():
        assert [len(row) for row in rows] == [8] * 6 and set("".join(rows)) <= set("#o.")
        out, (light, dark) = covers.sign(category), covers.INK[category]
        assert out.count("v3") + out.count("v1") == 48
        assert f"light-dark({light[0]},{dark[0]})" in out and f"light-dark({light[1]},{dark[1]})" in out
        assert any(f"light-dark({a},{b})" in out for a, b in zip(light[2], dark[2]))
        assert 'aria-hidden="true"' in out and not re.search(r"\b(id|class)=|<style", out)
    assert len({covers.sign(c) for c in covers.INK}) == 5


def test_the_title_and_the_ground_of_each_category_are_readable_in_the_two_themes():
    assert list(covers.TITLE) == list(covers.INK)
    for category, (light, dark) in covers.TITLE.items():
        assert contrast(light, "#f9f9f7") >= 7 and contrast(dark, "#0d0d0d") >= 7, category
