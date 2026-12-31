"""Tests of the full review: the text for the opinion, the measures of the structure and the review artifact."""
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts/full_review.py"
sys.path.insert(0, str(SCRIPT.parent))
import full_review as fr  # noqa: E402

PAGE = """<!doctype html>
<html lang="en"><head><title>Old title</title><style>main p{color:red}
@font-face{font-family:"S";src:url(assets/fonts/s.woff2)}</style>
<script>document.documentElement.classList.add("js")</script></head>
<body><!-- page-top:start (tools/reports/page.py) -->
<div class="pg-top"><a href="index.html">All reports</a></div>
<div class="pg-head"><h1><span class="nb">Alpha</span> is faster than Beta</h1><p class="pg-meta">By Vitor</p></div>
<div class="pg-body"><nav class="pg-toc"><a href="#hard">Hard</a></nav>
<!-- page-top:end -->
<main>
<p class="lead">Alpha 1.5 against Beta, 42 GB &amp; 72 GB.</p>
<p>My driver stays.</p>
<section id="hard" data-toc="Hard problems"><h2>On hard problems it thinks more</h2>
<p>It wrote 1.5 times more.</p>
<ul><li>One <a href="other.html">link</a></li></ul>
<div class="panel"><h3>Solved</h3><div class="bar"><span>Alpha</span><b>67</b></div>
<p class="small cap">They tied.</p></div>
<p>After the chart.</p></section>
<section id="limits"><h2>What I can't tell you yet</h2><ul><li>One.</li><li>Two.</li></ul></section>
<section id="numbers"><h2>All the numbers</h2>
<details><summary>Every score</summary><table><tr><th>A</th><td>1</td></tr></table></details></section>
<!-- model-stack:start --><section id="model-stack"><h2>Full stack</h2><p>Alpha, 35B.</p></section><!-- model-stack:end -->
<footer><p>Tested in December.</p></footer>
</main><!-- page-end:start (tools/reports/page.py) -->
</div><script>frame()</script><!-- page-end:end -->
</body></html>
"""
DRAFT = PAGE.replace("My driver stays.", "Alpha stays.")
REVIEW = {
    "page": "today.html", "draft": "draft.html", "lang": "pt", "round": 1, "name": "Revisão da página Alpha",
    "title": "Alpha is fast, but Beta solves more", "summary": "Two models, 100 problems.",
    "verdict": "Vale ler depois de um corte.", "opinion": "opinion.md", "my_view": "Concordo com o corte.", "meaning": [],
    "points": [
        {"id": 1, "areas": ["structure", "relevance"], "weight": "high", "where": "hard", "quote": "It wrote 1.5 times more.",
         "problem": "A decisão não aparece.", "change": "Entra uma conclusão."},
        {"id": 2, "areas": ["voice"], "weight": "low", "where": "lead", "quote": "My driver stays.",
         "problem": "Palavra interna.", "ask": "Por que o Alpha fica?"},
    ],
}


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "assets/fonts").mkdir(parents=True)
    (tmp_path / "assets/fonts/s.woff2").write_bytes(b"font")
    (tmp_path / "today.html").write_text(PAGE)
    (tmp_path / "draft.html").write_text(DRAFT)
    (tmp_path / "opinion.md").write_text("**1. Verdict.** Worth reading </script><b>x</b>")
    editor = tmp_path / "editor"
    editor.mkdir()
    for name in ("editable.js", "editable.css"):
        (editor / name).write_text("/* editor */")
    return tmp_path


def build(folder, **changes):
    (folder / "review.yaml").write_text(yaml.safe_dump({**REVIEW, **changes}, allow_unicode=True))
    fr.build(folder / "review.yaml", folder / "out", folder / "editor")
    return (folder / "out/index.html").read_text()


# ---------- the text for the opinion ----------

def test_text_has_what_a_reader_sees():
    text = fr.reader_text(PAGE)
    assert text.startswith("# Alpha is faster than Beta\n")
    assert "## On hard problems it thinks more" in text
    assert "42 GB & 72 GB" in text
    assert "- One link" in text
    assert "[closed section: Every score]" in text


def test_text_has_no_frame_no_code_and_no_closed_table():
    text = fr.reader_text(PAGE)
    for hidden in ("All reports", "frame()", "color:red", "By Vitor", "| 1"):
        assert hidden not in text


def test_text_has_no_signature():
    signed = PAGE.replace("<footer>", "<footer><p><b>Method.</b> Two runs.</p>").replace("</footer>", "<p><b>Vitor and Claude</b></p></footer>")
    text = fr.reader_text(signed)
    assert "Vitor" not in text and "Method. Two runs." in text and "Tested in December." in text


