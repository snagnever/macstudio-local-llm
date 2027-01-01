"""The speed tests in "Result so far" of the live page: the service (reader.speeds) and what the page draws."""
import json
import math
import sys
import time
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS / "scripts/rig-live"), str(TOOLS / "bench"), str(Path(__file__).parent)]
import reader  # noqa: E402
import stats  # noqa: E402
from rig_live_campaign import Campaign  # noqa: E402

K32, K128 = 32768, 131072
TEXTS = ("code-python", "code-swift", "code-sql", "refactor", "prose-pt", "prose-en", "analysis", "log-summary")
BASE, PACK = "base configuration", "pack GSQ-RCO IQ3_XXS"


@pytest.fixture(autouse=True)
def registry(tmp_path, monkeypatch):
    monkeypatch.setenv("BENCH_REGISTRY", str(tmp_path / "registry"))


@pytest.fixture
def campaign(tmp_path):
    return Campaign(tmp_path)


def turn_rows(arm, tps, context=K128, first_ms=1000.0, cold_ms=100000.0, **more):
    """The records of cache_probe.py for one start of the engine."""
    common = {"arm": arm, "context_target": context, "prompt_tokens": context - 5000, "completion_tokens": 600, "finish_reason": "stop", "error": None, **more}
    return [{**common, "scenario": "cold", "ttft_ms": cold_ms, "decode_tps": 50.0},
            *({**common, "scenario": name, "ttft_ms": first_ms, "decode_tps": tps} for name in stats.WARM)]


def text_rows(arm, tps, context=K128, texts=TEXTS, **more):
    """The records of decode_probe.py for one start. Each type of text has its own speed."""
    common = {"arm": arm, "context": context, "error": None, "finish_reason": "length", "completion_tokens": 1025, **more}
    return [{"record_type": "warmup", "arm": arm, "error": None, "completion_tokens": 512, "decode_s": 5.0, "decode_tps": 110.0},
            {**common, "record_type": "cold", "completion_tokens": 1, "ttft_s": 100.0, "decode_s": 0.0, "decode_tps": None},
            *({**common, "record_type": "decode", "task": task, "rep": 0, "decode_s": 1024 / (tps + i), "decode_tps": tps + i} for i, task in enumerate(texts))]


def add(campaign, name, rows, phase="a", title=None, status="ok", model="nemochonk"):
    """A step with its records. `status` is running, ok or failed."""
    path = f"results/{name}.jsonl"
    campaign.state.begin_step(name, phase, None)
    campaign.state.step(name, model_id=model, files={"records": path}, title=title)
    now = time.time()
    (campaign.dir / path).write_text("".join(json.dumps({"wall_start": now, "wall_end": now + 1, **row}) + "\n" for row in rows))
    if status != "running":
        campaign.state.end_step(name, 0 if status == "ok" else 3)
    return campaign


def waits(campaign, *steps, phase="a"):
    """Steps of the queue that did not start: (id, title)."""
    campaign.edit(lambda d: d["steps"].extend({"id": name, "phase": phase, "title": title, "status": "pending"} for name, title in steps))
    return campaign


def speeds(campaign):
    return reader.speeds(campaign.dir, campaign.document())


def iteration(campaign, phase="a", base=(103.6, 102.4), pack=(123.1, 127.9)):
    """Two starts of each side, as the queue of a real campaign runs them."""
    for n, (arm, name, at) in enumerate((("base", BASE, 0), ("gsq", PACK, 0), ("gsq", PACK, 1), ("base", BASE, 1))):
        tps = (base if arm == "base" else pack)[at]
        add(campaign, f"{phase}-{arm}-{at}", turn_rows(arm, tps), phase, f"{name}: agent turn at 128K, start {at + 1}")
    return campaign


def measure(phase, key, context=K128):
    return next(m for m in phase["measures"] if (m["key"], m["context"]) == (key, context))


# The service

def test_the_speeds_of_two_configurations(campaign):
    (phase,) = speeds(iteration(campaign))
    assert (phase["phase"], [s["name"] for s in phase["sides"]]) == ("a", [BASE, PACK])  # the first side is the first one of the queue
    assert [m["key"] for m in phase["measures"]] == ["turn_tps", "turn_s", "read_s"]
    tps, turn, read = phase["measures"]
    assert [s["starts"] for s in tps["sides"]] == [[103.6, 102.4], [123.1, 127.9]] and tps["prompt"] == K128 - 5000
    ratio = stats.ratio_runs([103.6, 102.4], [123.1, 127.9])
    assert tps["ratios"] == [None, {"ratio": ratio[0], "low": ratio[1], "high": ratio[2], "reads": "within noise"}]
    assert tps["sides"][1]["mean"] == pytest.approx(math.sqrt(123.1 * 127.9))  # the mean of the ratio: geometric
    assert turn["sides"][0]["starts"] == [pytest.approx(1 + stats.ANSWER_TOKENS / 103.6), pytest.approx(1 + stats.ANSWER_TOKENS / 102.4)]
    assert read["sides"][0]["starts"] == [100.0, 100.0]


