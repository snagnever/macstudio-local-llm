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


# ---- the frame

stack_spec = importlib.util.spec_from_file_location("report_stack", TOOLS / "stack.py")
stack = importlib.util.module_from_spec(stack_spec)
stack_spec.loader.exec_module(stack)

BAR = ('<!doctype html><html><head><meta charset="utf-8"><title>T</title></head><body class="x">\n<main><header><h1>T</h1>'
       "</header><p>x</p><footer>f</footer></main><script>'<body><title></title>'</script></body></html>")
BARE = '<title>T</title>\n<style>p{}</style>\n\n<div class="wrap"><p>x</p></div>\n'
STACKS = {"machine": "M", "models": {}, "draft": {}, "lora": {}, "weights": {}}
ROW = {"effort": "`high`", "rows": [{"model": "A", "weights": "`a`, hosted", "engine": "hosted", "quant": "hosted", "draft": "hosted",
                                     "effort": "`high`"}]}


@pytest.fixture
def data(tmp_path):
    return data_of(tmp_path, {"a.html": entry(), "own.html": entry(card="assets/own.png"),
                              "q.html": entry(title='A "B" & <C>')})


def block_of(doc, name):
    return doc.split(f"<!-- {name}:start", 1)[1].split(f"<!-- {name}:end -->", 1)[0]


@pytest.mark.parametrize("doc", [BAR, BARE])
def test_strip_gives_back_the_page_of_the_author(data, doc):
    out = page.render(doc, "a.html", data, True)
    assert out != doc and page.strip(out) == doc
    assert page.render(out, "a.html", data, True) == out


@pytest.mark.parametrize("doc", [BAR, BARE])
def test_the_bar_comes_before_the_content_and_links_to_the_index(data, doc):
    out = page.render(doc, "a.html", data, True)
    assert out.index("</title>") < out.index('<a class="pg-home" href="index.html"') < out.index("<p>x</p>")
    # stack.py looks for these tags to place its blocks.
    assert not any(tag in block_of(out, "page-top") for tag in ("<header", "</header", "<footer", "<main", "</main"))


def test_the_order_of_the_two_tools_does_not_matter(data):
    first = page.render(stack.render(BAR, ROW, STACKS), "a.html", data, True)
    assert first == stack.render(page.render(BAR, "a.html", data, True), ROW, STACKS)


def test_a_bar_page_keeps_its_own_metadata(data):
    own = '<meta name="description" content="mine"><meta property="og:image" content="own.png">'
    out = page.render(BAR.replace("<title>", own + "<title>", 1), "a.html", data, True)
    assert out.count('name="description"') == 1 and out.count('property="og:image"') == 1
    assert "og:image:width" not in out and out.count('property="og:title"') == 1


def test_a_link_shows_the_title_the_summary_and_the_image(data):
    out = page.render(BAR, "a.html", data, True)
    for tag in ('<meta name="description" content="A summary.">', '<meta property="og:title" content="A title">',
                '<meta property="og:description" content="A summary.">', '<meta property="og:type" content="article">',
                '<meta property="og:url" content="https://example.org/site/a.html">',
                '<meta property="og:image" content="https://example.org/site/assets/cards/a.png">',
                '<meta property="og:image:width" content="1200">', '<meta property="og:image:height" content="630">',
                '<meta name="twitter:card" content="summary_large_image">'):
        assert tag in out, tag
    assert 'content="https://example.org/site/assets/own.png"' in page.render(BAR, "own.html", data, True)


def test_metadata_is_escaped(data):
    assert 'og:title" content="A &quot;B&quot; &amp; &lt;C&gt;"' in page.render(BAR, "q.html", data, True)


def test_an_older_page_can_correct_the_bar_for_its_own_layout(tmp_path):
    data = data_of(tmp_path, {"a.html": entry(bar_css=".pg-top{--pg-out:32px}"), "b.html": entry()})
    assert ".pg-top{--pg-out:32px}</style>" in page.render(BAR, "a.html", data, True)
    assert "--pg-out:32px" not in page.render(BAR, "b.html", data, True)
