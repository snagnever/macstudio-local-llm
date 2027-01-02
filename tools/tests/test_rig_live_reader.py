"""The data of the live page. fixtures/rig_live has the real samples of stack-updates-2026-12, run k2c2LL-262144-j3, with
only the fields that the page uses. Its sushi-*.jsonl are the same for the engine Sushi."""
import json
import os
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "scripts/rig-live"), str(TOOLS / "bench")]
import reader  # noqa: E402
import scenarios  # noqa: E402
import tool_eval_compare  # noqa: E402

FIXTURE = Path(__file__).with_name("fixtures") / "rig_live"


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def status(active=(), read=(0, 0), write=(0, 0), reused=0, completed=0, gb=70):
    """A status page. active: (id, phase, prompt, processed, generated)."""
    return {"active_requests": [dict(zip(("id", "phase", "prompt_tokens", "prompt_processed", "generated_tokens"), a), age_ms=1000)
                                for a in active],
            "metrics": {"prefill_input_tokens": read[0], "prefill_wall_ms": read[1],
                        "decode_output_tokens": write[0], "decode_wall_ms": write[1]},
            "cache": {"reused_tokens": reused}, "requests": {"completed": completed}, "memory_actual": {"current_bytes": gb * 1e9}}


def engine(*samples, start=100, every=5):
    e = reader.Engine()
    for i, page in enumerate(samples):
        e.add(reader.sample_of({"t": start + i * every, "status": page}))
    return e


# Tail

def test_an_incomplete_line_waits_for_its_end(tmp_path):
    path = tmp_path / "a.jsonl"
    path.write_text('{"a":1}\n{"a":')
    tail = reader.Tail(path)
    assert tail.read() == (False, [{"a": 1}]) and tail.read() == (False, [])
    with path.open("a") as f:
        f.write('2}\n')
    assert tail.read() == (False, [{"a": 2}])


def test_a_missing_file_gives_nothing_until_it_exists(tmp_path):
    tail = reader.Tail(tmp_path / "a.jsonl")
    assert tail.read() == (False, [])
    (tmp_path / "a.jsonl").write_text('{"a":1}\n')
    assert tail.read() == (False, [{"a": 1}])


def test_a_shorter_file_starts_again(tmp_path):
    path = tmp_path / "a.jsonl"
    path.write_text('{"a":1}\n{"a":2}\n')
    tail = reader.Tail(path)
    tail.read()
    path.write_text('{"a":3}\n')
    assert tail.read() == (True, [{"a": 3}])


def test_a_replaced_file_starts_again(tmp_path):
    path = tmp_path / "a.jsonl"
    path.write_text('{"a":1}\n')
    tail = reader.Tail(path)
    tail.read()
    (tmp_path / "b").write_text('{"a":1}\n{"a":2}\n')
    os.replace(tmp_path / "b", path)
    assert tail.read() == (True, [{"a": 1}, {"a": 2}])


def test_a_line_that_is_not_a_json_object_is_left_out(tmp_path):
    (tmp_path / "a.jsonl").write_text('x\n[1]\n\n{"a":1}\n')
    assert reader.Tail(tmp_path / "a.jsonl").read() == (False, [{"a": 1}])


def test_a_path_must_stay_in_the_campaign(tmp_path):
    campaign = tmp_path / "campaign"
    (campaign / "logs").mkdir(parents=True)
    (tmp_path / "secret").write_text("x")
    (campaign / "logs/link").symlink_to(tmp_path / "secret")
    assert reader.inside(campaign, "results/x.jsonl") == campaign.resolve() / "results/x.jsonl"
    for path in ("../secret", "/etc/hosts", "logs/link", "", None, 3):
        assert reader.inside(campaign, path) is None


# Engine

@pytest.mark.parametrize("after, tps", [((1000, 2000), 500.0), ((31, 2000), None), ((32, 1000), 32.0), ((1000, 0), None)])
def test_the_speed_is_tokens_over_busy_time(after, tps):
    assert engine(status(), status(read=after, write=after)).speed[-1] == [105, tps, tps]


def test_a_counter_that_falls_is_a_new_engine():
    e = engine(status([(1, "prefill", 9000, 4000, 0)], read=(5000, 9000), completed=7), status(read=(900, 1000), completed=2))
    assert e.speed[-1] == [105, None, None]
    assert e.requests[0]["end"] == 100 and e.requests[0]["points"][-1][1] == 4000
    assert e.short_requests == 9


