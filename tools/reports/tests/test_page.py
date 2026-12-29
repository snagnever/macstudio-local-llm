import importlib.util
import sys
from collections import Counter
from pathlib import Path

import pytest
import yaml

TOOLS = Path(__file__).resolve().parents[1]
REPO = TOOLS.parents[1]
sys.path.insert(0, str(TOOLS))
spec = importlib.util.spec_from_file_location("report_page", TOOLS / "page.py")
page = importlib.util.module_from_spec(spec)
spec.loader.exec_module(page)

SITE = {"url": "https://example.org/site/", "note": "A note."}


def entry(**changes):
    return {"frame": "bar", "category": "speed", "composition": 1, "title": "A title", "summary": "A summary.",
            "date": "2026-12-01", **changes}


def data_of(tmp_path, pages, demos=()):
    """A pages.yaml with these pages, read by page.load."""
    path = tmp_path / "pages.yaml"
    path.write_text(yaml.safe_dump({"site": SITE, "pages": pages, "demos": list(demos)}, sort_keys=False), encoding="utf-8")
    return page.load(path)


# ---- the data

def test_load_gives_the_seed_and_the_date_as_text(tmp_path):
    path = tmp_path / "pages.yaml"
    path.write_text("site: {url: 'https://example.org/', note: n}\npages:\n  a-b.html: {date: 2026-12-01}\ndemos: []\n", encoding="utf-8")
    loaded = page.load(path)["pages"]["a-b.html"]
    assert loaded["seed"] == "a-b" and loaded["date"] == "2026-12-01"


@pytest.mark.parametrize("changes, message", [
    ({"title": "x" * 71}, "x.html: title has 71 characters, the limit is 70"),
    ({"summary": "x" * 201}, "x.html: summary has 201 characters, the limit is 200"),
    ({"title": None}, "x.html: has no title"),
    ({"category": "other"}, "x.html: unknown category 'other'"),
    ({"frame": "half"}, "x.html: unknown frame 'half'"),
    ({"date": "December"}, "x.html: date 'December' is not YYYY-MM-DD"),
    ({"composition": 6}, "x.html: composition 6 is not from 1 to 5"),
    ({"card": "assets/none.png"}, "x.html: no file assets/none.png"),
    ({"frame": "full"}, "x.html: a full page needs headline"),
    ({"headline": "H"}, "x.html: headline is only for a full page"),
    ({"sumary": "typo"}, "x.html: unknown field 'sumary'"),
])
def test_a_wrong_entry_is_reported(tmp_path, changes, message):
    (tmp_path / "x.html").write_text("<title>x</title>")
    assert any(p.startswith(message) for p in page.data_problems(data_of(tmp_path, {"x.html": entry(**changes)}), tmp_path))


def test_a_page_and_its_entry_must_both_exist(tmp_path):
    (tmp_path / "x.html").write_text("")
    (tmp_path / "index.html").write_text("")
    (tmp_path / "opencode-metrics.template.html").write_text("")
    data = data_of(tmp_path, {"y.html": entry(), "built.html": entry(built_by="tools/build.py")})
    assert page.data_problems(data, tmp_path) == ["x.html: add it to pages.yaml", "y.html: in pages.yaml, not in reports/"]


def test_a_missing_composition_gets_a_proposal(tmp_path):
    pages = {"old.html": entry(composition=2, date="2026-10-01"), "new.html": entry(composition=5, date="2026-12-01"),
             "other.html": entry(category="memory", composition=2), "x.html": entry(composition=None)}
    for name in pages:
        (tmp_path / name).write_text("")
    assert page.data_problems(data_of(tmp_path, pages), tmp_path) == ["x.html: use composition: 1, the next one of speed"]


def test_the_real_data_is_right():
    data = page.load()
    assert page.data_problems(data, REPO / "reports") == []
    assert Counter(p["category"] for p in data["pages"].values()) == {"speed": 15, "compare": 9, "memory": 5, "agents": 7, "reference": 9}
    assert len(data["demos"]) == 9


def test_the_summaries_keep_the_limits_of_the_results():
    pages = page.load()["pages"]
    assert "refuses 256K" in pages["qwen38-flashnext-perf-lines.html"]["summary"]
    assert "recommended sampling" in pages["qwen38-flashnext-swift15.html"]["summary"]
    assert "agent turn" in pages["qwen38-27b-stacks.html"]["summary"]
