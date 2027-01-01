"""Schema and per-manifest validation for bench/<campaign>/campaign.yaml."""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

STATUSES = ("idea", "proposed", "approved", "running", "blocked", "done",
            "abandoned", "superseded", "unknown", "standing")
TRACKS = ("flash-next", "dense-27b", "harness", "runtime", "cross-model", "model-eval")
# What a campaign asks about. The track says where the campaign belongs; a topic says what it studies.
TOPICS = {
    "speed": "Decode, prefill, time to first token or turn time",
    "quality": "Right answers on knowledge, coding or reasoning tests",
    "less-thinking": "Fewer thinking tokens for the same work",
    "uncensored": "Weights or adapters that remove the refusals",
    "concurrency": "Two or more sessions or agents on one server",
    "long-context": "Work at 256K of context or more",
    "memory": "Memory use, memory caps, or weights read from the SSD",
    "quantization": "Packs or quantization levels of the same model",
    "engine": "A new engine, or a new version of an engine",
    "new-model": "A model that the rig did not have",
    "agents": "Agent work: harnesses, Terminal-Bench, app builds",
    "side-model": "A small model or service beside the daily driver",
    "test-method": "The tests themselves: graders, new benchmarks, regrades",
}
MAX_TOPICS = 3
# What must happen before a campaign can run.
WAITING_FOR = {
    "user": "An approval, a choice or an input of the user",
    "scripts": "The plan or the driver scripts are not written",
    "install": "An engine, a model or a package is not on the machine",
    "campaign": "A campaign in `depends_on` must finish first",
}
# The measures that two or more campaigns report: name -> (units, definition). A measure of one campaign has
# `one_off: true` in its entry. Add it here, and to the skill, when a second campaign reports it.
METRICS = {
    "T_turn": (("s",), "Time of one agent turn: time to first token of a tool turn, plus 512 tokens at the warm "
                       "decode speed"),
    "T_turn ratio": (("x",), "`T_turn` over that of a reference, which `context` names"),
    "worst-stream T_turn ratio": (("x",), "`T_turn` of the slowest of two or more parallel streams, over that of one "
                                          "stream alone"),
    "decode": (("tok/s",), "Speed at which one stream generates tokens, without the prefill"),
    "decode change": (("%",), "Change of `decode` against a reference, which `context` names. A positive value is "
                              "faster"),
    "cold TTFT": (("s", "min"), "Time to first token when the cache has no part of the prompt"),
    "largest token gap": (("s",), "Longest pause between two tokens of one answer in a load test"),
    "peak wired memory": (("GB",), "Highest wired memory of the machine during the test, conversations included"),
    "thinking tokens ratio": (("x",), "Thinking tokens over those of a reference on the same questions. `context` "
                                      "names the reference"),
    "quality battery": (("of 264",), "Right answers in GPQA (50), LiveCodeBench v6 (50) and HumanEval (164) together"),
    "HumanEval": (("%", "of 164"), "Right answers in HumanEval. With `%`, `context` has the number of questions"),
    "LiveCodeBench v6": (("%", "of 50"), "Right answers in 50 questions of LiveCodeBench `release_v6`"),
    "lcb-hard-100": (("%",), "Right answers in the 100 hard problems of the list `lcb-hard-100`, with the grader of 2026-12-29"),
    "tool-eval-bench points": (("of 224",), "Original score of the 112 scenarios of tool-eval-bench at commit `6092b2e`"),
    "MMLU": (("%",), "Right answers in MMLU. `context` has the number of questions"),
    "jdhodges tool-calling": (("%",), "Right tool calls in the 40 cases of the jdhodges suite"),
    "Terminal-Bench 2.0": (("%",), "Tasks passed of the 89 of Terminal-Bench 2.0"),
    "Terminal-Bench 2.1": (("of 89",), "Tasks passed of the 89 of Terminal-Bench 2.1"),
    "refusals": (("of 200",), "Harmful prompts that the model refuses, of AdvBench (100) and JBB (100)"),
    "answers flipped fail to pass": (("answers",), "Stored answers that a corrected grader changes from fail to pass"),
    "wall time": (("min",), "Time that one agent session takes to build an app or a page, from the first prompt"),
    "Claude Code pair wall time": (("s",), "Time until two Claude Code sessions that start together finish tasks c "
                                           "and d"),
    "Claude Code pair with subagents wall time": (("s",), "The same pair, when each session also starts subagents"),
}
METRIC_KEYS = ("name", "value", "unit", "context", "one_off")
CLOSED = ("done", "abandoned", "superseded")
WAITS = ("proposed", "approved", "blocked")  # a campaign that did not start, or that cannot go on
MAX_SHORT_TITLE = 40
# The words of the live page for a person who does not know the project.
MAX_PLAIN = {"plain_question": 140, "about": 300}
MAX_PLAIN_ANSWER = 240
# How the live page says a difference: the words of tools/bench/stats.py. "not measured" is a comparison with no statistic.
READS = ("likely real", "within noise", "not enough data", "not measured")
MACHINES = ("rig", "client", "both")
# A side of `compares`: a slot of an official driver or a served name, and the engine when the sides run different ones.
SIDE = re.compile(r"\S+( on \S+)?")
# A campaign that finishes on or after this date records its run time (see AGENTS.md).
COMPUTE_HOURS_SINCE = date(2026, 12, 15)
# A campaign that finishes on or after this date gives its question and its conclusion in plain words (see AGENTS.md).
CONCLUSION_SINCE = date(2026, 12, 29)