@pytest.mark.parametrize("prompt, lanes, short", [(1999, 0, 1), (2000, 1, 0)])
def test_a_small_request_has_no_lane(prompt, lanes, short):
    e = engine(status(), status([(1, "decode", prompt, prompt, 5)]), status(completed=1))
    assert (len(e.requests), e.short_requests) == (lanes, short)


@pytest.mark.parametrize("answer, lanes, short", [(199, 0, 1), (200, 1, 0)])
def test_a_small_prompt_with_a_long_answer_has_a_lane(answer, lanes, short):
    e = engine(status(), status([(1, "decode", 246, 246, answer)]), status(completed=1))
    assert (len(e.requests), e.short_requests) == (lanes, short)


def test_a_lane_that_comes_late_has_the_real_start():
    e = reader.Engine()
    for t, generated in ((100, 40), (105, 190), (110, 900)):
        page = status([(1, "decode", 246, 246, generated)])
        page["active_requests"][0]["age_ms"] = (t - 98) * 1000
        e.add(reader.sample_of({"t": t, "status": page}))
    assert (e.requests[0]["start"], e.requests[0]["points"]) == (98, [[98, 0, 0], [110, 246, 900]])


def test_the_reused_tokens_go_to_the_requests_that_left_the_wait():
    e = engine(status([(1, "queued", 9000, 0, 0), (2, "queued", 9000, 0, 0)]),
               status([(1, "prefill", 9000, 3000, 0), (2, "prefill", 9000, 4000, 0)], reused=5000),
               status([(1, "prefill", 9000, 6000, 0), (2, "prefill", 9000, 5000, 0)], reused=5000))
    assert [r["cached"] for r in e.requests] == [3000, 2000]
    assert [r["phases"] for r in e.requests] == [[[99, "wait"], [100, "read"]]] * 2


@pytest.mark.parametrize("record_first", [True, False])
def test_the_record_gives_the_exact_cache_and_the_end(record_first):
    e = engine(status([(1, "decode", 9000, 9000, 40)], reused=5000))
    record = reader.record_of({"scenario": "append", "prompt_tokens": 9000, "cached_tokens": 8000, "completion_tokens": 55, "wall_end": 101.5})
    if record_first:
        e.record(record)
    e.add(reader.sample_of({"t": 105, "status": status(reused=5000, completed=1)}))
    if not record_first:
        assert e.requests[0]["end"] == 102.5
        e.record(record)
    assert (e.requests[0]["cached"], e.requests[0]["end"], e.requests[0]["points"][-1]) == (8000, 101.5, [101.5, 9000, 55])


@pytest.mark.parametrize("row, thinking", [({"reasoning_tokens": 30}, 30), ({}, None)])
def test_the_record_of_a_question_gives_its_thinking_to_the_request(row, thinking):
    e = engine(status([(1, "decode", 9000, 9000, 40)]), status(completed=1))
    assert e.requests[0]["thinking"] is None  # no sample of the engine has it
    e.record(reader.record_of({"question_num": 1, "prompt_tokens": 9000, "completion_tokens": 55, "wall_end": 101.5, **row}))
    assert (e.requests[0]["points"][-1][2], e.requests[0]["thinking"]) == (55, thinking) and 0 in e.changed


def text_row(kind, **fields):
    """A record of bench/probe/decode_probe.py."""
    return {"record_type": kind, "arm": "omlx", "context": 32768, "wall_end": 101.5, "prompt_tokens": 29742, "completion_tokens": 1024,
            "cached_tokens": 28672, "ttft_s": 1.62, "decode_tps": 82.67, "error": None, **fields}


def test_the_record_of_a_type_of_text():
    assert reader.record_of(text_row("decode", task="code-python", rep=0)) == {
        "kind": "text", "t": 101.5, "session": None, "task": "code-python", "context": 32768, "prompt": 29742, "cached": 28672, "ttft_ms": 1620,
        "output": 1024, "write_tps": 82.67, "failed": False}


def test_the_new_prompt_before_the_types_of_text():
    cold = reader.record_of(text_row("cold", completion_tokens=1, cached_tokens=0, ttft_s=30.707, decode_tps=None))
    assert (cold["kind"], cold["task"], cold["ttft_ms"], cold["write_tps"]) == ("text", "cold", 30707, None)


