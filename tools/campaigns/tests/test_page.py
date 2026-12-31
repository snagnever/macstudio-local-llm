import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import build
from index import build_index, render_html
from load import load_all
from schema import STATUSES, TOPICS

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"
TEMPLATE = (HERE.parent / "template.html").read_text(encoding="utf-8")
REPO = HERE.parents[2]

DOM_IDS = ("q", "toggles", "active", "pop", "f-closed",
           "view-table", "view-kanban", "view-timeline", "view-next", "waiting", "waitingToggle")


@pytest.fixture(scope="module")
def page():
    campaigns, backlog, issues = load_all(FIXTURES)
    assert [i for i in issues if i.level == "error"] == []
    return render_html(build_index(campaigns, backlog), TEMPLATE)


def embedded(page):
    m = re.search(r'<script type="application/json" id="campaigns-data">(.*?)</script>',
                  page, re.S)
    assert m, "embedded JSON script not found"
    return json.loads(m.group(1))


def test_page_embeds_parsable_json(page):
    data = embedded(page)
    assert len(data["campaigns"]) == 4
    assert len(data["backlog"]) == 1
    done = next(c for c in data["campaigns"] if c["id"] == "done-camp")
    assert "</script><b>x</b>" in done["verdict"]


def test_page_has_controls_tabs_and_panels(page):
    for dom_id in DOM_IDS:
        assert f'id="{dom_id}"' in page, dom_id
    for tab in ("table", "kanban", "timeline", "next"):
        assert f'data-tab="{tab}"' in page, tab


ALLOWED_HOSTS = {"fonts.googleapis.com", "fonts.gstatic.com", "cdn.jsdelivr.net"}


def test_the_template_writes_its_content_and_leaves_the_frame_to_page_py(page):
    data = build.page.load()
    assert data["pages"]["campaigns.html"]["frame"] == "full" and build.page.frame_problems(page, "campaigns.html", data) == []
    out = build.page.render(page, "campaigns.html", data, False)
    assert out.count("<h1") == 1 and out.count('class="pg-theme"') == 1 and "themeBtn" not in out and "applyLabel" not in out
    assert '<a class="pg-all" href="index.html">All reports</a>' in out
    assert '<nav class="pg-toc"' not in out and '<p class="lead">Every benchmark campaign in this repository' in out


def test_page_loads_only_allowed_hosts(page):
    tags = re.findall(r"<(?:script|link)\b[^>]*>", page)
    hosts = set()
    for tag in tags:
        for url in re.findall(r'(?:src|href)\s*=\s*["\']?((?:https?:)?//[^"\'\s>]+)', tag):
            hosts.add(re.match(r"(?:https?:)?//([^/]+)", url).group(1))
    assert hosts <= ALLOWED_HOSTS, hosts
    assert "@import" not in page


def test_page_loads_pinned_icons_and_mono_font(page):
    assert "cdn.jsdelivr.net/npm/@tabler/icons-webfont@3.56.0/" in page
    assert "fonts.googleapis.com/css2?family=JetBrains+Mono" in page


def test_page_has_light_and_dark_tokens(page):
    assert "--accent-fill:#1f5fbf" in page
    assert "prefers-color-scheme: dark" in page


def test_site_index_links_the_dashboard():
    html = (REPO / "reports" / "index.html").read_text(encoding="utf-8")
    rows = re.findall(r'<a class="row[^>]* href="([^"]+)">', html)
    assert set(rows[:2]) == {"campaigns.html", "official-drivers.html"}


def test_render_escapes_every_less_than():
    index = build_index([{"id": "a", "title": "T", "status": "unknown", "track": "runtime", "topics": ["speed"],
                          "created": "2026-12-01", "notes": "<!-- <script> hi"}], [])
    out = render_html(index, TEMPLATE)
    m = re.search(r'<script type="application/json" id="campaigns-data">(.*?)</script>',
                  out, re.S)
    block = m.group(1)
    assert "<!--" not in block and "<script" not in block
    assert out.count("<script") == TEMPLATE.count("<script")
    assert json.loads(block)["campaigns"][0]["notes"] == "<!-- <script> hi"


def test_status_filter_labels_unknown_as_to_review(page):
    assert "unknown (to review)" in page


def test_views_registered(page):
    assert "CT.views.kanban =" in page
    assert "CT.views.timeline =" in page
    assert "not built yet" not in page


