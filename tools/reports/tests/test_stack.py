import importlib.util
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("report_stack", HERE / "stack.py")
stack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stack)

MODEL = {"name": "Big", "repo": "o/big", "maker": "O", "total": "35B", "active": "3B", "extra": "2B MTP", "experts": 256,
         "experts_active": "8 + 1 shared", "layers": 40, "context": "1M", "license": "MIT"}
CATALOG = {"machine": "M", "models": {"big": MODEL}, "weights": {"w": {"repo": "o/r", "rev": "0142554", "quant": "`Q4`", "draft": "d", "tune": "Base", "arch": "big", "disk": 35.24, "ngram": 11.5,
                               "memory": {"Splash 1.0": 25.5, "Splash 1.0.1": 40}}},
           "draft": {"d": "DFlash2, `o/d` @ `a`"}, "lora": {"l": "`o/l` @ `b`"}}
PAGE = {"effort": "both ran at `high`.", "sampling": "temperature 1.0",
        "rows": [{"model": "A <x>", "weights": "w", "lora": "l", "engine": "Splash 1.0", "effort": "`high`"},
                 {"model": "B", "weights": "`gpt`, hosted", "quant": "hosted", "draft": "hosted", "engine": "hosted", "effort": "not recorded"}]}
DOC = "<html><body><main><header><h1>T</h1></header>\n<p>x</p>\n<footer>f</footer></main><script>'</main><footer'</script></body></html>"


def test_section_goes_before_the_footer_and_the_effort_after_the_header():
    out = stack.render(DOC, PAGE, CATALOG)
    order = [out.index(x) for x in ("</header>", "effort:start", "<p>x</p>", "stack:start", 'id="model-stack"', "stack:end", "<footer>")]
    assert order == sorted(order)


def test_a_page_can_leave_out_the_effort_line():
    page = {k: v for k, v in PAGE.items() if k != "effort"} | {"effort_line": False}
    out = stack.render(stack.render(DOC, PAGE, CATALOG), page, CATALOG)
    assert "effort:start" not in out and "Splash 1.0, effort <code>high</code>" in out
    assert stack.strip(out) == DOC


def test_a_page_with_no_effort_line_says_so(tmp_path):
    (tmp_path / "a.html").write_text(DOC)
    page = {k: v for k, v in PAGE.items() if k != "effort"}
    found = lambda p: [x for x in stack.problems({"catalog": CATALOG, "pages": {"a.html": p}, "without_stack": {}}, tmp_path) if "effort" in x]
    assert found({**page, "effort_line": False}) == []
    assert found(page) == ["a.html: needs effort and rows"]
    assert found({**PAGE, "effort_line": False}) == ["a.html: has effort_line: false, so remove its effort"]


def test_render_is_idempotent_and_replaces_old_data():
    once = stack.render(DOC, PAGE, CATALOG)
    assert stack.render(once, PAGE, CATALOG) == once
    changed = stack.render(once, {**PAGE, "effort": "low"}, CATALOG)
    assert "both ran at" not in changed and changed.count('id="model-stack"') == 1


def test_strip_gives_back_the_original_page():
    for doc in (DOC, DOC.replace("</header>\n", "</header>")):
        assert stack.strip(stack.render(doc, PAGE, CATALOG)) == doc


def test_a_row_shows_the_whole_stack():
    out = stack.section(PAGE, CATALOG)
    for text in ("Base: <code>o/r</code> @ <code>0142554</code>", "<code>Q4</code>", "<code>o/l</code>", "DFlash2 drafts:</b> <code>o/d</code>",
                 "Splash 1.0, effort <code>high</code>", "A &lt;x&gt;", "Hosted models", "effort not recorded"):
        assert text in out


def test_a_pack_shows_its_size_with_the_memory_of_the_engines_that_ran():
    out = stack.section(PAGE, CATALOG)
    assert "35.2 GB on disk (11.5 GB of it n-gram table) · in memory 25.5 GB (Splash 1.0)<" in out
    assert out.count("Size:</b>") == 1 and out.count("GB on disk") == 1
    other = stack.section({**PAGE, "lang": "pt", "rows": [{**PAGE["rows"][0], "engine": "Splash 2.0"}]}, CATALOG)
    assert "35,2 GB em disco" in other and "25,5 GB (Splash 1.0), 40,0 GB (Splash 1.0.1)" in other
    text = {"model": "T", "weights": "text", "arch": "big", "engine": "e", "effort": "`low`"}
    assert "size on disk not recorded · memory not recorded" in stack.section({**PAGE, "rows": [text]}, CATALOG)
    assert "12.0 GB on disk · memory not recorded" in stack.section({**PAGE, "rows": [{**text, "disk": 12}]}, CATALOG)


def test_a_page_with_only_hosted_models_has_no_size():
    out = stack.section({**PAGE, "rows": PAGE["rows"][1:]}, CATALOG)
    assert "on disk" not in out and "Size:" not in out


