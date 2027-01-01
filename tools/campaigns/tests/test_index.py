from index import build_index, dump_json, render_html
from schema import normalize

CAMPAIGN_KEYS = {"id", "short_title", "title", "status", "track", "topics", "plain_question", "about", "plain_result", "created", "started", "finished",
                 "question", "verdict", "models", "runtimes", "compares", "machine", "metrics", "parts",
                 "depends_on", "superseded_by", "notes", "source", "links", "days", "compute_hours",
                 "tokens_out", "tokens_in", "waiting_for", "next_step", "readiness", "missing"}
REPO = "https://github.com/snagnever/macstudio-local-llm"
BLOB = f"{REPO}/blob/main/bench/c1/"


def camp(cid="c1", **extra):
    return normalize({"id": cid, "title": "T", "status": "unknown", "track": "runtime", "topics": ["speed"],
                      "created": "2026-12-01", **extra})


def test_minimal_unknown_campaign_gets_all_defaults():
    idx = build_index([camp()], [])
    c = idx["campaigns"][0]
    assert set(c) == CAMPAIGN_KEYS
    assert idx["schema_version"] == 1
    for key in ("models", "runtimes", "metrics", "parts", "depends_on", "links"):
        assert c[key] == []
    assert c["started"] is None and c["notes"] == ""
    assert c["source"] == "bench/c1/campaign.yaml"
    assert "idea" in idx["statuses"] and "runtime" in idx["tracks"] and "speed" in idx["topics"]
    assert c["topics"] == ["speed"]
    assert c["waiting_for"] == [] and c["next_step"] is None


def test_waiting_for_and_next_step_reach_the_page():
    c = build_index([camp(waiting_for=["user"], next_step="Choose the judge")], [])["campaigns"][0]
    assert (c["waiting_for"], c["next_step"]) == (["user"], "Choose the judge")


def test_the_readiness_reaches_the_page():
    found = build_index([camp(), camp("c2")], [], [], {"c1": {"readiness": "preparing", "missing": ["scripts/: no file"]}})["campaigns"]
    assert {c["id"]: (c["readiness"], c["missing"]) for c in found} == {"c1": ("preparing", ["scripts/: no file"]), "c2": (None, [])}


def test_links_are_resolved():
    c = camp(links={"plans": ["plan.md"], "summary": "results/summary.md",
                    "reports": ["x.html"], "demos": ["demo"], "prs": [96],
                    "branch": "feat/x", "references": ["https://example.com/a/b"]})
    links = build_index([c], [])["campaigns"][0]["links"]
    by_kind = {}
    for link in links:
        by_kind.setdefault(link["kind"], []).append(link)
    assert by_kind["summary"][0]["href"] == BLOB + "results/summary.md"
    assert by_kind["plan"][0]["href"] == BLOB + "plan.md"
    assert by_kind["report"][0]["href"] == "x.html"
    assert by_kind["demo"][0]["href"] == f"{REPO}/tree/main/bench/c1/demo"
    assert by_kind["pr"][0]["href"] == f"{REPO}/pull/96"
    assert by_kind["pr"][0]["label"] == "#96"
    assert by_kind["branch"][0]["href"] == f"{REPO}/tree/feat/x"
    assert by_kind["reference"][0]["label"] == "example.com"


def test_backlog_items_get_reference_links():
    item = {"id": "i1", "title": "T", "track": "runtime", "topics": ["speed"], "created": "2026-12-01",
            "question": "Q?", "status": "idea", "references": ["https://a.org/x"]}
    entry = build_index([], [item])["backlog"][0]
    assert entry["status"] == "idea"
    assert entry["models"] == [] and entry["notes"] == "" and entry["topics"] == ["speed"]
    assert entry["links"] == [{"kind": "reference", "label": "a.org", "href": "https://a.org/x"}]


