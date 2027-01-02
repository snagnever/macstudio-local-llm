#!/usr/bin/env python3
"""Turn the files of a campaign into the data of the live page. Python 3.9 (the rig's) and no dependency.

It sends no request to the engine, and writes only what it read from the recordings (kept()). The run index (tools/bench/state.py) says which files. A result has no
command, no log line and no absolute path. It has the text of a prompt or an answer only for a quality test: question(), Talk
and check_of(). The input, the expected output and the output of the program in a check are cut, but a path in them stays: it is data of the question.
server.py hides the keys in all that it sends (tools/bench/secret_filter.py). A text that comes in parts, or that is cut, is checked here: a part of a
key has not its form.

Every time is in epoch seconds. README.md has the format of the data.
"""
from __future__ import annotations

import bisect
import gzip
import hashlib
import json
import math
import os
import re
import sys
import threading
import time
import zlib
from contextlib import nullcontext
from pathlib import Path
from functools import lru_cache
from statistics import fmean, median
from typing import Callable, ContextManager, Iterator, Optional

import scenarios
from catalog import CLOSED, WAITS, Catalog, result_of
from note_targets import ELEMENTS

try:
    import state  # install.sh puts it, energy.py, queue_file.py, secret_filter.py and stats.py beside this file
except ImportError:
    sys.path.append(str(Path(__file__).resolve().parents[2] / "bench"))
    import state
import energy  # noqa: E402
import secret_filter  # noqa: E402
from queue_file import BadQueue, Queue, read_queue  # noqa: E402
from stats import difference_paired, mcnemar, ratio_runs, ratios_paired, served, turn, word  # noqa: E402

LANES = 4
LANE_MIN, LANE_ANSWER = 2000, 200  # tokens of the prompt, or of the answer. A smaller request is only counted
NO_DATA_S = 15
JUST_S = 180  # a step that ended this long before a pause is the one before it. The cooldown of older tools starts after the gap
TEXTS_KEEP = 200000  # characters in one part of the text of a recording. The last answer of a part can go over it
TEXT_KEEP = 20000  # characters of the live text that a browser gets when it comes late
MAC_KEEP_S, MAC_READ = 900, 96_000  # the page draws ten minutes of the sensors, and a whole pause of 12. The first look reads this many bytes, not a file of days
USED_ROWS, USED_AGAIN_S = 120, 30  # the chart of the test before a pause has at most these points. With no sensors yet, look again after this time
STEPS_MAX = 512  # the page draws each writing step of a run of decode-profile
SIDE = r"\w[\w .,:()+-]{0,79}"  # the name of a side, or of a group of them, that a campaign writes for the reader
NAMES_MAX = 24  # the runs of a step that compares predictions: the page has a row for each one
PLAN_MAX = 6  # the page draws each part of a step, so a longer plan is only counted
MIN_TOKENS = 32  # fewer tokens in an interval give no speed
NOTE_MAX, NOTES_KEEP = 280, 200  # characters of a note of the agent (rig note refuses a longer one), and the notes that the page gets
NOTE_CHARTS = ("reading", "writing", "memory")  # rig.py has the same names
REASON_MAX = 300  # characters of each text in the reason of a wrong answer
WRONG = {"output": ("test", "input", "expected", "got", "many"), "error": ("test", "input", "expected", "error"), "timeout": ("test", "input", "expected"),
         "choice": ("expected", "got"), "value": ("expected", "got"), "missing": ("what",), "cut": ()}  # the fields of each kind
PHASES = {"queued": "wait", "prefill": "read", "decode": "write"}


def number(value: object) -> Optional[float]:
    """A finite number, or None: JSON for a browser has no NaN."""
    try:
        return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None
    except OverflowError:  # a whole number that no float can hold
        return None


def count(value: object) -> Optional[int]:
    """A whole number from 0, or None."""
    return value if isinstance(value, int) and number(value) is not None and value >= 0 else None


def field(data: object, *path: str) -> object:
    for key in path:
        data = data.get(key) if isinstance(data, dict) else None
    return data


def inside(campaign: Path, relative: object) -> Optional[Path]:
    """The file of the campaign, or None when the path leaves the campaign, also through a link."""
    if not relative or not isinstance(relative, str):
        return None
    try:
        path = (campaign / relative).resolve()
        path.relative_to(campaign.resolve())
        return path
    except (OSError, ValueError, RuntimeError):
        return None


class Left(Exception):
    """Nobody waits for the data any more. It is no OSError: Tail reads on after one."""


class Tail:
    """The new lines of a JSONL file. `keep` makes each row small before the next one is read: a status page has 20 KB."""

    def __init__(self, path: Path, keep: Callable[[dict], object] = lambda row: row):
        self.path, self.keep, self.inode, self.offset, self.first, self.failed = path, keep, None, 0, b"", False

    def read(self) -> tuple[bool, list]:
        """(the file started again, the new rows). A line with no end waits for the next call."""
        rows: list = []
        try:
            with self.path.open("rb") as f:
                info = os.fstat(f.fileno())
                # The first bytes find a file that was emptied and then grew to its old size before this look.
                again = self.inode is not None and (info.st_ino != self.inode or info.st_size < self.offset
                                                    or f.read(len(self.first)) != self.first)
                if again:
                    self.offset, self.first = 0, b""
                self.inode = info.st_ino
                f.seek(self.offset)
                for line in f:
                    if not line.endswith(b"\n"):
                        break
                    self.offset += len(line)
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(row, dict):
                        rows.append(self.keep(row))
                if len(self.first) < 256:
                    f.seek(0)
                    self.first = f.read(min(self.offset, 256))
        except OSError as error:
            self.failed = not isinstance(error, FileNotFoundError)
            return False, []
        return again, rows


def sample_of(row: dict) -> dict:
    """A status page of Splash (schemas 8 and 9) or of Sushi without the names of the engine. A field that is absent is None."""
    page, requests = row.get("status"), None
    if isinstance(field(page, "counters"), dict):
        return sushi_of(row)
    if isinstance(field(page, "active_requests"), list):
        requests = []
        for r in page["active_requests"]:
            if not isinstance(r, dict) or not isinstance(r.get("id"), (int, str)) or number(r.get("prompt_tokens")) is None:
                continue
            done, generated = number(r.get("prompt_processed")) or 0, number(r.get("generated_tokens")) or 0
            phase = PHASES.get(str(r.get("phase"))) or ("write" if generated else "read" if done else "wait")
            requests.append({"id": r["id"], "phase": phase, "prompt": r["prompt_tokens"], "done": done, "generated": generated,
                             "age": number(r.get("age_ms"))})
    return {"t": number(row.get("t")), "requests": requests,
            "read_tokens": number(field(page, "metrics", "prefill_input_tokens")),
            "read_ms": number(field(page, "metrics", "prefill_wall_ms")),
            "write_tokens": number(field(page, "metrics", "decode_output_tokens")),
            "write_ms": number(field(page, "metrics", "decode_wall_ms")),
            "reused": number(field(page, "cache", "reused_tokens")), "completed": number(field(page, "requests", "completed")),
            "bytes": number(field(page, "memory_actual", "current_bytes"))}


def sushi_of(row: dict) -> dict:
    """The same for /metrics.json of Sushi 2.0.0. Its counters get a prompt only when the request ends: until then, `part` has the tokens and the
    ms of the blocks that the request read. Sushi has no total for the cache, because each request tells its own."""
    page, requests = row.get("status"), None
    if isinstance(page.get("sessions"), list):
        requests = []
        for r in page["sessions"]:
            if not isinstance(r, dict) or not isinstance(r.get("request_id"), (int, str)) or number(r.get("context_tokens")) is None:
                continue
            generated, cached, age = number(r.get("generated_tokens")) or 0, number(r.get("cached_tokens")), number(r.get("elapsed_seconds"))
            phase = PHASES.get(str(r.get("phase"))) or ("write" if generated else "read")
            prompt = r["context_tokens"] - generated
            done, ms = (number(field(r, "prefill", key)) for key in ("processed", "time_ms"))
            requests.append({"id": r["request_id"], "phase": phase, "prompt": prompt, "done": prompt if phase == "write" else done or 0,
                             "generated": generated, "cached": cached,
                             "age": None if age is None or phase != "write" else age * 1000,  # while it reads, it is the age at the end of a block
                             "part": None if None in (done, ms, cached) else [done - cached, ms]})
    read_s, write_ns = number(field(page, "histograms", "prefill_time_seconds", "sum")), number(field(page, "counters", "decode_step_ns_total"))
    return {"t": number(row.get("t")), "requests": requests,
            "read_tokens": number(field(page, "counters", "prefill_tokens_total")), "read_ms": None if read_s is None else read_s * 1000,
            "write_tokens": number(field(page, "gauges", "generation_tokens_live")), "write_ms": None if write_ns is None else write_ns / 1e6,
            "reused": None, "completed": number(field(page, "counters", "requests_success_total")), "bytes": None, "blocks": True}


def sensors_of(row: dict) -> Optional[list]:
    """[t, chip in C, GPU use in %, CPU use in %, wired GB, GPU power in W, power of the whole Mac in W, SSD read in MB/s, SSD write in MB/s] of a
    row of the queue (Sensors in bench/with_server.py). The power of the Mac is None when the sensor gives only the chip, and the SSD is None in
    the rows of older tools."""
    def at(key: str, factor: float = 1, digits: Optional[int] = None) -> Optional[float]:
        value = number(row.get(key))
        return None if value is None else round(value * factor, digits)

    t = number(row.get("t"))
    whole = None if t is None else energy.row_of(row)[1]
    return None if t is None else [t, at("chip_temp_c", 1, 1), at("gpu_use", 100), at("cpu_use", 100), at("wired_gb", 1, 1),
                                   at("gpu_power_w", 1, 1), None if whole is None else round(whole, 1),
                                   at("ssd_read_mb_s", 1, 1), at("ssd_write_mb_s", 1, 1)]


def sensors_in(folder: Path, step: dict) -> Optional[list]:
    """The sensors during a step, for its recording: the rows that bench/recordings.py kept, or the file of the queue. An older campaign has
    none, and with older tools a new queue deleted the rows of the one before it."""
    start, end = number(step.get("started")), number(step.get("ended")) or time.time()
    if start is None:
        return None
    for path in (state.sensors_path(state.recordings() / folder.name, step["id"]), folder / state.SENSORS):
        rows = [row for row in Tail(path, sensors_of).read()[1] if row and start <= row[0] <= end] if path else []
        if rows:
            return rows
    return None


def sensors(campaign: Optional[str], step_id: Optional[str]) -> Optional[list]:
    """The sensors of a step from its start, also while it runs. The page has the last minutes, and asks for the others when a person points at them."""
    for folder, document in Registry().load():
        step = next((s for s in document["steps"] if s["id"] == step_id), None)
        if document.get("campaign") == campaign and step is not None:
            return sensors_in(folder, step)
    return None


def what_used(folder: Path, step: dict) -> Optional[dict]:
    """What a step that ended used, for the pause after it: its energy, its mean power, and its sensors as [t, chip in C, whole Mac in W]. Each
    row is the mean of a part of the step. None with no sensors. The energy is None when they do not cover the step."""
    rows, start, end = sensors_in(folder, step), number(step.get("started")), number(step.get("ended"))
    if not rows or start is None or end is None or end <= start:
        return None
    wh, size = energy.energy([[row[0], row[6]] for row in rows], start, end), max(1e-9, (end - start) / USED_ROWS)
    parts: dict[int, list] = {}
    for row in rows:
        parts.setdefault(min(USED_ROWS - 1, int((row[0] - start) / size)), []).append(row)

    def mean(part: list, at: int) -> Optional[float]:
        known = [row[at] for row in part if row[at] is not None]
        return round(sum(known) / len(known), 1) if known else None
    return {"wh": None if wh is None else round(wh, 2), "watts": None if wh is None else round(wh * 3600 / (end - start), 1),
            "rows": [[mean(part, 0), mean(part, 1), mean(part, 6)] for _, part in sorted(parts.items())]}


class Mac:
    """The last minutes of the sensors that the queue writes, also between two steps."""

    def __init__(self, path: Path):
        self.rows: list[list] = []
        self.tail = Tail(path, sensors_of)
        try:
            self.tail.offset = max(0, path.stat().st_size - MAC_READ)  # the first line can be a part of one: Tail leaves it out
        except OSError:
            pass
        self.read()

    def read(self) -> tuple[bool, list]:
        """(the file started again, the new rows)"""
        again, rows = self.tail.read()
        first = time.time() - MAC_KEEP_S
        rows = [row for row in rows if row and row[0] > first]
        self.rows = [row for row in ([] if again else self.rows) if row[0] > first] + rows
        return again, rows

    def chip(self) -> Optional[float]:
        return self.rows[-1][1] if self.rows and time.time() - self.rows[-1][0] < NO_DATA_S else None


def name_of(value: object, pattern: str = r"[\w .:/+-]{1,80}") -> Optional[str]:
    """A short name. The name of a tool comes from the model, so another text is not shown."""
    if value is None:
        return None
    return str(value) if re.fullmatch(pattern, str(value)) else "other"


def thinking_of(row: dict) -> Optional[float]:
    """The tokens of the thinking in one answer of a quality test, or None when the record does not tell them."""
    thinking, output = number(row.get("reasoning_tokens")), number(row.get("completion_tokens"))
    if thinking is None or output is None or not 0 <= thinking <= output:
        return None
    # bench2.py also writes 0 when the engine does not tell the tokens, so only a count of no characters makes a 0 sure
    return thinking if thinking or number(row.get("reasoning_chars")) == 0 else None


def empty(row: dict) -> bool:
    """The model reached the token limit before the first text of its answer."""
    return row.get("finish_reason") == "length" and row.get("correct") is not True and not str(row.get("raw_response", "?") or "").strip()


def steps_of(values: object) -> Optional[list[float]]:
    """The time of each writing step of one run of decode-profile, in ms, in their order. None when the record does not have them all."""
    if not isinstance(values, list) or not 0 < len(values) <= STEPS_MAX or any((number(v) or 0) <= 0 for v in values):
        return None
    return [round(v, 2) for v in values]


