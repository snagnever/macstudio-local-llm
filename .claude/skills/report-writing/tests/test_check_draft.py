"""Tests of the checks of a draft: each number against its record, and each change against a point of the review."""
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/check_draft.py"
sys.path.insert(0, str(SCRIPT.parent))
import check_draft as cd  # noqa: E402

PAGE = """<html><head><title>Alpha gets 254 of 264</title></head><body><main>
<p class="lead">Alpha 1.5 got <b>254</b> of the 264 questions on oMLX 0.8.9 with 128K tokens.</p>
<section id="time"><h2>It is slower</h2><p>It took 129 minutes. Over 100 replies it adds up to 2 min 41 s.</p></section>
<section id="end"><h2>Conclusion</h2><p>Alpha got 254 of 264.</p><h3>Next steps</h3></section>
<section id="numbers"><h2>All the numbers</h2><p>It wrote 987 tokens.</p></section>
</main></body></html>"""
SUMMARY = """| arm | total | generation | queue |
|---|---:|---:|---:|
| Alpha, high | 254 | 129 min | 172 min |
| Alpha, max | 257 | 311 min | 354 min |

O total é 1.656.243 tokens e 0,405 do outro.
"""
ROWS = [{"model": "alpha", "reasoning_effort": "high", "suite": "gpqa", "correct": True, "elapsed_s": 10.0},
        {"model": "alpha", "reasoning_effort": "high", "suite": "gpqa", "correct": False, "elapsed_s": 20.0},
        {"model": "beta", "reasoning_effort": "high", "suite": "gpqa", "correct": True, "elapsed_s": 60.0}]


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "draft.html").write_text(PAGE)
    (tmp_path / "summary.md").write_text(SUMMARY)
    (tmp_path / "rows.jsonl").write_text("\n".join(map(json.dumps, ROWS)) + "\n")
    (tmp_path / "speed.json").write_text(json.dumps({"model": "alpha", "runs": [{"turn_s": 7.41}, {"turn_s": 5.80}]}))
    return tmp_path


def entry(**changes):
    return {"say": "It took 129 minutes", "number": "129", "who": "Alpha, high, generation time",
            "from": {"file": "summary.md", "line": "| Alpha, high |", "column": "generation"}, **changes}


def check(repo, *entries):
    """The result of the first entry, and all the lines."""
    (repo / "sources.yaml").write_text(yaml.safe_dump({"page": "draft.html", "numbers": list(entries)}, sort_keys=False))
    results = cd.check_numbers(repo / "sources.yaml", repo)
    return results[0], results


# ---------- a number against its record ----------

def test_a_number_in_the_line_of_the_record_passes_and_shows_the_line(repo):
    result, _ = check(repo, entry())
    assert result.ok
    assert "Alpha, high" in result.detail and "generation" in result.detail  # the header tells which column it is


def test_a_number_of_another_line_fails(repo):
    result, _ = check(repo, entry(**{"from": {"file": "summary.md", "line": "| Alpha, max |", "column": "generation"}}))
    assert result.ok is False


def test_a_row_of_a_table_needs_the_column_of_the_measure(repo):
    row = {"file": "summary.md", "line": "| Alpha, high |"}
    result, _ = check(repo, entry(**{"from": row}))
    assert result.ok is False and "column" in result.detail and "queue" in result.detail
    (repo / "draft.html").write_text(PAGE.replace("129 minutes", "172 minutes"))
    queue = entry(say="It took 172 minutes", number="172")
    assert check(repo, queue)[0].ok is False
    assert check(repo, {**queue, "from": {**row, "column": "queue"}})[0].ok
    assert "no column" in check(repo, {**queue, "from": {**row, "column": "memory"}})[0].detail


def test_a_line_that_is_not_in_the_record_or_is_there_twice_fails(repo):
    assert "no line" in check(repo, entry(**{"from": {"file": "summary.md", "line": "| Beta |"}}))[0].detail
    assert "2 lines" in check(repo, entry(**{"from": {"file": "summary.md", "line": "| Alpha"}}))[0].detail


def test_a_summary_in_portuguese_has_its_own_separators(repo):
    (repo / "draft.html").write_text(PAGE.replace("129 minutes", "1,656,243 tokens, 0.41 of the other"))
    source = {"file": "summary.md", "line": "O total é"}
    assert "one of" in check(repo, entry(say="0.41 of the other", number="0.41", **{"from": source}))[0].detail
    assert check(repo, entry(say="1,656,243 tokens", number="1,656,243", **{"from": source}))[0].ok
    assert check(repo, entry(say="0.41 of the other", number="0.41", **{"from": source}))[0].ok