# ---------- the measures ----------

def measure(page, name):
    return next(m for m in fr.measures(page) if m.name == name)


def test_words_stop_at_all_the_numbers_and_leave_out_tables_and_chart_labels():
    base = measure(PAGE, "words").value
    longer = PAGE.replace("Alpha, 35B.", "word " * 50).replace("<span>Alpha</span>", "<span>a b c d</span>")
    assert measure(longer, "words").value == base
    assert measure(PAGE.replace("They tied.", "They tied again."), "words").value == base + 1


def test_a_page_with_no_conclusion_fails():
    assert not measure(PAGE, "conclusion").ok


def test_a_conclusion_just_before_the_numbers_passes_and_an_early_one_fails():
    part = "<section id='end'><h2>Conclusion</h2><p>Alpha.</p><h3>Next steps</h3><ul><li>A test.</li></ul></section>"
    assert measure(PAGE.replace('<section id="numbers">', part + '<section id="numbers">'), "conclusion").ok
    assert not measure(PAGE.replace('<section id="limits">', part + '<section id="limits">'), "conclusion").ok


def test_long_paragraphs_and_internal_words_are_quoted():
    page = PAGE.replace("After the chart.", "word " * 51)
    assert "word word" in measure(page, "paragraphs").detail
    assert "driver" in measure(PAGE, "internal words").detail


def test_internal_words_of_the_full_stack_do_not_count():
    page = PAGE.replace("My driver stays.", "Alpha stays.").replace("Alpha, 35B.", "The driver, slot 1/c.")
    assert measure(page, "internal words").ok


def test_the_internal_words_are_in_the_skill():
    skill = (SKILL / "SKILL.md").read_text()
    assert [w for w in fr.INTERNAL if w not in skill] == []


def test_the_numbers_of_the_lead_leave_out_the_versions():
    assert fr.numbers("It uses Flash-Next Swift 1.5 with 42 GB. On 100 problems (8.5 h) Mistral 5 Nano got 60%.") == ["42", "100", "(8.5", "60%."]


def test_title_length():
    assert measure(PAGE, "title").ok
    assert not measure(PAGE.replace("is faster than Beta", "x" * 70), "title").ok


# ---------- the artifact ----------

def test_each_text_of_the_rewrite_is_one_editable_part_and_charts_are_not(folder):
    page = build(folder)
    ids = re.findall(r'data-edit="([^"]+)"', page)
    assert len(ids) == len(set(ids))
    assert {"title", "summary", "lead-1", "hard-1", "hard-2", "limits-1", "footer-1", "reply-1", "reply-2"} <= set(ids)
    assert not [i for i in ids if i.startswith("model-stack")]
    group = re.search(r'<div data-edit="hard-1"[^>]*>(.*?)</div>', page, re.S).group(1)
    assert "<h2>" in group and "<ul>" in group and "panel" not in group


def test_a_part_that_the_draft_marks_stays_as_it_is(folder):
    (folder / "draft.html").write_text(DRAFT.replace("<p>After the chart.</p>", '<p data-edit="mine">After the chart.</p>'))
    page = build(folder)
    assert page.count('data-edit="mine"') == 1
    assert "hard-3" in page and "hard-4" not in page  # the caption is hard-3


def test_the_page_of_today_is_there_with_its_own_ids(folder):
    page = build(folder)
    assert "My driver stays." in page and "Alpha stays." in page
    assert page.count('id="hard"') == 1 and page.count('id="today-hard"') == 1


def test_the_frame_is_out_and_the_fonts_are_beside_the_page(folder):
    page = build(folder)
    assert "frame()" not in page and "All reports" not in page
    assert (folder / "out/assets/fonts/s.woff2").read_bytes() == b"font"
    assert (folder / "out/editable.js").exists() and (folder / "out/editable.css").exists()


def test_links_to_other_pages_go_to_the_site(folder):
    assert f'href="{fr.SITE}other.html"' in build(folder)


def test_the_opinion_is_whole_and_is_only_text(folder):
    page = build(folder)
    assert "Worth reading &lt;/script&gt;&lt;b&gt;x&lt;/b&gt;" in page


def test_a_measure_of_zero_is_shown(folder):
    assert re.search(r"<td>Tabelas largas</td><td[^>]*>0</td>", build(folder))


def test_an_answer_stays_in_the_next_round(folder):
    points = [dict(p) for p in REVIEW["points"]]
    points[1]["reply"] = "Porque resolve mais."
    page = build(folder, points=points, round=2)
    assert re.search(r'data-edit="reply-2"[^>]*><p>Porque resolve mais\.</p>', page)