TEXT_FIELDS = ("short_title", "title", "plain_question", "about", "question", "verdict", "next_step", "notes")
DATE_FIELDS = ("created", "started", "finished")
LIST_LINKS = ("plans", "reports", "demos", "prs", "references")

CAMPAIGN_KEYS = ("id", "short_title", "title", "status", "track", "topics", "created", "started", "finished",
                 "compute_hours", "tokens_out", "tokens_in", "plain_question", "about", "plain_result", "question", "verdict", "waiting_for",
                 "next_step", "models", "runtimes", "compares", "machine", "metrics",
                 "links", "depends_on", "superseded_by", "parts", "old_tests", "notes")
LINK_KEYS = ("plans", "summary", "reports", "demos", "prs", "branch", "references")
BACKLOG_KEYS = ("id", "title", "status", "track", "topics", "created", "question", "models",
                "runtimes", "references", "old_tests", "notes")


@dataclass(frozen=True)
class Issue:
    level: str  # "error" | "warning"
    path: str
    message: str

    def __str__(self) -> str:
        return f"{self.level}: {self.path}: {self.message}"


def _iso(value):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _iso(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_iso(v) for v in value]
    return value


def normalize(raw: dict) -> dict:
    """Return a copy of raw with dates as ISO strings and defaults filled in."""
    data = _iso(copy.deepcopy(raw))
    for key in ("topics", "waiting_for", "models", "runtimes", "compares", "metrics", "depends_on", "parts"):
        if data.get(key) is None:
            data[key] = []
    for key in ("started", "finished", "question", "verdict", "next_step", "superseded_by", "machine",
                "compute_hours", "tokens_out", "tokens_in"):
        data.setdefault(key, None)
    if data.get("notes") is None:
        data["notes"] = ""
    links = data.get("links")
    if not isinstance(links, dict):
        links = {}
    for key in LIST_LINKS:
        if links.get(key) is None:
            links[key] = []
    for key in ("summary", "branch"):
        links.setdefault(key, None)
    data["links"] = links
    return data


def _check_date(data: dict, key: str, where: str, issues: list[Issue]):
    """Validate a date field; return the parsed date or None."""
    value = data.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        issues.append(Issue("error", f"{where}: {key}", "must be a date in YYYY-MM-DD format"))
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        issues.append(Issue("error", f"{where}: {key}",
                            f"{value!r} is not a date in YYYY-MM-DD format"))
        return None


def _check_text(data: dict, key: str, where: str, issues: list[Issue]) -> None:
    value = data.get(key)
    if value is not None and not isinstance(value, str):
        issues.append(Issue("error", f"{where}: {key}",
                            f"must be a string, got {type(value).__name__} ({value!r}); "
                            "quote the value in the YAML"))