def test_json_field_with_the_rounding_of_the_page(repo):
    (repo / "draft.html").write_text(PAGE.replace("129 minutes", "7.4 seconds"))
    source = {"file": "speed.json", "at": "runs.0.turn_s"}
    assert check(repo, entry(say="7.4 seconds", number="7.4", **{"from": source}))[0].ok
    source["at"] = "runs.1.turn_s"
    assert check(repo, entry(say="7.4 seconds", number="7.4", **{"from": source}))[0].ok is False


def test_rows_with_a_calculation(repo):
    (repo / "draft.html").write_text(PAGE.replace("129 minutes", "15 seconds"))
    source = {"file": "rows.jsonl", "where": {"model": "alpha"}, "field": "elapsed_s", "take": "mean"}
    result, _ = check(repo, entry(say="15 seconds", number="15", **{"from": source}))
    assert result.ok
    assert "model=alpha" in result.detail and "reasoning_effort=high" in result.detail and "2 rows" in result.detail


def test_rows_of_two_models_fail_also_when_the_value_agrees(repo):
    (repo / "draft.html").write_text(PAGE.replace("129 minutes", "30 seconds"))
    source = {"file": "rows.jsonl", "field": "elapsed_s", "take": "mean"}
    result, _ = check(repo, entry(say="30 seconds", number="30", **{"from": source}))
    assert result.ok is False and "alpha, beta" in result.detail


def test_rows_inside_a_json_and_rows_of_more_than_one_file(repo):
    (repo / "draft.html").write_text(PAGE.replace("129 minutes", "90 seconds"))
    (repo / "runs.json").write_text(json.dumps({"engine": "omlx", "runs": [{"arm": "a", "turn_s": 90}, {"arm": "b", "turn_s": 60}]}))
    seconds = entry(say="It took 90 seconds", number="90")
    result, _ = check(repo, {**seconds, "from": {"file": "runs.json", "at": "runs", "where": {"arm": "a"}, "field": "turn_s"}})
    assert result.ok and "engine=omlx" in result.detail and "arm=a" in result.detail
    (repo / "more.jsonl").write_text(json.dumps({**ROWS[0], "elapsed_s": 60.0}))
    source = {"file": ["rows.jsonl", "more.jsonl"], "where": {"model": "alpha"}, "field": "elapsed_s", "take": "sum"}
    assert check(repo, {**seconds, "from": source})[0].ok


def test_count_of_rows(repo):
    (repo / "draft.html").write_text(PAGE.replace("129 minutes", "1 answer"))
    source = {"file": "rows.jsonl", "where": {"model": "alpha", "correct": True}, "take": "count"}
    assert check(repo, entry(say="It took 1 answer", number="1", **{"from": source}))[0].ok


def test_a_number_that_you_calculated_and_a_duration(repo):
    sources = {"a": {"file": "speed.json", "at": "runs.0.turn_s"}, "b": {"file": "speed.json", "at": "runs.1.turn_s"}}
    result, _ = check(repo, entry(say="adds up to 2 min 41 s", number="2 min 41 s", calc="(a - b) * 100", **{"from": sources}))
    assert result.ok and "(a - b) * 100" in result.detail
    result, _ = check(repo, entry(say="adds up to 2 min 41 s", number="2 min 41 s", calc="(a - b) * 200", **{"from": sources}))
    assert result.ok is False


def test_a_value_of_a_line_in_a_calculation_is_named(repo):
    sources = {"a": {"file": "summary.md", "line": "O total é", "value": "0,405"}}
    assert check(repo, entry(calc="a * 1000 / 405 * 129", **{"from": sources}))[0].ok
    sources["a"]["value"] = "130"
    assert check(repo, entry(calc="a", **{"from": sources}))[0].ok is False


def test_calc_runs_only_arithmetic(repo):
    sources = {"a": {"file": "speed.json", "at": "runs.0.turn_s"}}
    assert check(repo, entry(calc="__import__('os')", **{"from": sources}))[0].ok is False


def test_nearest_accepts_a_rounded_number_and_not_a_wrong_one(repo):
    (repo / "draft.html").write_text(PAGE.replace("129 minutes", "130 minutes"))
    assert check(repo, entry(say="130 minutes", number="130", **{"from": {"file": "summary.md", "line": "| Alpha, high |", "column": "generation"}}))[0].ok is False
    assert check(repo, entry(say="130 minutes", number="130", nearest=10, **{"from": {"file": "summary.md", "line": "| Alpha, high |", "column": "generation"}}))[0].ok


