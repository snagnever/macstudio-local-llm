"""The Portuguese probe: the letters that it counts, and an answer that did not come."""
import json

import pytest
from chat_server import run

import portuguese_probe as pp


@pytest.mark.parametrize("text,letters", [
    ("Ação, coração, à, ü, ñ, €, π, “aspas” — 😀", {}), ("привет", {"cyrillic": 6}), ("em 动态 e 日", {"han": 3}),
    ("カナ かな", {"kana": 4}), ("한국어", {"hangul": 3}), ("o الحمل", {"arabic": 5}), ("\ufeffolá", {})])
def test_the_letters_of_other_alphabets(text, letters):
    assert pp.foreign_letters(text) == letters


def test_the_prompts_are_30_of_three_kinds():
    rows = pp.prompts()
    assert len({r["id"] for r in rows}) == 30
    assert {kind: sum(r["kind"] == kind for r in rows) for kind in ("livre", "codigo", "resumo")} == dict.fromkeys(
        ("livre", "codigo", "resumo"), 10)


def test_each_answer_is_kept_and_graded(tmp_path, capsys):
    replies = iter(["Olá 你好", "o الحمل", "", 500])
    code, rows, bodies = run(pp, lambda body: next(replies, "Olá, tudo bem?"), tmp_path / "o.jsonl")
    assert code == 3 and len(rows) == 30 == len(bodies)
    # Arabic is recorded, and the rule of the slot campaigns does not count it. No answer is not a right answer.
    assert [r["correct"] for r in rows[:5]] == [False, True, None, None, True]
    assert [r["foreign_letters"] for r in rows[:3]] == [{"han": 2}, {"arabic": 5}, {}]
    assert rows[0]["content"] == "Olá 你好" and rows[0]["benchmark"] == "portuguese-leak" and rows[3]["error"]
    assert all(rows[0][k] for k in ("wall_start", "wall_end", "prompt_tokens", "completion_tokens"))
    assert not any(k in bodies[0] for k in ("temperature", "reasoning_effort")) and bodies[0]["max_tokens"] == 131072
    out = capsys.readouterr().out
    assert "1 of 28 answers with foreign letters (rule: at most 1 of 30)" in out and "1 more with Arabic only" in out
    assert "2 without an answer" in out


def test_the_records_compare_with_stats(tmp_path):
    import stats
    sides = []
    for name, first in (("base", "Olá"), ("cand", "Olá 你")):
        replies = iter([first])
        run(pp, lambda body: next(replies, "Olá"), tmp_path / name)
        sides.append(stats.read([tmp_path / name]))
    got = stats.compare_answers(*sides)
    assert (got["questions"], got["lost"], got["won"]) == (30, 1, 0)