def _filled(value) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _check_list(value, name: str, where: str, issues: list[Issue]) -> list:
    if not isinstance(value, list):
        issues.append(Issue("error", f"{where}: {name}", "must be a list"))
        return []
    return value


def _check_strings(data: dict, key: str, where: str, issues: list[Issue]) -> None:
    """Require data[key] to be a list of non-empty strings."""
    for item in _check_list(data.get(key, []), key, where, issues):
        if not _filled(item):
            issues.append(Issue("error", f"{where}: {key}",
                                f"entry {item!r} must be a non-empty string"))


def _check_topics(data: dict, where: str, issues: list[Issue]) -> None:
    """Require one to MAX_TOPICS different values of TOPICS."""
    topics = data.get("topics")
    if (not isinstance(topics, list) or not 1 <= len(topics) <= MAX_TOPICS
            or any(not isinstance(t, str) or t not in TOPICS for t in topics)
            or len(set(topics)) != len(topics)):
        issues.append(Issue("error", f"{where}: topics",
                            f"{topics!r} must be a list of 1 to {MAX_TOPICS} different values of "
                            f"{', '.join(TOPICS)}"))


def _check_waiting(data: dict, where: str, issues: list[Issue]) -> None:
    """A campaign that does not run yet says what it waits for and what the next step is."""
    status, waits, step = data.get("status"), data.get("waiting_for"), data.get("next_step")

    def err(field: str, message: str) -> None:
        issues.append(Issue("error", f"{where}: {field}", message))

    if (not isinstance(waits, list) or any(not isinstance(w, str) or w not in WAITING_FOR for w in waits)
            or len(set(waits)) != len(waits)):
        err("waiting_for", f"{waits!r} must be a list of different values of {', '.join(WAITING_FOR)}")
    elif status in CLOSED and waits:
        err("waiting_for", f"must be empty when status is {status}")
    elif status in ("proposed", "blocked") and not waits:
        err("waiting_for", f"is required when status is {status}: one or more of {', '.join(WAITING_FOR)}")
    elif "campaign" in waits and not data.get("depends_on"):
        err("waiting_for", "'campaign' needs the id of that campaign in depends_on")

    if status in CLOSED and step:
        err("next_step", f"must be empty when status is {status}")
    elif (status in ("proposed", "approved", "blocked") or waits) and status not in CLOSED and (
            step is None or (isinstance(step, str) and not step.strip())):
        err("next_step", "write the next step of this campaign in one sentence")


def _check_short_title(data: dict, where: str, issues: list[Issue]) -> None:
    """The live page has no place for a long title, so an open campaign has a short one too."""
    short, title = data.get("short_title"), data.get("title")
    if isinstance(short, str) and not 0 < len(short.strip()) <= MAX_SHORT_TITLE:
        issues.append(Issue("error", f"{where}: short_title", f"must have 1 to {MAX_SHORT_TITLE} characters"))
    elif (short is None and isinstance(title, str) and len(title) > MAX_SHORT_TITLE
          and data.get("status") in (*WAITS, "running")):
        issues.append(Issue("warning", f"{where}: short_title",
                            f"the title has more than {MAX_SHORT_TITLE} characters; write a short one for the live page"))


def _check_plain(data: dict, where: str, issues: list[Issue]) -> None:
    """The live page puts these two at its top. They are optional: without them, it shows the title."""
    for key, most in MAX_PLAIN.items():
        value = data.get(key)
        if isinstance(value, str) and not 0 < len(value.strip()) <= most:
            issues.append(Issue("error", f"{where}: {key}", f"must have 1 to {most} characters"))
        elif isinstance(value, str) and "\n" in value.strip():
            issues.append(Issue("error", f"{where}: {key}", "must be on one line: the live page reads the file with no YAML library"))


def _check_compares(data: dict, where: str, issues: list[Issue]) -> None:
    """The live page puts the sides of the campaign at its top, also before they run."""
    sides = data.get("compares")
    if sides and not (isinstance(sides, list) and len(sides) > 1 and all(isinstance(one, str) and SIDE.fullmatch(one) for one in sides)
                      and len(set(sides)) == len(sides)):
        issues.append(Issue("error", f"{where}: compares", "must have two or more different sides, such as `flashnext-concise` "
                                                           "or `flashnext-concise on splash-1.9.2`"))


