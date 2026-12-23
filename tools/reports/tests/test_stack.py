import importlib.util
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("report_stack", HERE / "stack.py")
stack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stack)

CATALOG = {"machine": "M", "weights": {"w": {"repo": "o/r", "rev": "0142554", "quant": "`Q4`", "draft": "d"}},
           "draft": {"d": "DFlash2 `o/d` @ `a`"}, "lora": {"l": "`o/l` @ `b`"}}
PAGE = {"effort": "both ran at `high`.", "sampling": "temperature 1.0",
        "rows": [{"model": "A <x>", "weights": "w", "lora": "l", "engine": "Splash 1.0", "effort": "`high`"},
                 {"model": "B", "weights": "`gpt`, hosted", "quant": "hosted", "draft": "hosted", "engine": "hosted", "effort": "not recorded"}]}
DOC = "<html><body><main><header><h1>T</h1></header>\n<p>x</p>\n<footer>f</footer></main><script>'</main><footer'</script></body></html>"


def test_section_goes_before_the_footer_and_the_effort_after_the_header():
    out = stack.render(DOC, PAGE, CATALOG)
    order = [out.index(x) for x in ("</header>", "effort:start", "<p>x</p>", "stack:start", 'id="model-stack"', "stack:end", "<footer>")]
    assert order == sorted(order)


def test_render_is_idempotent_and_replaces_old_data():
    once = stack.render(DOC, PAGE, CATALOG)
    assert stack.render(once, PAGE, CATALOG) == once
    changed = stack.render(once, {**PAGE, "effort": "low"}, CATALOG)
    assert "both ran at" not in changed and changed.count('id="model-stack"') == 1


def test_strip_gives_back_the_original_page():
    for doc in (DOC, DOC.replace("</header>\n", "</header>")):
        assert stack.strip(stack.render(doc, PAGE, CATALOG)) == doc


def test_a_row_shows_every_column():
    out = stack.section(PAGE, CATALOG)
    for text in ("<code>o/r</code> @ <code>0142554</code>", "<code>Q4</code>", "<code>o/l</code>", "<code>o/d</code>", "Splash 1.0", "A &lt;x&gt;"):
        assert text in out
    assert out.count("<td ") == 2 * len(stack.COLUMNS)


def test_a_page_with_the_footer_after_main_and_one_without_a_header():
    out = stack.render("<body><main><h1>T</h1><p>lead</p></main><footer>f</footer></body>", PAGE, CATALOG)
    assert out.index("</p>") < out.index("effort:start") < out.index("stack:start") < out.index("</main>")


@pytest.mark.parametrize("change, message", [
    ({"pages": {}}, "add it to pages"), ({"without_stack": {"a.html": "x", "gone.html": "y"}}, "not in reports/"),
    ({"pages": {"a.html": {"rows": PAGE["rows"]}}}, "needs effort"),
    ({"pages": {"a.html": {"effort": "x", "rows": [{"model": "A", "weights": "w", "engine": "e"}]}}}, "has no effort"),
    ({"catalog": {**CATALOG, "weights": {"w": {"repo": "o/r", "rev": 142554, "quant": "q"}}}}, "put quotes around rev")])
def test_problems(tmp_path, change, message):
    (tmp_path / "a.html").write_text(DOC)
    data = {"catalog": CATALOG, "pages": {"a.html": PAGE}, "without_stack": {}, **change}
    assert any(message in p for p in stack.problems(data, tmp_path))


def test_every_report_of_the_repository_is_current():
    data = yaml.safe_load(stack.DATA.read_text(encoding="utf-8"))
    reports = stack.ROOT / "reports"
    assert stack.problems(data, reports) == []
    for name, page in data["pages"].items():
        doc = (reports / name).read_text(encoding="utf-8")
        assert stack.render(doc, page, data["catalog"]) == doc, name
