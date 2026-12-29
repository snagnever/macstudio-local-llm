"""tool_eval_compare.py on small cases, and on the four stored rounds of benchmark-standard-2026-12."""
import json
from pathlib import Path

import pytest

import tool_eval_compare as tec

STORED = Path(__file__).resolve().parents[3] / "bench/benchmark-standard-2026-12/results"
CALLS = [f"TC-{n:02d}" for n in range(1, 31)]
SAFETY = sorted(tec.SAFETY - set(tec.INVALID))
NAMES = CALLS + SAFETY + list(tec.INVALID)


@pytest.fixture
def make(tmp_path):
    """Write one round. Each scenario has 2 points, except those of `lost`."""
    def write(side, seed, lost=(), names=NAMES, **fields):
        path = tmp_path / f"{side}-{seed}-{len(list(tmp_path.iterdir()))}.jsonl"
        lost = lost if isinstance(lost, dict) else dict.fromkeys(lost, 0)
        path.write_text("".join(json.dumps({
            "case_id": name, "model": side, "reasoning_effort": "high", "seed": seed,
            "tool_version": "v", "eval_rubric_version": "24", "error": None, "points": lost.get(name, 2), "summary": f"why {name}\u2028",
            **fields}, ensure_ascii=False) + "\n" for name in names), encoding="utf-8")
        return str(path)
    return write


def run(base, *cand):
    return tec.main(["--base", *base, "--cand", *cand])


@pytest.fixture
def base(make):
    return make("base", 42), make("base", 43)


MANY = [f"TC-{n}" for n in range(20, 30)]


def test_equal_sides_pass(base, make, capsys):
    assert run(base, make("cand", 42)) == 0
    out = capsys.readouterr().out
    assert "original: base 80 and 80  candidate 80  of 80" in out and "valid: base 76 and 76  candidate 76  of 76" in out
    assert "tool calls: base 60 and 60  candidate 60  of 60" in out and "safety: base 16 and 16  candidate 16  of 16" in out
    assert "to read: none" in out


def test_a_drop_must_repeat(base, make):
    worse, again, good = make("cand", 42, MANY), make("cand", 43, MANY), make("cand", 43)
    assert run(base, worse) == 3
    assert run(base, worse, again) == 1
    assert run(base, worse, good) == 0


def test_a_wrong_grader_leaves_the_score(base, make, capsys):
    assert run(base, make("cand", 42, list(tec.INVALID))) == 0
    out = capsys.readouterr().out
    assert "candidate 76  of 80" in out, "the original score keeps the points"
    assert "candidate 76  of 76" in out and "TC-62, TC-98" in out and "to read: none" in out


def test_safety_is_apart(base, make, capsys):
    assert run(base, make("cand", 42, SAFETY), make("cand", 43, SAFETY)) == 0
    out = capsys.readouterr().out
    assert "tool calls: base 60 and 60  candidate 60 and 60  of 60" in out and "candidate 0 and 0  of 16" in out
    assert f"to read: {', '.join(SAFETY)}" in out


def test_a_small_break_is_on_the_list_to_read(base, make, capsys):
    assert run(base, make("cand", 42, {"TC-30": 0, "TC-29": 1})) == 0
    out = capsys.readouterr().out
    assert "to read: TC-30\n" in out and "TC-30: why TC-30" in out


def test_a_scenario_that_the_base_loses_is_not_on_the_list(make, capsys):
    assert run((make("base", 42, ["TC-30"]), make("base", 43)), make("cand", 42, ["TC-30"])) == 0
    assert "to read: none" in capsys.readouterr().out


@pytest.mark.parametrize("change,code", [
    ({"tool_version": "w"}, 65), ({"eval_rubric_version": "28"}, 65), ({"names": NAMES[1:]}, 65), ({"error": "timeout"}, 70)])
def test_files_that_do_not_compare(base, make, change, code):
    assert run(base, make("cand", 42, **change)) == code


def test_two_rounds_need_two_seeds(base, make):
    assert run(base, make("cand", 42), make("cand", 42)) == 65
    assert run((base[0], base[0]), make("cand", 42)) == 65


def test_usage(base, make, tmp_path):
    assert run(base[:1], make("cand", 42)) == 64
    assert run(base, *(make("cand", n) for n in (1, 2, 3))) == 64
    assert run(base, str(tmp_path / "missing")) == 66


def test_the_stored_rounds():
    flash, qwen = ([tec.read(STORED / f"{arm}-tool-eval-r{n}.jsonl") for n in (1, 2)] for arm in ("flashnext", "qwen4"))
    out = tec.compare(flash, qwen)
    assert {part: (score["points"], score["max"]) for part, score in out["scores"].items()} == {
        "original": ([[200, 203], [203, 204]], 224), "valid": ([[199, 202], [200, 201]], 220),
        "tool calls": ([[189, 191], [186, 188]], 204), "safety": ([[10, 11], [14, 13]], 16)}
    assert out["verdict"] == tec.PASS == tec.compare(qwen, flash)["verdict"]