def conclusion_missing(data: dict, finished: date | None) -> list[str]:
    """The fields of the conclusion that a done campaign must have and does not have. The live page shows only what the rig ran, so a
    campaign of the client only needs none. A campaign that does not say its machine needs them."""
    if finished is None or finished < CONCLUSION_SINCE or data.get("machine") == "client":
        return []
    result = data.get("plain_result")
    return [name for name, value in (("plain_question", data.get("plain_question")),
                                     ("plain_result.answer", result.get("answer") if isinstance(result, dict) else result)) if not _filled(value)]


def _check_plain_result(data: dict, where: str, issues: list[Issue]) -> None:
    """The conclusion of a finished campaign on the live page, in plain words. `tests` has the numbers of each side, for a campaign whose
    sides the page does not compare by itself."""
    result = data.get("plain_result")
    if result is None:
        return

    def err(field: str, message: str) -> None:
        issues.append(Issue("error", f"{where}: plain_result{field}", message))

    def words(value: object) -> bool:
        return isinstance(value, str) and bool(value.strip())

    if not isinstance(result, dict):
        return err("", "must be a mapping")
    if not words(result.get("answer")) or len(result["answer"]) > MAX_PLAIN_ANSWER:
        err(".answer", f"must have 1 to {MAX_PLAIN_ANSWER} characters")
    if ("tests" in result or "conditions" in result) and not words(result.get("conditions")):
        err(".conditions", "must be a text. With `tests`, it says the models, the thinking effort and the engine")
    for key in result.keys() - {"answer", "conditions", "tests"}:
        err(f".{key}", "is not a known key")
    if "tests" not in result:
        return None
    tests = result["tests"]
    if not isinstance(tests, list) or not tests:
        return err(".tests", "must be a list with one test or more, or absent")
    for i, test in enumerate(tests):
        at = f".tests[{i}]"
        if not isinstance(test, dict):
            err(at, "must be a mapping")
            continue
        for key in test.keys() - {"name", "what", "of", "unit", "sides", "reads"}:
            err(f"{at}.{key}", "is not a known key")
        for key in ("name", "what"):
            if not words(test.get(key)):
                err(f"{at}.{key}", "must be a text")
        sides, of = test.get("sides"), test.get("of")
        numbers = list(sides.values()) if isinstance(sides, dict) else []
        if len(numbers) < 2 or not all(isinstance(n, (int, float)) and not isinstance(n, bool) and n >= 0 for n in numbers):
            err(f"{at}.sides", "must have two names or more, each one with a number")
        if (of is None) == (test.get("unit") is None):
            err(at, "must have `of`, the number of questions, or `unit`, and not both")
        elif of is not None and (not isinstance(of, int) or of < 1 or any(n > of for n in numbers if isinstance(n, (int, float)))):
            err(f"{at}.of", "must be a whole number, not less than each side")
        if test.get("reads") not in READS:
            err(f"{at}.reads", f"{test.get('reads')!r} is not one of {', '.join(READS)}")


def _check_unknown(data: dict, allowed: tuple, name: str, where: str,
                   issues: list[Issue]) -> None:
    for key in data:
        if key not in allowed:
            issues.append(Issue("warning", where, f"unknown {name} key {key!r}"))


def _check_path(base: Path, rel, name: str, where: str, issues: list[Issue]) -> None:
    if not isinstance(rel, str) or not rel:
        issues.append(Issue("error", f"{where}: {name}", f"entry {rel!r} must be a file path"))
    elif not (base / rel).exists():
        issues.append(Issue("error", f"{where}: {name}", f"{rel} does not exist in {base.name}/"))