def _el_source() -> str:
    m = re.search(r"^function el\(tag, attrs\)\{.*?^\}", TEMPLATE, re.S | re.M)
    assert m, "el() not found in template"
    return m.group(0)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_el_appends_nested_children_as_nodes():
    # The "Depends on" field passes [[sep, button], ...] to el().
    script = _el_source() + r"""
const document = {
  createElement: tag => ({nodeType: 1, tag, kids: [], append(k){ this.kids.push(k); },
                          setAttribute(){}, addEventListener(){}}),
  createTextNode: text => ({nodeType: 3, text}),
};
const a = document.createElement("button"), b = document.createElement("button");
const p = el("p", {}, [["", a], [", ", b]].map(x => x));
console.log(JSON.stringify(p.kids.map(k => k.nodeType === 3 ? k.text : k.tag)));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == ["", "button", ", ", "button"]


def _js_function(name: str) -> str:
    m = re.search(rf"^function {name}\(.*?^\}}", TEMPLATE, re.S | re.M)
    assert m, f"{name}() not found in template"
    return m.group(0)


def _run_node(script: str):
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


LINKS = [
    {"kind": "plan", "label": "plan.md", "href": "p"},
    {"kind": "summary", "label": "results/summary.md", "href": "s"},
    {"kind": "report", "label": "a.html", "href": "a.html"},
    {"kind": "report", "label": "b.html", "href": "b.html"},
    {"kind": "pr", "label": "#84", "href": "u"},
    {"kind": "reference", "label": "example.org", "href": "https://example.org/x"},
]


def _link_consts() -> str:
    names = ("ARTIFACT_KINDS", "ARTIFACT_LABELS", "KIND_LABELS", "FORMATS")
    return "\n".join(re.search(rf"^const {n} = .*?;$", TEMPLATE, re.M).group(0) for n in names)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_split_links_separates_artifacts_from_references():
    demo = {"kind": "demo", "label": "demo/", "href": "d"}
    script = _link_consts() + "\n" + _js_function("splitLinks") + f"""
const r = splitLinks({json.dumps([demo] + LINKS)});
const none = splitLinks({json.dumps(LINKS[:1])});
console.log(JSON.stringify({{artifacts: r.artifacts.map(l => l.href), refs: r.refs.map(l => l.href),
  noneArtifacts: none.artifacts.length, noneRefs: none.refs.length}}));
"""
    # Reports come first, then demos, then summaries. References keep their order.
    assert _run_node(script) == {"artifacts": ["a.html", "b.html", "d", "s"],
                                 "refs": ["p", "u", "https://example.org/x"],
                                 "noneArtifacts": 0, "noneRefs": 1}


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_cell_links_keep_artifacts_before_references():
    demo = {"kind": "demo", "label": "demo/", "href": "d"}
    script = _link_consts() + "\n" + _js_function("splitLinks") + "\n" + _js_function("cellLinks") + f"""
const r = cellLinks({json.dumps([demo] + LINKS)}, 3, 3);
const few = cellLinks({json.dumps(LINKS[:2])}, 3, 3);
console.log(JSON.stringify({{artifacts: r.artifacts.map(l => l.href), refs: r.refs.map(l => l.href), more: r.more,
  fewMore: few.more}}));
"""
    assert _run_node(script) == {"artifacts": ["a.html", "b.html", "d"], "refs": ["p", "u", "https://example.org/x"],
                                 "more": 1, "fewMore": 0}


def test_artifact_links_have_a_tint_and_reference_links_are_gray_text():
    art = _css_rule("a.art")
    assert "color-mix(in srgb, var(--accent)" in art and "color:var(--accent-fill)" in art
    assert "color:var(--ink-2)" in _css_rule("a.ref")
    assert "text-overflow:ellipsis" in _css_rule("a.ref span")
    assert "max-width:none" in _css_rule(".links.full a.ref span")
    assert TEMPLATE.count("--accent-fill:") == 3 and TEMPLATE.count("--on-accent:") == 3


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_link_label_names_each_kind():
    extra = [{"kind": "plan", "label": "plan-runtime-refresh.md", "href": "q"},
             {"kind": "branch", "label": "feat/x", "href": "t"},
             {"kind": "demo", "label": "demo/", "href": "d"},
             {"kind": "doc", "label": "research/note-20261214.md", "href": "n"}]
    fns = "\n".join(_js_function(n) for n in ("fileName", "linkLabel", "shortLabel"))
    script = _link_consts() + "\n" + fns + f"""