def test_the_code_of_an_arm_is_not_in_the_data(campaign):
    add(campaign, "x1", turn_rows("gsq", 100.0), title=None)
    add(campaign, "x2", turn_rows("gsq", 101.0), title=None)
    assert "gsq" not in json.dumps(speeds(campaign)) and speeds(campaign)[0]["sides"] == [{"name": None, "model": "nemochonk"}]


def test_a_phase_with_one_start_of_each_side_is_not_a_measurement(campaign):
    """The smoke: it shows that the engine loads. Nothing tells its noise."""
    for arm in ("base", "gsq", "kv16"):
        add(campaign, f"smoke-{arm}", turn_rows(arm, 100.0, K32))
    assert speeds(campaign) == []


def test_the_first_start_counts_when_the_queue_has_a_second_one(campaign):
    add(campaign, "b1", turn_rows("base", 103.0), title=f"{BASE}: agent turn at 128K, start 1")
    assert speeds(campaign) == []
    waits(campaign, ("g1", f"{PACK}: agent turn at 128K, start 1"), ("b2", f"{BASE}: agent turn at 128K, start 2"))
    (phase,) = speeds(campaign)
    assert [s["name"] for s in phase["sides"]] == [BASE, PACK]
    assert [(s["starts"], s["state"]) for s in measure(phase, "turn_tps")["sides"]] == [([103.0], "waits"), ([], "waits")]
    assert measure(phase, "turn_tps")["ratios"] == [None, None]


def test_a_start_that_runs_has_no_speed_yet(campaign):
    iteration(campaign)
    add(campaign, "b-text", text_rows("base", 84.0)[:5], title=f"{BASE}: 8 types of text, start 1", status="running")
    waits(campaign, ("g-text", f"{PACK}: 8 types of text, start 1"))
    (phase,) = speeds(campaign)
    assert [m["key"] for m in phase["measures"]] == ["turn_tps", "turn_s", "read_s"]
    assert phase["more"] == [{"name": "8 types of text", "states": ["runs", "waits"]}]


def test_the_types_of_text_are_compared_in_pairs(campaign):
    iteration(campaign)
    add(campaign, "b-text", text_rows("base", 84.0, K32) + text_rows("base", 80.0), title=f"{BASE}: 8 types of text, start 1")
    waits(campaign, ("g-text", f"{PACK}: 8 types of text, start 1"))
    (phase,) = speeds(campaign)
    one = measure(phase, "text_tps")
    assert phase["more"] == [] and [(len(s["starts"]), s["state"]) for s in one["sides"]] == [(1, None), (0, "waits")] and one["ratios"] == [None, None]
    add(campaign, "g-text", text_rows("gsq", 100.0, K32) + text_rows("gsq", 96.0), title=f"{PACK}: 8 types of text, start 1")
    (phase,) = speeds(campaign)
    assert [(m["key"], m["context"]) for m in phase["measures"]][3:] == [("text_tps", K32), ("text_tps", K128)]
    one, ratio = measure(phase, "text_tps"), measure(phase, "text_tps")["ratios"][1]
    logs = stats.difference_paired(*([math.log(tps + TEXTS.index(task)) for task in sorted(TEXTS)] for tps in (80, 96)))
    assert one["texts"] == 8 and ratio["reads"] == "likely real"
    assert [ratio["ratio"], ratio["low"], ratio["high"]] == [pytest.approx(math.exp(v)) for v in logs]
    assert one["sides"][0]["mean"] == pytest.approx(math.exp(sum(math.log(80 + i) for i in range(8)) / 8))


def test_few_types_of_text_give_no_interval(campaign):
    iteration(campaign)
    for arm, name, tps in (("base", BASE, 80.0), ("gsq", PACK, 96.0)):
        add(campaign, f"{arm}-text", text_rows(arm, tps, texts=TEXTS[:3]), title=f"{name}: 3 types of text, start 1")
    ratio = measure(speeds(campaign)[0], "text_tps")["ratios"][1]
    assert ratio["low"] is None and ratio["reads"] == "not enough data" and ratio["ratio"] == pytest.approx(1.2, abs=0.01)