def test_an_answer_that_failed_has_no_numbers():
    failed = reader.record_of({"record_type": "decode", "task": "prose-pt", "context": 32768, "wall_end": 101.5, "error": "TimeoutError: x"})
    assert failed["failed"] and failed["ttft_ms"] is None and failed["write_tps"] is None


@pytest.mark.parametrize("kind", ["warmup", "calibration"])
def test_the_preparation_of_the_types_of_text_is_no_measurement(kind):
    assert reader.record_of(text_row(kind)) is None


def test_a_record_of_another_time_does_not_match():
    e = engine(status([(1, "decode", 9000, 9000, 40)]), status(completed=1))
    e.record(reader.record_of({"scenario": "append", "prompt_tokens": 9000, "cached_tokens": 8000, "wall_end": 300}))
    assert (e.requests[0]["end"], e.requests[0]["cached"]) == (102.5, 0)


def test_a_request_that_was_cancelled_does_not_fill_its_prompt():
    e = engine(status([(1, "prefill", 9000, 4000, 0)]), status())
    assert e.requests[0]["points"][-1] == [102.5, 4000, 0]


def test_the_fifth_large_request_is_only_counted():
    e = engine(status([(i, "prefill", 9000, 10, 0) for i in range(1, 7)]))
    assert ([r["lane"] for r in e.requests], e.more_requests) == ([0, 1, 2, 3], 2)


def test_a_free_lane_is_used_again():
    e = engine(status([(1, "decode", 9000, 9000, 1), (2, "decode", 9000, 9000, 1)]),
               status([(2, "decode", 9000, 9000, 9), (3, "prefill", 9000, 10, 0)], completed=1))
    first, _, third = e.requests
    assert third["lane"] == first["lane"] == 0 and third["start"] >= first["end"]


PATHS = [("active_requests",), ("requests", "completed"), ("cache", "reused_tokens"), ("memory_actual", "current_bytes"),
         *(("metrics", k) for k in ("prefill_input_tokens", "prefill_wall_ms", "decode_output_tokens", "decode_wall_ms")),
         ("metrics",), ("cache",), ("requests",), ("memory_actual",)]


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("value", ["absent", None, "text"])
def test_a_field_that_the_engine_does_not_have_removes_only_its_data(path, value):
    pages = [status([(1, "queued", 9000, 0, 0)]),
             status([(1, "prefill", 9000, 6000, 0)], read=(4000, 1000), write=(100, 1000), reused=2000)]
    for page in pages:
        place = page
        for key in path[:-1]:
            place = place[key]
        if value == "absent":
            del place[path[-1]]
        else:
            place[path[-1]] = value
    e = engine(*pages)
    assert e.live == (path[0] != "active_requests")
    read, write = e.speed[-1][1:]
    assert (read is None) == (path[0] == "metrics" and "decode" not in path[-1])
    assert (write is None) == (path[0] == "metrics" and "prefill" not in path[-1])
    assert (e.memory == []) == (path[0] == "memory_actual")
    if e.live:
        assert e.requests[0]["cached"] == (None if path[0] == "cache" else 2000)


@pytest.mark.parametrize("key", ["id", "phase", "prompt_tokens", "prompt_processed", "generated_tokens", "age_ms"])
def test_a_request_with_a_missing_field_raises_nothing(key):
    page = status([(1, "prefill", 9000, 6000, 0)])
    del page["active_requests"][0][key]
    e = engine(status(), page, page, status(completed=1))
    assert len(e.requests) == (0 if key in ("id", "prompt_tokens") else 1)


def test_the_real_step():
    e = reader.Engine()
    for row in lines(FIXTURE / "status.jsonl"):
        e.add(reader.sample_of(row))
    for row in lines(FIXTURE / "records.jsonl"):
        e.record(reader.record_of(row))
    ended = [r for r in e.requests if r["end"] is not None]
    assert len(e.requests) == 13 and {r["lane"] for r in e.requests} == {0, 1} and all(r["prompt"] > 250_000 for r in e.requests)
    assert len(ended) + e.short_requests == 91
    for r in e.requests:
        times, done, generated = zip(*r["points"])
        assert list(times) == sorted(times) and list(done) == sorted(done) and list(generated) == sorted(generated)
        assert done[-1] <= r["prompt"] and r["start"] == times[0]
    for a in e.requests:
        for b in e.requests:
            assert a is b or a["lane"] != b["lane"] or a["end"] is not None and a["end"] <= b["start"] or b["end"] is not None and b["end"] <= a["start"]
    exact = {(r["prompt"], r["cached"]) for r in ended}
    assert {(256609, 32), (256609, 256576), (257642, 256576), (256657, 32), (256657, 256640)} <= exact
    assert e.interval_s == 10