def record_of(row: dict) -> Optional[dict]:
    """The numbers of one record, or None when the page does not know its kind."""
    common = {"t": number(row.get("wall_end")), "session": name_of(row.get("session_id")), "prompt": number(row.get("prompt_tokens")),
              "cached": number(row.get("cached_tokens")), "output": number(row.get("completion_tokens")),
              "failed": bool(row.get("error"))}
    if row.get("scenario"):
        ttft = number(row.get("client_ttft_ms"))
        return {"kind": "probe", "scenario": name_of(row["scenario"]), **common,
                "ttft_ms": number(row.get("ttft_ms")) if ttft is None else ttft, "write_tps": number(row.get("decode_tps"))}
    if row.get("record_type") in ("cold", "decode"):  # decode_probe.py: a new prompt, then answers with a type of text each
        ttft = number(row.get("ttft_s"))
        return {"kind": "text", "task": "cold" if row["record_type"] == "cold" else name_of(row.get("task")), "context": number(row.get("context")),
                **common, "ttft_ms": None if ttft is None else round(ttft * 1000), "write_tps": number(row.get("decode_tps"))}
    if row.get("record_type") in ("profile", "predictions"):  # a program of Splash with no server
        side = name_of(row.get("name"), SIDE) or " ".join(filter(None, map(name_of, (row.get("pack"), row.get("arm")))))
        common = {"side": side or None, "group": name_of(row.get("group"), SIDE), **common}
    if row.get("record_type") == "predictions":  # how far a change moves the probabilities of the next token
        return {"kind": "predictions", "noise": row.get("noise") is True, "limit": number(row.get("limit")), "kl": number(row.get("kl")),
                "same": number(row.get("same_first_choice")), "places": number(row.get("positions")), **common}
    if row.get("record_type") == "profile":  # decode-profile of Splash: the time of one writing step with a fixed number of rows
        return {"kind": "profile", "reference": row.get("reference") is True,
                "rows": number(row.get("rows")), "wall_ms": number(row.get("wall_ms")), "kept": number(row.get("tokens_per_cycle")),
                "context": number(row.get("context")), "steps": steps_of(row.get("steps_ms")), **common}
    if number(row.get("turn")) is not None:
        correct = row.get("correct")
        return {"kind": "tool", "turn": row["turn"], "tool": name_of(row.get("tool_name"), r"[\w.:-]{1,40}"),
                "correct": correct if isinstance(correct, bool) else None, **common}
    if number(row.get("question_num")) is not None:  # a quality test, without its texts
        correct = row.get("correct")
        return {"kind": "question", "test": name_of(row.get("benchmark"), r"[\w.-]{1,40}"), "question": row["question_num"],
                "of": number(row.get("question_of")), "time_s": number(row.get("elapsed_s")), "write_tps": number(row.get("tok_s")),
                "correct": correct if isinstance(correct, bool) else None, "cut": row.get("finish_reason") == "length",
                "empty": empty(row), "thinking": thinking_of(row), **common}
    if row.get("case_id") is not None:  # a scenario of tool-eval-bench, without its texts, or a task of another test
        correct = row.get("correct")
        at = scenarios.number_of(row["case_id"]) if row.get("benchmark") == "tool-eval-bench" else None
        more = {} if at is None else {"question": at, "name": cut(row.get("title") or scenarios.title_in(row.get("raw_response")), 120),
                                      "skill": scenarios.skill_of(row.get("category")), "calls": scenarios.calls_in(row.get("raw_response"))}
        return {"kind": "case", "test": name_of(row.get("benchmark"), r"[\w.-]{1,40}"), "case": name_of(row["case_id"], r"[\w.-]{1,40}"),
                "of": number(row.get("case_of")),
                "time_s": number(row.get("elapsed_s")), "turns": number(row.get("turns")),
                "correct": correct if isinstance(correct, bool) else None, "partial": row.get("status") == "partial", **more, **common}
    return None


def growth(before: dict, after: dict, key: str) -> Optional[float]:
    return None if before[key] is None or after[key] is None else after[key] - before[key]


class Engine:
    """What the engine did, from its samples in order: the requests in their lanes, the speeds and the memory."""

    def __init__(self) -> None:
        self.live = False  # the engine says which requests it has
        self.requests: list[dict] = []
        self.speed: list[list] = []
        self.memory: list[list] = []
        self.more_requests = 0
        self.changed: set[int] = set()  # positions in requests, for the next update
        self.last: Optional[dict] = None
        self.open: dict = {}  # id of the engine -> position in requests
        self.windows: dict[int, tuple[float, float]] = {}  # position -> the two samples around the end, until a record comes
        self.unmatched: list[dict] = []
        self.finished = self.drawn = 0
        self.gaps: list[float] = []

    @property
    def short_requests(self) -> int:
        return max(0, int(self.finished - self.drawn))

    @property
    def interval_s(self) -> Optional[float]:
        return round(median(self.gaps), 1) if self.gaps else None

    def add(self, now: dict) -> None:
        if now["t"] is None or (self.last and now["t"] <= self.last["t"]):
            return
        before = self.last
        if before and any((growth(before, now, key) or 0) < 0 for key in ("read_tokens", "write_tokens", "completed", "reused")):
            for key in list(self.open):  # another engine: its counters start at zero
                self.end(key, before["t"], before["t"], False)
            before = None
        if self.last:
            self.gaps = (self.gaps + [now["t"] - self.last["t"]])[-9:]
        self.live = now["requests"] is not None
        completed = growth(before, now, "completed") if before else now["completed"]
        self.finished += completed or 0
        if now.get("blocks"):
            self.parts(before, now, completed)
        read, write = self.rate(before, now, "read"), self.rate(before, now, "write")
        if read is not None or write is not None or not self.in_block(before, now):
            self.speed.append([now["t"], read, write])
        if now["bytes"] is not None:
            self.memory.append([now["t"], round(now["bytes"] / 1e9, 1)])
        self.follow(before, now, completed)
        self.last = now

    @staticmethod
    def rate(before: Optional[dict], now: dict, name: str) -> Optional[float]:
        """Tokens over busy time. The counters also have the requests that lived between two samples."""
        tokens, ms = (growth(before, now, f"{name}_{unit}") if before else None for unit in ("tokens", "ms"))
        if name == "read" and tokens is not None and ms is not None:  # what the open requests read, and the counters do not have yet
            tokens, ms = (total + sum(r["part"][i] for r in now["requests"] or [] if r.get("part"))
                          - sum(r["part"][i] for r in before["requests"] or [] if r.get("part")) for i, total in enumerate((tokens, ms)))
        return None if tokens is None or not ms or ms < 0 or tokens < MIN_TOKENS else round(tokens / (ms / 1000), 1)

    @staticmethod
    def parts(before: Optional[dict], now: dict, completed: Optional[float]) -> None:
        """A request of Sushi that writes does not tell what it read, so it keeps its last `part`. At its first sample, the whole prompt is read, and
        the time of the reading is its age without the time of the writing. That is known only when no other request wrote since the sample before."""
        if not before or before["requests"] is None or now["requests"] is None:
            return
        earlier = {r["id"]: r for r in before["requests"]}
        alone = len(now["requests"]) == 1 and completed == 0 and all(r["phase"] != "write" for r in before["requests"])
        wrote = growth(before, now, "write_ms")
        for r in now["requests"]:
            if r["part"]:
                continue
            r["part"] = earlier.get(r["id"], {}).get("part")
            if r["phase"] == "write" and alone and None not in (wrote, r["age"], r["cached"]):
                whole = [r["prompt"] - r["cached"], r["age"] - wrote]
                if all(a > b for a, b in zip(whole, r["part"] or [0, 0])):
                    r["part"] = whole

    @staticmethod
    def in_block(before: Optional[dict], now: dict) -> bool:
        """Sushi reads a block of the prompt after another one, and tells nothing until its end. The line of the chart goes from one to the next."""
        if not now.get("blocks") or not before:
            return False
        earlier = {r["id"]: r["part"] for r in before["requests"] or [] if r["phase"] == "read" and r["part"] and r["part"][1] > 0}
        return any(r["phase"] == "read" and r["id"] in earlier and r["part"] == earlier[r["id"]] for r in now["requests"] or [])

    def follow(self, before: Optional[dict], now: dict, completed: Optional[float]) -> None:
        requests = sorted(now["requests"] or [], key=lambda r: str(r["id"]).zfill(12))
        here = {r["id"] for r in requests}
        last = self.last_tokens(before, now, completed)
        for key in [k for k in self.open if k not in here]:
            self.end(key, before["t"] if before else now["t"], now["t"], completed is None or completed > 0, last)
        cached = {**self.share(before, now, requests), **{r["id"]: r["cached"] for r in requests if r.get("cached") is not None}}
        self.more_requests = 0
        for r in requests:
            if r["prompt"] < LANE_MIN and r["generated"] < LANE_ANSWER and r["id"] not in self.open:
                continue
            if r["id"] not in self.open and not self.begin(r, before, now["t"]):
                self.more_requests += 1
                continue
            at = self.open[r["id"]]
            request = self.requests[at]
            if r["id"] in cached:
                request["cached"] = cached[r["id"]]
            _, done, generated = request["points"][-1]
            request["points"].append([now["t"], max(done, min(r["done"], r["prompt"])), max(generated, r["generated"])])
            if not request["phases"] or request["phases"][-1][1] != r["phase"]:  # the change is after the sample before
                since = max(request["start"], before["t"]) if before else request["start"]
                request["phases"].append([since, r["phase"]])
            self.changed.add(at)

    @staticmethod
    def last_tokens(before: Optional[dict], now: dict, completed: Optional[float]) -> Optional[float]:
        """The tokens that a request wrote after its last sample: what the counter grew, without the tokens of the other requests. None when
        more than one request ended, because the counter does not tell the part of each one."""
        wrote = growth(before, now, "write_tokens") if before else None
        if wrote is None or completed != 1 or before["requests"] is None or now["requests"] is None:
            return None
        earlier, here = ({r["id"]: r["generated"] for r in sample["requests"]} for sample in (before, now))
        others = sum(generated - earlier.get(key, 0) for key, generated in here.items())
        return wrote - others if len(earlier.keys() - here.keys()) == 1 and wrote >= others else None

    def share(self, before: Optional[dict], now: dict, requests: list[dict]) -> dict:
        """An estimate, because the engine gives only the total: the reused tokens of this interval go to the requests that left
        the wait in it, by id."""
        waited = {r["id"]: r["phase"] == "wait" for r in (before["requests"] or [])} if before else {}
        left = [r for r in requests if r["phase"] != "wait" and waited.get(r["id"], True)]
        reused = growth(before, now, "reused") if before else now["reused"]
        if reused is None:
            return {r["id"]: None for r in left}
        cached = {}
        for r in left:
            cached[r["id"]] = min(reused, r["done"])
            reused -= cached[r["id"]]
        return cached

    def begin(self, r: dict, before: Optional[dict], t: float) -> bool:
        busy = {self.requests[at]["lane"] for at in self.open.values()}
        lane = next((i for i in range(LANES) if i not in busy), None)
        if lane is None:
            return False
        new = before and r["id"] not in {x["id"] for x in before["requests"] or []}  # a small prompt gets its lane later
        earliest = max([x["end"] for x in self.requests if x["lane"] == lane] + ([before["t"]] if new else []), default=0)
        start = t - r["age"] / 1000 if r["age"] is not None else (before["t"] + t) / 2 if before else t
        start = min(t, max(start, earliest))
        self.open[r["id"]] = len(self.requests)
        self.requests.append({"id": r["id"], "lane": lane, "prompt": r["prompt"], "cached": 0, "thinking": None, "at_least": False, "start": start, "end": None,
                              "points": [[start, 0, 0]], "phases": []})
        return True

    def end(self, key: object, after: float, until: float, complete: bool, last: Optional[float] = None) -> None:
        """last: the tokens after the last sample. None: nobody knows them, so the answer has at least the tokens of that sample."""
        at = self.open.pop(key)
        request = self.requests[at]
        end = (after + until) / 2
        _, done, generated = request["points"][-1]
        request["end"] = end
        request["points"].append([end, request["prompt"] if complete else done, generated + (last or 0)])
        request["at_least"] = last is None
        self.drawn += complete
        self.changed.add(at)
        if complete:
            self.windows[at] = (after, until)
            self.match()

    def record(self, record: dict) -> None:
        """A record has the exact end, the exact cache and the length of the answer."""
        if record["t"] is not None and record["prompt"] is not None:
            self.unmatched = (self.unmatched + [record])[-50:]
            self.match()

    def match(self) -> None:
        for record in list(self.unmatched):
            for at, (after, until) in list(self.windows.items()):
                request = self.requests[at]
                if request["prompt"] != record["prompt"] or not after - 1 <= record["t"] <= until + 1:
                    continue
                last = request["points"][-1]
                following = min((r["start"] for r in self.requests[at + 1:] if r["lane"] == request["lane"]), default=until)
                request["end"] = last[0] = max(request["points"][-2][0], after, min(until, following, record["t"]))
                if record["output"] is not None:
                    last[2], request["at_least"] = max(request["points"][-2][2], record["output"]), False
                if record["cached"] is not None:
                    request["cached"] = record["cached"]
                request["thinking"] = record.get("thinking")
                self.changed.add(at)
                self.unmatched.remove(record)
                del self.windows[at]
                break

    def finish(self, t: float) -> None:
        """The step ended, and no later sample says how the open requests ended."""
        if self.last:
            self.finished += len(self.open)  # no counter has them
            for key in list(self.open):
                self.end(key, self.last["t"], max(self.last["t"], t), True)


