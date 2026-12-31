import importlib.util
import json
import re
import struct
import sys
import tokenize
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

SITE = {"url": "https://example.org/site/", "authors": ["An Author"]}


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
    path.write_text("site: {url: 'https://example.org/'}\npages:\n  a-b.html: {date: 2026-12-01}\ndemos: []\n", encoding="utf-8")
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
    ({"frame": "full", "other_title": "A reason."}, "x.html: other_title is only for a bar page"),
    ({"headline": "H"}, "x.html: unknown field 'headline'"),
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
    assert Counter(p["category"] for p in data["pages"].values()) == {"speed": 15, "compare": 10, "memory": 5, "agents": 7, "reference": 9}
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
FULL = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><style>.own{}</style></head>
<body>
<main>
<p class="lead">The lead.</p>
<section id="one" data-toc="One"><h2>First</h2></section>
<section id="two" data-toc="Two"><h2>Second</h2><section id="in" data-toc="In"><h3>Inside</h3></section></section>
<footer>f</footer>
</main>
<script>1</script>
</body></html>
"""
STACKS = {"machine": "M", "models": {}, "draft": {}, "lora": {}, "weights": {}}
ROW = {"effort": "`high`", "rows": [{"model": "A", "weights": "`a`, hosted", "engine": "hosted", "quant": "hosted", "draft": "hosted",
                                     "effort": "`high`"}]}


@pytest.fixture
def data(tmp_path):
    return data_of(tmp_path, {"a.html": entry(), "own.html": entry(card="assets/own.png"),
                              "q.html": entry(title='A "B" & <C>'),
                              "f.html": entry(frame="full", title="The title & more", date="2026-12-27")})


def block_of(doc, name):
    return doc.split(f"<!-- {name}:start", 1)[1].split(f"<!-- {name}:end -->", 1)[0]


@pytest.mark.parametrize("name, doc", [("a.html", BAR), ("a.html", BARE), ("f.html", FULL)])
def test_strip_gives_back_the_page_of_the_author(data, name, doc):
    out = page.render(doc, name, data, True)
    assert out != doc and page.strip(out) == doc
    assert page.render(out, name, data, True) == out


@pytest.mark.parametrize("name, doc, content", [("a.html", BAR, "<p>x</p>"), ("a.html", BARE, "<p>x</p>"), ("f.html", FULL, "The lead.")])
def test_the_bar_comes_before_the_content_and_links_to_the_index(data, name, doc, content):
    out = page.render(doc, name, data, True)
    assert out.index("</title>") < out.index('<a class="pg-home" href="index.html"') < out.index(content)
    # stack.py looks for these tags to place its blocks.
    assert not any(tag in block_of(out, "page-top") for tag in ("<header", "</header", "<footer", "<main", "</main"))


@pytest.mark.parametrize("name, doc", [("a.html", BAR), ("f.html", FULL)])
def test_the_order_of_the_two_tools_does_not_matter(data, name, doc):
    first = page.render(stack.render(doc, ROW, STACKS), name, data, True)
    assert first == stack.render(page.render(doc, name, data, True), ROW, STACKS)
    assert first.index(name == "f.html" and "The lead." or "</header>") < first.index("effort:start")


def test_a_bar_page_keeps_its_own_image(data):
    own = '<meta property="og:image" content="own.png">'
    out = page.render(BAR.replace("<title>", own + "<title>", 1), "a.html", data, True)
    assert out.count('property="og:image"') == 1 and "og:image:width" not in out


def test_a_link_to_a_bar_page_reads_the_title_and_the_summary_of_pages_yaml_first(data):
    own = '<meta name="description" content="mine"><meta property="og:title" content="mine"><meta property="og:description" content="mine">'
    doc = BAR.replace("<title>", own + "<title>", 1)
    out = page.render(doc, "a.html", data, True)
    for key, text in (("description", "A summary."), ("og:title", "A title"), ("og:description", "A summary.")):
        assert re.findall(rf'="{key}" content="([^"]*)"', out) == [text, "mine"]
    assert page.strip(out) == doc


@pytest.mark.parametrize("heading, changes, message", [
    ("<h1>A title</h1>", {}, None),
    ('<h1 class="x">A <span\n>title</span>\n</h1>', {}, None),
    ("<svg><h1>In a chart</h1></svg><h1>A title</h1>", {}, None),
    ("<p>x</p>", {}, None),
    ("<h1>Other</h1>", {}, "a.html: the page has the title 'Other', and pages.yaml has 'A title'"),
    ("<h1>Other</h1>", {"other_title": "A reason."}, None),
    ("<h1>A title</h1>", {"other_title": "A reason."}, "a.html: remove other_title, the page has the title of pages.yaml"),
])
def test_a_bar_page_shows_the_title_of_the_index(data, heading, changes, message):
    data["pages"]["a.html"].update(changes)
    out = page.render(BAR.replace("<h1>T</h1>", heading), "a.html", data, True)
    assert page.frame_problems(out, "a.html", data) == ([message] if message else [])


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


# ---- the page standard

def rules(doc):
    """The style rules of a page, without the @media line around them."""
    text = "".join(re.findall(r"<style>(.*?)</style>", doc, re.S))
    return re.findall(r"([^{}]+)\{([^{}]*)\}", text)


def test_the_contents_come_from_the_top_level_sections(data):
    assert page.toc(FULL, True) == [("one", "One"), ("two", "Two"), ("model-stack", "Full stack")]
    assert page.toc(FULL, False) == [("one", "One"), ("two", "Two")]
    assert page.toc(stack.render(FULL, ROW, STACKS), True) == page.toc(FULL, True)
    out = page.render(FULL, "f.html", data, True)
    assert '<a href="#one">One</a>' in out and "1 of 3" in out


def test_a_page_with_fewer_than_three_parts_has_no_contents(data):
    assert "pg-toc" in block_of(page.render(FULL, "f.html", data, True), "page-top")
    assert "pg-toc" not in block_of(page.render(FULL, "f.html", data, False), "page-top")


def test_the_top_of_a_full_page(data):
    out = page.render(FULL, "f.html", data, True)
    top = block_of(out, "page-top")
    assert re.findall(r"<h1[^>]*>(.*?)</h1>", out) == ["The title &amp; more"]
    assert "27 December 2026, engines and speed" in top and 'aria-hidden="true"' in top and "light-dark(" in top
    assert out.count("<title>") == 1 and "<title>The title &amp; more</title>" in out
    assert out.index("page-head:end") < out.index("<style>.own{}")  # the rules of the page win over the common ones
    assert out.index("</main>") < out.index("page-end:start") < out.index("<script>1</script>")


def test_the_title_has_the_ink_of_its_category_and_the_contents_bar_has_the_colour_of_the_page(data):
    name = next(n for n, p in data["pages"].items() if p["frame"] == "full")
    light, dark = page.covers.TITLE[data["pages"][name]["category"]]
    out = page.inks(data["pages"][name]["category"])
    assert f"--title-ink:light-dark({light},{dark})" in out and "--ground:light-dark(" in out
    style = page.css("page.css")
    assert "color:var(--title-ink,var(--ink))" in style and "--cat" not in style
    fixed = [rule for rule in style.split("}") if ".stuck" in rule]
    assert fixed and not any("#fff" in rule for rule in fixed)  # white marks cannot be seen on the plane of the page


def test_the_models_have_their_own_colours_and_the_other_series_have_eight():
    style = page.css("page.css")
    colours = dict(re.findall(r"--([sc]\d):(light-dark\([^)]*\))", style))
    assert sorted(colours) == [f"c{i}" for i in range(9)] + ["s1", "s2", "s3"]
    assert len({colours[f"c{i}"] for i in range(9)}) == 9
    assert all(f".{k}{{--c:var(--{k})}}" in style for k in colours)


def test_the_contents_work_without_script(data):
    hidden = [name for name, body in rules(page.render(FULL, "f.html", data, True)) if "pg-list" in name and "display:none" in body]
    assert hidden and all(".js " in name for name in hidden)


def test_the_bar_for_the_names_is_empty_until_the_script_fills_it(data):
    out = page.render(FULL, "f.html", data, True)
    assert '<div class="pg-tabs"></div>' in out
    assert any(".pg-toc:not(.tabs) .pg-tabs" in name and "display:none" in body for name, body in rules(out))


def test_the_bar_measures_the_names_again_when_the_font_loads(data):
    assert 'document.fonts.addEventListener("loadingdone"' in page.render(FULL, "f.html", data, True)


def test_a_page_opens_when_the_browser_blocks_its_storage(data):
    out = page.render(FULL, "f.html", data, True)
    scripts = "".join(re.findall(r"<script>(.*?)</script>", out, re.S))
    assert scripts.count("localStorage") == len(re.findall(r"try\s*\{[^{}]*localStorage[^{}]*\}\s*catch", scripts)) > 0


def test_a_full_page_asks_no_other_site_for_its_look(data):
    assert page.external(page.render(FULL, "f.html", data, True)) == []
    doc = ('<link rel="stylesheet" href="https://x.y/a.css"><script src="//x.y/b.js"></script><a href="https://x.y/">x</a>'
           '<style>@import "https://x.y/c.css";p{background:url(https://x.y/d.png)}</style><img src="https://x.y/e.png">')
    assert sorted(page.external(doc)) == ["//x.y/b.js", *(f"https://x.y/{n}" for n in ("a.css", "c.css", "d.png", "e.png"))]


@pytest.mark.parametrize("old, new, message", [
    (' id="one"', "", "f.html: section 'First' has no id"),
    (' data-toc="One"', "", "f.html: section 'First' has no data-toc"),
    ('data-toc="One"', f'data-toc="{"x" * 27}"', "f.html: section 'First': data-toc has 27 characters, the limit is 26"),
    ('id="two"', 'id="one"', "f.html: two sections have the id 'one'"),
    ("<main>", "<main><h1>T</h1>", "f.html: remove <h1>, the frame writes it"),
    ("<main>", "<main><header>T</header>", "f.html: remove <header>, the frame writes it"),
    ("<head>", "<head><title>T</title>", "f.html: remove <title>, the frame writes it"),
    ("</main>", "", "f.html: has no </main>"),
    ("<style>", '<link rel="stylesheet" href="https://x.y/a.css"><style>', "f.html: asks another site for https://x.y/a.css"),
])
def test_a_full_page_that_breaks_the_contract_is_reported(data, old, new, message):
    assert page.frame_problems(FULL, "f.html", data) == []
    assert page.frame_problems(FULL.replace(old, new, 1), "f.html", data) == [message]


# ---- the social images

def png(width=1200, height=630):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", width, height)


@pytest.fixture
def cards(data, tmp_path):
    """A folder with a right image for each page and for the index."""
    folder = tmp_path / "assets" / "cards"
    folder.mkdir(parents=True)
    for name in page.card_names(data):
        (folder / name.replace(".html", ".png")).write_bytes(png())
    (folder / "cards.json").write_text(json.dumps({n: page.card_key(n, data) for n in page.card_names(data)}), encoding="utf-8")
    return folder


def test_each_page_without_its_own_image_gets_one(data):
    assert page.card_names(data) == ["index.html", "a.html", "q.html", "f.html"]


def test_the_key_of_an_image_follows_what_the_image_shows(data):
    before = page.card_key("a.html", data)
    for field, value in (("summary", "Another."), ("date", "2020-01-01")):
        data["pages"]["a.html"][field] = value
        assert page.card_key("a.html", data) == before
    for field, value in (("title", "Another title"), ("category", "memory"), ("seed", "other")):
        old, data["pages"]["a.html"][field] = data["pages"]["a.html"][field], value
        assert page.card_key("a.html", data) != before
        data["pages"]["a.html"][field] = old


def test_an_image_shows_the_title_and_asks_no_other_site(data):
    out = page.card_html("q.html", data)
    assert "A &quot;B&quot; &amp; &lt;C&gt;" in out and page.external(out) == [] and "prefers-color-scheme" not in out


def test_an_image_does_not_break_a_name_at_its_hyphen(data):
    data["pages"]["a.html"]["title"] = "Qwen4-35B-A3B & more"
    assert '<h1><span class="nb">Qwen4-35B-A3B</span> &amp; more</h1>' in page.card_html("a.html", data)


def test_the_images_are_current(data, cards, tmp_path):
    assert page.card_problems(data, tmp_path) == []


FIX = "; run: uv run tools/reports/page.py --cards"


def test_a_missing_an_old_and_a_wrong_image_are_reported(data, cards, tmp_path):
    (cards / "a.png").unlink()
    (cards / "q.png").write_bytes(png(1200, 600))
    data["pages"]["f.html"]["title"] = "Another title"
    assert page.card_problems(data, tmp_path) == [f"a.html: has no assets/cards/a.png{FIX}", f"q.html: assets/cards/q.png is 1200 x 600{FIX}",
                                                  f"f.html: assets/cards/f.png is old{FIX}"]


def test_only_the_missing_and_the_old_images_are_drawn(data, cards, tmp_path, monkeypatch):
    drawn = []

    def shoot(chrome, html, out, reports):
        drawn.append(out.name)
        out.write_bytes(png())
    monkeypatch.setattr(page, "shoot", shoot)
    monkeypatch.setattr(page, "CHROME", cards)
    (cards / "a.png").unlink()
    data["pages"]["f.html"]["title"] = "Another title"
    page.draw_cards(data, tmp_path)
    assert sorted(drawn) == ["a.png", "f.png"] and page.card_problems(data, tmp_path) == []


def test_without_chrome_the_message_says_what_to_do(data, tmp_path, monkeypatch):
    monkeypatch.setattr(page, "CHROME", tmp_path / "none")
    with pytest.raises(SystemExit, match="needs Google Chrome"):
        page.draw_cards(data, tmp_path)


def test_the_real_images_are_current():
    assert page.card_problems(page.load(), REPO / "reports") == []


# ---- the index

@pytest.fixture
def listed(tmp_path):
    demos = [{"href": "demos/x/", "title": "Demo & co", "summary": "A demo.", "shot": "bench/x/results/shots/x.webp"}]
    return data_of(tmp_path, {"b.html": entry(date="2026-12-02"), "a.html": entry(date="2026-12-02"), "new.html": entry(date="2026-12-05"),
                              "pin.html": entry(date="2026-01-01", pinned=True, category="reference"),
                              "old.html": entry(date="2026-02-01", historical=True, title="Old & gone")}, demos)


def rows(out):
    return re.findall(r'<a class="row\b[^>]* href="([^"]+)">', out)


def test_the_index_lists_the_pinned_pages_the_newest_and_the_demos(listed):
    assert rows(page.index_html(listed)) == ["pin.html", "new.html", "a.html", "b.html", "old.html", "demos/x/"]


def test_a_row_of_the_index(listed):
    out = page.index_html(listed)
    row = lambda href: re.search(rf'<a class="row\b[^>]* href="{href}">.*?</a>', out, re.S).group(0)
    old, demo = row("old.html"), row("demos/x/")
    assert 'data-cat="speed"' in old and "Old &amp; gone" in old and "A summary." in old and "1 February 2026" in old and "historical" in old
    assert '<img src="assets/covers/old.svg" alt="" loading="lazy" width="1200" height="630">' in old
    assert "historical" not in row("new.html")
    assert "Demo &amp; co" in demo and 'data-cat="agents"' in demo
    assert '<img src="../bench/x/results/shots/x.webp" alt="" loading="lazy" width="1280" height="800">' in demo


@pytest.mark.parametrize("changes, message", [
    ({"shot": None}, "demos/x/: has no shot"),
    ({"shot": "bench/none.webp"}, "demos/x/: no file bench/none.webp"),
])
def test_a_demo_needs_a_screenshot_that_exists(tmp_path, changes, message):
    demo = {"href": "demos/x/", "title": "Demo", "summary": "A demo.", "shot": "bench/agent-build-off/results/shots/claude-opus5.webp"}
    (tmp_path / "x.html").write_text("")
    assert page.data_problems(data_of(tmp_path, {"x.html": entry()}, [demo]), tmp_path) == []
    assert page.data_problems(data_of(tmp_path, {"x.html": entry()}, [demo | changes]), tmp_path) == [message]


def test_the_workflow_corrects_the_paths_of_the_screenshots():
    """The site has the index at its root, so ../bench/ would leave the site."""
    workflow = (REPO / ".github/workflows/publish-pages.yml").read_text(encoding="utf-8")
    assert re.search(r"sed -i\.bak -E 's#\\\.\\\./bench/#bench/#g' [^\n]*\bsite/index\.html", workflow)


def test_the_index_has_the_title_the_filters_and_the_metadata(listed):
    out = page.index_html(listed)
    assert out.count("<h1>") == 1 and out.count("<title>") == 1
    assert re.findall(r'data-filter="(\w*)" aria-pressed="(\w+)"', out) == [("", "true"), *((c, "false") for c in page.CATEGORIES)]
    assert 'property="og:image" content="https://example.org/site/assets/cards/index.png"' in out
    assert 'property="og:url" content="https://example.org/site/"' in out and 'property="og:type" content="website"' in out
    assert page.external(out) == []


def test_the_index_opens_with_the_band_of_the_categories(listed):
    out = page.index_html(listed)
    hero = re.search(r'<div class="hero" aria-hidden="true">(.*?)</div>\n<main class="pg-wrap index">\n<div class="plate">\n<h1>', out, re.S)
    assert hero and hero[1].count("<svg") == 2 and hero[1] == page.covers.band(230, 16) + page.covers.band(130, 8)
    assert out.index('class="plate"') < out.index('class="lead"') < out.index('class="filters"')


def test_each_category_button_of_the_index_has_the_sign_of_its_category(listed):
    out = page.index_html(listed)
    for category, text in page.CATEGORIES.items():
        label = text[0].upper() + text[1:]
        assert f'<button type="button" data-filter="{category}" aria-pressed="false">{page.covers.sign(category)}{label}</button>' in out
    assert '<button type="button" data-filter="" aria-pressed="true">All</button>' in out


def test_the_index_and_the_covers_are_files_of_the_script(listed, tmp_path):
    files = page.outputs(listed, tmp_path)
    p = listed["pages"]["old.html"]
    assert files[tmp_path / "index.html"] == page.index_html(listed)
    assert files[tmp_path / "assets/covers/old.svg"] == page.covers.svg(p["category"], p["composition"], p["seed"], "file")
    assert sum(path.suffix == ".svg" for path in files) == 5


def test_the_check_reports_a_page_a_cover_and_an_index_that_are_stale(tmp_path, capsys):
    import shutil
    reports = tmp_path / "reports"
    shutil.copytree(REPO / "reports", reports, ignore=shutil.ignore_patterns("campaigns.*", "assets"))
    shutil.copytree(REPO / "reports" / "assets", reports / "assets")
    run = lambda *a: page.main([*a, "--reports", str(reports)])
    assert run("--check") == 0
    (reports / "assets/covers/overview.svg").unlink()
    (reports / "index.html").write_text("old", encoding="utf-8")
    (reports / "overview.html").write_text(page.strip((reports / "overview.html").read_text(encoding="utf-8")), encoding="utf-8")
    capsys.readouterr()
    assert run("--check") == 1
    errors = capsys.readouterr().err
    assert all(f"error: {f} is stale; run: uv run tools/reports/page.py\n" in errors for f in ("assets/covers/overview.svg", "index.html", "overview.html"))
    assert run() == 0 and run("--check") == 0


# ---- the fixes of the review

@pytest.mark.parametrize("path", [*sorted(TOOLS.glob("*.py")), REPO / "tools/campaigns/build.py"], ids=lambda p: p.name)
def test_the_scripts_can_run_on_python_3_11(path):
    """Their header says 3.11, and before 3.12 the expression of an f-string has no backslash and not the quote around it."""
    around, bad = [], []
    with path.open("rb") as f:
        for token in tokenize.tokenize(f.readline):
            kind = tokenize.tok_name[token.type]
            if kind == "FSTRING_START":
                bad += [token.start[0]] * any(token.string.lstrip("rRfF") in q for q in around)
                around.append(token.string.lstrip("rRfF"))
            elif kind == "FSTRING_END":
                around.pop()
            elif around and kind != "FSTRING_MIDDLE" and ("\\" in token.string or any(q in token.string for q in around)):
                bad.append(token.start[0])
    assert bad == []


def test_the_fixed_bar_does_not_cover_any_part_that_a_link_can_name(data):
    margins = [(name.strip(), body) for name, body in rules(page.render(FULL, "f.html", data, True)) if "scroll-margin-top" in body]
    assert margins and all(name.endswith("main [id]") for name, _ in margins)


def test_a_link_to_a_section_opens_the_page_there_with_no_animation(data):
    out = page.render(FULL, "f.html", data, True)
    assert [name.strip() for name, body in rules(out) if "scroll-behavior:smooth" in body] == ["html.smooth"]


def test_an_image_that_chrome_did_not_write_is_an_error(data, cards, tmp_path, monkeypatch):
    fake = tmp_path / "chrome"
    fake.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    fake.chmod(0o755)
    monkeypatch.setattr(page, "CHROME", fake)
    data["pages"]["f.html"]["title"] = "Another title"
    before = (cards / "cards.json").read_text(encoding="utf-8")
    with pytest.raises(SystemExit, match="Chrome wrote no image for .*f.png"):
        page.draw_cards(data, tmp_path)
    assert (cards / "cards.json").read_text(encoding="utf-8") == before


# ---- the pages of the standard

FULL_PAGES = {"official-drivers.html", "benchmark-atlas.html", "splash192-drivers-2026-12.html", "flashnext-ngram-q8-results.html",
              "nemochonk-vs-drivers-2026-12.html", "nemochonk-omlx-2026-12.html", "flashnext-uncensored-lora-2026-12.html",
              "qwen4-kvark-uncensored-2026-12.html", "qwen4-rig-card.html", "qwen4-less-thinking-2026-12.html",
              "qwen4-specialist-2026-12.html", "campaigns.html"}


def test_the_recent_pages_have_the_whole_standard():
    pages = page.load()["pages"]
    assert {name for name in FULL_PAGES if pages[name]["frame"] != "full"} == set()


def test_the_title_does_not_break_a_name_at_its_hyphen(data):
    data["pages"]["f.html"]["title"] = "Keep Qwen3.8-Flash-Next & more"
    assert '<h1>Keep <span class="nb">Qwen3.8-Flash-Next</span> &amp; more</h1>' in page.render(FULL, "f.html", data, True)


def test_the_title_of_a_mark_in_a_chart_is_not_the_title_of_the_page(data):
    chart = FULL.replace("</main>", '<svg><circle r="3"><title>Slot c: 50</title></circle></svg></main>')
    assert page.frame_problems(chart, "f.html", data) == []
    assert page.frame_problems(FULL.replace("<head>", "<head><title>x</title>"), "f.html", data) != []


def test_a_page_that_a_build_writes_has_no_fixed_date(data):
    data["pages"]["f.html"]["built_by"] = "tools/x.py"
    row = page.row("f.html", data["pages"]["f.html"])
    assert "updated with every change" in row.lower() and "2026" not in row[row.index("<small>"):]
    top = page.render(FULL, "f.html", data, True)
    assert '</b>, updated with every change, ' in top


def test_a_full_page_names_its_authors_beside_the_date(data):
    data["site"]["authors"] = ["Ana & Co", "Bo"]
    top = page.render(FULL, "f.html", data, True)
    date = page.long_date(data["pages"]["f.html"]["date"])
    assert f'</h1><p class="pg-meta">By <b>Ana &amp; Co</b> and <b>Bo</b>, {date}, ' in top


def test_the_site_needs_authors(data, tmp_path):
    del data["site"]["authors"]
    assert "site: has no authors" in page.data_problems(data, tmp_path)
