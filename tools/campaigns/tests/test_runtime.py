import json

from runtime import campaign_seconds, record_span, set_compute_hours, union_seconds


def test_record_with_wall_start_and_end_is_an_interval():
    assert record_span({"wall_start": 100.0, "wall_end": 160.5}) == (100.0, 160.5)


def test_record_with_timestamp_and_elapsed_ends_at_the_timestamp():
    span = record_span({"timestamp": "2026-10-14T23:01:34", "elapsed_s": 30})
    assert span[1] - span[0] == 30
    # A naive timestamp counts as UTC.
    assert span[1] == 1792018894.0


def test_record_with_start_and_end_timestamps_is_an_interval():
    span = record_span({"timestamp_start": "2026-07-07T15:00:00", "timestamp_end": "2026-07-07T16:30:00",
                        "elapsed_s": 5400})
    assert span[1] - span[0] == 5400


def test_record_with_epoch_ts_and_total_s_is_an_interval():
    assert record_span({"ts": 1000.0, "total_s": 2.5}) == (997.5, 1000.0)


def test_record_with_only_a_duration_is_a_loose_duration():
    assert record_span({"wall_s": 141.2}) == 141.2
    assert record_span({"duration_ms": 143172}) == 143.172
    # wall_s wins when a session file has both.
    assert record_span({"wall_s": 143.6, "duration_ms": 143172}) == 143.6


def test_record_without_time_fields_or_with_bad_values_is_skipped():
    assert record_span({"runtime": "splash", "total_slots": 1}) is None
    assert record_span({"wall_start": 200.0, "wall_end": 100.0}) is None
    assert record_span({"wall_s": True}) is None
    assert record_span({"wall_s": 90000 * 2}) is None      # longer than one day
    assert record_span({"timestamp": "not a date", "elapsed_s": 3}) == 3


def test_union_counts_overlapping_intervals_once():
    assert union_seconds([(0, 10), (5, 20), (30, 40)]) == 30
    assert union_seconds([]) == 0


def test_campaign_seconds_reads_json_and_jsonl_under_results(tmp_path):
    results = tmp_path / "results" / "v1"
    results.mkdir(parents=True)
    (results / "streams.jsonl").write_text(
        json.dumps({"wall_start": 0, "wall_end": 100}) + "\n"
        + json.dumps({"wall_start": 50, "wall_end": 150}) + "\n\n")
    (results / "session.json").write_text(json.dumps({"wall_s": 60.0}))
    (results / "list.json").write_text(json.dumps([{"ts": 1000, "total_s": 10}, "text"]))
    (results / "broken.json").write_text("{not json")
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs" / "raw.json").write_text(json.dumps({"wall_s": 999}))
    out = campaign_seconds(tmp_path)
    assert out == {"records": 4, "interval_s": 160.0, "loose_s": 60.0, "total_s": 220.0}


def test_set_compute_hours_adds_the_field_after_finished():
    text = "id: c1\nstarted: '2026-12-02'\nfinished: '2026-12-03'\nquestion: Q\n"
    assert set_compute_hours(text, 6.25) == (
        "id: c1\nstarted: '2026-12-02'\nfinished: '2026-12-03'\ncompute_hours: 6.25\nquestion: Q\n")


def test_set_compute_hours_replaces_an_old_value_and_appends_without_an_anchor():
    assert set_compute_hours("id: c1\ncompute_hours: 1.0\nnotes: ''\n", 2.5) == (
        "id: c1\ncompute_hours: 2.5\nnotes: ''\n")
    assert set_compute_hours("id: c1\ntitle: T\n", 0.4) == "id: c1\ntitle: T\ncompute_hours: 0.4\n"