class Talk:
    """The text of the answer that the model writes now, from the rows of tools/bench/probe/live_text.py."""

    def __init__(self) -> None:
        self.live: Optional[dict] = None
        self.new: dict = {}  # for the next update: more text for thinking and answer, and a new value for the others
        self.fresh = False   # another question: the next update has all of it
        self.times: list[float] = []  # the time of each row with text, and the characters until it
        self.sizes: list[int] = []
        self.end = math.inf
        self.part, self.stream = "think", secret_filter.Stream()  # the text that comes now, and its end that can be a part of a key

    def add(self, row: dict) -> None:
        kind, value, t = row.get("kind"), row.get("value"), number(row.get("t"))
        if kind == "start" and number(row.get("question")) is not None:
            self.live = {"question": row["question"], "started": t, "read": None, "thinking": "", "answer": "", "chars": [0, 0],
                         "answer_at": None, "ended": None, "tokens": []}
            self.new, self.fresh = {}, True
            self.times, self.sizes, self.end = [], [], math.inf
            self.part, self.stream = "think", secret_filter.Stream()
        elif not self.live or row.get("question") != self.live["question"]:
            return
        elif kind in ("think", "answer") and isinstance(value, str) and value:
            if kind != self.part:
                self.put(self.stream.end(), t)
                self.part = kind
            self.put(self.stream.add(value), t)
        elif kind == "read" and isinstance(value, list) and len(value) == 3 and all(number(v) is not None for v in value):
            self.set("read", value)
        elif kind == "end":
            self.put(self.stream.end(), t)
            self.end = t
            self.set("ended", value is True)

    def put(self, text: str, t: Optional[float]) -> None:
        """Text with no key goes to the page."""
        if not text:
            return
        name, at = ("thinking", 0) if self.part == "think" else ("answer", 1)
        chars = list(self.live["chars"])
        chars[at] += len(text.encode("utf-16-le", "surrogatepass")) // 2  # as JavaScript counts them
        self.live[name] = (self.live[name] + text)[-TEXT_KEEP:]
        self.new[name] = self.new.get(name, "") + text
        self.set("chars", chars)
        self.times.append(t)
        self.sizes.append(sum(chars))
        if at and self.live["answer_at"] is None:
            self.set("answer_at", t)

    def sample(self, now: dict) -> None:
        """A sample of the engine tells how many tokens the text had at its time. The page counts its dots with this."""
        if not self.live or now["t"] is None or not self.live["started"] <= now["t"] <= self.end:
            return
        requests = [r for r in now["requests"] or []
                    if r["generated"] > 0 and (r["age"] is None or now["t"] - r["age"] / 1000 >= self.live["started"] - 1)]
        rows = bisect.bisect_right(self.times, now["t"])
        if len(requests) == 1 and rows:
            size, tokens = self.sizes[rows - 1], requests[0]["generated"]
            before = self.live["tokens"][-1] if self.live["tokens"] else [0, 0]
            if size > before[0] and tokens >= before[1]:
                self.set("tokens", [*self.live["tokens"], [size, tokens]])

    def record(self, records: list[dict]) -> None:
        """The record of the question has the exact tokens of all its text. It comes after the end of the text."""
        if not self.live or self.live["ended"] is None or not self.sizes:
            return
        for r in reversed(records):
            if r["t"] is None or r["t"] < self.live["started"]:
                return
            if r["kind"] == "question" and r["question"] == self.live["question"] and r["output"]:
                size = self.sizes[-1]
                tokens = [p for p in self.live["tokens"] if p[0] < size and p[1] <= r["output"]] + [[size, r["output"]]]
                if tokens != self.live["tokens"]:
                    self.set("tokens", tokens)
                return

    def set(self, name: str, value: object) -> None:
        self.live[name] = self.new[name] = value

    def sent(self) -> None:
        self.new, self.fresh = {}, False


# The check of an answer

def no_paths(text: str) -> str:
    """The text with the name of each file and not its folders. bench2.py has the same expression."""
    return re.sub(r"""(?<![\w./:])/(?:[^\s"':,/]+/)+([^\s"':,/]*)""", r"\1", text)


def cut(value: object, most: int = REASON_MAX) -> Optional[str]:
    """A short text with no key, or None when the value is not a text."""
    if not isinstance(value, str):
        return None
    value = secret_filter.hide(value)
    return value if len(value) <= most else value[:most - 1] + "…"


def clean(value: object) -> Optional[str]:
    """A short text with no folder of the computer."""
    return cut(no_paths(value) if isinstance(value, str) else None)


def reason_of(value: object) -> Optional[dict]:
    """Why an answer is wrong, with only the fields that its kind has. None when the page does not know the kind."""
    kind = field(value, "kind")
    if not isinstance(kind, str) or kind not in WRONG:
        return None
    known = {"test": lambda v: count(v) or None, "many": lambda v: v if isinstance(v, bool) else None,
             "what": lambda v: v if v in ("code", "result") else None, "error": clean}
    found = {name: known.get(name, cut)(value.get(name)) for name in WRONG[kind]}
    return {"kind": kind, **{name: v for name, v in found.items() if v is not None}}


def checked_as(question: float, correct: object, detail: object) -> dict:
    """The check of an answer that has its grade. `detail` is {done, of, reason}, from the grader."""
    of, done = count(field(detail, "of")), count(field(detail, "done"))
    return {"question": question, "of": of, "done": None if None not in (of, done) and done > of else done,
            "state": ("right" if correct else "wrong") if isinstance(correct, bool) else "open",
            "reason": reason_of(field(detail, "reason")) if correct is False else None, "code": None}


def check_of(row: dict) -> Optional[dict]:
    """The check in a record of bench2.py, or None when it is not of a question. An older record, and a test that has a fault, have only
    the code of the reason."""
    asked, detail = number(row.get("question_num")), row.get("grade_detail")
    if asked is None:
        return None
    if row.get("error") or empty(row):
        return {**checked_as(asked, None, None), "state": "failed" if row.get("error") else "none"}
    check = checked_as(asked, row.get("correct"), detail)
    return {**check, "code": clean(row.get("grade_reason"))} if check["state"] == "wrong" and not check["reason"] else check


class Grader:
    """The check of the answer of now, from the same rows as Talk. The last result stays until the check of the next answer."""

    def __init__(self) -> None:
        self.now: Optional[dict] = None
        self.since: Optional[float] = None  # the start of the question of `now`
        self.question: Optional[float] = None  # the newest question, and its start
        self.started: Optional[float] = None

    def add(self, row: dict) -> None:
        kind, value, asked = row.get("kind"), row.get("value"), number(row.get("question"))
        checking = self.now is not None and self.now["state"] == "checking"
        if asked is None:
            return
        if kind == "start":
            self.question, self.started = asked, number(row.get("t"))
            self.now = None if checking else self.now
        elif asked != self.question:
            return
        elif kind == "end" and value is True:
            self.since = self.started
            self.now = {"question": asked, "of": None, "done": None, "state": "checking", "reason": None, "code": None}
        elif not checking:
            return
        elif kind == "check" and (value is None or count(value) is not None):
            self.now = {**self.now, "of": value, "done": 0}
        elif kind == "test" and count(value) is not None and self.now["of"] is not None and value <= self.now["of"]:
            self.now = {**self.now, "done": value}
        elif kind == "verdict" and isinstance(value, dict) and (value.get("correct") is None or isinstance(value["correct"], bool)):
            self.now = checked_as(asked, value.get("correct"), value)


# The campaigns

class Registry:
    """The index of each campaign, read again only when its file changed."""

    def __init__(self) -> None:
        self.cache: dict[Path, tuple] = {}
        self.known: dict[tuple, tuple[float, bool]] = {}

    def load(self) -> list[tuple[Path, dict]]:
        """(folder of the campaign, index), the last written first. The folder is the copy of bench/recordings.py when the worktree is gone."""
        found, cache = [], {}
        names = {path.stem for path in state.registry().glob("*.json")} | {path.name for path in state.recordings().glob("[!.]*")}
        for name in sorted(names):
            one = self.worktree(name, cache) or self.index(state.recordings() / name / "logs/state.json", cache)
            if one:
                found.append(one)
        self.cache = cache
        return sorted(found, key=lambda one: -(one[1].get("updated") or 0))

    def worktree(self, name: str, cache: dict) -> Optional[tuple[Path, dict]]:
        """The campaign in the last worktree that ran it, or None when the worktree is gone."""
        try:
            return self.index(Path(self.read(state.registry() / f"{name}.json", cache)["state"]), cache)
        except (OSError, KeyError, TypeError):
            return None

    def index(self, path: Path, cache: dict) -> Optional[tuple[Path, dict]]:
        try:
            document = self.read(path, cache)
        except OSError:
            return None
        return (path.parent.parent, document) if state.valid(document) else None

    def read(self, path: Path, cache: dict) -> object:
        info = path.stat()
        mark, old = (info.st_ino, info.st_size, info.st_mtime_ns), self.cache.get(path)
        if not old or old[0] != mark:
            try:
                old = (mark, json.loads(path.read_text(encoding="utf-8")))
            except ValueError:  # the last good content stays while the file exists
                old = (mark, old[1] if old else None)
        cache[path] = old
        return old[1]

    def live(self, document: dict) -> bool:
        """state.alive() starts `ps`, so its answer holds for 5 s. A process that is gone does not come back."""
        runner, activity = document.get("runner") or {}, document.get("activity") or {}
        if runner.get("ended") or activity.get("kind") in state.FINISHED:
            return False
        key = (runner.get("pid"), runner.get("pid_started"))
        until, answer = self.known.get(key, (0.0, True))
        if answer and time.monotonic() >= until:
            answer = state.alive(document)
            self.known[key] = (time.monotonic() + 5, answer)
        return answer


REASONS = {
    "held": "Another campaign holds the rig. See which one with rig status, and start the queue again after its end.",
    "server_running": "Another model server is running. Unload it, then start the queue again.",
    "idle_timeout": "The rig did not become idle in time. See what uses the GPU, then start the queue again.",
    "disk": "The disk has too little free space. Free some space, then start the queue again.",
    "swap": "The rig uses too much swap. Close what holds the memory, then start the queue again.",
    "wired": "Something still holds the memory of a model. Unload it, then start the queue again.",
    "stop_file": "Somebody asked for the stop with a stop file. Remove the file and start the queue again to go on.",
    "signal": "Somebody ended the queue. Start it again to go on: the step that ran starts from its beginning.",
    "error": "The queue had an error. Read its output, then start it again.",
}
STAGES = {"wait_memory": ("wait_memory", "Waiting for free memory", "The step starts when the model fits."),
          "load": ("load", "Loading the model", ""), "ready_check": ("load", "Loading the model", "The server gets its first check."),
          "stop_server": ("stop_server", "Stopping the model", "The samples of this step ended."),
          "measure": ("measure", "Measuring", "")}


def situation(document: dict, live: bool, now: float, last_sample: Optional[float], engine: bool = True,
              last_answer: Optional[float] = None, chip: Optional[float] = None) -> dict:
    """What happens now, in words. The page itself says what the requests do, because it draws them some seconds later.
    `last_answer` is the last time that the engine told its requests: the memory samples go on without the engine.
    `chip` is the temperature of now."""
    activity = document.get("activity") or {}
    kind, since, until = activity.get("kind"), activity.get("since"), activity.get("until")
    runner = "queue" if field(document, "runner", "kind") != "server" else "run"

    def answer(key: str, title: str, detail: str = "", since: Optional[float] = since, until: Optional[float] = None) -> dict:
        return {"key": key, "title": title, "detail": detail, "since": since, "until": until}

    if kind == "stopped":
        return answer("stopped", f"The {runner} stopped", REASONS.get(activity.get("reason"), "Read the output of the queue."))
    if kind == "done":
        failed = sum(s.get("status") == "failed" for s in document["steps"])
        return answer("done", "The tests are done",
                      f"{failed} step{'s' * (failed != 1)} failed." if failed else "Each step ended with no error.")
    if not live:
        return answer("dead", f"The {runner} ended without closing",
                      "Its process is gone. Start it again to go on: it skips the steps that ended.", document.get("updated"))
    if kind == "paused":
        return answer("paused", "Paused: a person uses the rig", "The queue goes on after the command rig resume.")
    if kind in ("cooldown", "gap"):
        late, limit = until is None or until <= now, activity.get("limit_c")
        title, detail = "Planned pause: the Mac is cooling down", "Nothing is stuck. A warm chip can make a test slower, so each test starts after a pause."
        if late and kind == "cooldown":
            title, waits = (("The next test waits for a cool and free Mac", "the chip is cool and the memory is free") if chip is None or limit is None else
                            ("The Mac is still too warm for the next test", "the chip is cool") if chip >= limit else
                            ("The next test waits for free memory", "the memory is free"))
            detail = f"Nothing is stuck. The planned pause is over, and the test starts by itself when {waits}."
        return {**answer(kind, title, detail, until=None if late else until), "pause": pause_of(document, activity, late)}
    if kind != "step":
        return answer("checking", "Checking the rig before the next step")
    step = next((s for s in document["steps"] if s["id"] == document.get("current")), {})
    stage = step.get("stage")
    if stage in ("load", "measure") and last_sample is not None and now - last_sample > NO_DATA_S:
        return answer("no_data", "No new data from the rig", "The samples stopped. The step can still run.", last_sample)
    if stage == "measure" and last_answer is not None and now - last_answer > NO_DATA_S:
        return answer("no_data", "No new data from the engine", "The engine does not answer. The memory samples go on.", last_answer)
    if stage not in STAGES:
        return answer("running", "Running the step", "This step has no model server.", step.get("started") or since)
    key, title, detail = STAGES[stage]
    if key == "measure" and not engine and now - (step.get("stage_since") or 0) > NO_DATA_S:  # the first sample can be late
        key, detail = "no_engine", "This engine reports no live progress."
    return answer(key, title, detail, step.get("stage_since") or since)


def asked_for(document: dict, live: bool, folder: Path) -> Optional[dict]:
    """The request of a person for the rig that the queue did not fulfill yet: {since, waits}. The file is there also when the tools of the
    queue are older than this page. `waits`: "answer", "step", "unknown" (one of them) or "soon"."""
    if not live or not field(document, "runner", "can_pause") or field(document, "activity", "kind") == "paused":
        return None
    try:
        request = state.pause_request(folder / "logs")
    except (OSError, ValueError):
        return None
    point = request and state.pause_point(document, request[0])
    return {"since": request[1], "waits": "step" if point == "older" else point} if request else None