def test_a_model_shows_its_parameters():
    out = stack.section(PAGE, CATALOG)
    assert "35B parameters, 3B active, plus 2B MTP · MoE, 256 experts, 8 + 1 shared active per token · 40 layers · 1M native context · MIT" in out
    dense = {**MODEL, "total": "27B", "active": None, "extra": None, "experts": None, "kind": "dense"}
    assert stack.model_facts(dense, stack.TEXT["en"]).startswith("27B parameters, all active · dense · 40 layers")


def test_tests_of_one_pack_share_a_row_and_another_draft_gets_its_own():
    row = PAGE["rows"][0]
    page = {**PAGE, "rows": [row, {**row, "model": "A2", "effort": "`max`"}, {**row, "model": "A3", "draft": "none"}]}
    out = stack.section(page, CATALOG)
    assert out.count('class="pack"') == 2 and out.count("o/big") == 1 and out.count("<code>o/d</code>") == 1
    assert "no draft" in out


def test_a_row_that_cites_several_models_shows_the_parameters_of_each():
    small = {**MODEL, "name": "Small", "repo": "o/small", "total": "9B"}
    page = {**PAGE, "rows": [{"model": "Cited", "weights": "both", "arch": ["big", "small"], "engine": "e", "effort": "`low`"}]}
    out = stack.section(page, {**CATALOG, "models": {"big": MODEL, "small": small}})
    assert "35B parameters" in out and "9B parameters" in out and out.count("Cited") == 1


def test_a_page_with_the_footer_after_main_and_one_without_a_header():
    out = stack.render("<body><main><h1>T</h1><p>lead</p></main><footer>f</footer></body>", PAGE, CATALOG)
    assert out.index("</p>") < out.index("effort:start") < out.index("stack:start") < out.index("</main>")


@pytest.mark.parametrize("change, message", [
    ({"pages": {}}, "add it to pages"), ({"without_stack": {"a.html": "x", "gone.html": "y"}}, "not in reports/"),
    ({"pages": {"a.html": {"rows": PAGE["rows"]}}}, "needs effort"),
    ({"pages": {"a.html": {"effort": "x", "rows": [{"model": "A", "weights": "w", "engine": "e"}]}}}, "has no effort"),
    ({"catalog": {**CATALOG, "weights": {"w": {"repo": "o/r", "rev": 142554, "quant": "q"}}}}, "put quotes around rev"),
    ({"catalog": {**CATALOG, "weights": {"w": {"repo": "o/r", "rev": "a", "quant": "q", "arch": "big"}}}}, "has no tune"),
    ({"catalog": {**CATALOG, "weights": {"w": {**CATALOG["weights"]["w"], "disk": None}}}}, "has no disk"),
    ({"catalog": {**CATALOG, "weights": {"w": {**CATALOG["weights"]["w"], "memory": 25}}}}, "has no memory"),
    ({"catalog": {**CATALOG, "models": {"big": {**MODEL, "active": None}}}}, "has no active"),
    ({"catalog": {**CATALOG, "models": {}}}, "no model 'big'"),
    ({"pages": {"a.html": {"effort": "x", "rows": [{"model": "A", "weights": "text", "engine": "e", "effort": "f"}]}}}, "needs arch")])
def test_problems(tmp_path, change, message):
    (tmp_path / "a.html").write_text(DOC)
    data = {"catalog": CATALOG, "pages": {"a.html": PAGE}, "without_stack": {}, **change}
    assert any(message in p for p in stack.problems(data, tmp_path))


@pytest.mark.parametrize("built", [True, False])
def test_a_page_that_git_does_not_track_can_be_absent(tmp_path, built):
    (tmp_path / "a.html").write_text(DOC)
    if built:
        (tmp_path / "tracker.html").write_text("x")
    data = {"catalog": CATALOG, "pages": {"a.html": PAGE}, "without_stack": {}, "not_tracked": {"tracker.html": "x"}}
    assert not [p for p in stack.problems(data, tmp_path) if "tracker.html" in p]


def test_a_page_that_git_does_not_track_is_listed_once(tmp_path):
    (tmp_path / "a.html").write_text(DOC)
    data = {"catalog": CATALOG, "pages": {"a.html": PAGE}, "without_stack": {}, "not_tracked": {"a.html": "x"}}
    assert "a.html: in more than one list" in stack.problems(data, tmp_path)


def test_a_page_can_take_its_rows_from_the_drivers_block():
    slot = {"name": "S", "weights": "w", "effort": {"value": "xhigh", "origin": "Splash default"},
            "speed": [{"context": "32K", "engine": "Splash 0.9", "effort": "high"}]}
    block = {"kinds": {"original": {"n": 0, "nick": "o", "label": "Original"}, "concise": {"n": 1, "nick": "c", "label": "Concise"}},
             "list": [{"id": "big", "name": "Big", "engine": "Splash 1.0", "slots": {"original": {"gap": "none"}, "concise": slot},
                       "rollback": {**slot, "engine": "mlx-serve 1.0", "lora": "l", "speed": []}}]}
    page = stack.driver_page(block)
    assert page["rows"] == [
        {"model": "Big, slot c (Concise): S", "weights": "w", "engine": "Splash 1.0", "effort": "`xhigh`, Splash default"},
        {"model": "Big, slot c: S, speed at 32K", "weights": "w", "engine": "Splash 0.9", "effort": "`high`"},
        {"model": "Big, rollback driver (no slot): S", "weights": "w", "lora": "l", "engine": "mlx-serve 1.0", "effort": "`xhigh`, Splash default"}]
    assert "`xhigh`" in page["effort"] and "Big" in page["effort"]