def test_an_answered_point_goes_to_its_own_group_and_the_round_says_what_changed(folder):
    points = [{**REVIEW["points"][0], "reply": "ok"}, REVIEW["points"][1]]
    page = build(folder, points=points, round=2, changes=["O título é o seu."])
    assert page.index("O que mudou na rodada 2") < page.index("O título é o seu.") < page.index("O que só você pode responder")
    assert page.index("O que só você pode responder") < page.index("O que você já respondeu") < page.index('id="point-1"')
    assert "Muda o que o leitor" not in page


def test_the_changes_of_meaning_are_a_table_of_the_review(folder):
    page = build(folder, meaning=[{"today": "over 60 tokens/s", "now": "about 60 tokens/s", "why": "A tabela diz 59,8 <b>"},
                                  {"today": "It ran on 8 GB", "why": "Não muda a conclusão"}])
    assert "<td lang=\"en\">over 60 tokens/s</td><td lang=\"en\">about 60 tokens/s</td><td>A tabela diz 59,8 &lt;b&gt;</td>" in page
    assert "<td lang=\"en\">It ran on 8 GB</td><td>(saiu)</td>" in page


def test_the_page_to_confirm_has_the_new_title_and_no_old_contents(folder):
    draft = DRAFT.replace('class="pg-body"', 'class="pg-body has-toc"')
    (folder / "draft.html").write_text(draft)
    build(folder)
    page = (folder / "confirm-page.html").read_text()
    assert "<h1>Alpha is fast, but Beta solves more</h1>" in page and "Alpha stays." in page
    assert "pg-toc" not in page and "has-toc" not in page
    assert (folder / "assets/fonts/s.woff2").exists()
    assert (folder / "draft.html").read_text() == draft


def test_too_many_numbers_in_the_lead():
    assert measure(PAGE, "lead numbers").ok
    assert not measure(PAGE.replace("My driver stays.", "It got 1, 2, 3, 4 and 5."), "lead numbers").ok


def test_no_change_of_meaning_is_said(folder):
    assert "Nada mudou de sentido" in build(folder, meaning=[])


def test_a_change_of_meaning_needs_its_reason(folder):
    with pytest.raises(fr.Problem, match="why"):
        build(folder, meaning=[{"today": "over 60", "now": "about 60"}])


def test_a_review_that_does_not_compare_the_meaning_stops_the_build(folder):
    (folder / "review.yaml").write_text(yaml.safe_dump({k: v for k, v in REVIEW.items() if k != "meaning"}))
    with pytest.raises(fr.Problem, match="meaning"):
        fr.build(folder / "review.yaml", folder / "out", folder / "editor")


def test_a_request_that_is_still_in_the_draft_stops_the_build(folder):
    (folder / "draft.html").write_text(DRAFT.replace("Alpha stays.", "Alpha stays. {{explain why}}"))
    with pytest.raises(fr.Problem, match="explain why"):
        build(folder)


@pytest.mark.parametrize("change, message", [
    ({"quote": "Not on the page."}, "not on the page"),
    ({"where": "nowhere"}, "nowhere"),
    ({"areas": ["style"]}, "style"),
    ({"weight": "huge"}, "huge"),
    ({"change": None}, "change"),
    ({"typo": 1}, "typo"),
])
def test_a_wrong_point_stops_the_build(folder, change, message):
    point = {k: v for k, v in {**REVIEW["points"][0], **change}.items() if v is not None}
    with pytest.raises(fr.Problem, match=message):
        build(folder, points=[point])


def test_a_long_summary_stops_the_build(folder):
    with pytest.raises(fr.Problem, match="201"):
        build(folder, summary="x" * 201)


def test_repeated_ids_stop_the_build(folder):
    with pytest.raises(fr.Problem, match="1"):
        build(folder, points=[REVIEW["points"][0], REVIEW["points"][0]])


def test_the_source_pages_do_not_change(folder):
    build(folder)
    assert (folder / "today.html").read_text() == PAGE and (folder / "draft.html").read_text() == DRAFT


def test_a_missing_editor_says_which_skill(folder):
    (folder / "review.yaml").write_text(yaml.safe_dump(REVIEW))
    with pytest.raises(fr.Problem, match="editable-artifacts"):
        fr.build(folder / "review.yaml", folder / "out", folder / "none")


# ---------- the command ----------

def test_the_commands_run_on_a_real_page():
    page = next((SKILL.parents[2] / "reports").glob("nemochonk-vs-drivers-*.html"))
    for command in ("text", "check"):
        run = subprocess.run([sys.executable, SCRIPT, command, page], capture_output=True, text=True)
        assert run.returncode == 0, run.stderr
        assert run.stdout.strip()