const links = {json.dumps(LINKS + extra)};
console.log(JSON.stringify({{full: links.map(linkLabel), short: links.map(shortLabel)}}));
"""
    # The detail panel names the file or what the link is. The table names a doc by its format.
    assert _run_node(script) == {
        "full": ["Plan", "Summary", "a.html", "b.html", "PR #84", "example.org",
                 "plan-runtime-refresh.md", "Branch", "Demo demo", "note-20261214.md"],
        "short": ["Plan", "Summary", "Report", "Report", "#84", "example.org",
                  "Plan", "Branch", "Demo", "Markdown"]}


def test_detail_panel_shows_every_link_after_the_verdict(page):
    assert page.index('field("Verdict"') < page.index('field("Links", linkList(c.links)') < page.index('field("Metrics"')
    assert 'field("Results"' not in page and 'field("References"' not in page


def test_table_view_lists_backlog_ideas(page):
    assert "CT.views.table = function(root, campaigns, backlog)" in page
    assert "No campaign or idea matches the filters." in page


def _js_const(name: str) -> str:
    m = re.search(rf"^const {name} = .*?;(?: *//.*)?$", TEMPLATE, re.S | re.M)
    assert m, f"const {name} not found in template"
    return m.group(0)


def _period_source() -> str:
    return "\n".join([_js_const("PERIODS"), _js_const("LIVE"), _js_function("periodRange"), _js_function("activeSpan")])


def _filter_source(state: dict) -> str:
    fields = re.search(r"^const FACET_FIELDS = .*?;$", TEMPLATE, re.M).group(0)
    empty = {"q": "", "status": [], "track": [], "topic": [], "model": [], "runtime": [], "period": ""}
    return "\n".join([fields, _period_source(), 'const todayIso = () => "2026-12-26";',
                      f"const state = {json.dumps({**empty, **state})};",
                      _js_function("facetValues"), _js_function("plain"), _js_function("matches")])


MATCH_ITEMS = [
    {"id": "a", "title": "Parallel sessions", "status": "done", "track": "runtime", "topics": ["concurrency", "engine"],
     "models": ["m1"], "runtimes": ["r1"], "question": "Do two streams pay off?", "verdict": "They stall.", "notes": "See b."},
    {"id": "b", "title": "Session load", "status": "idea", "track": "runtime", "topics": ["concurrency"],
     "question": None, "notes": ""},
    {"id": "b-2", "title": "Cold start", "status": "done", "track": "runtime", "topics": ["speed"],
     "models": ["flash-next"], "notes": "Runs Terminal-Bench. Versão nova.", "next_step": "Choose the judge"},
]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
@pytest.mark.parametrize("state, found", [
    ({}, ["a", "b", "b-2"]),
    ({"topic": ["concurrency"]}, ["a", "b"]),
    ({"topic": ["engine", "speed"]}, ["a", "b-2"]),              # one list: any of the values
    ({"topic": ["concurrency"], "status": ["done"]}, ["a"]),     # two lists: both must match
    ({"model": ["m1"], "runtime": ["r2"]}, []),
    ({"q": "STREAMS"}, ["a"]),       # question
    ({"q": "stall"}, ["a"]),         # verdict
    ({"q": "see b"}, ["a"]),         # notes
    ({"q": "concurrency"}, ["a", "b"]),  # topic
    ({"q": "r1"}, ["a"]),
    ({"q": "null"}, []),
    ({"q": "id:b"}, ["b"]),          # a link to one campaign: the exact id only
    ({"q": "sessions stall"}, ["a"]),         # words from two fields
    ({"q": "stall  sessions "}, ["a"]),       # in any order
    ({"q": "sessions cold"}, []),             # every word must match
    ({"q": "terminal bench"}, ["b-2"]),       # a hyphen is the same as a space
    ({"q": "cold-start"}, ["b-2"]),
    ({"q": "next-flash"}, []),                # a hyphen keeps the words together and in order
    ({"q": "versao"}, ["b-2"]),               # accents do not matter
    ({"q": "judge"}, ["b-2"]),                # the next step
    ({"q": " - "}, ["a", "b", "b-2"]),
])
def test_filters_and_search(state, found):
    script = _filter_source(state) + f"""
console.log(JSON.stringify({json.dumps(MATCH_ITEMS)}.filter(i => matches(i)).map(i => i.id)));
"""
    assert _run_node(script) == found


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_option_counts_follow_the_other_lists_but_not_their_own():
    script = _filter_source({"topic": ["speed"], "status": ["done"]}) + "\n" + _js_function("optionCounts") + f"""