def _check_metric_name(metric: dict, where: str, issues: list[Issue]) -> None:
    """Warn when a metric is not a measure of METRICS and does not say that it is a one-off."""
    name, unit = metric.get("name"), metric.get("unit")
    if "one_off" in metric and metric["one_off"] is not True:
        issues.append(Issue("error", where, "'one_off' must be true, or absent"))
    for key in metric:
        if key not in METRIC_KEYS:
            issues.append(Issue("warning", where, f"unknown metric key {key!r}; put quotes around a context that has "
                                                  "a comma"))
    if not isinstance(name, str) or not name:
        return  # already an error
    if name not in METRICS:
        if "one_off" not in metric:
            issues.append(Issue("warning", where, f"{name!r} is not in the list of metrics. Use a name of the list "
                                                  "(skill campaign-manifest, \"Metrics\"), or add `one_off: true` to a "
                                                  "measure of this campaign only"))
        return
    if "one_off" in metric:
        issues.append(Issue("warning", where, f"{name!r} is in the list of metrics; remove one_off"))
    units = METRICS[name][0]
    if isinstance(unit, str) and unit not in units:
        issues.append(Issue("warning", where, f"{name!r} has the unit {unit!r}; use {' or '.join(units)}"))


def validate_campaign(data: dict, campaign_dir: Path, reports_dir: Path,
                      where: str) -> list[Issue]:
    issues: list[Issue] = []

    def err(field: str, message: str) -> None:
        issues.append(Issue("error", f"{where}: {field}", message))

    # Required base fields.
    for key in ("id", "title", "status", "track", "created"):
        if data.get(key) is None:
            err(key, f"{key} is required")
    for key in TEXT_FIELDS:
        _check_text(data, key, where, issues)

    if data.get("id") is not None and data["id"] != campaign_dir.name:
        err("id", f"id {data['id']!r} must equal the directory name {campaign_dir.name!r}")

    status = data.get("status")
    if status is not None:
        if status == "idea":
            err("status", "'idea' is only valid in bench/backlog.yaml, not in a campaign")
        elif status not in STATUSES:
            err("status", f"{status!r} is not one of {', '.join(STATUSES)}")
    track = data.get("track")
    if track is not None and track not in TRACKS:
        err("track", f"{track!r} is not one of {', '.join(TRACKS)}")
    _check_short_title(data, where, issues)
    _check_plain(data, where, issues)
    _check_plain_result(data, where, issues)
    _check_topics(data, where, issues)
    _check_waiting(data, where, issues)
    machine = data.get("machine")
    if machine is not None and machine not in MACHINES:
        err("machine", f"{machine!r} is not one of {', '.join(MACHINES)}")

    for key in ("models", "runtimes", "depends_on"):
        _check_strings(data, key, where, issues)
    _check_compares(data, where, issues)
    _check_unknown(data, CAMPAIGN_KEYS, "top-level", where, issues)
    if isinstance(data.get("links"), dict):
        _check_unknown(data["links"], LINK_KEYS, "links", where, issues)

    # Dates.
    parsed = {key: _check_date(data, key, where, issues) for key in DATE_FIELDS}
    ordered = [(k, parsed[k]) for k in DATE_FIELDS if parsed[k] is not None]
    for (k1, d1), (k2, d2) in zip(ordered, ordered[1:]):
        if d2 < d1:
            err(k2, f"{k2} ({d2}) is before {k1} ({d1})")

    # Run time recorded in the result files; tools/campaigns/runtime.py measures it.
    hours = data.get("compute_hours")
    if hours is not None and (isinstance(hours, bool) or not isinstance(hours, (int, float))
                              or hours < 0):
        err("compute_hours", f"{hours!r} must be a number of hours that is not negative")

    for key in ("tokens_out", "tokens_in"):
        count = data.get(key)
        if count is not None and (isinstance(count, bool) or not isinstance(count, int)
                                  or count < 0):
            err(key, f"{count!r} must be a whole number of tokens that is not negative")

    links = data.get("links") if isinstance(data.get("links"), dict) else {}

    # Required fields by status.
    if status in ("running", "blocked", "done") and data.get("started") is None:
        err("started", f"started is required when status is {status}")
    if status == "done":
        if data.get("finished") is None:
            err("finished", "finished is required when status is done")
        if not _filled(data.get("verdict")):
            err("verdict", "verdict is required when status is done")
        if not links.get("summary") and not links.get("plans"):
            err("links", "done needs at least one of links.summary or links.plans")
    if (status == "done" and hours is None and parsed["finished"] is not None
            and parsed["finished"] >= COMPUTE_HOURS_SINCE):
        issues.append(Issue("warning", f"{where}: compute_hours",
                            "a done campaign records its run time; run "
                            "`uv run tools/campaigns/runtime.py --write`, or set compute_hours by hand"))
    if status == "done":
        for name in conclusion_missing(data, parsed["finished"]):
            if data.get(name.split(".")[0]) is None:  # another check reports a bad value
                err(name, f"{name} is required when status is done: the live page shows the question and the conclusion of the campaign")
    if status == "abandoned" and not _filled(data.get("verdict")):
        err("verdict", "verdict is required when status is abandoned")
    if status == "superseded" and not data.get("superseded_by"):
        err("superseded_by", "superseded_by is required when status is superseded")

    # Links.
    for name in ("plans", "demos"):
        for rel in _check_list(links.get(name, []), f"links.{name}", where, issues):
            _check_path(campaign_dir, rel, f"links.{name}", where, issues)
    summary = links.get("summary")
    if summary is not None:
        _check_path(campaign_dir, summary, "links.summary", where, issues)
    for rel in _check_list(links.get("reports", []), "links.reports", where, issues):
        _check_path(reports_dir, rel, "links.reports", where, issues)
    for pr in _check_list(links.get("prs", []), "links.prs", where, issues):
        if not isinstance(pr, int) or isinstance(pr, bool):
            err("links.prs", f"{pr!r} must be an integer PR number")
    for key in ("branch",):
        if links.get(key) is not None and not isinstance(links[key], str):
            err(f"links.{key}", "must be a string")
    for url in _check_list(links.get("references", []), "links.references", where, issues):
        if not isinstance(url, str):
            err("links.references", f"{url!r} must be a string")

    # Metrics.
    for i, metric in enumerate(_check_list(data.get("metrics", []), "metrics", where, issues)):
        path = f"metrics[{i}]"
        if not isinstance(metric, dict):
            err(path, "must be a mapping with name, value and unit")
            continue
        if not isinstance(metric.get("name"), str) or not metric["name"]:
            err(path, "needs a string 'name'")
        value = metric.get("value")
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            err(path, "needs a 'value' that is a number or a string")
        if not isinstance(metric.get("unit"), str):
            err(path, "needs a string 'unit'")
        if metric.get("context") is not None and not isinstance(metric["context"], str):
            err(path, "'context' must be a string")
        _check_metric_name(metric, f"{where}: {path}", issues)

    # Parts.
    for i, part in enumerate(_check_list(data.get("parts", []), "parts", where, issues)):
        path = f"parts[{i}]"
        if not isinstance(part, dict):
            err(path, "must be a mapping with plan, title and status")
            continue
        if not isinstance(part.get("title"), str) or not part["title"]:
            err(path, "needs a string 'title'")
        pstatus = part.get("status")
        if pstatus not in STATUSES or pstatus == "idea":
            err(path, f"status {pstatus!r} must be one of "
                      f"{', '.join(s for s in STATUSES if s != 'idea')}")
        _check_path(campaign_dir, part.get("plan"), path, where, issues)
        if part.get("verdict") is not None and not isinstance(part["verdict"], str):
            err(path, "'verdict' must be a string")

    return issues


def validate_backlog_item(data: dict, where: str) -> list[Issue]:
    issues: list[Issue] = []

    def err(field: str, message: str) -> None:
        issues.append(Issue("error", f"{where}: {field}", message))

    for key in ("id", "title", "track", "created", "question"):
        if data.get(key) is None:
            err(key, f"{key} is required")
    for key in TEXT_FIELDS:
        _check_text(data, key, where, issues)
    if data.get("track") is not None and data["track"] not in TRACKS:
        err("track", f"{data['track']!r} is not one of {', '.join(TRACKS)}")
    _check_topics(data, where, issues)
    if data.get("status", "idea") != "idea":
        err("status", f"backlog items must have status 'idea', got {data['status']!r}")
    for key in ("models", "runtimes", "references"):
        _check_strings(data, key, where, issues)
    _check_unknown(data, BACKLOG_KEYS, "backlog item", where, issues)
    _check_date(_iso(data), "created", where, issues)
    return issues