def test_the_pack_of_an_earlier_run_gets_its_own_row():
    slot = {"name": "S", "weights": "w", "effort": {"value": "xhigh", "origin": "launcher"}}
    block = {"kinds": {"concise": {"n": 1, "nick": "c", "label": "Concise"}},
             "list": [{"name": "Big", "engine": "E 2", "slots": {"concise": slot},
                       "runs": {"old": {"title": "May", "names": {"concise": "S, old table"}, "packs": {"concise": "x"}, "engine": "E 1", "effort": "high"}}}]}
    assert stack.driver_page(block)["rows"][1] == {"model": "Big, slot c in an earlier run: S, old table", "weights": "x", "engine": "E 1", "effort": "`high`"}


def test_the_effort_of_a_driver_with_different_slots_names_each_slot():
    def slot(value, origin):
        return {"name": "S", "weights": "w", "effort": {"value": value, "origin": origin}}
    block = {"kinds": {"original": {"n": 0, "nick": "o", "label": "Original"}, "concise": {"n": 1, "nick": "c", "label": "Concise"}},
             "list": [{"name": "Big", "engine": "E 1", "slots": {"original": slot("high", "launcher"), "concise": slot("high", "launcher")}},
                      {"name": "Two", "engine": "E 1", "slots": {"original": slot("xhigh", "E default"), "concise": slot("xhigh", "launcher")},
                       "rollback": slot("not recorded", "not set by the launcher")}]}
    assert stack.driver_page(block)["effort"] == (
        "Big: `high` in every slot. Two: slot o (S): `xhigh`, E default; slot c (S): `xhigh`; "
        "rollback driver (S): not recorded, not set by the launcher.")


def test_a_speed_test_at_another_effort_than_the_slot_gets_its_own_row():
    measures = [{"context": c, "engine": "E 1", "effort": "xhigh"} for c in ("32K", "128K", "256K")]
    slot = {"name": "S", "weights": "w", "effort": {"value": "not recorded", "origin": "not set by the launcher"}, "speed": measures}
    block = {"kinds": {"original": {"n": 0, "nick": "o", "label": "Original"}}, "list": [{"name": "Big", "engine": "E 1", "slots": {"original": slot}}]}
    assert stack.driver_page(block)["rows"][1] == {"model": "Big, slot o: S, speed at 32K, 128K and 256K", "weights": "w", "engine": "E 1", "effort": "`xhigh`"}


def test_the_sampling_of_a_page_names_the_slots_that_differ():
    def slot(value, origin):
        return {"name": "S", "weights": "w", "effort": {"value": "high", "origin": "launcher"}, "sampling": {"value": value, "origin": origin}}
    block = {"kinds": {"original": {"n": 0, "nick": "o", "label": "Original"}, "concise": {"n": 1, "nick": "c", "label": "Concise"}},
             "list": [{"name": "Big", "engine": "E 1", "slots": {"original": slot("t 1.0.", "launcher"), "concise": slot("t 1.0.", "launcher")}},
                      {"name": "Two", "engine": "E 1", "slots": {"original": slot("t 1.0.", "launcher"), "concise": {"gap": "none"}},
                       "rollback": slot("not recorded", "not set by the launcher")}]}
    assert stack.driver_page(block)["sampling"] == (
        "Big: t 1.0 in every slot. Two: slot o (S): t 1.0; rollback driver (S): not recorded, not set by the launcher.")
    assert "sampling" not in stack.driver_page({**block, "list": [{"name": "B", "engine": "E", "slots": {"original": {"name": "S", "weights": "w", "effort": {"value": "h", "origin": "launcher"}},
                                                                                             "concise": {"gap": "none"}}}]})


def test_load_keeps_the_other_keys_of_a_page_and_the_other_pages(tmp_path):
    path = tmp_path / "stacks.yaml"
    path.write_text("""drivers: {kinds: {original: {n: 0, nick: o, label: Original}}, list: [{name: Big, engine: E 1, slots: {original: {name: S, weights: w, effort: {value: high, origin: launcher}}}}]}
pages: {a.html: {rows: drivers, sampling: s}, b.html: {effort: e, rows: [{model: M}]}}
""")
    pages = stack.load(path)["pages"]
    assert pages["a.html"]["sampling"] == "s" and pages["a.html"]["rows"][0]["model"] == "Big, slot o (Original): S"
    assert pages["b.html"] == {"effort": "e", "rows": [{"model": "M"}]}


def test_every_report_of_the_repository_is_current():
    data = stack.load()
    reports = stack.ROOT / "reports"
    assert stack.problems(data, reports) == []
    for name, page in data["pages"].items():
        doc = (reports / name).read_text(encoding="utf-8")
        assert stack.render(doc, page, data["catalog"]) == doc, name
