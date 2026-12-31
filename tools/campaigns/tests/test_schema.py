import copy
import sys
from datetime import date
from pathlib import Path

from schema import READS, Issue, normalize, validate_backlog_item, validate_campaign

VALID_DONE = {
    "id": "c1", "title": "T", "status": "done", "track": "runtime", "topics": ["speed"],
    "created": date(2026, 12, 1), "started": date(2026, 12, 2), "finished": date(2026, 12, 3),
    "verdict": "It passes.",
    "links": {"plans": ["plan.md"], "summary": "results/summary.md", "reports": ["x.html"]},
}

BASE = {"id": "c1", "title": "T", "track": "runtime", "topics": ["speed"], "created": "2026-12-01"}
WAITS = {"waiting_for": ["scripts"], "next_step": "Write the scripts"}


def check(make_campaign, **overrides):
    campaign_dir, reports_dir = make_campaign
    data = {**copy.deepcopy(BASE), **overrides}
    return validate_campaign(normalize(data), campaign_dir, reports_dir, "bench/c1/campaign.yaml")


def errors(issues):
    return [i for i in issues if i.level == "error"]


def test_valid_done_has_no_errors(make_campaign):
    campaign_dir, reports_dir = make_campaign
    issues = validate_campaign(normalize(VALID_DONE), campaign_dir, reports_dir, "w")
    assert issues == []


def test_normalize_turns_dates_into_iso_strings():
    assert normalize(VALID_DONE)["created"] == "2026-12-01"
    assert VALID_DONE["created"] == date(2026, 12, 1)  # input untouched


def test_normalize_fills_defaults():
    out = normalize({"id": "c1"})
    assert out["metrics"] == [] and out["models"] == [] and out["parts"] == []
    assert out["links"]["prs"] == [] and out["links"]["summary"] is None
    assert out["notes"] == "" and out["machine"] is None and out["started"] is None


def test_id_must_match_directory(make_campaign):
    errs = errors(check(make_campaign, id="other", status="unknown"))
    assert len(errs) == 1 and "id" in errs[0].message


def test_unknown_status_and_track_are_errors(make_campaign):
    errs = errors(check(make_campaign, status="closed", track="misc"))
    assert len(errs) == 2


def test_topics_are_one_to_three_known_values(make_campaign):
    assert errors(check(make_campaign, status="unknown", topics=["speed", "memory", "engine"])) == []
    for bad in ([], None, "speed", ["parallel"], ["speed", "speed"], [3],
                ["speed", "memory", "engine", "quality"]):
        found = errors(check(make_campaign, status="unknown", topics=bad))
        assert [i.path for i in found] == ["bench/c1/campaign.yaml: topics"], bad


def test_idea_topics_follow_the_same_rule():
    item = {"id": "i1", "title": "T", "track": "harness", "created": "2026-12-01", "question": "Why?"}
    assert validate_backlog_item({**item, "topics": ["agents"]}, "w") == []
    for bad in ({}, {"topics": []}, {"topics": ["parallel"]}):
        found = errors(validate_backlog_item({**item, **bad}, "w"))
        assert [i.path for i in found] == ["w: topics"], bad


def paths(issues):
    return [i.path.removeprefix("bench/c1/campaign.yaml: ") for i in errors(issues)]


def test_a_campaign_that_does_not_run_yet_says_what_is_missing(make_campaign):
    started = {"started": "2026-12-02"}
    for status in ("proposed", "blocked"):
        assert paths(check(make_campaign, status=status, **started)) == ["waiting_for", "next_step"]
        assert paths(check(make_campaign, status=status, **started, **WAITS)) == []
    # An approved campaign can be ready: it waits for nothing, and the next step is its run.
    assert paths(check(make_campaign, status="approved")) == ["next_step"]
    assert paths(check(make_campaign, status="approved", next_step="Run the queue")) == []


def test_waiting_for_takes_different_known_values(make_campaign):
    for bad in ("user", ["rig"], ["user", "user"], [3]):
        found = check(make_campaign, status="proposed", waiting_for=bad, next_step="N")
        assert paths(found) == ["waiting_for"], bad
    assert paths(check(make_campaign, status="proposed", waiting_for=["user"], next_step=3)) == ["next_step"]


def test_waiting_for_a_campaign_needs_depends_on(make_campaign):
    waits = {"status": "proposed", "waiting_for": ["campaign"], "next_step": "N"}
    assert paths(check(make_campaign, **waits)) == ["waiting_for"]
    assert paths(check(make_campaign, **waits, depends_on=["c0"])) == []


