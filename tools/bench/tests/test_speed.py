"""The checks and the ratios of the two speed probes. No server."""
import json

import pytest

import speed

K = 131072


def write(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return path


def start(path, **change):
    rows = [{"scenario": s, "finish_reason": "stop", "error": None, "correct": True, "cache_hit_ratio": 0.0 if s == "cold" else 0.99}
            for s in ("cold", "identical", "append", "tool_turn")]
    for scenario, fields in change.items():
        next(r for r in rows if r["scenario"] == scenario).update(fields)
    return write(path, rows)


@pytest.mark.parametrize("change,text", [
    ({}, None), ({"append": {"correct": False}}, "wrong keys"), ({"tool_turn": {"cache_hit_ratio": 0.5}}, "cache hit 0.50"),
    ({"cold": {"cache_hit_ratio": 0.9}}, "not empty"), ({"identical": {"cache_hit_ratio": None}}, "cache hit 0.00"),
    ({"append": {"error": "http_500", "finish_reason": None}}, "no answer in append")])
def test_problems(tmp_path, change, text):
    found = speed.problems(start(tmp_path / "a.jsonl", **change))
    assert found == [] if text is None else any(text in f for f in found)


def replies(path, tps, tokens=1001, tasks=8, short=0):
    return write(path, [{"record_type": "decode", "context": c, "task": f"t{t}", "error": None, "decode_s": (tokens - 1) / (tps + t),
                         "completion_tokens": 50 if t == 0 and r < short else tokens} for c in (32768, K) for r in (0, 1) for t in range(tasks)]
                 + [{"record_type": "prefill", "context": K, "error": None}])


def test_compare_texts(tmp_path):
    base, cand = replies(tmp_path / "b.jsonl", 80), replies(tmp_path / "c.jsonl", 80)
    same = speed.compare_texts([base], [cand], K)
    assert same["ratio"] == pytest.approx([1, 1, 1]) and same["word"] == "within noise" and 80 < same["base"] < 87
    faster = speed.compare_texts([base], [replies(tmp_path / "d.jsonl", 100)], K)
    assert faster["ratio"][0] > 1.2 and faster["word"] == "likely real" and faster["texts"]["t0"][2] == pytest.approx(1.25)


def test_a_text_with_no_long_reply_gives_no_ratio(tmp_path):
    base = replies(tmp_path / "b.jsonl", 80)
    assert speed.compare_texts([base], [replies(tmp_path / "c.jsonl", 80, short=1)], K) is not None
    assert speed.compare_texts([base], [replies(tmp_path / "d.jsonl", 80, short=2)], K) is None
    assert speed.compare_texts([base], [replies(tmp_path / "e.jsonl", 80, tasks=7)], K) is None


def test_splash_cycles(tmp_path):
    page = {"status": {"metrics": {"decode_output_tokens": 100, "accepted_draft_tokens": 60, "decode_wall_ms": 1200.0}}}
    path = write(tmp_path / "s.jsonl", [{}, page, {"error": "timeout"}])
    assert speed.splash_cycles(path) == {"tokens_per_cycle": 2.5, "ms_per_cycle": 30.0, "accepted": 60}
    assert speed.splash_cycles(tmp_path / "none.jsonl") is None
    assert speed.splash_cycles(write(tmp_path / "e.jsonl", [{}])) is None


def test_compare_starts(tmp_path):
    base = [replies(tmp_path / f"b{n}.jsonl", tps) for n, tps in enumerate((80, 81, 82))]
    cand = [replies(tmp_path / f"c{n}.jsonl", tps) for n, tps in enumerate((88, 89, 90))]
    found = speed.compare_starts(base, cand, (32768, K))
    assert 1.08 < found["ratio"] < 1.1 and min(found["texts_interval"] + found["starts_interval"]) > 1
    assert len(found["pairs"]) == 16 and [len(side) for side in found["start_tps"]] == [3, 3]
    with pytest.raises(ValueError):
        speed.compare_starts(base, [replies(tmp_path / "d.jsonl", 90, tasks=7)] * 2, (32768, K))