const items = {json.dumps(MATCH_ITEMS)};
console.log(JSON.stringify([optionCounts(items, "topic"), optionCounts(items, "status")]));
"""
    assert _run_node(script) == [{"concurrency": 1, "engine": 1, "speed": 1}, {"done": 1}]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_dropdown_puts_the_options_with_results_first():
    script = _js_function("dropdownOrder") + """
const all = ["a", "b", "c", "d", "e"], counts = {b: 1, d: 3};
console.log(JSON.stringify([dropdownOrder(all, [], counts), dropdownOrder(all, ["e"], counts)]));
"""
    # The largest count is first. A selected option stays with them when the other filters leave it with no result.
    assert _run_node(script) == [["d", "b", "a", "c", "e"], ["d", "b", "e", "a", "c"]]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
@pytest.mark.parametrize("text, found", [
    ("", ["splash-1.8.2", "splash-1.9.2", "llama.cpp-b11609"]),
    ("splash 1.9", ["splash-1.9.2"]),
    ("1.8 SPLASH", ["splash-1.8.2"]),
    ("vllm", []),
])
def test_dropdown_search_finds_options(text, found):
    script = _js_function("plain") + "\n" + _js_function("optionsFound") + f"""
console.log(JSON.stringify(optionsFound(["splash-1.8.2", "splash-1.9.2", "llama.cpp-b11609"], {json.dumps(text)})));
"""
    assert _run_node(script) == found


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_click_on_an_option_changes_only_that_option():
    script = _js_function("withToggled") + """
const on = ["done", "idea"];
console.log(JSON.stringify([withToggled(on, "running"), withToggled(on, "done"), withToggled([], "idea"), on]));
"""
    assert _run_node(script) == [["done", "idea", "running"], ["idea"], ["idea"], ["done", "idea"]]


def test_every_status_has_its_own_color():
    colors = {}
    for selectors, color in re.findall(r"^((?:\[data-status=\"[a-z]+\"\](?:, )?)+)\{--c:([^}]+)\}$", TEMPLATE, re.M):
        for status in re.findall(r'"([a-z]+)"', selectors):
            colors[status] = color
    assert set(colors) == set(STATUSES)
    assert len(set(colors.values())) == len(STATUSES)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_topic_hues_are_apart():
    script = _js_function("topicHue") + f"""
console.log(JSON.stringify(Array.from({{length: {len(TOPICS)}}}, (_, i) => topicHue(i, {len(TOPICS)}))));
"""
    hues = sorted(_run_node(script))
    gaps = [b - a for a, b in zip(hues, hues[1:] + [hues[0] + 360])]
    assert min(gaps) >= 18, gaps


def test_topics_show_in_the_table_and_on_the_kanban_cards(page):
    assert "topicTags(c.topics, true)" in page and "topicTags(item.topics, false)" in page


def test_every_filter_is_a_dropdown_in_the_bar(page):
    # The same panel for all: checkboxes for the values, and one choice for the period and the order.
    assert "<select" not in page and 'type:"checkbox"' in _js_function("checkRow")
    assert 'type:"radio"' in _js_function("radioRow")
    assert 'const PANELS = FACETS.concat("period", "sort");' in page
    assert 'id="lists"' not in page


def test_the_filter_data_sits_with_the_filters_above_the_tabs(page):
    order = [page.index(f'id="{i}"') for i in ("q", "toggles", "pop", "kpiToggle", "active", "kpis")]
    assert order == sorted(order)
    assert order[-1] < page.index('role="tablist"') < page.index('id="view-table"')


def test_the_filters_share_one_row_under_the_search_when_the_bar_is_short_of_space():
    medium = TEMPLATE[TEMPLATE.index("@media (max-width:1200px)"):TEMPLATE.index("@media (max-width:700px)")]
    assert ".toggles{display:contents}" in medium
    # The search and the sort are first, then a line break, then the filters.
    assert re.search(r"\.controls::after\{[^}]*order:1; flex-basis:100%", medium)
    assert "button.toggle{order:2}" in medium and 'button.toggle[data-toggle="sort"]{order:0' in medium


def test_narrow_screens_open_the_panel_at_the_bottom():
    narrow = TEMPLATE[TEMPLATE.index("@media (max-width:700px)"):]
    assert re.search(r"\.pop\{position:fixed;[^}]*bottom:0", narrow)
    assert "position:absolute" in _css_rule(".pop")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
@pytest.mark.parametrize("period, expected", [
    ("this-month", ["2026-12-01", "2026-12-31"]),
    ("last-month", ["2026-11-01", "2026-11-30"]),
    ("3m", ["2026-10-01", "2026-12-31"]),
    ("6m", ["2026-07-01", "2026-12-31"]),
    ("12m", ["2026-01-01", "2026-12-31"]),
])
def test_periods_are_calendar_months(period, expected):
    script = _period_source() + f"""
