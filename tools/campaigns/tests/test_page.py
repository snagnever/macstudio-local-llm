import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from index import build_index, render_html
from load import load_all
from schema import STATUSES, TOPICS

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"
TEMPLATE = (HERE.parent / "template.html").read_text(encoding="utf-8")
REPO = HERE.parents[2]

DOM_IDS = ("q", "toggles", "active", "filters", "f-closed",
           "view-table", "view-kanban", "view-timeline")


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
    for tab in ("table", "kanban", "timeline"):
        assert f'data-tab="{tab}"' in page, tab


ALLOWED_HOSTS = {"fonts.googleapis.com", "fonts.gstatic.com", "cdn.jsdelivr.net"}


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
    assert "--plane:#f9f9f7" in page
    assert "prefers-color-scheme: dark" in page


def test_site_index_links_the_dashboard():
    html = (REPO / "reports" / "index.html").read_text(encoding="utf-8")
    nav = re.search(r'<nav class="jump".*?</nav>', html, re.S).group(0)
    assert re.findall(r'<a href="(#[^"]+)"', nav)[:2] == ["#drivers", "#campaigns"]
    section = re.search(r'<section class="block" id="campaigns">.*?</section>', html, re.S)
    assert section and 'href="campaigns.html"' in section.group(0)
    assert html.index('id="campaigns"') < html.index('id="flashnext"')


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


def _filter_source(state: dict) -> str:
    fields = re.search(r"^const FACET_FIELDS = .*?;$", TEMPLATE, re.M).group(0)
    empty = {"q": "", "status": [], "track": [], "topic": [], "model": [], "runtime": []}
    return "\n".join([fields, f"const state = {json.dumps({**empty, **state})};",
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
def test_long_lists_show_the_first_useful_options_and_every_selected_one():
    script = _js_function("visibleOptions") + """
const all = ["a", "b", "c", "d", "e"], counts = {b: 1, c: 2, d: 1};
console.log(JSON.stringify([visibleOptions(all, [], counts, 2, false), visibleOptions(all, ["e"], counts, 2, false),
  visibleOptions(all, [], counts, 2, true)]));
"""
    # An option with no result does not take a place in the closed list, unless it is selected.
    assert _run_node(script) == [["b", "c"], ["b", "c", "e"], ["a", "b", "c", "d", "e"]]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_each_filter_opens_and_closes_without_the_others():
    script = _js_function("withToggled") + """
const open = ["status", "topic"];
console.log(JSON.stringify([withToggled(open, "model"), withToggled(open, "status"), withToggled([], "track"), open]));
"""
    assert _run_node(script) == [["status", "topic", "model"], ["topic"], ["track"], ["status", "topic"]]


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


def test_filters_are_lists_of_buttons_not_dropdowns(page):
    assert "<select" not in page
    assert '"aria-pressed":String(on)' in page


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


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_window_start_is_the_first_day_two_months_back():
    script = _js_function("windowStart") + """
console.log(JSON.stringify([windowStart("2026-12-14", 3), windowStart("2027-01-31", 3)]));
"""
    assert _run_node(script) == ["2026-10-01", "2026-11-01"]


def test_table_verdict_is_cut_at_four_lines():
    assert "-webkit-line-clamp:4" in _css_rule(".verdict .vtext")


def test_filters_and_table_head_stay_on_screen():
    assert "position:sticky" in _css_rule(".bar")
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


def test_timeline_opens_on_the_last_three_months(page):
    assert 'range:"3m"' in page
    assert "Last 3 months" in page and "windowStart(today, 3)" in page


def test_detail_panel_shows_the_full_verdict(page):
    # The table cuts the verdict at four lines, so the detail panel carries the whole text.
    assert 'field("Verdict", el("p", {text:c.verdict}), true)' in page


def test_period_sits_under_the_title_not_in_its_own_column(page):
    assert '["Status","Campaign","Verdict","Links"]' in page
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
    assert "max-width:1400px" in _css_rule(".wrap")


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
    # The summary line sits on the tab row, inside the bar that stays on screen.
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
