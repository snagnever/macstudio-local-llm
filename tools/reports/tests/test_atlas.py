import copy
import importlib.util
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
spec = importlib.util.spec_from_file_location("report_atlas", HERE / "atlas.py")
atlas = importlib.util.module_from_spec(spec)
spec.loader.exec_module(atlas)


@pytest.fixture(scope="module")
def real():
    return atlas.load(), atlas.stack.load()


@pytest.fixture
def data(real):
    return copy.deepcopy(real[0])


def replaced(d):
    return next(t for t in d["rig"]["tests"] if t.get("replaced"))


def today_tests(data):
    return [t for t in data["rig"]["tests"] if t.get("today")]


def test_the_data_of_the_repository_is_valid(real):
    assert atlas.problems(real[0], real[1]["catalog"]) == []


def test_the_page_is_current(capsys):
    assert atlas.main(["--check"]) == 0, capsys.readouterr().err


def test_the_page_has_one_title_and_only_its_main_parts_in_the_contents(real):
    out = atlas.render(*real)
    assert out.count("<h1") == 1 and "<header" not in out and "themeBtn" not in out and 'class="toc"' not in out
    contents = out[out.index('<nav class="pg-toc"'):out.index("</nav>")]
    assert re.findall(r'href="#([^"]+)"', contents) == ["today", "findings", "room", "here", "cards", "market", "method", "model-stack"]


def test_every_link_inside_the_page_has_a_target():
    page = (atlas.ROOT / "reports" / atlas.PAGE).read_text(encoding="utf-8")
    ids = re.findall(r'\sid="([^"]+)"', page)
    assert [i for i in set(ids) if ids.count(i) > 1] == []
    assert [h for h in re.findall(r'href="#([^"]+)"', page) if h not in ids] == []


@pytest.mark.parametrize("change, message", [
    (lambda d: d["market"]["benchmarks"].append(copy.deepcopy(d["market"]["benchmarks"][0])), "is there twice"),
    (lambda d: d["market"]["benchmarks"][0].update(status="popular"), "unknown status popular"),
    (lambda d: d["market"]["benchmarks"][0].update(category="other"), "unknown category other"),
    (lambda d: d["market"]["benchmarks"][0].update(results=[{"model": "M", "score": 120, "unit": "%", "by": "maker", "url": "https://a"}]), "120% is not a percentage"),
    (lambda d: d["market"]["benchmarks"][0].update(results=[{"model": "M", "score": 12, "unit": "%", "by": "maker"}]), "a score has no url"),
    (lambda d: d["rig"]["tests"][0].update(state="new"), "unknown state new"),
    (lambda d: d["rig"]["tests"][0].update(public=["no-such-test"]), "no public benchmark no-such-test"),
    (lambda d: d["rig"]["tests"][0].update(sources=["bench/no-such-file.md"]), "no file bench/no-such-file.md"),
    (lambda d: d["rig"]["tests"][0].update(results=[{"weights": "no-such-pack"}]), "weights no-such-pack is not in the catalog"),
    (lambda d: d["rig"]["tests"][0].update(table={"caption": "c", "head": ["a", "b"], "rows": [["1"]]}), "a row of the table does not have"),
    (lambda d: today_tests(d)[0]["today"].pop("asks"), "today has no asks"),
    (lambda d: today_tests(d)[0]["today"].update(group="Cooking"), "unknown group Cooking"),
    (lambda d: today_tests(d)[0]["today"].update(draw="castle"), "unknown drawing castle"),
    (lambda d: d["rig"]["page"]["today"]["groups"].append("Empty"), "no test in the group Empty"),
    (lambda d: today_tests(d)[0].update(state="dropped"), "is in the table of today with the state dropped"),
    (lambda d: replaced(d)["replaced"].pop("since"), "replaced: no since"),
    (lambda d: replaced(d)["replaced"].update(by="battery-264"), "replaced: battery-264 is not a standard test"),
    (lambda d: replaced(d)["replaced"].update(words="(a"), "replaced: words: "),
    (lambda d: replaced(d).update(state="standard"), "replaced: the state is standard"),
    (lambda d: d["rig"]["cited"][0].update(public=["no-such-test"]), "rig cited: no public benchmark"),
    (lambda d: d["cards"]["rows"][0]["scores"].update({"no-such-model": 1}), "unknown model no-such-model"),
])
def test_wrong_data_is_named(real, data, change, message):
    change(data)
    assert any(message in p for p in atlas.problems(data, real[1]["catalog"]))


def test_wrong_data_stops_before_the_page_is_written(data, monkeypatch, capsys):
    data["rig"]["tests"][0]["state"] = "new"
    monkeypatch.setattr(atlas, "load", lambda: data)
    page = atlas.ROOT / "reports" / atlas.PAGE
    before = page.stat().st_mtime_ns
    assert atlas.main([]) == 1 and "unknown state new" in capsys.readouterr().err
    assert page.stat().st_mtime_ns == before


def test_text_is_escaped_and_marked_up():
    assert atlas.rich("a < b & **c** `d` [e](#f)") == 'a &lt; b &amp; <b>c</b> <code>d</code> <a href="#f">e</a>'
    assert "<script" not in atlas.rich("<script>x</script>")


def test_a_test_shows_its_details_and_its_table():
    test = {"id": "x", "name": "X", "details": [["Rule", "a < b"]], "table": {"caption": "c", "head": ["Part", "What", "Points"], "rows": [["A", "`d`", 3]]}}
    card = atlas.test_card(test, {})
    assert "<dt>Rule</dt><dd>a &lt; b</dd>" in card
    assert "<td>A</td><td><code>d</code></td><td class=num>3</td>" in card


def test_a_benchmark_takes_the_strongest_state_of_its_tests(data):
    used = next(t for t in data["rig"]["tests"] if t["state"] == "standard" and t.get("public"))
    data["rig"]["tests"].append({**used, "id": "copy", "state": "considered"})
    assert atlas.states(data)[used["public"][0]] == "standard"


def test_the_chart_leaves_out_old_tests_and_starts_with_the_most_room(data):
    rows = atlas.room_rows(data)
    assert rows and all(r["b"]["status"] not in ("superseded", "retired", "contaminated") or r["own"] for r in rows)
    scores = [float(r["local"]["score"]) for r in rows]
    assert scores == sorted(scores)


def test_the_table_of_today_has_every_marked_test_once_in_the_order_of_the_groups(data):
    out = atlas.today(data)
    ids = re.findall(r'<a class="name" href="#rig-([^"]+)"', out)
    order = data["rig"]["page"]["today"]["groups"]
    assert sorted(ids) == sorted(t["id"] for t in today_tests(data))
    groups = {t["id"]: t["today"]["group"] for t in today_tests(data)}
    assert [groups[i] for i in ids] == sorted((groups[i] for i in ids), key=order.index)
    assert out.count("<svg") == len(ids)


def test_the_state_of_a_row_comes_from_the_test(data):
    test = today_tests(data)[0]
    test["state"] = "evaluating"
    row = atlas.today_row(test, {})
    assert "st-evaluating" in row and "In evaluation" in row


def test_a_public_test_links_to_its_official_site(data):
    test = next(t for t in today_tests(data) if t.get("public"))
    sites = {b["id"]: b["url"] for b in data["market"]["benchmarks"]}
    assert f'href="{sites[test["public"][0]]}"' in atlas.today_row(test, sites)
    assert "Official site" not in atlas.today_row({**test, "public": []}, sites)
