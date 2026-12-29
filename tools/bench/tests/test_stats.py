"""stats.py against numbers that closed campaigns published, and against small cases."""
import json
import random
from pathlib import Path

import pytest

import stats

BENCH = Path(__file__).resolve().parents[3] / "bench"


def test_mcnemar():
    assert stats.mcnemar(0, 0) == 1.0
    assert stats.mcnemar(6, 0) == pytest.approx(0.03125) == stats.mcnemar(0, 6)
    assert stats.mcnemar(5, 5) == 1.0


def test_words():
    assert stats.word(p=stats.mcnemar(5, 0), differing=5) == "not enough data"
    assert stats.word(p=0.03, differing=6) == "likely real"
    assert stats.word(p=0.5, differing=20) == "within noise"
    assert stats.word(interval=(0.9, 0.8, 1.01)) == "within noise"
    assert stats.word(interval=(1.1, 1.01, 1.2)) == "likely real"


@pytest.mark.parametrize("arm,lost,won,think", [("sph", 14, 10, (0.5215, 0.3383, 0.7023)), ("tch", 18, 7, (0.4956, 0.3164, 0.7317))])
def test_answers_of_qwen4_less_thinking(arm, lost, won, think):
    battery = BENCH / "qwen4-less-thinking-2026-12/results/battery/t1"
    base = next(d for d in sorted(battery.iterdir()) if d.name.startswith("q8"))
    out = stats.compare_answers(*(stats.read(sorted(d.glob("*.jsonl"))) for d in (base, battery / arm)))
    assert (out["questions"], out["lost"], out["won"]) == (264, lost, won)
    # The questions are in another order there, so the draws of the interval differ a little.
    assert out["reasoning_tokens"]["ratio"] == pytest.approx(think, abs=0.03)


def test_turn_time_of_the_flashnext_driver():
    files = sorted((BENCH / "flashnext-ngram-q8-2026-12/results").glob("t8k-131072-t1.0-b?.jsonl"))
    out = stats.turn(stats.read(files))
    assert round(out["t_turno_s"], 1) == 5.8 and round(out["warm_decode_tps"]) == 119 and round(out["cold_ttft_s"]) == 158


def test_a_failed_request_has_no_speed():
    good = {"scenario": "tool_turn", "finish_reason": "length", "error": "finish_reason:length", "ttft_ms": 1000, "decode_tps": 512}
    assert stats.turn([good, {**good, "finish_reason": None, "error": "http_507", "ttft_ms": 1, "decode_tps": 0}])["t_turno_s"] == 2
    assert stats.turn([])["t_turno_s"] is None


def test_difference_of_scores():
    def scores(only_base, only_cand, size=100):
        same = size - only_base - only_cand
        return [1] * only_base + [0] * only_cand + [1] * same, [0] * only_base + [1] * only_cand + [1] * same

    diff, low, high = stats.difference_paired(*scores(21, 9))  # the smallest one that 30 differing questions of 100 can show
    assert diff == pytest.approx(-0.12) and low < diff < high < 0
    diff, low, high = stats.difference_paired(*scores(19, 11))
    assert low < diff < 0 < high
    assert stats.difference_paired([1, 0.5], [1, 0.5]) == (0, 0, 0)
    with pytest.raises(ValueError):
        stats.difference_paired([1], [1, 2])


def test_ratio_of_runs():
    ratio, low, high = stats.ratio_runs([100, 101, 99], [110, 111, 109])
    assert ratio == pytest.approx(1.1, abs=0.001) and 1.05 < low < ratio < high < 1.15
    # Welch with 2 runs per side and equal spread: 2 degrees of freedom, t = 4.303.
    ratio, low, high = stats.ratio_runs([1, 1.21], [1, 1.21])
    assert ratio == 1 and high == pytest.approx(1.21 ** (4.303 / 2 ** 0.5), rel=0.001) and low == pytest.approx(1 / high)
    with pytest.raises(ValueError):
        stats.ratio_runs([1], [1, 2])


def test_several_ratios_over_the_same_questions():
    base = {"tokens": [100.0] * 8, "seconds": [2.0] * 8, "right": [1.0] * 8, "none": [0.0] * 8}
    cand = {"tokens": [200.0] * 8, "seconds": [2.0] * 8, "right": [1.0, 0.0] * 4, "none": [1.0] * 8}
    found = stats.ratios_paired(base, cand, {"tokens": ("tokens", None), "speed": ("tokens", "seconds"), "each right": ("tokens", "right"),
                                             "no base": ("none", None), "nothing right": ("tokens", "none")})
    assert found["tokens"] == found["speed"] == (2, 2, 2)
    ratio, low, high = found["each right"]  # 1600 tokens for 4 right answers against 800 for 8
    assert ratio == 4 and 2 <= low < 4 < high
    assert found["no base"] is None and found["nothing right"] is None  # a total of zero has no ratio
    rng = random.Random(1)
    base, cand = ({"n": [rng.uniform(1, 9) for _ in range(60)]} for _ in range(2))
    assert stats.ratios_paired(base, cand, {"n": ("n", None)})["n"] == pytest.approx(stats.ratio_paired(base["n"], cand["n"]), rel=0.03)


def test_questions_are_matched_by_test_and_id():
    def row(test, n, right):
        return {"benchmark": test, "dataset_idx": n, "correct": right, "completion_tokens": 10}
    out = stats.compare_answers([row("a", 1, True), row("b", 1, False), row("a", 2, True)], [row("b", 1, True), row("a", 1, False)])
    assert (out["questions"], out["left_out"], out["lost"], out["won"]) == (2, 1, 1, 1)
    with pytest.raises(ValueError, match="twice"):
        stats.compare_answers([row("a", 1, True)] * 2, [row("a", 1, True)])


def test_tool_calling_rows_and_the_command_line(tmp_path, capsys):
    for name, right in (("base", True), ("cand", False)):
        (tmp_path / name).write_text("".join(json.dumps(
            {"suite": "jdhodges", "case_id": f"c{i}", "score_pass": right, "completion_tokens": 5}) + "\n" for i in range(6)))
    args = ["answers", "--base", str(tmp_path / "base"), "--cand", str(tmp_path / "cand")]
    assert stats.main(args) == 0
    text = capsys.readouterr().out
    assert "lost: 6" in text and "answers: likely real" in text
    assert stats.main([*args, "--json"]) == 0 and json.loads(capsys.readouterr().out)["p"] == 0.03125
    assert stats.main(["answers", "--base", str(tmp_path / "base"), "--cand", str(tmp_path / "none")]) == 65


def test_read_keeps_a_record_with_a_unicode_line_separator(tmp_path):
    row = {"question_num": 1, "raw_response": "a\u2028b\u0085c"}
    (tmp_path / "a.jsonl").write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
    assert stats.read([tmp_path / "a.jsonl"]) == [row]