console.log(JSON.stringify(periodRange({json.dumps(period)}, "2026-12-26")));
"""
    assert _run_node(script) == expected


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_periods_cross_the_year():
    script = _period_source() + """
console.log(JSON.stringify([periodRange("last-month", "2027-01-31"), periodRange("3m", "2027-02-28"), periodRange("", "2027-01-31")]));
"""
    assert _run_node(script) == [["2026-12-01", "2026-12-31"], ["2026-12-01", "2027-02-28"], None]


PERIOD_ITEMS = [
    {"id": "nov-dec", "title": "x", "status": "done", "started": "2026-11-20", "finished": "2026-12-02"},
    {"id": "nov", "title": "x", "status": "done", "started": "2026-11-03", "finished": "2026-11-04"},
    {"id": "running", "title": "x", "status": "running", "started": "2026-10-30", "finished": None},
    {"id": "abandoned", "title": "x", "status": "abandoned", "started": "2026-10-30", "finished": None},
    {"id": "idea", "title": "x", "status": "idea", "created": "2026-12-20"},
]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
@pytest.mark.parametrize("period, found", [
    ("", ["nov-dec", "nov", "running", "abandoned", "idea"]),
    ("this-month", ["nov-dec", "running", "idea"]),     # active on one day of the period is enough
    ("last-month", ["nov-dec", "nov", "running"]),      # a live campaign is active until today
    ("3m", ["nov-dec", "nov", "running", "abandoned", "idea"]),
])
def test_period_keeps_the_campaigns_that_were_active_in_it(period, found):
    script = _filter_source({"period": period}) + f"""
console.log(JSON.stringify({json.dumps(PERIOD_ITEMS)}.filter(i => matches(i)).map(i => i.id)));
"""
    assert _run_node(script) == found


SORT_ITEMS = [
    {"id": "a", "title": "beta", "status": "done", "finished": "2026-12-02", "compute_hours": 2, "tokens_out": None},
    {"id": "b", "title": "Alpha", "status": "idea", "created": "2026-12-20"},
    {"id": "c", "title": "gamma", "status": "running", "started": "2026-10-30", "compute_hours": 10, "tokens_out": 5},
    {"id": "d", "title": "delta", "status": "done", "finished": "2026-11-02", "compute_hours": 0, "tokens_out": 9},
]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
@pytest.mark.parametrize("sort, order", [
    ("date-desc", "badc"),
    ("date-asc", "cdab"),
    ("title-asc", "badc"),
    ("title-desc", "cdab"),
    ("status-asc", "bcad"),     # the order of the statuses, then the newest first
    ("status-desc", "adcb"),
    ("hours-desc", "cadb"),     # an item with no value is last in both directions
    ("hours-asc", "dacb"),
    ("tokens-desc", "dcba"),
    ("tokens-asc", "cdba"),
])
def test_sort_orders(sort, order):
    script = "\n".join([_js_const("rowDate"), _js_const("SORTS"), _js_function("sortItems")]) + f"""
const items = {json.dumps(SORT_ITEMS)};
console.log(JSON.stringify([sortItems(items, {json.dumps(sort)}, ["idea", "running", "done"]).map(i => i.id).join(""),
  items.map(i => i.id).join("")]));
"""
    assert _run_node(script) == [order, "abcd"]     # the input list does not change


def test_table_and_kanban_use_the_sort(page):
    assert page.count("sortItems(") == 4    # the function, the table, the Kanban board and the next steps
    assert '"aria-sort"' in page


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
@pytest.mark.parametrize("address, saved, used", [
    ("", "", ""),
    ("", "status=done&sort=title-asc", "status=done&sort=title-asc"),
    ("tab=kanban", "tab=table&status=done", "tab=kanban&status=done"),   # a link to a tab keeps the saved filters
    ("tab=table&topic=speed", "status=done", "tab=table&topic=speed"),   # a link with filters wins
    ("q=splash", "status=done", "q=splash"),
    ("tab=table", "", "tab=table"),
])
def test_saved_filters_apply_unless_the_link_has_its_own(address, saved, used):
    script = _js_function("startParams") + f"""