# Sushi: another status page. It counts a prompt only when its request ends, and its reading moves one block at a time

def reads(key, prompt, done, seconds, cached=0):
    """A request that reads. Sushi tells its time only when a block ends."""
    return {"request_id": key, "phase": "prefill", "context_tokens": prompt, "cached_tokens": cached, "generated_tokens": 0, "elapsed_seconds": seconds,
            "prefill": {"total": prompt, "cache": cached, "processed": done, "time_ms": seconds * 1000}}


def writes(key, prompt, generated, seconds, cached=0):
    return {"request_id": key, "phase": "decode", "context_tokens": prompt + generated, "cached_tokens": cached, "generated_tokens": generated,
            "elapsed_seconds": seconds}


def sushi(*sessions, read=(0, 0), write=(0, 0), completed=0):
    """A status page of Sushi. read, write: tokens and seconds since the start of the engine."""
    return {"counters": {"prefill_tokens_total": read[0], "requests_success_total": completed, "decode_step_ns_total": write[1] * 1e9},
            "gauges": {"generation_tokens_live": write[0]}, "histograms": {"prefill_time_seconds": {"sum": read[1]}}, "sessions": list(sessions)}


def test_sushi_tells_the_request_of_now():
    e = engine(sushi(), sushi(reads(7, 50000, 30000, 0, cached=30000)), sushi(reads(7, 50000, 46384, 20, cached=30000)),
               sushi(writes(7, 50000, 90, 27, cached=30000), write=(90, 2)))
    request, = e.requests
    assert e.live and (request["prompt"], request["cached"]) == (50000, 30000)
    assert request["points"] == [[102.5, 0, 0], [105, 30000, 0], [110, 46384, 0], [115, 50000, 90]]
    assert [name for _, name in request["phases"]] == ["read", "write"]


def test_the_reading_of_sushi_has_a_speed_when_a_block_ends():
    """Nothing between two blocks, so the chart joins them. Before the first one it has a gap: the speed before is of another request."""
    page = [sushi(reads(1, 40000, done, seconds)) for done, seconds in ((0, 0), (0, 0), (16384, 20), (16384, 20), (16384, 20), (32768, 36))]
    assert engine(sushi(), *page).speed == [[100, None, None], [105, None, None], [110, None, None], [115, 819.2, None], [130, 1024.0, None]]


def test_the_last_block_of_sushi_has_its_speed_when_the_answer_starts():
    e = engine(sushi(read=(500, 1), write=(60, 2), completed=1), sushi(reads(2, 20000, 16384, 20), read=(500, 1), write=(60, 2), completed=1),
               sushi(writes(2, 20000, 100, 28), read=(500, 1), write=(160, 4), completed=1),  # 28 s, and 2 s of them wrote
               sushi(writes(2, 20000, 350, 33), read=(500, 1), write=(410, 9), completed=1),
               sushi(read=(20500, 27), write=(420, 9.2), completed=2))  # now the counters have the prompt: it does not count again
    assert [row[1:] for row in e.speed[2:]] == [[602.7, 50.0], [None, 50.0], [None, None]]


def test_a_prompt_that_sushi_read_beside_another_answer_has_its_speed_at_its_end():
    """The samples do not tell how long it read until the counters have it."""
    e = engine(sushi(writes(1, 3000, 400, 15), read=(0, 0), write=(400, 8)),
               sushi(writes(2, 4000, 50, 5), read=(3000, 7), write=(500, 10), completed=1),
               sushi(writes(2, 4000, 300, 10), read=(3000, 7), write=(750, 15), completed=1),
               sushi(read=(7000, 11), write=(800, 16), completed=2))
    assert [row[1] for row in e.speed] == [None, 428.6, None, 1000.0]


def test_a_new_server_of_sushi_starts_at_zero():
    e = engine(sushi(reads(3, 40000, 16384, 20), read=(9000, 10), write=(900, 20), completed=2), sushi(),
               sushi(reads(1, 40000, 16384, 16)))
    assert e.speed[1] == [105, None, None] and [r["end"] for r in e.requests] == [100, None]
    assert e.speed[2] == [110, 1024.0, None]


