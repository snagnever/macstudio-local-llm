import importlib.util
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
spec = importlib.util.spec_from_file_location("report_charts", HERE / "charts.py")
charts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(charts)

ROW = {"label": "<b>c</b>", "cls": "k1", "text": "50", "tip": "Slot c: 50"}


@pytest.mark.parametrize("top, steps", [(218.9, [0, 50, 100, 150, 200, 250]), (164, [0, 50, 100, 150, 200]), (1985, [0, 500, 1000, 1500, 2000]),
                                        (350.7, [0, 100, 200, 300, 400]), (100, [0, 20, 40, 60, 80, 100]), (0.9, [0, 0.2, 0.4, 0.6, 0.8, 1]), (0, [0, 1])])
def test_ticks_are_round_steps_that_reach_the_top(top, steps):
    assert charts.ticks(top) == steps


def test_a_bar_has_the_width_of_its_value_and_a_value_of_zero_has_no_bar():
    out = charts.bars("Count <of> 200", [{**ROW, "segs": [(50, "")]}, {**ROW, "text": "0", "segs": [(0, "")]}, {**ROW, "text": "not run"}], 200,
                      marks=[(0, "0"), (200, "200")], meter=True)
    assert out.count('<i class="seg " style="width:25%"></i>') == 1 and out.count('class="seg') == 1
    assert "<figcaption>Count &lt;of&gt; 200</figcaption>" in out and '<div class="bars meter">' in out
    assert '<span class="bvalue na">not run</span>' in out and 'title="Slot c: 50"' in out
    assert '<span style="left:0%">0</span><span class="end" style="left:100%">200</span>' in out


def test_a_reference_line_is_in_every_track_and_has_its_name_on_the_scale():
    out = charts.bars("Size", [{**ROW, "segs": [(40, "soft"), (10, "soft hatch")]}, {**ROW, "segs": []}], 128, ref=(128, "128 GB of RAM"), marks=[(0, "0")])
    assert out.count('<em class="ref" style="left:100%"></em>') == 2 and '<span class="end at-ref" style="left:100%">128 GB of RAM</span>' in out
    assert '<i class="seg soft" style="width:31.25%"></i><i class="seg soft hatch" style="width:7.81%"></i>' in out


def test_an_interval_has_its_point_and_its_line_and_the_reference_has_a_point_only():
    rows = [{**ROW, "value": 1.0}, {**ROW, "value": 0.5, "low": 0.25, "high": 0.75}, {**ROW, "value": None, "text": "not run"}]
    out = charts.intervals("Ratio", rows, ref_name="slot o")
    assert out.count('class="dot"') == 2 and out.count('class="whisk"') == 1 and out.count('<em class="ref" style="left:80%">') == 3
    assert '<i class="whisk" style="left:20%;width:40%"></i><i class="dot" style="left:40%"></i>' in out  # the scale ends at 1.25
    assert "<small>Dashed line: 1 = slot o.</small>" in out and '<span class="at-ref" style="left:80%">1</span>' in out
    assert ">1.25<" not in out  # too near the number of the line
    wide = charts.intervals("Ratio", [{**ROW, "value": 1.1, "low": 0.86, "high": 1.41}])
    assert '<span class="end" style="left:100%">1.75</span>' in wide


def test_a_line_chart_draws_a_line_for_two_points_and_a_mark_for_one():
    series = [{"cls": "k1", "shape": "square", "name": "one", "points": [(32, 100, "a <1>"), (128, 50, "b")]},
              {"cls": "kr", "shape": "circle", "name": "two", "hollow": True, "old": True, "points": [(128, 75, "c")]}]
    out = charts.lines("Decode", "tok/s", [(32, "32K"), (128, "128K")], series)
    assert out.count('<path class="ln ') == 1 and out.count('class="mk k1"') == 2 and out.count('class="mk kr old hollow"') == 1
    assert out.count('class="hit"') == 3 and "<title>a &lt;1&gt;</title>" in out and "<figcaption>Decode, tok/s</figcaption>" in out
    assert ">32K</text>" in out and ">100</text>" in out and 'aria-label="Decode by context.' in out
    key = charts.legend(series)
    assert key.count("<li>") == 2 and '<path class="ln kr old hollow"' in key and "<span>two</span>" in key


def test_each_slot_shape_is_a_different_mark():
    marks = [charts.marker(shape, 10, 10, "k0") for shape in charts.SHAPES]
    assert [m.split(" ")[0] for m in marks] == ["<circle", "<rect", "<path", "<path"] and len(set(marks)) == 4


def test_a_group_row_is_a_heading_and_a_row_can_have_its_own_total():
    rows = [{"group": "GPQA", "note": "of 50"}, {"label": "c", "cls": "k1", "text": "43", "tip": "c: 43", "segs": [(43, "")], "top": 50},
            {"group": "All"}, {"label": "c", "cls": "k1", "text": "252", "tip": "c: 252", "segs": [(252, "")]}]
    out = charts.bars("Right answers", rows, 264, meter=True)
    assert '<div class="bgroup">GPQA<small>of 50</small></div>' in out and '<div class="bgroup">All</div>' in out
    assert 'width:86%' in out and 'width:95.45%' in out and out.count('class="brow ') == 2


def test_the_label_of_the_reference_line_does_not_take_the_look_of_a_result_badge():
    out = charts.scale([(0, "0"), (128, "128 GB of RAM")], 200, 128)
    names = {n for value in re.findall(r'class="([^"]+)"', out) for n in value.split()} - {"bscale"}
    common = (Path(charts.__file__).parent / "page.css").read_text(encoding="utf-8")
    assert names and not [n for n in names if re.search(rf"\.{n}\b", common)]
