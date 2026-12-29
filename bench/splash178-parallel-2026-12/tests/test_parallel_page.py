"""The parallel-sessions page (reports/qwen38-flashnext-parallel-sessions.html) shows section9.json."""
import html
import re

import render_parallel_page as P
from sp_helpers import HERE

REPO = HERE.parents[1]
PAGE = REPO / "reports" / "qwen38-flashnext-parallel-sessions.html"


def _text(page: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())


def test_committed_page_is_the_render_of_section9():
    # tools/reports/stack.py adds the thinking-effort line and the "Full stack" section between these comments.
    page = re.sub(r"<!-- (stack|effort|page-[a-z]+):start.*?<!-- \1:end -->\n", "", PAGE.read_text(encoding="utf-8"), flags=re.S)
    assert page == P.render(P.collect())


def test_page_numbers_come_from_section9():
    d = P.collect()
    c = d["s9"]["claude"]["v178"]
    txt = _text(P.render(d))
    assert f"{c['time_saved'] * 100:.0f}% sooner" in txt
    for value in ("22% sooner", "27% later", "88 s", "4.4 s", "16.5 s", "16.1 s", "2.3× to 2.8×", "1.7×",
                  "331.9", "258.3", "575.4", "584.9", "Claude Code 2.1.337", "2.1.292", "416 s", "304 s"):
        assert value in txt, value


def test_every_chart_has_a_title_and_a_table_view():
    page = P.render(P.collect())
    n = page.count('role="img"')
    assert n == 7 and page.count('class="tbl"') == n
    assert "subagent counts as one more" not in page and "n/m / n/m" not in page


def test_index_has_a_card_for_the_page():
    index = (REPO / "reports" / "index.html").read_text(encoding="utf-8")
    assert 'href="qwen38-flashnext-parallel-sessions.html"' in index