def test_a_request_that_sushi_cancelled_is_no_new_server():
    e = engine(sushi(), sushi(reads(1, 40000, 16384, 20)), sushi(), sushi(reads(2, 40000, 16384, 16)))
    assert [row[1] for row in e.speed] == [None, 819.2, None, 1024.0]
    assert e.requests[0]["points"][-1] == [107.5, 16384, 0]  # its prompt is not full


def test_a_request_that_ended_between_two_samples_has_all_its_tokens():
    """The last sample has it at 0 tokens, and the counter of the engine has the other ones. The page showed "Finished" with no answer."""
    e = engine(sushi(write=(6288, 9), completed=47), sushi(reads(48, 2253, 2097, 1, cached=2097), write=(6288, 9), completed=47),
               sushi(reads(49, 2600, 0, 0), write=(6438, 12), completed=48))
    assert e.requests[0]["points"][-1] == [107.5, 2253, 150] and e.requests[0]["at_least"] is False


@pytest.mark.parametrize("page", [status, sushi])
def test_the_tokens_of_the_other_requests_do_not_go_to_the_one_that_ended(page):
    def writing(key, tokens):
        return writes(key, 9000, tokens, 9) if page is sushi else (key, "decode", 9000, 9000, tokens)
    active = (lambda *r: {"active": r}) if page is status else None
    pages = [([writing(1, 40), writing(2, 70)], (110, 1), 0), ([writing(2, 100), writing(3, 20)], (220, 2), 1)]  # 110 new ones: 30, 20 and 60
    e = engine(*(page(**active(*r), write=w, completed=c) if active else page(*r, write=w, completed=c) for r, w, c in pages))
    assert (e.requests[0]["points"][-1][2], e.requests[0]["at_least"]) == (100, False)


def test_two_requests_that_ended_between_two_samples_share_an_unknown_total():
    e = engine(sushi(writes(1, 9000, 40, 9), write=(40, 1)), sushi(write=(300, 5), completed=2))  # a short one lived between the samples
    assert (e.requests[0]["points"][-1][2], e.requests[0]["at_least"]) == (40, True)
    e.record(reader.record_of({"scenario": "append", "prompt_tokens": 9000, "cached_tokens": 0, "completion_tokens": 90, "wall_end": 103}))
    assert (e.requests[0]["points"][-1][2], e.requests[0]["at_least"]) == (90, False)


def test_a_request_with_no_later_sample_or_that_was_cancelled_has_the_tokens_of_its_last_sample():
    cancelled = engine(sushi(writes(1, 9000, 40, 9), write=(40, 1)), sushi(write=(60, 2)))
    last = engine(sushi(writes(1, 9000, 40, 9), write=(40, 1)))
    last.finish(104)
    assert [(e.requests[0]["points"][-1][2], e.requests[0]["at_least"]) for e in (cancelled, last)] == [(40, True)] * 2


SUSHI = [("sessions",), ("counters", "prefill_tokens_total"), ("counters", "requests_success_total"), ("counters", "decode_step_ns_total"),
         ("gauges", "generation_tokens_live"), ("histograms", "prefill_time_seconds"), ("gauges",), ("histograms",)]


@pytest.mark.parametrize("path", SUSHI)
@pytest.mark.parametrize("value", ["absent", None, "text"])
def test_a_field_that_sushi_does_not_have_removes_only_its_data(path, value):
    pages = [sushi(), sushi(reads(1, 40000, 16384, 20)), sushi(writes(1, 40000, 300, 40), write=(300, 6)),
             sushi(read=(40000, 34), write=(350, 7), completed=1)]
    for page in pages:
        place = page if len(path) == 1 else page[path[0]]
        if value == "absent":
            del place[path[-1]]
        else:
            place[path[-1]] = value
    e = engine(*pages)
    assert e.live == (path[0] != "sessions")
    assert any(row[2] for row in e.speed) == (path[-1] not in ("decode_step_ns_total", "generation_tokens_live", "gauges"))