console.log(JSON.stringify(startParams({json.dumps(address)}, {json.dumps(saved)}).toString()));
"""
    assert _run_node(script) == used


def test_the_search_text_is_not_saved_and_a_link_does_not_replace_the_saved_filters(page):
    assert 'p.delete("q")' in _js_function("saveFilters")
    # Only a change of the user saves. The first render does not.
    assert "saveFilters()" in page[page.index("setState: function"):page.index("render: function")]
    assert "saveFilters()" not in page[page.index("render: function"):page.index("/* ---- KPI strip")]


def test_motion_is_off_for_users_who_ask_for_less(page):
    assert "@media (prefers-reduced-motion:reduce)" in page
    assert 'matchMedia("(prefers-reduced-motion:reduce)")' in page
    assert "LESS_MOTION.matches" in _js_function("glide") and "LESS_MOTION.matches" in _js_function("closePop")


def test_links_to_one_campaign_search_by_id_and_clear_the_topic(page):
    # Every link opens the campaign with its details. A link from another campaign also clears the filters.
    assert 'CT.setState(Object.assign(filters || {}, {tab:"table", q:"id:" + id}))' in _js_function("openItem")
    assert "expanded.add(id)" in _js_function("openItem")
    assert "openItem(id, noFilters())" in page
    assert "openItem(item.id)" in page and "openItem(c.id)" in page


def _kanban_source() -> str:
    consts = "\n".join(re.search(rf"^const {n} = .*?;$", TEMPLATE, re.S | re.M).group(0)
                       for n in ("KANBAN_COLUMNS", "CLOSED_COLUMN", "REVIEW_COLUMN"))
    return consts + "\n" + _js_function("kanbanColumns")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_kanban_has_one_column_for_every_status():
    script = _kanban_source() + """
console.log(JSON.stringify(kanbanColumns(true, [], ["unknown"]).flatMap(c => c.statuses)));
"""
    assert sorted(_run_node(script)) == sorted(STATUSES)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_kanban_shows_the_closed_out_column_when_its_status_is_selected():
    script = _kanban_source() + """
const titles = (closed, selected, present) => kanbanColumns(closed, selected, present).map(c => c.title);
console.log(JSON.stringify([titles(false, [], ["done", "abandoned"]), titles(false, ["abandoned"], []),
  titles(false, ["done"], []), titles(true, [], [])]));
"""
    base = ["Backlog", "Planned", "Running", "Standing", "Done"]
    assert _run_node(script) == [base, base + ["Closed out"], base, base + ["Closed out"]]


def test_kanban_ideas_open_their_details(page):
    assert "clickable:false" not in page


def test_page_lists_the_campaigns_that_wait_for_the_user(page):
    assert page.index('id="waiting"') < page.index('id="view-table"')
    assert 'c.waiting_for.includes("user")' in _js_function("renderWaiting")
    assert "renderWaiting(campaigns)" in page


def test_the_waiting_box_hides_and_the_browser_remembers_it(page):
    show = _js_function("showWaiting")
    assert 'localStorage.setItem("campaign-waiting"' in show
    # The box and the button that brings it back are never on screen together. The tab of next steps has the full list.
    render = _js_function("renderWaiting")
    assert '$("waiting").hidden = !any || !waitingShown' in render
    assert '$("waitingToggle").hidden = !any || waitingShown' in render
    assert 'state.tab !== "next"' in render
    # A link must not hide the box for another person, so the choice is not in the address.
    assert "waiting" not in _js_function("stateParams")


NEXT_ITEMS = [
    {"id": "user", "status": "proposed", "waiting_for": ["user", "install"]},
    {"id": "scripts", "status": "proposed", "waiting_for": ["scripts"]},
    {"id": "blocked", "status": "blocked", "waiting_for": ["campaign"]},
    {"id": "blocked-user", "status": "blocked", "waiting_for": ["user"]},
    {"id": "ready", "status": "approved", "waiting_for": []},
    {"id": "approved-install", "status": "approved", "waiting_for": ["install"]},
    {"id": "running", "status": "running", "waiting_for": []},
    {"id": "review", "status": "unknown", "waiting_for": []},
    {"id": "idea", "status": "idea"},
    *({"id": s, "status": s, "waiting_for": []} for s in ("done", "abandoned", "superseded", "standing")),
]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_next_steps_put_each_open_item_in_one_group():
    script = _js_const("NEXT_GROUPS") + "\n" + _js_function("nextGroups") + f"""