def test_a_closed_campaign_waits_for_nothing(make_campaign):
    for status, extra in (("abandoned", {"verdict": "V"}), ("superseded", {"superseded_by": "c2"})):
        assert paths(check(make_campaign, status=status, **extra)) == []
        assert paths(check(make_campaign, status=status, **extra, **WAITS)) == ["waiting_for", "next_step"]


def test_idea_is_not_a_campaign_status(make_campaign):
    errs = errors(check(make_campaign, status="idea"))
    assert len(errs) == 1 and "idea" in errs[0].message


def test_done_requires_started_finished_verdict_and_plan_or_summary(make_campaign):
    errs = errors(check(make_campaign, status="done"))
    assert len(errs) == 4


def test_running_requires_started(make_campaign):
    errs = errors(check(make_campaign, status="running"))
    assert len(errs) == 1 and "started" in errs[0].message


def test_abandoned_requires_verdict(make_campaign):
    errs = errors(check(make_campaign, status="abandoned"))
    assert len(errs) == 1 and "verdict" in errs[0].message


def test_superseded_requires_superseded_by(make_campaign):
    errs = errors(check(make_campaign, status="superseded"))
    assert len(errs) == 1 and "superseded_by" in errs[0].message


def test_unknown_needs_only_base_fields(make_campaign):
    assert check(make_campaign, status="unknown") == []


def test_dates_must_be_ordered(make_campaign):
    errs = errors(check(make_campaign, status="running",
                        started="2026-12-05", finished="2026-12-04"))
    assert len(errs) == 1 and "finished" in errs[0].message


def test_bad_date_string_is_an_error(make_campaign):
    errs = errors(check(make_campaign, status="unknown", created="Dec 2026"))
    assert len(errs) == 1 and "created" in errs[0].path


def test_text_field_must_be_string(make_campaign):
    errs = errors(check(make_campaign, status="abandoned", verdict=False))
    assert any("verdict" in e.path for e in errs)


def test_missing_link_targets_are_errors(make_campaign):
    errs = errors(check(make_campaign, status="unknown",
                        links={"plans": ["nope.md"], "reports": ["nope.html"]}))
    assert len(errs) == 2
    assert any("nope.md" in e.message for e in errs)
    assert any("nope.html" in e.message for e in errs)


def test_machine_must_be_known(make_campaign):
    errs = errors(check(make_campaign, status="unknown", machine="laptop"))
    assert len(errs) == 1 and "machine" in errs[0].path


def test_metric_needs_name_value_unit(make_campaign):
    errs = errors(check(make_campaign, status="unknown", metrics=[{"name": "TPS"}]))
    assert len(errs) >= 1 and "metrics" in errs[0].path


def metric_issues(make_campaign, **metric):
    metric = {"name": "T_turn", "value": 6.1, "unit": "s", **metric}
    return [(i.level, i.message) for i in check(make_campaign, status="unknown", metrics=[metric])]


def test_a_metric_of_the_list_has_no_issue(make_campaign):
    assert metric_issues(make_campaign, context="128K") == []
    assert metric_issues(make_campaign, name="HumanEval", value=162, unit="of 164") == []


def test_a_metric_name_outside_the_list_is_a_warning(make_campaign):
    [(level, message)] = metric_issues(make_campaign, name="T_turno")
    assert level == "warning" and "'T_turno'" in message and "one_off: true" in message


def test_a_one_off_metric_gives_no_warning(make_campaign):
    assert metric_issues(make_campaign, name="loop rate", unit="%", one_off=True) == []


def test_a_metric_of_the_list_is_not_a_one_off(make_campaign):
    [(level, message)] = metric_issues(make_campaign, one_off=True)
    assert level == "warning" and "remove one_off" in message


def test_one_off_is_true_or_absent(make_campaign):
    for bad in ("yes", 1, False):
        found = metric_issues(make_campaign, name="loop rate", one_off=bad)
        assert ("error", "'one_off' must be true, or absent") in found, bad


def test_a_unit_outside_the_list_is_a_warning(make_campaign):
    [(level, message)] = metric_issues(make_campaign, unit="ms")
    assert level == "warning" and "'ms'" in message and "use s" in message


def test_an_unknown_metric_key_is_a_warning(make_campaign):
    # {context: 32K, two reps} without quotes: YAML reads "two reps" as a key, and the page loses the text.
    [(level, message)] = metric_issues(make_campaign, **{"context": "32K", "two reps": None})
    assert level == "warning" and "'two reps'" in message and "quotes" in message