def test_words_that_are_not_on_the_page_fail(repo):
    assert "not on the page" in check(repo, entry(say="It took 129 hours"))[0].detail
    assert "not in the words" in check(repo, entry(number="311"))[0].detail


@pytest.mark.parametrize("change", [{"who": None}, {"from": None}, {"other": 1}])
def test_an_incomplete_entry_is_an_error(repo, change):
    with pytest.raises(cd.Problem):
        check(repo, {k: v for k, v in entry(**change).items() if v is not None})


# ---------- the numbers with no record ----------

def missing(results):
    return {r.name: r.ok for r in results if "no source" in r.detail}


def test_the_numbers_with_no_source_are_listed(repo):
    found = missing(check(repo, entry())[1])
    assert found["254 (title)"] is False
    assert found["254 (lead)"] is False
    assert found["254 (Conclusion)"] is False
    assert found["2 min 41 s (It is slower)"] is None  # outside of the title, the lead and the conclusion: to read
    assert "129 (It is slower)" not in found


def test_a_number_of_the_list_of_mistakes_needs_a_source(repo):
    (repo / "draft.html").write_text(PAGE.replace("It is slower", "What I ran into along the way"))
    assert missing(check(repo, entry())[1])["100 (What I ran into along the way)"] is False


def test_versions_sizes_in_names_and_all_the_numbers_are_not_listed(repo):
    names = " ".join(missing(check(repo, entry())[1]))
    for number in ("1.5", "0.8.9", "128", "987"):
        assert number not in names


def test_one_entry_can_have_more_than_one_place_and_given_needs_no_record(repo):
    total = entry(say=["Alpha gets 254", "got 254 of the 264", "Alpha got 254 of 264"], number="254",
                  **{"from": {"file": "summary.md", "line": "| Alpha, high |", "column": "total"}})
    size = {"say": ["254 of 264", "of the 264 questions"], "number": "264", "given": "The size of the three benchmarks"}
    results = check(repo, total, size, entry())[1]
    assert all(r.ok is not False for r in results), [str(r) for r in results]
    assert set(missing(results)) == {"100 (It is slower)", "2 min 41 s (It is slower)"}


def test_the_title_and_the_summary_of_the_review_are_read_too(repo):
    data = {"page": "draft.html", "title": "Alpha takes 7 hours", "summary": "It got 11 right.", "numbers": [entry()]}
    (repo / "sources.yaml").write_text(yaml.safe_dump(data))
    found = missing(cd.check_numbers(repo / "sources.yaml", repo))
    assert found["7 (title)"] is False and found["11 (summary)"] is False and "254 (title)" not in found


# ---------- the changes and the points ----------

DRAFT = PAGE.replace("It took 129 minutes.", "It needed 129 minutes.").replace("Alpha got 254 of 264.</p>", "Alpha got 254 of 264. It stays.</p>")


def test_a_change_with_no_point_is_out():
    results = {r.name: r for r in cd.check_changes(PAGE, DRAFT, [{"id": 1, "where": "end"}])}
    assert results["Conclusion"].ok and "point 1" in results["Conclusion"].detail
    assert results["It is slower"].ok is False and "It needed 129 minutes" in results["It is slower"].detail
    assert "lead" not in results


def test_a_section_that_left_needs_a_point_with_a_quote_of_it():
    draft = PAGE.replace(PAGE[PAGE.index('<section id="time">'):PAGE.index('<section id="end">')], "")
    assert next(r for r in cd.check_changes(PAGE, draft, []) if r.name == "It is slower").ok is False
    points = [{"id": 2, "where": "lead", "quote": "It took 129 minutes."}]
    assert next(r for r in cd.check_changes(PAGE, draft, points) if r.name == "It is slower").ok


def test_the_share_of_the_words_that_stay():
    assert cd.check_changes(PAGE, PAGE, [])[-1].value == "100%"
    assert cd.check_changes(PAGE, DRAFT, [])[-1].value != "100%"


# ---------- the command ----------

def test_the_command_fails_when_a_number_is_out(repo):
    check(repo, entry())
    run = subprocess.run(["uv", "run", str(SCRIPT), "numbers", "sources.yaml", "--repo", str(repo)], cwd=repo, capture_output=True, text=True)
    assert run.returncode == 1 and "OUT 254 (title)" in run.stdout
    assert "see It is slower: 2 numbers with no source — 100, 2 min 41 s" in run.stdout