console.log(JSON.stringify(nextGroups({json.dumps(NEXT_ITEMS)}).map(g => [g.title, g.items.map(i => i.id)])));
"""
    # Closed and standing campaigns have no next step. The groups that need an action come first.
    assert _run_node(script) == [
        ["Waiting for you", ["user", "blocked-user"]],
        ["Running", ["running"]],
        ["Ready to start", ["ready"]],
        ["Waiting for scripts, an install or another campaign", ["scripts", "blocked", "approved-install"]],
        ["To review", ["review"]],
        ["Ideas", ["idea"]],
    ]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_next_steps_leave_out_empty_groups():
    script = _js_const("NEXT_GROUPS") + "\n" + _js_function("nextGroups") + """
console.log(JSON.stringify(nextGroups([{id: "a", status: "idea"}, {id: "b", status: "done", waiting_for: []}]).map(g => g.title)));
"""
    assert _run_node(script) == ["Ideas"]


def test_next_step_shows_in_the_table_the_detail_panel_and_the_cards(page):
    assert "nextStep(c)" in page and 'field("Next step"' in page
    assert "item.verdict || item.next_step || item.question" in page


def test_filters_are_in_the_address_and_topics_are_in_the_detail_panel(page):
    assert 'state[k] = (p.get(k) || "").split(",")' in page
    assert 'p.set(k, state[k].join(","))' in page
    assert 'field("Topics"' in page


def test_doc_links_have_an_icon():
    assert re.search(r"doc:\s*\"ti-[a-z-]+\"", TEMPLATE)


def _css_rule(selector: str) -> str:
    m = re.search(re.escape(selector) + r"\{[^}]*\}", TEMPLATE)
    assert m, f"{selector} rule not found"
    return m.group(0)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_period_label_shows_one_month_once():
    consts = re.search(r"^const MONTHS = .*?;$", TEMPLATE, re.M).group(0)
    script = consts + "\n" + _js_function("monthLabel") + "\n" + _js_function("periodLabel") + """
console.log(JSON.stringify([periodLabel("2026-11-03", "2026-11-20"), periodLabel("2026-11-03", "2026-12-01"),
  periodLabel("2026-12-09", null), periodLabel("2026-12-20", "2027-01-05")]));
"""
    assert _run_node(script) == ["Nov 2026", "Nov → Dec 2026", "Dec 2026", "Dec 2026 → Jan 2027"]


def test_table_verdict_is_cut_at_four_lines():
    assert "-webkit-line-clamp:4" in _css_rule(".verdict .vtext")


def test_filters_and_table_head_stay_on_screen():
    assert "position:sticky" in _css_rule(".searchbar")
    assert "position:sticky" in _css_rule(".tabrow")
    assert "position:sticky" in _css_rule("table.ct th")
    # A scroll container on the table would stop the head from sticking to the page.
    assert "overflow-x:auto" not in _css_rule(".tablewrap")


def test_narrow_screens_show_rows_as_cards():
    narrow = TEMPLATE[TEMPLATE.index("@media (max-width:700px)"):]
    assert "table.ct thead{display:none}" in narrow
    assert "table.ct tr.row{display:grid" in narrow


def test_closed_out_checkbox_shows_only_on_the_kanban_tab(page):
    assert re.search(r'<label class="chk" id="closedWrap" hidden>', page)
    assert '$("closedWrap").hidden = state.tab !== "kanban"' in page


def test_kanban_columns_scroll_inside_and_empty_ones_are_narrow():
    assert "max-height" in _css_rule(".col")
    assert "overflow-y:auto" in _css_rule(".col-body")
    assert "flex:0 0" in _css_rule(".col.is-empty")


def test_timeline_follows_the_period_filter(page):
    timeline = page[page.index("CT.views.timeline ="):]
    assert "periodRange(state.period, today)" in timeline
    assert "data-range" not in page and "windowStart" not in page


def test_detail_panel_shows_the_full_verdict(page):
    # The table cuts the verdict at four lines, so the detail panel carries the whole text.
    assert 'field("Verdict", el("p", {text:c.verdict}), true)' in page


def test_period_sits_under_the_title_not_in_its_own_column(page):
    assert '[["Status", "status"], ["Campaign", "title"], ["Verdict"], ["Links"]]' in page
    assert 'el("span", {class:"period", text:periodLabel(start, c.finished)})' in page
    # On narrow screens the period goes to the top right corner of the card.
    narrow = TEMPLATE[TEMPLATE.index("@media (max-width:700px)"):]
    assert ".row .period{position:absolute; top:12px; right:14px}" in narrow
    assert "colspan:5" not in page


def test_campaign_id_shows_only_in_the_detail_panel(page):
    # The table row keeps the title and the period; the id goes to the detail panel.
    assert 'class:"c-id"' not in page
    assert 'field("ID", el("p", {class:"mono", text:c.id}))' in page


def test_page_uses_wide_screens():
    assert "max-width:1400px" in _css_rule(".pg-wrap, .pg-top .pg-wrap")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_effort_parts_name_days_and_run_time():
    script = _js_function("effortParts") + """