def test_a_failed_start_does_not_count_and_its_repetition_does(campaign):
    iteration(campaign)
    add(campaign, "a-gsq-1", turn_rows("gsq", 60.0), title=f"{PACK}: agent turn at 128K, start 2", status="failed")
    assert measure(speeds(campaign)[0], "turn_tps")["sides"][1]["starts"] == [123.1]
    assert measure(speeds(campaign)[0], "turn_tps")["ratios"][1]["reads"] == "not enough data"
    add(campaign, "a-gsq-again", turn_rows("gsq", 127.0), title=f"{PACK}: agent turn at 128K, start 2")
    assert measure(speeds(campaign)[0], "turn_tps")["sides"][1]["starts"] == [123.1, 127.0]


def test_a_side_whose_starts_all_failed(campaign):
    for n in (1, 2):
        add(campaign, f"b{n}", turn_rows("base", 103.0), title=f"{BASE}: agent turn at 128K, start {n}")
    add(campaign, "g1", [], title=f"{PACK}: agent turn at 128K, start 1", status="failed")
    assert [s["state"] for s in measure(speeds(campaign)[0], "turn_tps")["sides"]] == [None, "failed"]


def test_a_request_with_an_error_has_no_speed(campaign):
    iteration(campaign)
    bad = {"scenario": "tool_turn", "arm": "base", "context_target": K128, "error": "timeout", "finish_reason": None, "ttft_ms": 9e9, "decode_tps": 1.0}
    add(campaign, "a-base-0", turn_rows("base", 103.6) + [bad], title=f"{BASE}: agent turn at 128K, start 1")
    add(campaign, "a-base-1", turn_rows("base", 102.4)[1:] + [{**bad, "scenario": "cold"}], title=f"{BASE}: agent turn at 128K, start 2")
    (phase,) = speeds(campaign)
    assert sorted(measure(phase, "turn_tps")["sides"][0]["starts"]) == [102.4, 103.6]
    assert measure(phase, "read_s")["sides"][0]["starts"] == [100.0]  # the other start has no reading time


def test_a_short_answer_does_not_measure_a_type_of_text(campaign):
    iteration(campaign)
    for arm, name in (("base", BASE), ("gsq", PACK)):
        rows = text_rows(arm, 80.0)
        rows[-1].update(completion_tokens=40)
        add(campaign, f"{arm}-text", rows, title=f"{name}: 8 types of text, start 1")
    assert measure(speeds(campaign)[0], "text_tps")["texts"] == 7


def test_more_than_two_sides_are_compared_with_the_first_one(campaign):
    iteration(campaign)
    for n, tps in enumerate((140.0, 141.0), 1):
        add(campaign, f"kv-{n}", turn_rows("kv16", tps), title=f"KV cache in BF16: agent turn at 128K, start {n}")
    one = measure(speeds(campaign)[0], "turn_tps")
    assert len(one["sides"]) == 3 and one["ratios"][0] is None
    assert one["ratios"][2]["ratio"] == pytest.approx(stats.ratio_runs([103.6, 102.4], [140.0, 141.0])[0])


def test_the_sides_have_the_order_of_the_written_result(campaign):
    """The phases stay on the page beside the result, so "103 -> 126" must not become "126 -> 103" there."""
    iteration(campaign)
    written = {"tests": [{"sides": {PACK: 126, BASE: 103}}]}
    (found,) = reader.speeds(campaign.dir, campaign.document(), written=written)
    assert [side["name"] for side in found["sides"]] == [PACK, BASE]
    assert found["measures"][0]["ratios"][1]["ratio"] < 1
    for other in (None, {}, {"tests": []}, {"tests": [{"sides": {"another side": 1}}]}, {"tests": ["x", {"name": "y"}, {"sides": 3}]}):  # no names in common: the order of the queue
        (found,) = reader.speeds(campaign.dir, campaign.document(), written=other)
        assert [side["name"] for side in found["sides"]] == [BASE, PACK]


def test_one_arm_on_two_versions_of_the_engine_is_two_sides(campaign):
    """A real campaign: the arm was the model, and the title had the version."""
    for n in (1, 2):
        add(campaign, f"s182-{n}", turn_rows("fn1c", 100.0 + n), title=f"Splash 1.8.2, start {n}")
        add(campaign, f"s192-{n}", turn_rows("fn1c", 120.0 + n), title=f"Splash 1.9.2, start {n}")
    assert [s["name"] for s in speeds(campaign)[0]["sides"]] == ["Splash 1.8.2", "Splash 1.9.2"]