def pauses_of(document: dict, live: bool) -> list[dict]:
    """The times that a person used the rig during the campaign. `after` is only in the pause of now, and says what comes next: the test
    "goes_on" with its answers, it runs "again" from its start, or a test that did not run "starts"."""
    pauses = document.get("pauses")
    found = [{**{key: number(p.get(key)) for key in ("requested", "started", "ended")}, "next": p["next"] if isinstance(p.get("next"), str) else None,
              "interrupted": bool(p.get("interrupted")), "after": None}
             for p in (pauses if isinstance(pauses, list) else []) if isinstance(p, dict) and number(p.get("started")) is not None]
    if found and live and field(document, "activity", "kind") == "paused" and found[-1]["ended"] is None:
        step = next((s for s in document["steps"] if s["id"] == found[-1]["next"]), {})
        found[-1]["after"] = "starts" if not found[-1]["interrupted"] else "goes_on" if state.goes_on(step) else "again"
    return found


def pause_of(document: dict, activity: dict, late: bool) -> dict:
    """The wait between two steps. An index of older tools does not name the next step: then it is the first one that did not run."""
    since, steps = number(activity.get("since")) or 0, document["steps"]
    coming = next((s for s in steps if s["id"] == activity.get("next")), None) or next((s for s in steps if s.get("status") == "pending"), None)
    last = max((s for s in steps if number(s.get("ended"))), key=lambda s: s["ended"], default=None)
    return {"since": activity.get("since"), "until": activity.get("until"), "late": late, "limit_c": activity.get("limit_c"),
            "before": last["id"] if last and since - last["ended"] < JUST_S else None,
            "next": coming and coming["id"], "next_s": estimate(document, coming) if coming else None}


def plan_of(step: dict) -> Optional[dict]:
    """The parts of a step in their order, and how many ended. None for a long plan, or for more than one session."""
    parts = list((step.get("parts") or {}).values())
    names = field(parts[0], "plan") if len(parts) == 1 else None
    if not isinstance(names, list) or not 0 < len(names) <= PLAN_MAX:
        return None
    return {"names": [name_of(name) for name in names], "done": number(field(parts[0], "done")) or 0}


def progress_of(step: dict) -> Optional[dict]:
    """How many parts of a step ended, and the name of the one that runs, for a plan of any length. The runs of decode-profile use it."""
    parts = list((step.get("parts") or {}).values())
    names = field(parts[0], "plan") if len(parts) == 1 else None
    if not isinstance(names, list) or not names:
        return None
    found = {"of": len(names), "done": number(field(parts[0], "done")) or 0, "now": name_of(field(parts[0], "current"), r"\w[\w .,:()+-]{0,119}")}
    # this key tells the page what the step does before the first record
    return {**found, "names": [name_of(name, SIDE) for name in names]} if "predictions" in step["parts"] and len(names) <= NAMES_MAX else found


def estimate(document: dict, step: dict) -> Optional[float]:
    """The time that the step needs, in seconds: the median of the steps of its phase. None when they differ too much."""
    times = [s["ended"] - s["started"] for s in document["steps"]
             if step.get("phase") and s.get("phase") == step["phase"] and s["id"] != step["id"] and s.get("status") == "ok"
             and number(s.get("started")) is not None and number(s.get("ended")) is not None]
    return round(median(times), 1) if times and max(times) <= 1.5 * min(times) else None


catalog = Catalog()  # server.py gives it the address. Without one, the page has no next campaigns
WORDS = ("short_title", "plain_question", "about")  # the fields of campaign.yaml that the page shows
MANIFESTS: dict[Path, tuple] = {}
QUEUES: dict[Path, tuple] = {}
BUILT: dict[Path, tuple] = {}


def sides_in(path: Path) -> Optional[list[str]]:
    """The list `compares` of a campaign.yaml, on one line or with a line for each side. None when the file does not have it."""
    try:
        found = re.search(r"^compares:[ \t]*(?:\[([^\]\n]*)\][^\n]*|(?:#[^\n]*)?((?:\n[ \t]*- [^\n]*)+))", path.read_text(encoding="utf-8"), re.M)
    except (OSError, ValueError):
        return None
    if not found:
        return None
    sides = found[1].split(",") if found[1] is not None else [line.strip()[2:].partition(" #")[0] for line in found[2].strip().splitlines()]
    return [side for one in sides if (side := one.strip().strip("'\""))]


def manifest(folder: Path) -> dict:
    """The status and the words for the page in the campaign.yaml of the worktree that ran the campaign, read again only when it changed."""
    path = folder / "campaign.yaml"
    try:
        info = path.stat()
        mark = (info.st_ino, info.st_size, info.st_mtime_ns)
    except OSError:
        return {}
    if MANIFESTS.get(path, (None,))[0] != mark:
        MANIFESTS[path] = mark, {key: state.text_of(folder, key) for key in ("status", *WORDS)} | {"compares": sides_in(path)}
    return MANIFESTS[path][1]


def result(document: dict, folder: Path) -> Optional[dict]:
    """The conclusion of the campaign. The published list has it only after the merge. Until then it comes from the list that campaign.py
    built in the worktree, when the campaign closed there: that list is JSON, and the service has no YAML library."""
    name, path = document.get("campaign"), folder.parent.parent / "reports/campaigns.json"
    if (found := catalog.result(name)) or manifest(folder).get("status") not in CLOSED:
        return found
    try:
        info = path.stat()
        mark = (name, info.st_ino, info.st_size, info.st_mtime_ns)
        if BUILT.get(path, (None,))[0] != mark:
            BUILT[path] = mark, None  # a list that is not readable is not read again until it changes
            campaigns = json.loads(path.read_text(encoding="utf-8"))["campaigns"]
            BUILT[path] = mark, next((result_of(c) for c in campaigns if isinstance(c, dict) and c.get("id") == name), None)
        return BUILT[path][1]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def open_now(folder: Path, live: bool) -> bool:
    """The campaign is not finished: it can have no process between two queues. A copy has the manifest of its last step, and nobody
    updates it."""
    return live or (manifest(folder).get("status") == "running" and folder.parent != state.recordings())


def closed(document: dict, live: bool, folder: Path) -> Optional[bool]:
    """The campaign has its result. The worktree or the published list says it: one of them can be old. False: it can have no
    process while it waits for its next queue. None: nothing says its status. The manifest of a copy is old, so it does not count."""
    found = {None if folder.parent == state.recordings() else manifest(folder).get("status"), catalog.field(document.get("campaign"), "status")} - {None}
    return False if open_now(folder, live) else bool(found & set(CLOSED)) if found else None


def entry(document: dict, live: bool, folder: Path) -> dict:
    """The campaign, with its words for a person who does not know the project. The worktree has them before the published list."""
    name, question, about = (manifest(folder).get(key) or catalog.field(document.get("campaign"), key) for key in WORDS)
    return {"id": document.get("campaign"), "title": document.get("title"), "name": name, "question": question, "about": about,
            "live": live, "running": open_now(folder, live), "closed": closed(document, live, folder), "updated": document.get("updated")}


def following(found: list[tuple[Path, dict]], live: dict) -> Optional[list[dict]]:
    """The campaigns that run next. The worktree that ran a campaign knows its status before the published list does."""
    return catalog.following({d.get("campaign") for folder, d in found
                              if live[d.get("campaign")] or manifest(folder).get("status") not in (None, *WAITS)})


def queues_of(folder: Path) -> list[Queue]:
    """The queues of the campaign, scripts/queue*.txt, in the order of their names: queue-10 is after queue-9."""
    def order(path: Path) -> list:
        return [(int(part), "") if part.isdigit() else (-1, part) for part in re.split(r"([0-9]+)", path.stem) if part]

    try:
        paths = sorted((folder / "scripts").glob("queue*.txt"), key=order)
        mark = tuple((path.name, path.stat().st_mtime_ns) for path in paths)
    except OSError:
        return []
    if QUEUES.get(folder, (None,))[0] != mark:
        queues = []
        for path in paths:
            try:
                queues.append(read_queue(path))
            except (OSError, ValueError, BadQueue):  # run_queue.py says what is wrong when it starts
                continue
        QUEUES[folder] = mark, queues
    return QUEUES[folder][1]


def planned(document: dict, folder: Path) -> tuple[list[dict], list[dict]]:
    """(phases, steps) of the queues that did not start. The index gets a queue only when it starts."""
    phases, steps = [], []
    known, old = {s["id"] for s in document["steps"]}, {p.get("id") for p in document["phases"]}
    for queue in queues_of(folder):
        for phase, step, _ in queue.lines:
            if step in known:
                continue
            known.add(step)
            if phase not in old:
                old.add(phase)
                phases.append({"id": phase, "title": queue.phase_titles.get(phase) or phase})
            steps.append({"id": step, "phase": phase, "status": "planned", "stage": None, "started": None, "ended": None,
                          "parts_total": None, "title": queue.step_titles.get(step) or step, "parts_done": 0, "answers": None})
    return phases, steps


def campaign_of(document: dict, live: bool, folder: Path) -> dict:
    def step(s: dict) -> dict:
        parts = [number(field(p, "done")) or 0 for p in (s.get("parts") or {}).values()]
        return {**{k: s.get(k) for k in ("id", "phase", "status", "stage", "started", "ended", "parts_total")},
                "title": s.get("title") or s["id"], "model_id": model_of(s.get("model_id")), "parts_done": sum(parts), "answers": answers_of(folder, s)}

    phases, steps = planned(document, folder) if open_now(folder, live) else ([], [])
    compares = catalog.compares(document.get("campaign"), manifest(folder).get("compares"))
    ran = [model_of(s["model_id"]) for s in document["steps"] if s.get("model_id")]
    for side in compares:  # what the server of its last step loaded can be different from the slot, for example the thinking effort
        loaded = (catalog.running(document.get("campaign"), model_of(s.get("model_id")), s["server_command"]) for s in reversed(document["steps"])
                  if s.get("server_command") and model_of(s.get("model_id")) == side["model"])
        side["pack"] = next((pack for pack in loaded if pack and side["engine"] in (None, pack["engine"])), None)
    written = result(document, folder)
    return {**{k: v for k, v in entry(document, live, folder).items() if k != "updated"}, "current": document.get("current"),
            "result": written, "comparisons": comparisons(folder, document), "speeds": speeds(folder, document, tuple(steps), written), "usage": usage(folder, document),
            "pauses": pauses_of(document, live), "regraded": any(regraded_of(folder, s) for s in document["steps"]),
            "energy_price": catalog.energy_price(),
            "compares": compares,
            "technical": catalog.stack(document.get("campaign"), list(dict.fromkeys([*ran, *(side["model"] for side in compares)]))),
            "phases": [{"id": p.get("id"), "title": p.get("title") or p.get("id")} for p in document["phases"]] + phases,
            "steps": [step(s) for s in document["steps"]] + steps}


def model_of(name: object) -> Optional[str]:
    """Some servers use the path of the model as its name. The page shows no path."""
    return name.rstrip("/").rsplit("/", 1)[-1] if isinstance(name, str) and name.startswith(("/", "~", ".")) else name


def files_of(campaign: Path, step: dict) -> dict[str, Path]:
    """The files of a step that the page reads. A quality test writes each answer to `answers` at once, and `records` gets a
    copy of them at the end. When the index has no `answers`, they are in the folder that tools/bench/README.md gives.
    tool_eval.py writes its records at the end only: until then, `events` is the log of the line (see scenarios_in)."""
    paths = {key: inside(campaign, field(step, "files", key)) for key in ("engine_status", "memory", "records", "answers", "text")}
    folder = None if paths["answers"] else inside(campaign, f"logs/{step.get('run')}-answers")
    if folder:
        try:
            paths["answers"] = max(folder.glob("*.jsonl"), key=lambda path: path.stat().st_mtime, default=None)
        except OSError:
            pass
    if paths["answers"]:  # bench2.py writes the texts of the questions beside the answers
        texts = paths["answers"].with_name(f"{paths['answers'].stem}_questions.json")
        paths["questions"] = texts if texts.is_file() else None
    paths["records"] = paths["records"] or state.profile_path(campaign, step)
    if "scenarios" in (step.get("parts") or {}) and not has_data(paths["records"]):
        paths["events"] = inside(campaign, field(step, "files", "line_log"))
    again = regraded_of(campaign, step)
    return {key: path for key, path in {**paths, "regraded": again}.items() if path}


def has_data(path: Optional[Path]) -> bool:
    try:
        return bool(path and path.stat().st_size)
    except OSError:
        return False


def scenarios_in(rows: list[dict], step: dict, began: Optional[dict] = None) -> list[dict]:
    """The results of the scenarios in the log of tool_eval.py, in the format of its records. They do not tell a failed server from a
    wrong answer. The log of an older tool_eval.py has no texts, no tokens and no time. `began` keeps the start of each scenario for the
    next call: its title is only there."""
    total = number(field(step, "parts", "scenarios", "total"))  # after an interruption, the total of an event is only what was left
    began, found = {} if began is None else began, []
    for row in rows:
        name = row.get("scenario_id")
        if not isinstance(name, str):
            continue
        if row.get("event") == "scenario_start":
            began.pop(name, None)  # the last one in the dictionary is the one that started last
            began[name] = {"title": row.get("title"), "category": row.get("category"), "ended": False}
        elif row.get("event") == "scenario_result":
            start, trace = began.setdefault(name, {}), row.get("trace")
            start["ended"] = True
            found.append({**(trace if isinstance(trace, dict) else {}), "benchmark": "tool-eval-bench", "case_id": name, "case_of": total,
                          "title": start.get("title"), "category": row.get("category") or start.get("category"), "status": row.get("status"),
                          "correct": row.get("status") == "pass", "elapsed_s": row.get("duration_seconds"), "wall_start": row.get("wall_start"),
                          "wall_end": row.get("wall_end")})
    return found