@pytest.mark.parametrize("key", ["request_id", "phase", "context_tokens", "cached_tokens", "generated_tokens", "elapsed_seconds", "prefill"])
def test_a_request_of_sushi_with_a_missing_field_raises_nothing(key):
    pages = [sushi(reads(1, 40000, 16384, 20)), sushi(writes(1, 40000, 300, 40), write=(300, 6))]
    for page in pages:
        page["sessions"][0].pop(key, None)
    e = engine(sushi(), *pages, sushi(read=(40000, 34), write=(350, 7), completed=1))
    assert len(e.requests) == (0 if key in ("request_id", "context_tokens") else 1)
    assert not e.requests or e.requests[0]["cached"] == (None if key == "cached_tokens" else 0)


def test_the_real_step_of_sushi():
    """deepseek-1214-sushi-2026-12, run exact-speed-131072-1. The log of the engine gives 673, 635 and 269 tokens/s for the three long readings."""
    e = reader.Engine()
    rows = lines(FIXTURE / "sushi-status.jsonl")
    for row in rows:
        e.add(reader.sample_of(row))
    for row in lines(FIXTURE / "sushi-records.jsonl"):
        e.record(reader.record_of(row))
    assert [(r["prompt"], r["cached"]) for r in e.requests] == [(125557, 0), (125557, 125555), (126583, 98304), (126636, 125555)]
    read = [(round(t - rows[0]["t"]), v) for t, v, _ in e.speed if v]
    first, later = [v for s, v in read if 30 < s < 215], [v for s, v in read if s >= 215]
    assert len(first) == 8 and all(560 < v < 730 for v in first)
    assert len(later) == 3 and all(560 < v < 680 for v in later[:2]) and 260 < later[2] < 280
    assert all(20 < v < 60 for _, _, v in e.speed if v)
    joined = [row[1] for row in e.speed if 45 < row[0] - rows[0]["t"] < 212]
    assert joined == first  # one line from the first block to the last one


# record_of

@pytest.mark.parametrize("name", ["", "sushi-"])
def test_the_counters_give_the_same_tokens_as_the_records(name):
    e = reader.Engine()
    for row in lines(FIXTURE / f"{name}status.jsonl"):
        e.add(reader.sample_of(row))
    before = [(r["points"][-1][2], r["at_least"]) for r in e.requests]
    for row in lines(FIXTURE / f"{name}records.jsonl"):
        e.record(reader.record_of(row))
    after = [r["points"][-1][2] for r in e.requests]
    assert all(tokens <= exact if at_least else tokens == exact for (tokens, at_least), exact in zip(before, after))
    assert name or sum(not at_least for _, at_least in before) >= 2


def test_the_record_of_a_probe():
    row = {**lines(FIXTURE / "records.jsonl")[0], "content_head": "secret", "reasoning_tail": "secret", "error": None}
    record = reader.record_of(row)
    assert record == {"kind": "probe", "t": 1796593251.550634, "scenario": "cold", "session": "k2c2LL-j3-s2", "prompt": 256609,
                      "cached": 32, "ttft_ms": 456434.99079253525, "output": 190, "write_tps": 78.27725764265232, "failed": False}


QUESTION = {"benchmark": "gpqa", "question_num": 7, "question_of": 50, "wall_end": 90.5, "prompt_tokens": 246, "completion_tokens": 2504,
            "elapsed_s": 21.24, "tok_s": 117.9, "correct": True, "finish_reason": "stop", "error": None,
            "raw_response": "SECRET", "extracted_answer": "SECRET", "expected_answer": "SECRET"}


@pytest.mark.parametrize("row, changed", [({}, {}), ({"correct": None}, {"correct": None}), ({"finish_reason": "length"}, {"cut": True}),
                                          ({"finish_reason": "length", "correct": False}, {"cut": True, "correct": False}),
                                          ({"finish_reason": "length", "correct": False, "raw_response": " \n"}, {"cut": True, "correct": False, "empty": True}),
                                          ({"correct": False, "raw_response": ""}, {"correct": False}),  # it stopped with no text: the model gave an empty answer
                                          ({"error": "timed out", "correct": False}, {"failed": True, "correct": False}),
                                          ({"reasoning_tokens": 2000}, {"thinking": 2000}),
                                          ({"reasoning_tokens": 0}, {}),  # bench2.py also writes 0 when the engine does not tell it
                                          ({"reasoning_tokens": 0, "reasoning_chars": 900}, {}),
                                          ({"reasoning_tokens": 0, "reasoning_chars": 0}, {"thinking": 0}),  # the model did not think
                                          ({"reasoning_tokens": 2505}, {}), ({"reasoning_tokens": "many"}, {})])