def test_part_plan_must_exist(make_campaign):
    errs = errors(check(make_campaign, status="unknown",
                        parts=[{"plan": "plan-x.md", "title": "X", "status": "done"}]))
    assert len(errs) == 1 and "plan-x.md" in errs[0].message


def test_issue_str():
    assert str(Issue("error", "a/b", "bad")) == "error: a/b: bad"


def test_backlog_item_valid_and_invalid():
    item = {"id": "i1", "title": "T", "track": "harness", "topics": ["speed"], "created": date(2026, 12, 1),
            "question": "Why?"}
    assert validate_backlog_item(item, "bench/backlog.yaml[0]") == []
    assert validate_backlog_item({**item, "status": "idea"}, "w") == []
    bad = validate_backlog_item({**item, "status": "done"}, "w")
    assert len(errors(bad)) == 1
    missing = validate_backlog_item({"id": "i1"}, "w")
    assert len(errors(missing)) == 5


def test_list_fields_must_be_lists_of_nonempty_strings(make_campaign):
    for field, value in (("runtimes", ["mlx", 3.6]), ("models", "qwen3.8-27b"),
                         ("depends_on", "a"), ("models", [""])):
        issues = check(make_campaign, **{field: value})
        assert any(field in i.path for i in errors(issues)), (field, value)


def test_backlog_list_fields_are_type_checked():
    base = {"id": "i", "title": "T", "track": "runtime", "topics": ["speed"], "created": "2026-12-01",
            "question": "Q?", "models": [], "runtimes": [], "references": []}
    for field, value in (("models", "qwen"), ("runtimes", ["mlx", 3.6]),
                         ("references", "http://x"), ("references", [1])):
        issues = validate_backlog_item({**base, field: value}, "w")
        assert any(field in i.path for i in errors(issues)), (field, value)


def test_unknown_keys_warn(make_campaign):
    issues = check(make_campaign, status="unknown", bogus=1,
                   links={"plans": [], "extra": 1})
    warns = [i for i in issues if i.level == "warning"]
    assert any("bogus" in i.message for i in warns)
    assert any("extra" in i.message for i in warns)
    assert errors(issues) == []


def test_unknown_backlog_key_warns():
    item = {"id": "i", "title": "T", "track": "runtime", "topics": ["speed"], "created": "2026-12-01",
            "question": "Q?", "bogus": 1}
    issues = validate_backlog_item(item, "w")
    assert [i.level for i in issues] == ["warning"]


def test_done_may_have_superseded_by(make_campaign):
    campaign_dir, reports_dir = make_campaign
    data = {**VALID_DONE, "superseded_by": "later"}
    assert validate_campaign(normalize(data), campaign_dir, reports_dir, "w") == []


def test_compute_hours_must_be_a_number_that_is_not_negative(make_campaign):
    assert errors(check(make_campaign, status="unknown", compute_hours=6.5)) == []
    assert errors(check(make_campaign, status="unknown", compute_hours=0)) == []
    for bad in (-1, "6", True):
        found = errors(check(make_campaign, status="unknown", compute_hours=bad))
        assert [i.path for i in found] == ["bench/c1/campaign.yaml: compute_hours"], bad


def test_done_campaign_without_compute_hours_warns_from_the_rule_date(make_campaign):
    done = dict(status="done", verdict="V", links={"plans": ["plan.md"]})
    new = check(make_campaign, started="2026-12-15", finished="2026-12-15", **done)
    assert [(i.level, i.path) for i in new] == [("warning", "bench/c1/campaign.yaml: compute_hours")]
    assert "runtime.py --write" in new[0].message
    # Campaigns that finished before the rule have no time data to measure.
    assert check(make_campaign, started="2026-12-02", finished="2026-12-14", **done) == []
    assert check(make_campaign, started="2026-12-15", finished="2026-12-15", compute_hours=2.5, **done) == []


def test_token_counts_must_be_whole_numbers_that_are_not_negative(make_campaign):
    assert errors(check(make_campaign, status="unknown", tokens_out=120, tokens_in=0)) == []
    for bad in (-1, 1.5, "9", True):
        found = errors(check(make_campaign, status="unknown", tokens_out=bad))
        assert [i.path for i in found] == ["bench/c1/campaign.yaml: tokens_out"], bad


def test_an_open_campaign_with_a_long_title_has_a_short_one(make_campaign):
    long, found = "T" * 41, lambda **fields: [(i.level, i.path.split(": ")[1]) for i in check(make_campaign, **WAITS, **fields)]
    assert found(status="proposed") == [] and found(status="proposed", title=long, short_title="S") == []
    assert found(status="proposed", title=long) == [("warning", "short_title")]
    assert check(make_campaign, status="unknown", title=long) == []
    for short in ("", " ", "S" * 41, 7):
        assert ("error", "short_title") in found(status="proposed", short_title=short)