def regraded_of(campaign: Path, step: dict) -> Optional[Path]:
    """The corrected grades of a step: results/regraded/ has a file with the name of the records. They come after the end of the test,
    from tools/local-llm-bench-m4-32gb/scripts/lcb_regrade.py, when the grader had an error."""
    records = inside(campaign, field(step, "files", "records"))
    path = records and inside(campaign, str((records.parent / "regraded" / records.name).relative_to(campaign.resolve())))
    return path if path and path.is_file() else None


def asked_in(row: dict) -> object:
    """The question of a record or of a grade."""
    asked = row.get("question_num", row.get("case_id"))
    return asked if isinstance(asked, (int, float, str)) else None


def grades_in(path: Optional[Path]) -> dict:
    """{question: its corrected grade}."""
    rows = Tail(path).read()[1] if path else []
    return {asked_in(row): row for row in rows if isinstance(row.get("correct"), bool)}


def start_of(reason: object) -> object:
    """The test that failed and the kind of its error. A text with another format is given as it is."""
    found = re.match(r"fail_test\d+:(?:rc|mismatch|timeout|exec_error)", reason) if isinstance(reason, str) else None
    return found.group() if found else reason


def energy_in(path: Optional[Path]) -> dict:
    """{(question, end): Wh} of the records of a step. The time of the end separates two tries of one question."""
    rows = Tail(path).read()[1] if path else []
    return {(asked_in(row), number(row.get("wall_end"))): row.get("energy_wh") for row in rows if number(row.get("wall_end")) is not None}


def regraded(row: dict, grades: dict) -> dict:
    """The answer with its corrected grade. A grade that is older than the answer is of an earlier try. The detail of the first grade
    stays only when the corrected one found the same error."""
    grade = grades.get(asked_in(row))
    if not grade or (number(grade.get("wall_end")) or math.inf) < (number(row.get("wall_end")) or 0):
        return row
    same = grade["correct"] is row.get("correct") and start_of(grade.get("grade_reason")) == start_of(row.get("grade_reason"))
    return {**{key: value for key, value in row.items() if same or key != "grade_detail"},
            "correct": grade["correct"], "grade_reason": grade.get("grade_reason")}


def questions_of(path: Optional[Path]) -> list[dict]:
    """The rows of a list of questions, or nothing when the file is not a list of them."""
    try:
        rows = json.loads(path.read_text(encoding="utf-8")) if path else []
    except (OSError, ValueError):
        return []
    good = isinstance(rows, list) and all(isinstance(row, dict) and number(row.get("question")) is not None for row in rows)
    return rows if good else []


def short(row: dict) -> dict:
    """A question in the list of the page: its name, or the start of its text."""
    name, detail = (secret_filter.hide(" ".join(str(value or "").split())) for value in (row.get("name") or row.get("text"), row.get("detail")))
    name, detail = (value if len(value) <= 120 else value[:119] + "…" for value in (name, detail))
    return {"question": row["question"], "name": name, "detail": detail}


_answers: dict[tuple, tuple] = {}  # step -> (the state of its file, and what graded() gives)


def answers_of(folder: Path, step: dict) -> Optional[dict]:
    """The records of a step, counted for its bar: {right, wrong, none, open, of}. `open` has no grade, as a speed record.
    `none` is a question with no answer: it failed, or the model reached the token limit. A measurement that failed is in `wrong`.
    `of` is the number of questions, or None. None when the step has no record.

    The files of a step that ended do not change, so they are read once. Only its corrected grades can come later. The file of the
    step that runs is read when it changed."""
    return graded(folder, step)[0]


def graded(folder: Path, step: dict) -> tuple[Optional[dict], dict, Optional[str], dict]:
    """(the count of answers_of, {(test, question): right} of a quality test, the thinking effort that its records state,
    the tokens and the times of used_by)."""
    if not number(step.get("started")):
        return None, {}, None, {}
    again = regraded_of(folder, step)
    key = (folder, step["id"], step["started"], step.get("ended"), again and os.path.getmtime(again))
    if key in _answers and step.get("ended"):
        return _answers[key][1:]
    paths = files_of(folder, step)
    path = paths.get("answers") or paths.get("events") or paths.get("records")
    try:
        info = path.stat() if path else None
    except OSError:
        info = None
    mark = info and (path, info.st_ino, info.st_size, info.st_mtime_ns)
    if key not in _answers or _answers[key][0] != mark:
        rows = Tail(path).read()[1] if mark else []
        rows = scenarios_in(rows, step) if path == paths.get("events") else rows
        grades = grades_in(again)
        if step.get("ended") and "answers" in paths:  # with_server.py writes the energy at the end, in the copy of the answers
            spent_by = energy_in(paths.get("records"))
            rows = [{**row, "energy_wh": spent_by.get((asked_in(row), number(row.get("wall_end"))))} for row in rows]
        rows = [regraded(row, grades) for row in rows if "answers" in paths or (number(row.get("wall_end")) or math.inf) >= step["started"] - 1]
        found, efforts = [r for r in map(record_of, rows) if r], {name_of(row.get("reasoning_effort")) for row in rows} - {None}
        _answers[key] = (mark, count_of(found, len(questions_of(paths.get("questions")))), grades_of(found),
                         " and ".join(sorted(efforts)) or None, {} if path == paths.get("events") else used_by(rows))
    return _answers[key][1:]


_speeds: dict = {}
STARTS = re.compile(r",? start \d+$")
CONTEXT = re.compile(r", ((?:speed at )?\d+K)$")
MEASURES = {"turn": (("turn_tps", "warm_decode_tps"), ("turn_s", "t_turno_s"), ("read_s", "cold_ttft_s")), "text": (("text_tps", None),)}
TEXTS_MIN = 6  # types of text for an interval
WAITING = ("pending", "planned", "interrupted")


def side_in(title: Optional[str]) -> tuple[Optional[str], Optional[str], bool, bool]:
    """(side, what it measures, `what` came after a colon, the title has a start) of the title of a step:
    "base configuration: agent turn at 128K, start 1" or "Splash 1.9.2, 32K, start 1"."""
    if not isinstance(title, str) or not title.strip():
        return None, None, False, False
    short = STARTS.sub("", title.strip())
    name, colon, what = short.partition(": ")
    size = CONTEXT.search(name)
    name = re.sub(r" \(slot [^)]*\)", "", CONTEXT.sub("", name)).strip()
    return name or None, what.strip() or (size and size[1]) or None, bool(colon), short != title.strip()


def speed_in(rows: list[dict]) -> list[dict]:
    """The speeds in the records of one start of the engine: one entry for each arm, probe and context.
    `cache_probe.py` writes a `scenario`, and `decode_probe.py` a `record_type`."""
    groups: dict = {}
    for row in rows:
        kind = "turn" if name_of(row.get("scenario")) else "text" if row.get("record_type") == "decode" else None
        if kind:
            context = number(row.get("context_target")) or number(row.get("context"))
            groups.setdefault((name_of(row.get("arm")), kind, context), []).append(row)
    found = []
    for (arm, kind, context), own in groups.items():
        if kind == "turn":
            values = turn(own)
            sizes = [n for n in (number(r.get("prompt_tokens")) for r in own if r["scenario"] == "cold" and served(r)) if n]
            more = {"values": {key: values[field] for key, field in MEASURES["turn"] if values[field]}, "prompt": median(sizes) if sizes else None}
        else:
            more = {"texts": text_speeds(own)}
        found.append({"arm": arm, "kind": kind, "context": context, **more})
    return found


def text_speeds(rows: list[dict]) -> dict[str, list]:
    """{type of text: [tokens, seconds]} of decode_probe.py. An answer of less than 256 tokens does not measure a speed, and a type of
    text needs half of its answers."""
    texts: dict = {}
    for row in rows:
        tokens, seconds = number(row.get("completion_tokens")), number(row.get("decode_s"))
        good = served(row) and tokens is not None and tokens >= 256 and seconds
        texts.setdefault(str(row.get("task")), []).append((tokens - 1, seconds) if good else None)
    good = {task: [v for v in values if v] for task, values in texts.items()}
    return {task: [sum(v[0] for v in good[task]), sum(v[1] for v in good[task])] for task in texts if 2 * len(good[task]) >= len(texts[task])}


def speed_of(folder: Path, step: dict) -> list[dict]:
    """The result of speed_in for a step. The records of an earlier try are left out, and a quality test has none."""
    if not number(step.get("started")):
        return []
    key = (folder, step["id"], step["started"], step.get("ended"))
    if key in _speeds and step.get("ended"):
        return _speeds[key][1]
    paths = files_of(folder, step)
    path = None if "answers" in paths else paths.get("records")
    try:
        info = path.stat() if path else None
    except OSError:
        info = None
    mark = info and (path, info.st_ino, info.st_size, info.st_mtime_ns)
    if key not in _speeds or _speeds[key][0] != mark:
        rows = Tail(path).read()[1] if mark else []
        _speeds[key] = (mark, speed_in([r for r in rows if (number(r.get("wall_end")) or math.inf) >= step["started"] - 1]))
    return _speeds[key][1]


@lru_cache(maxsize=256)
def texts_ratio(base: tuple, cand: tuple) -> tuple[float, float, float]:
    """The ratio of the geometric means over the same types of text, and its 95% interval."""
    return tuple(math.exp(v) for v in difference_paired([math.log(v) for v in base], [math.log(v) for v in cand]))


def geometric(values: list[float]) -> Optional[float]:
    return math.exp(fmean(math.log(v) for v in values)) if values else None


def compared_speed(base: dict, cand: dict, texts: list[str]) -> Optional[dict]:
    """cand / base. With no interval, the ratio alone: the noise is not known."""
    if not (base["mean"] and cand["mean"]):
        return None
    found = None
    if texts:
        if len(texts) >= TEXTS_MIN:
            found = texts_ratio(*(tuple(side["texts"][t] for t in texts) for side in (base, cand)))
    elif min(len(base["starts"]), len(cand["starts"])) > 1:
        found = ratio_runs(base["starts"], cand["starts"])
    ratio, low, high = found or (cand["mean"] / base["mean"], None, None)
    return {"ratio": ratio, "low": low, "high": high, "reads": word(interval=found) if found else "not enough data"}


def speeds(folder: Path, document: dict, later: tuple = (), written: Optional[dict] = None) -> list[dict]:
    """The speed tests of each phase, one value for each start of the engine, and the ratio of each side to the first one.

    Two starts of one side in a phase make a measurement: one start alone, such as a smoke, does not tell its noise. The types of
    text are an exception, because the interval comes from the texts. `later` has the steps of the queues that did not start.
    `written` is the result of the campaign: its sides give the order, because the page shows it beside the phases."""
    steps = []
    for step in [*document["steps"], *later]:
        name, what, colon, start = side_in(step.get("title") if step.get("title") != step["id"] else None)
        state = {"ok": None, "running": "runs", "failed": "failed"}.get(step["status"], "waits" if step["status"] in WAITING else None)
        found = speed_of(folder, step) if state != "waits" else []
        arms = {entry["arm"] for entry in found}
        if found or start:  # the title of a step without records must say that it is a start
            steps.append({"phase": step.get("phase"), "name": name if len(arms) < 2 else None, "what": what, "colon": colon, "state": state,
                          "found": found, "arms": arms, "model": model_of(step.get("model_id"))})
    titled: dict = {}  # {arm: its names}
    for step in steps:
        for arm in step["arms"] if step["name"] else ():
            titled.setdefault(arm, set()).add(step["name"])
    # The sides in the order of the campaign, so that the reference of two phases is the same side.
    listed = [field(test, "sides") for test in (written or {}).get("tests") or ()]  # the service did not check the form of a test
    order = {("name", name): i for i, name in enumerate(dict.fromkeys(name for sides in listed if isinstance(sides, dict) for name in sides))}
    phases = []
    for phase in dict.fromkeys(step["phase"] for step in steps):
        own, users = [step for step in steps if step["phase"] == phase], {}
        for step in own:
            for arm in step["arms"] if step["name"] else ():
                users.setdefault(step["name"], set()).add(arm)

        def side(step: dict, arm: Optional[str]) -> Optional[tuple]:
            name = step["name"]
            if name is None and len(titled.get(arm, ())) == 1:
                (name,) = titled[arm]
                if sum(name in names for names in titled.values()) > 1:
                    name = None
            return ("name", name) if name and len(users.get(name, ())) < 2 else ("arm", arm) if step["arms"] else None

        sides: dict = {}  # {side: its model}
        groups: dict = {}  # {(probe, context): {side: {starts: [...], states: {...}}}}
        kinds: dict = {}  # {what: the probes and contexts of its records}
        for step in own:
            for entry in step["found"]:
                kinds.setdefault(step["what"], set()).add((entry["kind"], entry["context"]))
        for step in own:
            places = [(side(step, e["arm"]), (e["kind"], e["context"]), e) for e in step["found"]]
            if step["state"]:  # its place comes from the other steps that measure the same thing
                who = side(step, next(iter(step["arms"]), None))
                places = [(who, group, None) for group in kinds.get(step["what"], ())]
                if who and (places or step["colon"]):
                    sides.setdefault(who, step["model"])
            for who, group, entry in places:
                if who is None:
                    continue
                sides[who] = sides.get(who) or step["model"]
                cell = groups.setdefault(group, {}).setdefault(who, {"starts": [], "states": set()})
                if entry and (entry.get("values") or entry.get("texts")):
                    cell["starts"].append(entry)
                elif step["state"]:
                    cell["states"].add(step["state"])
                    cell["next"] = cell.get("next", 0) + (step["state"] != "failed")
        for who in sides:
            order.setdefault(who, len(order))
        names = sorted(sides, key=order.get)
        measures = [m for (kind, context), cells in sorted(groups.items(), key=lambda g: (g[0][0] == "text", g[0][1] or 0))
                    for m in measures_of(kind, context, [cells.get(who, {"starts": [], "states": set()}) for who in names])]
        if measures:
            more = {}
            for step in own:
                if step["colon"] and step["state"] and not any(s["what"] == step["what"] and not s["state"] for s in own):
                    more.setdefault(step["what"], {}).setdefault(side(step, next(iter(step["arms"]), None)), set()).add(step["state"])
            phases.append({"phase": phase, "sides": [{"name": who[1] if who[0] == "name" else None, "model": sides[who]} for who in names],
                           "measures": measures,
                           "more": [{"name": what, "states": [state_of(states.get(who, ())) for who in names]} for what, states in more.items()]})
    return phases