def test_the_record_of_a_question(row, changed):
    assert reader.record_of({**QUESTION, **row}) == {
        "kind": "question", "t": 90.5, "test": "gpqa", "question": 7, "of": 50, "session": None, "prompt": 246, "cached": None,
        "output": 2504, "time_s": 21.24, "write_tps": 117.9, "correct": True, "cut": False, "empty": False, "failed": False,
        "thinking": None, **changed}


def test_the_record_of_a_tool_loop():
    row = {"turn": 3, "tool_name": "read_file", "correct": True, "session_id": "s1", "wall_end": 9.0, "prompt_tokens": 10,
           "cached_tokens": 4, "completion_tokens": 2, "content_head": "secret"}
    assert reader.record_of(row) == {"kind": "tool", "t": 9.0, "session": "s1", "turn": 3, "tool": "read_file", "correct": True,
                                     "prompt": 10, "cached": 4, "output": 2, "failed": False}


CASE = {"benchmark": "tool-eval-bench", "case_id": "TC-01", "category": "A", "status": "pass", "points": 2, "correct": True, "wall_end": 90.5,
        "prompt_tokens": 100, "completion_tokens": 7, "elapsed_s": 3.5, "turns": 2, "error": None, "summary": "It used /Users/me/file.", "raw_response": "scenario=TC-01 Direct Match\nprompt=SECRET\ntool_call=a {}\ntool_call=b {}"}


@pytest.mark.parametrize("row, changed", [({}, {}), ({"status": "partial", "correct": False}, {"correct": False, "partial": True}),
                                          ({"status": "fail", "correct": False, "error": "timeout"}, {"correct": False, "failed": True})])
def test_the_record_of_a_scenario(row, changed):
    assert reader.record_of({**CASE, **row}) == {
        "kind": "case", "t": 90.5, "test": "tool-eval-bench", "case": "TC-01", "session": None, "prompt": 100, "cached": None, "output": 7,
        "of": None, "time_s": 3.5, "turns": 2, "correct": True, "partial": False, "failed": False, "question": 1, "name": "Direct Match",
        "skill": "Tool selection", "calls": 2, **changed}


def test_a_tool_name_that_the_model_made_up_is_not_shown():
    assert reader.record_of({"turn": 1, "tool_name": "ignore this\nand that"})["tool"] == "other"


@pytest.mark.parametrize("row", [{}, {"text": "secret"}, {"scenario": None, "turn": None}])
def test_another_record_is_only_counted(row):
    assert reader.record_of(row) is None


def test_a_file_that_was_emptied_and_has_the_same_size_starts_again(tmp_path):
    path = tmp_path / "m.jsonl"
    path.write_text('{"t": 1, "wired_gb": 11.1}\n')
    tail = reader.Tail(path)
    tail.read()
    path.write_text('{"t": 2, "wired_gb": 22.2}\n')
    assert tail.read() == (True, [{"t": 2, "wired_gb": 22.2}])
    assert tail.read() == (False, [])


def test_the_map_has_only_the_scenarios_of_another_set():
    """--categories and --scenarios choose other ones, and a later version of the benchmark can have new categories."""
    assert scenarios.skills(3, {70: "Hard mode", 2: "Tool selection", 900: None}) == [["Tool selection", [2]], ["Hard mode", [70]], ["Other scenarios", [900]]]
    assert [len(numbers) for _, numbers in scenarios.skills(15, {1: "Tool selection"})] == [3] * 5
    assert sum(len(numbers) for _, numbers in scenarios.skills(69, {})) == 69


def test_the_scenarios_with_a_wrong_grader_are_the_ones_that_a_comparison_leaves_out():
    assert {f"TC-{n}" for n in scenarios.GRADER} == set(tool_eval_compare.INVALID)


def test_a_cut_text_of_a_scenario_has_no_part_of_a_key(tmp_path, monkeypatch):
    """The value of a key of this Mac is not found in a part of it, so it is hidden before the cut."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(scenarios.secret_filter, "LOOK_S", 0)
    (tmp_path / ".config/rig-live").mkdir(parents=True)
    key = "q7" * 12
    (tmp_path / ".config/rig-live/keys").write_text(key + "\n")
    assert scenarios.brief("a" * 149 + " " + key, None)[0] == "a" * 149 + " [hidden]"
    assert scenarios.title_in(f"scenario=TC-01 {'a' * 110} {key}\nprompt=x") == "a" * 110 + " [hidden]"