console.log(JSON.stringify([effortParts(1, null), effortParts(3, 6.25), effortParts(null, 0.42),
  effortParts(null, null), effortParts(2, 12)]));
"""
    assert _run_node(script) == [["1 day"], ["3 days", "6.3 h run"], ["25 min run"], [], ["2 days", "12.0 h run"]]


def test_table_and_detail_show_days_and_run_time(page):
    assert "effortParts(c.days, c.compute_hours)" in page
    assert 'field("Run time"' in page and 'field("Calendar days"' in page


def test_campaign_column_fits_most_titles_on_one_line():
    # At 1400 px, 38% fits 37 of 45 titles on one line; 27% fit only 13.
    assert "width:38%" in _css_rule("table.ct th:nth-child(2)")


def test_days_and_run_time_follow_the_period_under_the_title(page):
    assert 'el("span", {class:"c-sub"}, el("span", {class:"period", text:periodLabel(start, c.finished)}),' in page
    assert '.c-sub .period + .effort::before, .c-sub .effort + .effort::before{content:" · "}' in page


KPI_CAMPAIGNS = [
    {"status": "done", "track": "runtime", "compute_hours": 2.5, "tokens_out": 1000,
     "links": [{"kind": "report"}]},
    {"status": "done", "track": "flash-next", "compute_hours": 7.5, "tokens_out": None, "links": []},
    {"status": "unknown", "track": "flash-next", "compute_hours": None, "tokens_out": 500, "links": []},
]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_kpi_totals_sum_the_campaigns_on_screen():
    script = _js_function("kpiTotals") + f"""
console.log(JSON.stringify(kpiTotals({json.dumps(KPI_CAMPAIGNS)}, ["flash-next", "runtime", "harness"])));
"""
    assert _run_node(script) == {
        "campaigns": 3, "done": 2,
        "hours": 10, "hoursOf": 2, "tokensOut": 1500, "tokensOf": 2,
        # Every track with hours, largest first; a track with no hours is left out.
        "byTrack": [{"track": "flash-next", "hours": 7.5}, {"track": "runtime", "hours": 2.5}],
    }


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_compact_number_uses_k_and_m():
    script = _js_function("compact") + """
console.log(JSON.stringify([compact(950), compact(12300), compact(4560000), compact(1250000000)]));
"""
    assert _run_node(script) == ["950", "12.3 K", "4.6 M", "1.25 B"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_kpi_summary_is_one_line_of_totals():
    script = _js_function("compact") + "\n" + _js_function("kpiSummary") + """
const t = {campaigns: 44, done: 34, hours: 303.4, tokensOut: 60200000};
console.log(JSON.stringify([kpiSummary(t, 44), kpiSummary({campaigns: 6, done: 6, hours: 27.4, tokensOut: 950}, 44)]));
"""
    assert _run_node(script) == ["44 campaigns · 34 done · 303 h run · 60.2 M tokens",
                                 "6 of 44 campaigns · 6 done · 27.4 h run · 950 tokens"]


def test_kpi_strip_is_closed_until_the_summary_line_opens_it(page):
    # The summary line sits under the search, inside the bar that stays on screen.
    assert page.index('id="bar"') < page.index('id="kpiToggle"') < page.index('id="kpis"')
    assert re.search(r'<section class="kpis" id="kpis"[^>]* hidden>', page)
    assert '$("kpis").hidden = !state.totals' in page
    assert 'if(state.totals) p.set("totals", "1")' in page


def test_kpi_strip_follows_the_filters(page):
    assert "renderKpis(campaigns)" in page
    for removed in ("To review", "No report", "Ideas"):
        assert f'kpiTile("{removed}"' not in page
    # The strip replaces the count that sat on the tab row.
    assert 'id="count"' not in page
    assert 'field("Tokens"' in page