def state_of(states: object) -> Optional[str]:
    return next((state for state in ("runs", "waits", "failed") if state in states), None)


def measures_of(kind: str, context: Optional[float], cells: list[dict]) -> list[dict]:
    """The measures of one probe at one context. Empty: it is not a measurement yet."""
    if not any(cell["starts"] for cell in cells) or kind == "turn" and max(len(c["starts"]) + c.get("next", 0) for c in cells) < 2:
        return []
    found = []
    have = [set().union(*(start["texts"] for start in cell["starts"])) for cell in cells if cell["starts"]] if kind == "text" else []
    texts = sorted(set.intersection(*have)) if have else []
    for key, _ in MEASURES[kind]:
        sides = []
        for cell in cells:
            states = cell["states"] - ({"failed"} if cell["starts"] else set())
            if kind == "turn":
                starts, by_text = [s["values"][key] for s in cell["starts"] if key in s["values"]], {}
                mean = geometric(starts)
            else:
                pairs = {t: [s["texts"][t] for s in cell["starts"] if t in s["texts"]] for t in texts}
                by_text = {t: sum(p[0] for p in values) / sum(p[1] for p in values) for t, values in pairs.items() if values}
                starts = [geometric([s["texts"][t][0] / s["texts"][t][1] for t in texts if t in s["texts"]]) for s in cell["starts"]]
                starts, mean = [v for v in starts if v], geometric(list(by_text.values()))
            sides.append({"starts": starts, "mean": mean, "state": state_of(states), "texts": by_text})
        if not any(side["starts"] for side in sides):
            continue
        ratios = [None, *(compared_speed(sides[0], side, texts) for side in sides[1:])]
        prompts = [s["prompt"] for cell in cells for s in cell["starts"] if s.get("prompt")]
        found.append({"key": key, "context": context, "prompt": median(prompts) if prompts else None, "texts": len(texts) or None,
                      "sides": [{k: side[k] for k in ("starts", "mean", "state")} for side in sides], "ratios": ratios})
    return found


def grades_of(records: list[dict]) -> dict:
    """{(test, question): right}. A question with no answer is not right. A question with no grade is left out."""
    grades = {}
    for r in records:
        if r["kind"] in ("question", "case") and (r["failed"] or r.get("empty") or r["correct"] is not None):
            grades[r["test"], r["question" if r["kind"] == "question" else "case"]] = bool(r["correct"]) and not r["failed"]
    return grades


def used_by(rows: list[dict]) -> dict:
    """{(test, question): the tokens and the times of its answer}, or None in place of them when the request failed."""
    used = {}
    for row in rows:
        r = record_of(row)
        if r is None or r["kind"] not in ("question", "case"):
            continue
        start, end = number(row.get("wall_start")), number(row.get("wall_end"))
        wh = number(row.get("energy_wh"))
        whole = r["time_s"] if r["time_s"] is not None else end - start if None not in (start, end) else None
        # Only `elapsed_s` is the time of the model. The time of a DeepSWE task also has the commands that the agent ran.
        used[r["test"], r["question" if r["kind"] == "question" else "case"]] = None if r["failed"] or r["output"] is None else {
            "written": r["output"], "read": r["prompt"], "thinking": r.get("thinking"), "time_s": whole, "model_s": r["time_s"] or None, "cut": bool(r.get("cut")),
            "wh": wh if wh is not None and wh >= 0 else None,
            # A scenario adds up the prompts of its requests, and the provider reads most of them from its cache. Not known: a maximum.
            "cached": r["cached"], "bound": r["kind"] == "case" and r["cached"] is None and r["turns"] != 1}
    return used


def same_questions(ran: list[tuple[dict, dict]], current: Optional[str]) -> list[list[tuple[dict, dict]]]:
    """The steps of one test in groups, one for each set of questions. `ran` has the steps with a dict of their questions."""
    groups: list[list[tuple[dict, dict]]] = []
    for step, asked in sorted(ran, key=lambda one: -len(one[1])):
        # A step that runs has a part of the questions. A short trial has a part too, but it ended: it is not a round.
        group = next((g for g in groups if asked.keys() <= g[0][1].keys()), None)
        if group is None:
            groups.append([(step, asked)])
        elif len(asked) == len(group[0][1]) or step["id"] == current:
            group.append((step, asked))
    return groups


def by_model(group: list[tuple[dict, dict]], document: dict) -> dict[str, list[tuple[dict, dict]]]:
    """The steps of a group for each model, in the order of the queue."""
    order, sides = [s["id"] for s in document["steps"]], {}
    for step, asked in sorted(group, key=lambda one: order.index(one[0]["id"])):
        sides.setdefault(model_of(step["model_id"]), []).append((step, asked))
    return sides


def by_test(folder: Path, document: dict, part: int) -> dict[str, list[tuple[dict, dict]]]:
    """{test: its steps, each one with its questions}. `part` is the place of the questions in the answer of graded().

    A step has no model until its engine is ready, and it can have the answers of an earlier try then. It is left out: its id is not a model."""
    tests: dict[str, list[tuple[dict, dict]]] = {}
    for step in (s for s in document["steps"] if s.get("model_id")):
        asked = graded(folder, step)[part]
        for name in dict.fromkeys(test for test, _ in asked):
            tests.setdefault(name, []).append((step, {q: value for q, value in asked.items() if q[0] == name}))
    return tests


RATES = {"right": ("right", None), "written": ("written", None), "thinking": ("thinking", None), "time_s": ("time_s", None),
         "tps": ("written", "model_s"), "written_right": ("written", "right"), "time_right": ("time_s", "right"), "api_right": ("usd", "right"),
         "energy_right": ("wh", "right")}


def price_at(slot: dict, day: str) -> Optional[dict]:
    """The API price of a slot on a day, such as 2026-12-30: the last one until then, or the first one when all are newer. The rows
    are in the order of their dates (tools/campaigns/technical.py), so a new price does not change an old result."""
    rows = slot.get("api") or []
    return next((row for row in reversed(rows) if row["as_of"] <= day), rows[0] if rows else None)


def day_of(document: dict) -> str:
    """The local date of the last step of a campaign."""
    times = [t for step in document["steps"] for key in ("started", "ended") if (t := number(step.get(key)))]
    return time.strftime("%Y-%m-%d", time.localtime(max(times, default=None)))


def bill(one: dict, row: Optional[dict]) -> Optional[float]:
    """The price of an answer in US$. The rows have US$ for each million tokens, and the providers sell the thinking as output."""
    if row is None or one["read"] is None:
        return None
    cached = min(one["cached"] or 0, one["read"])
    return ((one["read"] - cached) * row["read"] + cached * row["cached"] + one["written"] * row["write"]) / 1e6


def usage(folder: Path, document: dict) -> list[dict]:
    """The right answers, the tokens, the times and the speed of each model in each test.

    The averages count only the questions that every model answered, and a question that a model answered in two rounds counts
    once, with its mean: the models then have the same work. The totals count every answer of these steps."""
    out, day, slots = [], day_of(document), field(catalog.technical, "models")
    for test, ran in by_test(folder, document, 3).items():
        for group in same_questions(ran, document.get("current")):
            sides, prices = {}, {}
            for model, steps in by_model(group, document).items():
                slot = field(slots, model) or {}
                row = price_at(slot, day)
                steps = [(step, {q: one and {**one, "usd": bill(one, row)} for q, one in asked.items()}) for step, asked in steps]
                answers: dict = {}
                for _, asked in steps:
                    for q, one in asked.items():
                        if one:
                            answers.setdefault(q, []).append(one)
                if answers:
                    sides[model] = steps, answers
                    prices[model] = row and {**{key: row[key] for key in ("provider", "as_of", "name")},
                                             "mark": "similar" if row["similar"] else None if slot.get("tune") == "Base" else "base",
                                             "at_most": any(one["bound"] for ones in answers.values() for one in ones)}
            if not sides:
                continue
            common = sorted(set.intersection(*(set(answers) for _, answers in sides.values())))
            graded_by = {model: [{q: right for q, right in graded(folder, step)[1].items() if q in asked} for step, asked in steps]
                         for model, (steps, _) in sides.items()}
            both = set.intersection(*(set().union(*rounds) for rounds in graded_by.values()))
            models = [{**spent(model, steps, answers, common), **scored(graded_by[model], both),
                       "price": prices[model], "split": {key: split(steps, graded_by[model], common, part) for key, part in (("api", "usd"), ("energy", "wh"))},
                       "effort": next((e for e in (graded(folder, step)[2] for step, _ in steps) if e), None),
                       "points": points(steps, graded_by[model][0], common)} for model, (steps, answers) in sides.items()]
            each = [columns(answers, graded_by[model], common) for model, (_, answers) in sides.items()]
            for side, mine in zip(models, each):
                if side["price"] and (side["price"]["mark"] == "similar" or side["price"]["at_most"]):
                    mine["usd"] = None  # a price for reference only: the page does not say which model costs less
            for side, mine in zip(models[1:], each[1:]):
                side["ratios"] = ratios(each[0], mine)
            out.append({"test": test, "unit": "task" if isinstance(next(iter(group[0][1]))[1], str) else "question",
                        "common": len(common), "all": all(len(answers) == len(common) for _, answers in sides.values()), "models": models})
    return out


def spent(model: str, steps: list, answers: dict, common: list) -> dict:
    """The numbers of one model in one test. A number is None when an answer does not have it."""
    every = [one for ones in answers.values() for one in ones]

    def average(key: str) -> Optional[float]:
        values = [[one[key] for one in answers[q]] for q in common]
        return fmean(map(fmean, values)) if values and all(None not in v for v in values) else None

    def total(key: str) -> Optional[float]:
        return None if any(one[key] is None for one in every) else sum(one[key] for one in every)

    here = [one for q in common for one in answers[q]]
    timed = bool(here) and all(one["model_s"] for one in here)
    return {"model": model, "step": steps[0][0]["id"], "answers": len(every), "cut": sum(one["cut"] for one in every),
            "total_written": sum(one["written"] for one in every),
            "total_read": total("read"), "api": average("usd"), "total_api": total("usd"),
            "energy": average("wh"), "total_energy": total("wh"), "waits": any(not step.get("ended") for step, _ in steps),
            "written": average("written"), "thinking": average("thinking"), "time_s": average("time_s"),
            "tps": sum(one["written"] for one in here) / sum(one["model_s"] for one in here) if timed else None,
            "spread": {"written": spread([one["written"] for one in every]), "time_s": spread([one["time_s"] for one in every]),
                       "tps": spread([one["written"] / one["model_s"] if one["model_s"] else None for one in every])}}


def spread(values: list) -> Optional[list[float]]:
    """[mean, 5%, median, 95%, highest]: 90% of the values are between the second one and the fourth one."""
    if not values or None in values:
        return None
    ordered = sorted(values)
    return [fmean(ordered), ordered[int(0.05 * len(ordered))], median(ordered), ordered[math.ceil(0.95 * len(ordered)) - 1], ordered[-1]]


def scored(rounds: list[dict], both: set) -> dict:
    """The right answers of one model. `right` is the mean of its rounds, on the questions that every model did. `rounds` has all the
    questions of each round. `again` compares the first two rounds: the size of the difference that chance alone makes."""
    grades = {q: fmean(one[q] for one in rounds if q in one) for q in both}
    again = None
    if len(rounds) > 1:
        same = rounds[0].keys() & rounds[1].keys()
        lost, won = (sum(a[q] and not b[q] for q in same) for a, b in (rounds[:2], rounds[1::-1]))
        p = mcnemar(lost, won)
        again = {"only": [lost, won], "of": len(same), "p": p, "reads": word(p=p, differing=lost + won)}
    return {"right": sum(grades.values()) if grades else None, "of": len(grades), "again": again,
            "rounds": [{"right": sum(one.values()), "of": len(one)} for one in rounds]}


def split(steps: list, rounds: list[dict], common: list, key: str) -> Optional[list[float]]:
    """[in right answers, in wrong answers]: the parts of a cost on the questions of all models, with the mean of the rounds. Each answer
    counts on the side of its own grade. None when an answer has no cost or no grade."""
    sides = [0.0, 0.0]
    for q in common:
        ran = [(asked[q][key], grades.get(q)) for (_, asked), grades in zip(steps, rounds) if asked.get(q)]
        if any(None in one for one in ran):
            return None
        for value, right in ran:
            sides[0 if right else 1] += value / len(ran)
    return sides if common else None


def points(steps: list, grades: dict, common: list) -> list[list]:
    """[tokens, seconds, right, Wh, US$ from a provider] of each question in the first round of a model, in the same order for every model."""
    def point(one: dict, right: Optional[bool]) -> list:
        return [one["written"], one["time_s"] and round(one["time_s"], 2), right, one["wh"], None if one["usd"] is None else round(one["usd"], 9)]

    asked = steps[0][1]
    return [point(one, grades.get(q)) if (one := asked.get(q)) else [None] * 5 for q in common]


def columns(answers: dict, rounds: list[dict], common: list) -> dict[str, Optional[tuple]]:
    """A number for each question that every model answered: the mean of the rounds. None in place of a column that is not complete."""
    values = {key: [[one[key] for one in answers[q]] for q in common] for key in ("written", "thinking", "time_s", "model_s", "usd", "wh")}
    values["right"] = [[float(one[q]) for one in rounds if q in one] or [None] for q in common]
    return {key: tuple(map(fmean, rows)) if rows and all(None not in row for row in rows) else None for key, rows in values.items()}


def ratios(base: dict, other: dict) -> dict[str, Optional[dict]]:
    rates = tuple((name, rate) for name, rate in RATES.items() if all(side[key] for side in (base, other) for key in rate if key))
    found = dict(ratios_of(tuple(base.items()), tuple(other.items()), rates)) if rates else {}
    return {name: found.get(name) for name in RATES}