def test_the_plain_words_of_the_live_page_are_short(make_campaign):
    found = lambda **fields: [i.path.split(": ")[1] for i in errors(check(make_campaign, status="unknown", **fields))]
    assert found(plain_question="Q" * 140, about="A" * 300) == found() == []
    for bad in ("", " ", "Q" * 301, "One\ntwo", 7):
        assert found(plain_question=bad) == ["plain_question"] and found(about=bad) == ["about"], bad
    assert found(plain_question="Q" * 141, about="A" * 141) == ["plain_question"]


def test_the_sides_that_a_campaign_compares(make_campaign):
    found = lambda value: [i.path.split(": ")[1] for i in errors(check(make_campaign, status="unknown", compares=value))]
    assert found(None) == found([]) == found(["flashnext-concise", "qwen4-original"]) == []
    assert found(["flashnext-concise on splash-1.8.2", "flashnext-concise on splash-1.9.2"]) == []
    for bad in ("flashnext-concise", ["flashnext-concise"], ["a", "a"], ["a", 7], ["a", "b with c"], ["a", "b on "], ["a", ""]):
        assert found(bad) == ["compares"], bad


RESULT = {"answer": "Yes.", "conditions": "Model: M, effort high.",
          "tests": [{"name": "HumanEval", "what": "164 tasks", "of": 164, "sides": {"Old": 162, "New": 163}, "reads": "not enough data"},
                    {"name": "Turn", "what": "Shorter is better", "unit": "s", "sides": {"Old": 5.79, "New": 5.47}, "reads": "likely real"}]}


def test_the_plain_result_of_the_live_page(make_campaign):
    def found(change=lambda r: None):
        result = copy.deepcopy(RESULT)
        change(result)
        return [i.path.split(": ")[1] for i in errors(check(make_campaign, status="unknown", plain_result=result))]
    test = lambda **fields: found(lambda r: r["tests"][0].update(fields))
    assert found() == []
    assert found(lambda r: r.update(answer="A" * 241)) == ["plain_result.answer"]
    assert found(lambda r: r.pop("conditions")) == ["plain_result.conditions"]
    # A campaign whose models the page compares by itself gives only its conclusion.
    assert found(lambda r: r.pop("tests")) == found(lambda r: (r.pop("tests"), r.pop("conditions"))) == []
    assert found(lambda r: (r.pop("tests"), r.update(conditions=" "))) == ["plain_result.conditions"]
    assert found(lambda r: r.update(tests=[])) == ["plain_result.tests"]
    assert found(lambda r: r.update(more=1)) == ["plain_result.more"]
    assert test(reads="better") == ["plain_result.tests[0].reads"]
    assert test(sides={"Old": 162}) == test(sides={"Old": 162, "New": "x"}) == ["plain_result.tests[0].sides"]
    assert test(of=100) == ["plain_result.tests[0].of"] and test(unit="s") == ["plain_result.tests[0]"]
    assert test(name="") == ["plain_result.tests[0].name"]


def test_a_done_campaign_needs_its_question_and_its_conclusion_from_the_rule_date(make_campaign):
    def found(finished="2026-12-29", status="done", **fields):
        issues = check(make_campaign, status=status, verdict="V", links={"plans": ["plan.md"]}, compute_hours=1, started="2026-12-02", finished=finished, **fields)
        return [(i.level, i.path.split(": ")[1]) for i in issues]
    question, conclusion = ("error", "plain_question"), ("error", "plain_result.answer")
    both = dict(plain_question="Is it fast?", plain_result={"answer": "Yes."})
    assert found() == found(machine="rig") == found(machine="both") == [question, conclusion]
    assert found(plain_question="Is it fast?") == [conclusion] and found(plain_result={"answer": "Yes."}) == [question]
    assert found(**both) == [] and found(**{**both, "plain_result": {"answer": " "}}) == [conclusion]  # one error, and not two
    # The rule is not for an older campaign, one that was dropped, or one that did not use the rig.
    assert found("2026-12-28") == found(status="abandoned") == found(machine="client") == []


def test_the_words_of_the_statistics_are_the_ones_of_the_shared_tool():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "bench"))
    from stats import word
    assert {word(p=0.01, differing=9), word(p=0.5, differing=9), word(p=1, differing=1)} | {"not measured"} == set(READS)