def test_campaigns_sorted_newest_first():
    a = camp("a", created="2026-12-01")
    b = camp("b", created="2026-12-01", started="2026-12-05")
    c = camp("c", created="2026-12-01", started="2026-12-02", finished="2026-12-07")
    d = camp("d", created="2026-12-05")
    ids = [x["id"] for x in build_index([a, b, c, d], [])["campaigns"]]
    assert ids == ["c", "b", "d", "a"]


def test_render_html_escapes_script_close():
    idx = build_index([camp(notes="</script><b>")], [])
    tpl = '<script type="application/json" id="campaigns-data"><!-- CAMPAIGNS_JSON --></script>'
    out = render_html(idx, tpl)
    assert out.count("</script>") == 1
    assert out.endswith("</script>")
    assert "\\u003c/script>" in out


def test_dump_json_format():
    assert dump_json({"a": "é"}) == '{\n  "a": "é"\n}\n'


def test_repo_path_references_link_to_github():
    item = {"id": "i1", "title": "T", "track": "runtime", "topics": ["speed"], "created": "2026-12-01",
            "question": "Q?", "status": "idea",
            "references": ["research/note-20261214.md", "/docs/x.md", "https://a.org/x"]}
    links = build_index([], [item])["backlog"][0]["links"]
    assert links[0] == {"kind": "doc", "label": "research/note-20261214.md",
                        "href": f"{REPO}/blob/main/research/note-20261214.md"}
    assert links[1]["href"] == f"{REPO}/blob/main/docs/x.md"
    assert links[2]["kind"] == "reference"


def test_days_count_both_the_first_and_the_last_day():
    idx = build_index([camp("a", started="2026-12-08", finished="2026-12-08"),
                       camp("b", started="2026-11-30", finished="2026-12-02", compute_hours=6.25),
                       camp("c", started="2026-12-01")], [])
    by_id = {c["id"]: c for c in idx["campaigns"]}
    assert (by_id["a"]["days"], by_id["b"]["days"], by_id["c"]["days"]) == (1, 3, None)
    assert by_id["b"]["compute_hours"] == 6.25 and by_id["a"]["compute_hours"] is None


def test_token_counts_pass_through_to_the_index():
    c = build_index([camp(tokens_out=27, tokens_in=111)], [])["campaigns"][0]
    assert (c["tokens_out"], c["tokens_in"]) == (27, 111)
    assert build_index([camp()], [])["campaigns"][0]["tokens_out"] is None


def test_github_file_references_are_docs_named_by_their_path():
    from index import _reference
    url = "https://github.com/other/repo/blob/main/research/note-20261209.md"
    assert _reference(url) == {"kind": "doc", "label": "research/note-20261209.md", "href": url}
    assert _reference("https://github.com/other/repo")["kind"] == "reference"
    assert _reference("https://huggingface.co/a/b") == {"kind": "reference", "label": "huggingface.co",
                                                        "href": "https://huggingface.co/a/b"}


def test_the_plain_words_of_the_live_page_reach_the_page():
    index = build_index([camp(plain_question="Is it fast?", about="We measure it."), camp("c2")], [])
    assert {c["id"]: (c["plain_question"], c["about"]) for c in index["campaigns"]} == {"c1": ("Is it fast?", "We measure it."), "c2": (None, None)}


def test_the_sides_of_a_campaign_reach_the_page():
    index = build_index([camp(compares=["a on x-1", "a on x-2"]), camp("c2")], [])
    assert {c["id"]: c["compares"] for c in index["campaigns"]} == {"c1": ["a on x-1", "a on x-2"], "c2": []}


def test_the_order_of_the_next_campaigns_and_the_short_title_reach_the_page():
    index = build_index([camp(short_title="Short"), camp("c2")], [], ["c2", "c1"])
    assert index["next"] == ["c2", "c1"] and build_index([camp()], [])["next"] == []
    assert {c["id"]: c["short_title"] for c in index["campaigns"]} == {"c1": "Short", "c2": None}