@lru_cache(maxsize=256)
def ratios_of(base: tuple, other: tuple, rates: tuple) -> tuple:
    """How many times the value of `base` the other side has, with its 95% interval. Fewer than 6 questions give no interval."""
    ours, theirs, rates = dict(base), dict(other), dict(rates)
    few = len(ours["written"]) < 6
    found = ratios_paired(ours, theirs, rates, draws=1 if few else 2000)
    return tuple((name, None if value is None else {"ratio": value[0], "low": None, "high": None, "reads": word()} if few
                  else {**dict(zip(("ratio", "low", "high"), value)), "reads": word(interval=value)}) for name, value in found.items())


def comparisons(folder: Path, document: dict) -> list[dict]:
    """The models of the campaign that did the same questions, two at a time: the first model of a test against each other one.

    A round is one step of each side, in the order of the queue, and it counts only the questions that both answered. The two
    sides of a round are paired, so its p is of the exact McNemar test. `more` has the rounds that only one side did."""
    out = []
    for name, ran in by_test(folder, document, 1).items():
        for group in same_questions(ran, document.get("current")):
            sides = by_model(group, document)
            (base, ours), *others = sides.items()
            for other, theirs in others:
                one = compared(name, (base, ours), (other, theirs), len(group[0][1]))
                for side, ran_here in zip(one["sides"], (ours, theirs)):
                    side["effort"] = next((e for e in (graded(folder, step)[2] for step, _ in ran_here) if e), None)
                out.append(one)
    return out


def compared(test: str, base: tuple, other: tuple, of: int) -> dict:
    rounds, sides = [], [{"model": model, "step": ran[0][0]["id"], "right": 0} for model, ran in (base, other)]
    for (_, a), (_, b) in zip(base[1], other[1]):
        both = a.keys() & b.keys()
        lost, won = sum(a[q] and not b[q] for q in both), sum(b[q] and not a[q] for q in both)
        p = mcnemar(lost, won)
        right = [sum(side[q] for q in both) for side in (a, b)]
        for side, n in zip(sides, right):
            side["right"] += n
        rounds.append({"right": right, "only": [lost, won], "of": len(both), "p": p, "reads": word(p=p, differing=lost + won)})
    more = [{"side": at, "step": step["id"], "right": sum(grades.values()), "done": len(grades)}
            for at, (_, ran) in enumerate((base, other)) for step, grades in ran[len(rounds):]]
    return {"test": test, "of": of, "sides": sides, "rounds": rounds, "more": more}


def count_of(records: list[dict], questions: int) -> Optional[dict]:
    if not records and not questions:
        return None
    asked = {r["question"]: r for r in records if r["kind"] == "question"}  # the last answer of a question counts
    cases = {} if asked else {r["case"]: r for r in records if r["kind"] == "case"}
    of = questions or max((r["of"] or 0 for r in (asked or cases).values()), default=0) or len(cases) or None
    count = {"right": 0, "wrong": 0, "none": 0, "open": 0, "of": of}
    for r in (asked or cases).values() if asked or cases else records:
        if r["failed"] or r.get("empty"):
            count["none" if asked or cases else "wrong"] += 1
        else:
            count["open" if r.get("correct") is None else "right" if r["correct"] else "wrong"] += 1
    return count


class Step:
    """The files of one step, read from their start."""

    def __init__(self, campaign: Path, step: dict, look: Callable[[], object] = lambda: None):
        """`look` is called at each row. It raises Left when nobody waits for the step any more."""
        self.key, paths = self.key_of(campaign, step), files_of(campaign, step)
        if step.get("ended"):
            paths.pop("text", None)  # its file is half of the work, and the page asks for its parts with texts()
        self.live_text = "text" in paths
        self.answers = "answers" in paths
        self.questions = [short(row) for row in questions_of(paths.pop("questions", None))]
        if self.answers:
            paths["records"] = paths.pop("answers")
        self.began: dict = {}  # the scenarios of tool-eval-bench that started
        self.events = "events" in paths  # when the records come, the key of the step changes, and the caller makes a new Step
        if self.events:
            paths["records"] = paths.pop("events")
        self.grades = grades_in(paths.pop("regraded", None))

        def looking(keep: Callable[[dict], object]) -> Callable[[dict], object]:
            return lambda row: (look(), keep(row))[1]
        self.tails = {name: Tail(path, looking(sample_of if name == "engine_status" else dict)) for name, path in paths.items()}
        self.server = state.has_server(step)
        if not self.server:  # no run writes its memory, but the queue does
            kept = state.sensors_path(state.recordings() / campaign.name, step["id"])
            self.tails["sensors"] = Tail(kept if step.get("ended") and kept.is_file() else campaign / state.SENSORS, looking(sensors_of))
        self.engine, self.memory, self.records = Engine(), [], []
        self.other, self.finished = 0, False
        self.talk, self.grader = Talk(), Grader()
        self.graded: Optional[dict] = None  # the check in the last record of a question, and the time of the end of its answer
        self.graded_at = 0.0
        self.own_memory = False  # the memory comes from the file of the system, and not from the engine
        self.last_sample: Optional[float] = None
        self.last_answer: Optional[float] = None
        # with_server.py names the files before it empties them, so they can have the rows of an earlier try. The time of a
        # memory sample has whole seconds.
        self.since = (number(step.get("started")) or 0) - 1
        self.until = math.inf if self.server else (number(step.get("ended")) or math.inf) + 1  # the steps of a phase can share a file of profiles

    def new(self, t: object) -> bool:
        return number(t) is None or self.since <= t <= self.until

    @staticmethod
    def key_of(campaign: Path, step: dict) -> tuple:
        return step["id"], step.get("started"), files_of(campaign, step)

    def read(self, step: dict) -> bool:
        """Read what is new. False: a file started again, and the caller must make a new Step."""
        again, rows = self.tails["records"].read() if "records" in self.tails else (False, [])
        rows = scenarios_in(rows, step, self.began) if self.events else rows
        rows = [regraded(row, self.grades) for row in rows if self.answers or self.new(row.get("wall_end"))]  # a test goes on after a pause
        found = [record_of(row) for row in rows]
        records = [r for r in found if r]
        if again:  # with_server.py writes the records again at the end of the run
            if records[:len(self.records)] != self.records:
                return False
            records, self.other = records[len(self.records):], 0
        self.other += found.count(None)
        self.records += records
        for row, record in zip(rows, found):
            if record and record["kind"] == "question":
                self.graded, self.graded_at = check_of(row), record["t"] or 0.0
        again, rows = self.tails["memory"].read() if "memory" in self.tails else (False, [])
        points = [[row["t"], row["wired_gb"]] for row in rows
                  if number(row.get("t")) is not None and number(row.get("wired_gb")) is not None and self.new(row["t"])]
        if again or (points and self.memory and not self.own_memory):
            return False
        self.own_memory = self.own_memory or bool(points)
        self.memory += points
        again, rows = self.tails["sensors"].read() if "sensors" in self.tails else (False, [])
        if again:
            return False
        start, end = number(step.get("started")) or 0, number(step.get("ended")) or math.inf
        self.memory += [[row[0], row[4]] for row in rows if row and row[4] is not None and start <= row[0] <= end]
        again, samples = self.tails["engine_status"].read() if "engine_status" in self.tails else (False, [])
        if again:
            return False
        seen = len(self.engine.memory)
        for sample in samples:
            if self.new(sample["t"]):
                self.engine.add(sample)
                self.last_answer = sample["t"] if sample["requests"] is not None and sample["t"] is not None else self.last_answer
        if not self.own_memory:
            self.memory += self.engine.memory[seen:]
        for record in records:
            self.engine.record(record)
        again, texts = self.tails["text"].read() if "text" in self.tails else (False, [])
        if again:
            return False
        for row in texts:
            if number(row.get("t")) is not None and self.new(row["t"]):
                self.talk.add(row)
                self.grader.add(row)
        for sample in samples:  # after the text: each sample needs the text until its time
            if self.new(sample["t"]):
                self.talk.sample(sample)
        self.talk.record(self.records)
        if step.get("ended") and not self.finished:
            self.finished = True
            self.engine.finish(step["ended"])
        times = ([self.memory[-1][0]] if self.memory else []) + ([self.engine.last["t"]] if self.engine.last else [])
        self.last_sample = max(times) if times else None
        return True

    def fields(self, document: dict, step: dict) -> dict:
        return {**named(document, step), **self.found(step)}

    def found(self, step: dict) -> dict:
        return {"interval_s": self.engine.interval_s, "server": self.server, "engine": self.engine.live, "more_requests": self.engine.more_requests,
                "short_requests": self.engine.short_requests, "other_records": self.other,
                "questions": self.questions, **self.cases(step), "live_text": self.live_text,
                "live": None if step.get("ended") else self.talk.live, "check": self.check(step)}

    def cases(self, step: dict) -> dict:
        """The map of the scenarios of tool-eval-bench, and the scenario that the model does now."""
        own = [r for r in self.records if r["kind"] == "case" and r.get("question") is not None]
        name, last = next(reversed(self.began.items()), (None, None))
        total = number(field(step, "parts", "scenarios", "total")) if self.events else len(own)
        at = scenarios.number_of(name)
        now = None if step.get("ended") or not last or last["ended"] or at is None else {
            "question": at, "name": cut(last["title"], 120), "skill": scenarios.skill_of(last["category"])}
        return {"scenario": now, "skills": scenarios.skills(total, {r["question"]: r["skill"] for r in own}) if self.events or own else []}

    def check(self, step: dict) -> Optional[dict]:
        """The check of now, or the last one. The live text has it first. A record that came later replaces a check with no result,
        the check of another question, and a wrong result that does not say why when the record does."""
        now = self.grader.now
        if step.get("ended") or not now:
            return self.graded
        if not self.graded or self.graded_at <= self.grader.since:
            return now
        why = now["state"] == "wrong" and not now["reason"] and (self.graded["reason"] or self.graded["code"])
        return self.graded if now["state"] == "checking" or self.graded["question"] != now["question"] or why else now

    def lists(self) -> dict:
        return {"speed": self.engine.speed, "memory": self.memory, "records": self.records}


def named(document: dict, step: dict) -> dict:
    """What the index says about a step."""
    return {"id": step["id"], "title": step.get("title") or step["id"], "model_id": model_of(step.get("model_id")),
            "model": catalog.running(document.get("campaign"), model_of(step.get("model_id")), step.get("server_command")),
            "started": step.get("started"), "ended": step.get("ended"), "estimate_s": estimate(document, step),
            "plan": plan_of(step), "progress": progress_of(step)}


def opened(folder: Path, step: dict, look: Callable[[], object] = lambda: None) -> Step:
    """A Step with everything that its files have now."""
    for _ in range(3):
        one = Step(folder, step, look)
        if one.read(step):
            break
    return one


def aim(value: object) -> Optional[dict]:
    """The place of the page that a note points at, or None when it is not one that the page can look for. `rig note --at` writes it."""
    if not isinstance(value, dict):
        return None
    kind, name = value.get("kind"), value.get("id")
    place = {"kind": kind, "id": name}
    if kind in ("question", "chart"):  # they belong to one try of a test
        place.update(step=value.get("step"), started=number(value.get("started")))
        if kind == "chart":
            place["t"] = number(value.get("t"))
        known = name in NOTE_CHARTS if kind == "chart" else isinstance(name, int) and not isinstance(name, bool) and name > 0
        return place if known and isinstance(place["step"], str) and cut(place["step"]) == place["step"] and None not in place.values() else None
    if kind == "phase":
        return place if isinstance(name, str) and name and cut(name) == name else None
    return place if kind == "part" and isinstance(name, str) and name in ELEMENTS else None


class Notes:
    """What the agent of a campaign wrote for the page, the oldest first. `rig note` adds the lines."""

    def __init__(self, folder: Path):
        self.folder, self.tail, self.rows = folder, Tail(folder / state.NOTES, self.note), []

    @staticmethod
    def note(row: dict) -> Optional[dict]:
        text = cut(secret_filter.hide(no_paths(secret_filter.hide(row["text"])), strict=True), NOTE_MAX) if isinstance(row.get("text"), str) else None
        if number(row.get("t")) is None or not text or not text.strip():
            return None
        return {"t": row["t"], "agent": cut(row.get("agent"), 24), "text": text, "phase": cut(row.get("phase")), "at": aim(row.get("at"))}

    def read(self) -> list[dict]:
        again, new = self.tail.read()
        if again or new:
            self.rows = sorted([*([] if again else self.rows), *filter(None, new)], key=lambda row: row["t"])[-NOTES_KEEP:]
        return self.rows


