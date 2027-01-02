"""The decode probe with a fake stream. No model."""
import json

import decode_probe
import pytest
from sse_client import StreamResult

ARGS = ["--base-url", "http://x/v1", "--model", "m", "--arm", "a", "--temperature", "1.0", "--top-p", "1.0", "--top-k", "0",
        "--min-p", "0.005", "--reasoning-effort", "high"]


def run(tmp_path, monkeypatch, answer, *more):
    sent = []

    def fake(_base, payload):
        sent.append(payload)
        return answer(payload)

    monkeypatch.setattr(decode_probe, "stream_chat", fake)
    out = tmp_path / "results/out.jsonl"
    code = decode_probe.main([*ARGS, "--output", str(out), *more])
    return code, sent, [json.loads(line) for line in out.read_text().splitlines()]


def good(payload):
    words = payload["messages"][0]["content"]
    usage = {"prompt_tokens": max(1, len(words) // 3), "completion_tokens": payload["max_tokens"], "prompt_tokens_details": {"cached_tokens": 7}}
    return StreamResult("text", "", "length", 500.0, 10500.0, usage, 3)


def test_each_context_has_one_cold_request_and_every_task(tmp_path, monkeypatch):
    code, sent, rows = run(tmp_path, monkeypatch, good, "--contexts", "8192,16384")
    assert code == 0 and [r["record_type"] for r in rows].count("cold") == 2
    decode = [r for r in rows if r["record_type"] == "decode"]
    assert len(decode) == 2 * 2 * len(decode_probe.TASKS)
    assert decode[0]["decode_tps"] == pytest.approx(102.3) and decode[0]["cached_tokens"] == 7
    assert all(r["wall_start"] <= r["wall_end"] and r["prompt_tokens"] and r["completion_tokens"] for r in rows)
    assert all(p["min_p"] == 0.005 and p["top_k"] == 0 and p["reasoning_effort"] == "high" for p in sent)


def test_the_prompt_and_the_reply_fit_in_the_context_and_the_contexts_share_no_prefix(tmp_path, monkeypatch):
    _, _, rows = run(tmp_path, monkeypatch, good, "--contexts", "8192,16384")
    for r in rows:
        if r["record_type"] == "decode":
            assert 0.5 * r["context"] < r["prompt_tokens"] <= r["context"] - 1024
    first = [decode_probe.context_text(c, 30, 1024).split("\n")[0] for c in (8192, 16384)]
    assert first[0] != first[1]


@pytest.mark.parametrize("more, seeded", [((), True), (("--no-seed",), False)])
def test_the_seed_can_be_left_out(tmp_path, monkeypatch, more, seeded):
    _, sent, rows = run(tmp_path, monkeypatch, good, "--contexts", "8192", *more)
    assert all(("seed" in p) is seeded for p in sent) and all(r["seeded"] is seeded for r in rows)


def test_a_failed_request_keeps_its_error_and_fails_the_run(tmp_path, monkeypatch):
    def broken(payload):
        if "railway" in payload["messages"][0]["content"] or "ferrovias" in payload["messages"][0]["content"]:
            raise OSError("closed")
        return good(payload)

    code, _, rows = run(tmp_path, monkeypatch, broken, "--contexts", "8192")
    assert code == 1 and [r["task"] for r in rows if r["error"]] == ["prose-pt", "prose-pt"]


def test_a_stream_with_no_usage_is_an_error(tmp_path, monkeypatch):
    code, _, rows = run(tmp_path, monkeypatch, lambda _p: StreamResult("", "", "stop", 1.0, 2.0, {}, 1))
    assert code == 1 and len(rows) == 2 and rows[0]["error"] == "no usage in the stream"


def test_the_sampling_has_no_default(tmp_path):
    with pytest.raises(SystemExit):
        decode_probe.main(["--base-url", "x", "--model", "m", "--arm", "a", "--reasoning-effort", "high", "--output", str(tmp_path / "o")])