def test_the_context_in_a_title_is_not_a_part_of_the_name(campaign):
    for context, words in ((K32, "32K"), (K128, "speed at 128K")):
        for arm, name in (("qw1c", "Qwen4 Kvark (slot 1/c)"), ("qw3uc", "Qwen4 Kvark, uncensored (slot 3/uc)")):
            for n in (1, 2):
                add(campaign, f"{arm}-{context}-{n}", turn_rows(arm, 100.0, context), title=f"{name}, {words}, start {n}")
    (phase,) = speeds(campaign)
    assert [s["name"] for s in phase["sides"]] == ["Qwen4 Kvark", "Qwen4 Kvark, uncensored"]
    assert [(m["key"], m["context"]) for m in phase["measures"]][::3] == [("turn_tps", K32), ("turn_tps", K128)]


def test_an_arm_has_the_name_of_its_title_in_another_phase(campaign):
    for arm, name in (("omlx", "oMLX 0.8.9"), ("splash", "Splash 1.9.3")):
        add(campaign, f"smoke-{arm}", turn_rows(arm, 90.0, K32), "b", name)
        for n in (1, 2):
            add(campaign, f"{arm}-{n}", turn_rows(arm, 90.0))
    (phase,) = speeds(campaign)
    assert [s["name"] for s in phase["sides"]] == ["oMLX 0.8.9", "Splash 1.9.3"]


def test_a_title_that_two_arms_share_is_not_a_name(campaign):
    for arm in ("x", "y"):
        for n in (1, 2):
            add(campaign, f"{arm}{n}", turn_rows(arm, 90.0), title=f"Agent turn, start {n}")
    assert [s["name"] for s in speeds(campaign)[0]["sides"]] == [None, None]


def test_the_records_of_an_older_probe(campaign):
    """They have no time of the end, no context and a server time only."""
    for arm in ("x", "y"):
        for n in (1, 2):
            rows = [{k: v for k, v in row.items() if k != "context_target"} for row in turn_rows(arm, 90.0 + n)]
            add(campaign, f"{arm}{n}", [{**row, "wall_start": None, "wall_end": None} for row in rows])
    one = speeds(campaign)[0]["measures"][0]
    assert one["context"] is None and [s["starts"] for s in one["sides"]] == [[91.0, 92.0]] * 2


def test_the_records_of_an_earlier_try_do_not_count(campaign):
    iteration(campaign)
    old = [{**row, "wall_end": 1000.0} for row in turn_rows("base", 10.0)]
    add(campaign, "a-base-0", old + turn_rows("base", 103.6), title=f"{BASE}: agent turn at 128K, start 1")
    assert sorted(measure(speeds(campaign)[0], "turn_tps")["sides"][0]["starts"]) == [102.4, 103.6]


def test_a_quality_test_has_no_speeds(campaign):
    add(campaign, "q1", [{"benchmark": "gpqa", "question_num": 1, "correct": True, "completion_tokens": 9, "elapsed_s": 2.0}], title="Swift 1.5, start 1")
    assert speeds(campaign) == []
    iteration(campaign, "b")
    assert [p["phase"] for p in speeds(campaign)] == ["b"]


def test_a_quality_test_of_the_same_phase_is_not_a_speed_that_waits(campaign):
    iteration(campaign)
    add(campaign, "b-gpqa", [{"benchmark": "gpqa", "question_num": 1, "correct": True}], title=f"{BASE}: GPQA, start 1")
    waits(campaign, ("g-gpqa", f"{PACK}: GPQA, start 1"))
    assert speeds(campaign)[0]["more"] == []


def test_the_phases_are_in_the_order_of_the_campaign(campaign):
    iteration(iteration(campaign, "a"), "b")
    assert [p["phase"] for p in speeds(campaign)] == ["a", "b"]
    assert [p["phase"] for p in reader.campaign_of(campaign.document(), True, campaign.dir)["speeds"]] == ["a", "b"]


def test_a_queue_that_did_not_start_tells_the_other_side(campaign):
    """The index gets a queue when it starts. Until then, its titles come from the file."""
    add(campaign, "b1", turn_rows("base", 103.0), title=f"{BASE}: agent turn at 128K, start 1")
    (campaign.dir / "scripts").mkdir()
    (campaign.dir / "campaign.yaml").write_text("title: x\nstatus: running\n")
    (campaign.dir / "scripts/queue-2.txt").write_text(f"#: a b2 | {BASE}: agent turn at 128K, start 2\na b2 true\n")
    found = reader.campaign_of(campaign.document(), True, campaign.dir)["speeds"]
    assert measure(found[0], "turn_tps")["sides"][0]["state"] == "waits"


def test_a_step_that_ended_is_read_once(campaign, monkeypatch):
    iteration(campaign)
    first, reads = speeds(campaign), []
    monkeypatch.setattr(reader, "Tail", lambda *a: reads.append(a))
    assert speeds(campaign) == first and reads == []