class View:
    """What one browser sees. Without a campaign, it follows the live one. The caller locks: this class has no lock."""

    def __init__(self, campaign: Optional[str] = None):
        self.wanted, self.shown = campaign, campaign
        self.registry = Registry()
        self.step: Optional[Step] = None
        self.mac: Optional[Mac] = None
        self.notes: Optional[Notes] = None
        self.used: tuple = (None, None, 0.0)  # the step before the pause of now, what it used, and when to look again
        self.simple: dict = {}  # the parts that go as a whole when they change
        self.fields: Optional[dict] = None
        self.sent: dict = {}
        self.poll()

    def choose(self, found: list[tuple[Path, dict]], live: dict) -> Optional[tuple[Path, dict]]:
        """The campaign on the page stays there while it is live: two live campaigns must not take turns."""
        here = [one for one in found if one[1].get("campaign") == self.shown]
        if self.wanted or (here and live[self.shown]):
            return here[0] if here else None
        return next((one for one in found if live[one[1].get("campaign")]), found[0] if found else None)

    def poll(self) -> Optional[tuple[str, dict]]:
        found = self.registry.load()
        live = {d.get("campaign"): self.registry.live(d) for _, d in found}
        chosen = self.choose(found, live)
        folder, document = chosen or (None, None)
        before, was = self.shown, self.step
        self.shown = document.get("campaign") if document else self.wanted
        step = self.current(document) if document else None
        if not step:
            self.step = None
        elif before != self.shown or not self.step or self.step.key != Step.key_of(folder, step) or not self.step.read(step):
            self.step = opened(folder, step)
        now = time.time()
        path = inside(folder, field(document, "runner", "sensors")) if document and live[self.shown] else None
        other, old_mac = path != (self.mac and self.mac.tail.path), self.mac
        if other:
            self.mac = Mac(path) if path else None
        again, new_rows = self.mac.read() if self.mac and not other else (False, [])
        if (self.notes and self.notes.folder) != folder:
            self.notes = Notes(folder) if folder else None
        simple = {"notes": self.notes.read() if self.notes else [],
                  "campaigns": [entry(d, live[d.get("campaign")], f) for f, d in found], "next": following(found, live),
                  "finished": catalog.finished(),
                  "campaign": campaign_of(document, live[self.shown], folder) if document else None}
        running = self.step and document.get("current") == step["id"]
        simple["situation"] = (
            situation(document, live[self.shown], now, self.step.last_sample if running else None,
                      not running or self.step.engine.live, self.step.last_answer if running else None,
                      self.mac.chip() if self.mac else None) if document else
            {"key": "none", "title": "No campaign to show", "detail": "A campaign that uses tools/bench shows here when it starts.",
             "since": None, "until": None})
        if "pause" in simple["situation"]:
            simple["situation"]["pause"]["used"] = self.used_before(folder, document, simple["situation"]["pause"]["before"], now)
        simple["situation"]["asked"] = asked_for(document, live[self.shown], folder) if document else None
        fields = self.step.fields(document, step) if self.step else None
        change: dict = {k: v for k, v in simple.items() if v != self.simple.get(k)}
        if again or self.mac is not old_mac:
            change["mac"] = self.mac and self.mac.rows
        elif new_rows:
            change["mac_add"] = new_rows
        whole = self.step is not was or before != self.shown or not self.simple
        if self.step and not whole:
            talk = self.step.talk
            same = fields["live"] is not None and self.fields["live"] is not None and not talk.fresh
            part = {"fields": {k: v for k, v in fields.items() if v != self.fields.get(k) and not (k == "live" and same)},
                    "add": {k: rows[self.sent[k]:] for k, rows in self.step.lists().items() if len(rows) > self.sent[k]},
                    "requests": [[at, self.step.engine.requests[at]] for at in sorted(self.step.engine.changed)]}
            if same and talk.new:
                part["text"] = dict(talk.new)
            if any(part.values()):
                change["step"] = part
        self.simple, self.fields = simple, fields
        if self.step:
            self.step.engine.changed.clear()
            self.step.talk.sent()
            self.sent = {k: len(rows) for k, rows in self.step.lists().items()}
        if whole:
            return "snapshot", self.snapshot()
        return ("update", {"now": now, **change}) if change else None

    def used_before(self, folder: Path, document: dict, name: Optional[str], now: float) -> Optional[dict]:
        """what_used() of the step before a pause. It reads the files one time, and again later only when they had nothing."""
        step = next((s for s in document["steps"] if s["id"] == name), None) if name else None
        if not step:
            return None
        key, (known, found, again) = (folder, name, step.get("ended")), self.used
        if key != known or (found is None and now >= again):
            found = what_used(folder, step)
            self.used = (key, found, now + USED_AGAIN_S)
        return found

    @staticmethod
    def current(document: dict) -> Optional[dict]:
        """The step that runs, or the last one that ended."""
        for step in document["steps"]:
            if step["id"] == document.get("current"):
                return step
        return max((s for s in document["steps"] if s.get("ended")), key=lambda s: s["ended"], default=None)

    def snapshot(self) -> dict:
        """The data of the last poll. It reads no file."""
        step = {**self.fields, **self.step.lists(), "requests": self.step.engine.requests} if self.step else None
        return {"now": time.time(), **self.simple, "mac": self.mac and list(self.mac.rows), "step": step}


# Replay

def steps() -> list[dict]:
    """The campaigns, and their steps that have a file to show."""
    found = []
    for folder, document in Registry().load():
        phases = {p.get("id"): p.get("title") or p.get("id") for p in document["phases"]}
        with_data = [{"id": s["id"], "title": s.get("title") or s["id"], "phase": phases.get(s.get("phase"), s.get("phase")),
                      "status": s.get("status"), "started": s.get("started"), "ended": s.get("ended")}
                     for s in document["steps"] if any(path.is_file() for path in files_of(folder, s).values())]
        found.append({"id": document.get("campaign"), "title": document.get("title"), "steps": with_data})
    return found


# The text of a recording

def starts_in(path: Path) -> list[tuple[float, int, float]]:
    """(time, place in the file, question) of each answer. Only these lines are parsed, so a file of 20 MB takes some hundredths of a second."""
    found, place = [], 0
    try:
        with path.open("rb") as f:
            for line in f:
                if b'"kind": "start"' in line and line.endswith(b"\n"):  # a text has its quotation marks as \\", so it cannot have this
                    row = json.loads(line)
                    if number(row.get("t")) is not None and number(row.get("question")) is not None:
                        found.append((row["t"], place, row["question"]))
                place += len(line)
    except (OSError, ValueError):
        pass
    return found


def answers_from(path: Path, place: int) -> Iterator[dict]:
    """The answers from a place of starts_in(), one after the other: the rows of tools/bench/probe/live_text.py with the seconds from the
    start of the answer. An answer with no end did not come."""
    one, over, part, stream = None, False, 0, secret_filter.Stream()

    def put(text: str) -> None:
        if text:
            one["rows"].append([round(one["until"] - one["started"], 3), part, text])

    with path.open("rb") as f:
        f.seek(place)
        for line in f:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if not isinstance(row, dict) or number(row.get("t")) is None or not line.endswith(b"\n"):
                continue
            kind, value, t = row.get("kind"), row.get("value"), row["t"]
            if kind == "start" and number(row.get("question")) is not None:
                if one:
                    put(stream.end())
                    yield one
                one, over = {"question": row["question"], "started": t, "until": t, "ended": False, "read": [], "rows": []}, False
                part = 0
            elif not one or over or row.get("question") != one["question"]:  # after the end, the rows are of the check
                continue
            elif kind in ("think", "answer") and isinstance(value, str) and value:
                if part != (kind == "answer"):
                    put(stream.end())
                    part = int(kind == "answer")
                one["until"] = t
                put(stream.add(value))
            elif kind == "read" and isinstance(value, list) and len(value) == 3 and all(number(v) is not None for v in value):
                one["read"].append([round(t - one["started"], 3), *value])
            elif kind == "end":
                put(stream.end())
                one["until"], one["ended"], over = t, value is True, True
    if one:
        put(stream.end())
        yield one


def texts(campaign: Optional[str], step_id: Optional[str], t: float) -> Optional[dict]:
    """A part of the text of a recording: the answer of the time `t` and the ones after it, until TEXTS_KEEP. The part is good from `from` until
    `next`, and None is no limit. None when the step has no text."""
    for folder, document in Registry().load():
        step = next((s for s in document["steps"] if s["id"] == step_id), None)
        if document.get("campaign") != campaign or step is None:
            continue
        paths, since = files_of(folder, step), (number(step.get("started")) or 0) - 1  # the file keeps the text of an earlier try
        starts = [one for one in starts_in(paths["text"]) if one[0] >= since] if "text" in paths else []
        if not starts:
            return None
        first = max(0, sum(one[0] <= t for one in starts) - 1)
        asked = {row["question"]: row.get("text") for row in questions_of(paths.get("questions"))}
        tries, size = [], 0
        for one in answers_from(paths["text"], starts[first][1]):
            tries.append({**one, "text": asked.get(one["question"])})
            size += len(tries[-1]["text"] or "") + sum(len(row[2]) for row in one["rows"])
            if size >= TEXTS_KEEP:
                break
        after = first + len(tries)
        return {"from": starts[first][0] if first else None, "next": starts[after][0] if after < len(starts) else None, "tries": tries}
    return None


def thinking_in(path: Optional[Path], wanted: int) -> Optional[str]:
    """The thinking of the last answer of a question that came to its end."""
    for _, place, asked in reversed(starts_in(path) if path else []):
        if asked == wanted:
            one = next(answers_from(path, place))
            if one["ended"]:
                return "".join(value for _, part, value in one["rows"] if part == 0) or None
    return None


def scenario_texts(paths: dict[str, Path], step: dict, wanted: int) -> Optional[dict]:
    """The texts of one scenario of tool-eval-bench, or None when it has no result yet."""
    path = paths.get("events") or paths.get("records")
    rows = Tail(path).read()[1] if path else []
    rows = scenarios_in(rows, step) if "events" in paths else rows
    row = next((row for row in reversed(rows) if row.get("benchmark") == "tool-eval-bench" and scenarios.number_of(row.get("case_id")) == wanted), None)
    if row is None:
        return None
    known, found = record_of(row), scenarios.texts(row)
    return {"name": known["name"], "skill": known["skill"], **found, "did": no_paths(found["did"]) if isinstance(found["did"], str) else None}


def question(campaign: Optional[str], step_id: Optional[str], wanted: int) -> Optional[dict]:
    """The texts of one question of a quality test and of its answer, or None when the step does not have it."""
    for folder, document in Registry().load():
        step = next((s for s in document["steps"] if s["id"] == step_id), None)
        if document.get("campaign") != campaign or step is None:
            continue
        paths = files_of(folder, step)
        asked = next((row for row in questions_of(paths.get("questions")) if row["question"] == wanted), None)
        if "answers" not in paths:
            scenario = scenario_texts(paths, step, wanted)
            return scenario and {"question": wanted, "scenario": scenario}
        rows = Tail(paths["answers"]).read()[1]
        row = next((regraded(row, grades_in(paths.get("regraded"))) for row in reversed(rows) if row.get("question_num") == wanted), None)
        if asked is None and row is None:
            return None
        texts = {"text": (asked or {}).get("text"), **{name: (row or {}).get(key) for name, key in (
            ("answer", "raw_response"), ("expected", "expected_answer"), ("extracted", "extracted_answer"),
            ("reason", "grade_reason"), ("error", "error"))}}
        texts = {name: None if value is None else str(value) for name, value in texts.items()}
        return {"question": wanted, **{name: no_paths(value) if value and name in ("reason", "error") else value for name, value in texts.items()},
                "thinking": thinking_in(paths.get("text"), wanted) if row else None,
                "check": check_of(row) if row and isinstance(row.get("grade_detail"), dict) else None}
    return None


def campaign_state(campaign: Optional[str]) -> Optional[dict]:
    """The campaign and its steps now, for a page that shows a recording."""
    registry = Registry()
    found = registry.load()
    folder, document = next((one for one in found if one[1].get("campaign") == campaign), (None, None))
    if campaign is None or document is None:
        return None
    return {"now": time.time(), "campaigns": [entry(d, registry.live(d), f) for f, d in found],
            "campaign": campaign_of(document, registry.live(document), folder), "notes": Notes(folder).read()}


VERSION = hashlib.sha256(Path(__file__).read_bytes() + Path(scenarios.__file__).read_bytes()).hexdigest()  # another reader can find other things in the same files


def kept() -> Path:
    """The folder of the recordings that were read before. It can be deleted: the service makes each file again."""
    moved = os.environ.get("BENCH_REGISTRY")
    return Path(moved).with_name("rig-live-cache") if moved else Path.home() / ".cache/rig-live"


def mark_of(folder: Path, step: dict) -> list:
    """It changes when the data of a recording can change. It has no path: a copy of the campaign keeps the size and the time of each file."""
    files = {}
    for name, path in files_of(folder, step).items():
        try:
            info = path.stat()
        except OSError:
            continue
        files[name] = [info.st_size, info.st_mtime_ns]
    return [VERSION, step.get("started"), step["ended"], files]


def stored(path: Path, mark: list) -> Optional[dict]:
    try:
        found = json.loads(gzip.decompress(path.read_bytes()))
        return found["data"] if found["mark"] == mark else None
    except (OSError, EOFError, ValueError, KeyError, TypeError, zlib.error):
        return None


def store(path: Path, mark: list, data: dict) -> None:
    """A recording that cannot be stored is read again the next time."""
    new = path.with_suffix(f".{os.getpid()}-{threading.get_ident()}")
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with open(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
            f.write(gzip.compress(json.dumps({"mark": mark, "data": data}).encode(), 6))
        os.replace(new, path)
    except OSError:
        pass


def recording(document: dict, folder: Path, step: dict, reading: Callable[[], ContextManager]) -> dict:
    """What the files of a step have. A step that ended is read one time, and then its data is in kept()."""
    def read(look: Callable[[], object]) -> tuple[dict, bool]:
        one = opened(folder, step, look)
        return {**one.found(step), **one.lists(), "requests": one.engine.requests}, not any(tail.failed for tail in one.tails.values())

    if not step.get("ended"):
        with reading() as look:
            return read(look)[0]
    path = kept() / f"{hashlib.sha256(json.dumps([document.get('campaign'), step['id']]).encode()).hexdigest()[:32]}.json.gz"
    mark = mark_of(folder, step)  # before the reading, so a file that changes during it is read again
    data = stored(path, mark)
    if data is None:
        with reading() as look:
            data = stored(path, mark)  # another page can have asked for the same recording
            if data is None:
                data, whole = read(look)
                if whole:
                    store(path, mark, data)
    return data


def replay(campaign: Optional[str], step_id: Optional[str],
           reading: Callable[[], ContextManager] = lambda: nullcontext(lambda: None)) -> Optional[dict]:
    """A step in the format of a snapshot, or None when the index does not have it. `reading` is open while the files are read, and
    gives the `look` of Step."""
    registry = Registry()
    found = registry.load()
    for folder, document in found:
        step = next((s for s in document["steps"] if s["id"] == step_id), None)
        if document.get("campaign") != campaign or step is None:
            continue
        data = recording(document, folder, step, reading)
        return {"now": time.time(), "campaigns": [entry(d, registry.live(d), f) for f, d in found],
                "finished": catalog.finished(),
                "campaign": campaign_of(document, registry.live(document), folder), "situation": None, "mac": sensors_in(folder, step),
                "notes": Notes(folder).read(),
                "step": {**named(document, step), **data, "texts": bool((text := files_of(folder, step).get("text")) and text.is_file())}}
    return None
