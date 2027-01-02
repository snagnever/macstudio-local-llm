#!/usr/bin/env python3
"""Write and read the run index of a campaign, logs/state.json. Python 3.9 (the rig's) and no dependency.

usage: state.py part --key KEY [--plan A,B,C] [--current A] [--done N] [--resumes]
       state.py file --key KEY PATH

part   say which part of the step runs, for example a scenario or a session. An empty --current ends the current part.
       --resumes: a new start keeps the --done parts, so rig pause can interrupt the step after one more. Give it in each call
file   add a file of the campaign to the step

The index says what runs now and where each file is. It holds no measurement. run_queue.py writes the queue, the phases and the
steps; with_server.py writes the stage and the files of a step; the probes write the parts. They give BENCH_STATE (the path of
the index) and BENCH_STEP (the id of the step) to the commands that they start. Without them, this command does nothing.

~/.local/state/rig-campaigns/<campaign>.json (or BENCH_REGISTRY) points to the index of the last worktree that ran a campaign.

A failure here never stops a measurement: it prints one line, and the next write has the lost change too.
Exit 64 usage, 0 in every other case.
"""
from __future__ import annotations

import argparse
import copy
import fcntl
import json
import os
import re
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Callable, Iterator, Optional

SCHEMA = 1
LOCK_WAIT_S = 1.0
KEEP = object()  # "do not change this field". None is a value
FINISHED = ("stopped", "done")


def say(text: str) -> None:
    """One line on stderr. A full disk breaks the index and the log together, so this raises nothing. It does not use
    sys.stderr: a write that failed there stays in its buffer, and python3 then ends with exit 120."""
    try:
        os.write(2, f"state: {text}\n".encode())
    except OSError:
        pass


def process_start(pid: int) -> Optional[str]:
    """The start time of a process, the same text for every reader: ps writes it in the language and the zone of the caller."""
    done = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True,
                          env={**os.environ, "LC_ALL": "C", "TZ": "UTC"})
    return done.stdout.strip() or None


def alive(document: dict) -> bool:
    """False when the runner ended, or died and could not write it. The start time shows a pid that has a new owner."""
    runner, activity = document.get("runner") or {}, document.get("activity") or {}
    if not runner.get("pid") or runner.get("ended") or activity.get("kind") in FINISHED:
        return False
    start = process_start(runner["pid"])
    return start is not None and start == runner.get("pid_started")


def registry() -> Path:
    return Path(os.environ.get("BENCH_REGISTRY") or Path.home() / ".local/state/rig-campaigns")


def recordings() -> Path:
    """The copies that recordings.py keeps after a worktree is gone. A test that moves the registry moves them too."""
    moved = os.environ.get("BENCH_REGISTRY")
    return Path(moved).with_name("rig-recordings") if moved else Path.home() / ".local/share/rig-recordings"


SENSORS = "logs/queue-sensors.jsonl"  # run_queue.py writes it in the folder of the campaign

NOTES = "logs/notes.jsonl"  # what the agent of the campaign writes for the live page (`rig note`)


def sensors_path(copy: Path, step: str) -> Optional[Path]:
    """The sensors of a step in the copy of its campaign (recordings.py). A step whose name is no file name has none."""
    return copy / "logs/sensors" / f"{step}.jsonl" if re.fullmatch(r"\w[\w.+-]*", str(step)) else None


def has_server(step: dict) -> bool:
    """with_server.py writes its stage, its command and its files in the index. A program that the queue runs alone has only the output of its line."""
    return bool(step.get("stage") or step.get("run") or step.get("server_command") or set(step.get("files") or {}) - {"line_log"})


@lru_cache(maxsize=1024)
def profile_ends(path: str, *_mark: int) -> tuple[float, ...]:
    """The end of each run in a file of decode-profile (Splash) or of predictions. The first line tells if it is one. `_mark` changes when the file does."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            first = f.readline()
            if not re.search(r'"record_type": "(profile|predictions)"', first):
                return ()
            return tuple(float(json.loads(line)["wall_end"]) for line in (first, *f) if line.endswith("\n"))
    except (OSError, ValueError, KeyError, TypeError):
        return ()


def profile_path(campaign: Path, step: dict) -> Optional[Path]:
    """The file in results/ with the runs of decode-profile, or with the predictions, in the time of this step. The index does not name it, because no
    with_server.py runs. The steps of a phase can share one file."""
    start, end = step.get("started"), step.get("ended")
    if not isinstance(start, (int, float)) or has_server(step):
        return None
    for path in sorted((campaign / "results").glob("*.jsonl")):
        try:
            info = path.stat()
        except OSError:
            continue
        if not path.is_symlink() and info.st_mtime >= start and any(start <= t and (end is None or t <= end + 1) for t in profile_ends(str(path), info.st_ino, info.st_size, info.st_mtime_ns)):
            return path
    return None


def valid(document: object) -> bool:
    return (isinstance(document, dict) and document.get("schema") == SCHEMA
            and isinstance(document.get("steps"), list) and isinstance(document.get("phases"), list))


def read_all() -> list[dict]:
    """The index of each campaign in the registry. An index that is gone or not readable is left out."""
    found = []
    for pointer in sorted(registry().glob("*.json")):
        try:
            document = json.loads(Path(json.loads(pointer.read_text())["state"]).read_text())
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if valid(document):
            found.append(document)
    return found


def logs_of(campaign: str) -> Optional[Path]:
    """The logs/ of the last worktree that ran this campaign, or None."""
    try:
        return Path(json.loads((registry() / f"{campaign}.json").read_text())["state"]).parent
    except (OSError, ValueError, KeyError, TypeError):
        return None


def text_of(campaign: Path, key: str) -> Optional[str]:
    """One field of campaign.yaml with its value on one line, read as text: the rig's python3 has no YAML library."""
    try:
        text = re.search(rf"^{key}:[ \t]*(\S.*?)[ \t]*$", (campaign / "campaign.yaml").read_text(encoding="utf-8"), re.M).group(1)
        if text[0] == '"':
            return str(json.loads(text))
        if text[0] == "'" and text[-1] == "'":
            return text[1:-1].replace("''", "'")
        return None if text[0] in ">|" or text == "null" else text
    except (OSError, ValueError, AttributeError):
        return None


def title_of(campaign: Path) -> str:
    return text_of(campaign, "title") or campaign.name


def write_json(path: Path, data: dict) -> None:
    """A reader sees the old file or the new one, never a part."""
    part = path.with_name(f"{path.name}.{os.getpid()}.part")
    part.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(part, path)


def new_step(step_id: str) -> dict:
    return {"id": step_id, "phase": None, "title": None, "status": "pending", "stage": None, "stage_since": None,
            "started": None, "ended": None, "exit_code": None, "run": None, "model_id": None, "server_command": None, "parts_total": None,
            "parts": {}, "files": {}}


def find_step(document: dict, step_id: str) -> dict:
    for step in document["steps"]:
        if step["id"] == step_id:
            return step
    document["steps"].append(new_step(step_id))
    return document["steps"][-1]


def activity_of(kind: str, until: Optional[float] = None, reason: Optional[str] = None) -> dict:
    return {"kind": kind, "since": time.time(), "until": until, "reason": reason}


class State:
    """The index of one campaign. No method raises an exception: a measurement must not end because of its index."""

    def __init__(self, campaign: Path):
        self.campaign = Path(campaign).resolve()
        self.path = self.campaign / "logs" / "state.json"
        self.me: Optional[tuple] = None  # (pid, start time) after start_runner
        self.start: Optional[Callable[[dict], None]] = None
        self.pending: list[Callable[[dict], None]] = []
        self.mutex = threading.Lock()  # the sampler of with_server.py is a thread
        self.failed = False

    def apply(self, change: Callable[[dict], None]) -> bool:
        """Write this change, after the ones that could not be written before. False when they still wait."""
        self.pending.append(change)
        return self.flush()

    def flush(self) -> bool:
        if not self.pending:
            return True
        try:
            with self.locked():
                todo = list(self.pending)
                document = self.read()
                if self.start and not document["runner"]:  # a new file starts from the runner
                    document = self.changed(document, self.start)
                for change in todo:
                    document = self.changed(document, change)
                document["updated"] = time.time()
                write_json(self.path, document)
                del self.pending[:len(todo)]
            self.failed = False
            return True
        except Exception as error:
            first, self.failed = not self.failed, True
            if first:
                say(f"the run index is not written, and the campaign goes on: {error!r}")
            return False

    @contextmanager
    def locked(self) -> Iterator[None]:
        end = time.monotonic() + LOCK_WAIT_S
        if not self.mutex.acquire(timeout=LOCK_WAIT_S):
            raise TimeoutError("another thread writes")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with (self.path.parent / "state.lock").open("a") as f:  # its end frees the lock
                while True:
                    try:
                        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        break
                    except BlockingIOError:
                        if time.monotonic() >= end:
                            raise TimeoutError(f"state.lock is held for more than {LOCK_WAIT_S:g} s") from None
                        time.sleep(0.02)
                yield
        finally:
            self.mutex.release()

    def read(self) -> dict:
        try:
            document = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            document = None
        except ValueError:
            document = "broken"
        if valid(document):
            return document
        if document is not None:
            aside = self.path.with_name(f"state.json.bad-{time.time():.3f}")
            os.replace(self.path, aside)
            say(f"state.json is not an index: moved to {aside.name}")
        return {"schema": SCHEMA, "campaign": self.campaign.name, "title": title_of(self.campaign), "updated": None,
                "runner": None, "activity": None, "current": None, "phases": [], "steps": []}

    def changed(self, document: dict, change: Callable[[dict], None]) -> dict:
        """The document with the change, or the same document when the change is wrong."""
        try:
            new = copy.deepcopy(document)
            change(new)
            json.dumps(new)
            return new
        except Exception as error:
            say(f"a change of the run index is lost: {error!r}")
            return document

    def mine(self, document: dict) -> bool:
        runner = document["runner"] or {}
        return self.me is not None and self.me == (runner.get("pid"), runner.get("pid_started")) and not runner.get("ended")

    def start_runner(self, kind: str, file: Optional[str], prepare: Optional[Callable[[dict], None]] = None) -> None:
        """Take the runner and the activity, unless another live process has them. `prepare` adds the phases and the steps."""
        try:
            self.me = (os.getpid(), process_start(os.getpid()))
        except Exception as error:
            say(f"the start time of this process is not known: {error!r}")
            self.me = (os.getpid(), None)
        runner = {"kind": kind, "file": file, "pid": self.me[0], "pid_started": self.me[1], "started": time.time(), "ended": None,
                  "can_pause": kind == "queue",         # it reads logs/PAUSE (run_queue.py)
                  "pauses_at_part": kind == "queue"}    # also the request to wait only for the answer in progress
        activity = activity_of("check")

        def change(document: dict) -> None:
            if not self.mine(document) and alive(document):
                return
            document.update(title=title_of(self.campaign), runner=dict(runner), activity=dict(activity), current=None)
            for step in document["steps"]:
                if step["status"] == "running":  # its runner was killed
                    step.update(status="interrupted", stage=None, stage_since=None)
            if prepare:
                prepare(document)

        self.apply(change)
        self.start = change
        try:
            registry().mkdir(parents=True, exist_ok=True)
            write_json(registry() / f"{self.campaign.name}.json", {
                "schema": SCHEMA, "campaign": self.campaign.name, "state": str(self.path), "updated": time.time()})
        except Exception as error:
            say(f"the registry does not have this campaign: {error!r}")

    def end_runner(self, kind: str, reason: Optional[str] = None) -> None:
        now, activity = time.time(), activity_of(kind, reason=reason)

        def change(document: dict) -> None:
            if self.mine(document):
                document["runner"]["ended"] = now
                document.update(activity=activity, current=None)

        self.apply(change)

    def activity(self, kind: str, until: Optional[float] = None, **more) -> None:
        """`more`: for a wait between two steps, `next` (the step after it), `limit_c` (the chip must be cooler than this at its end)
        and `since`, when the wait started before this call."""
        activity = {**activity_of(kind, until), **more}
        self.apply(lambda document: document.update(activity=activity) if self.mine(document) else None)

    def begin_pause(self, requested: Optional[float], following: Optional[str], interrupted: bool) -> None:
        """A person uses the rig from now on. `requested`: when they asked. `following`: the step after the pause, and `interrupted`
        says that the pause ended an earlier try of it. The list `pauses` stays for the next queues and in the recording."""
        activity = activity_of("paused")
        pause = {"requested": requested, "started": activity["since"], "ended": None, "next": following, "interrupted": interrupted}

        def change(document: dict) -> None:
            if self.mine(document):
                document.update(activity=activity, pauses=[*document.get("pauses", []), pause])

        self.apply(change)

    def end_pause(self) -> None:
        """A pause whose queue died before this call has no end: nothing says when the person finished."""
        now = time.time()

        def change(document: dict) -> None:
            if self.mine(document) and document.get("pauses") and document["pauses"][-1]["ended"] is None:
                document["pauses"][-1]["ended"] = now

        self.apply(change)

    def begin_step(self, step_id: str, phase: Optional[str] = None, title: Optional[str] = None,
                   files: Optional[dict] = None) -> None:
        """Start a step with nothing of an earlier try."""
        now, activity = time.time(), activity_of("step")

        def change(document: dict) -> None:
            step = find_step(document, step_id)
            step.clear()
            step.update(new_step(step_id), phase=phase, title=title, status="running", started=now, files=dict(files or {}))
            if self.mine(document):
                document.update(activity=activity, current=step_id)

        self.apply(change)

    def end_step(self, step_id: str, code: Optional[int]) -> None:
        """No code: a signal ended the runner, and the step must run again."""
        now, status = time.time(), "interrupted" if code is None else "failed" if code else "ok"

        def change(document: dict) -> None:
            find_step(document, step_id).update(status=status, exit_code=code, ended=now, stage=None, stage_since=None)
            if self.mine(document):
                document["current"] = None

        self.apply(change)

    def step(self, step_id: str, **fields) -> None:
        """Change these fields. `files` adds to the files that the step has. A stage gets its start time."""
        files = {k: str(v) for k, v in (fields.pop("files", None) or {}).items()}
        if "stage" in fields:
            fields["stage_since"] = time.time() if fields["stage"] else None

        def change(document: dict) -> None:
            step = find_step(document, step_id)
            step.update(fields)
            step["files"].update(files)

        self.apply(change)

    def part(self, step_id: str, key: str, plan=KEEP, current=KEEP, done=KEEP, total=KEEP, resumes: bool = False) -> None:
        """`resumes`: a new start of the command keeps the `done` parts, so a pause can interrupt it between two of them. Say it in
        each call: a call without it takes it back."""
        fields = {k: v for k, v in (("plan", plan), ("current", current), ("done", done), ("total", total)) if v is not KEEP}

        def change(document: dict) -> None:
            part = find_step(document, step_id)["parts"].setdefault(key, {"plan": [], "done": 0, "current": None})
            part.pop("resumes", None)
            part.update(fields, **({"resumes": True} if resumes else {}))

        self.apply(change)


_from_env: dict[str, State] = {}  # one State per index, so a change that failed goes with the next one


def from_env() -> Optional[tuple[State, str]]:
    """The index and the step that run_queue.py or with_server.py gave to this process."""
    path, step_id = os.environ.get("BENCH_STATE"), os.environ.get("BENCH_STEP")
    if not path or not step_id:
        return None
    if path not in _from_env:
        _from_env[path] = State(Path(path).parent.parent)
    return _from_env[path], step_id


def goes_on(step: dict) -> bool:
    """An interruption of this step loses only the answer in progress: each of its parts says so (State.part)."""
    parts = step.get("parts")
    return isinstance(parts, dict) and bool(parts) and all(isinstance(p, dict) and p.get("resumes") is True for p in parts.values())


def kept_answers(step: dict) -> dict[str, int]:
    """{part: its number of answers} of a step that keeps them after an interruption, else {}. A finished part is left out: the line
    then ends by itself."""
    if not goes_on(step):
        return {}
    return {key: p["done"] for key, p in step["parts"].items()
            if isinstance(p.get("done"), int) and not (isinstance(p.get("total"), int) and 0 < p["total"] <= p["done"])}


def pause_request(logs: Path) -> Optional[tuple[str, float]]:
    """(word, time) of the request in logs/PAUSE, or None: "part" after the answer in progress, "now" at once, "line" after the
    current line, also for every other word. `rig pause --now` can change the word later, and the birth time of the file stays."""
    file = logs / "PAUSE"
    try:
        word, info = file.read_text().strip(), file.stat()
    except FileNotFoundError:
        return None
    return word if word in ("now", "part") else "line", getattr(info, "st_birthtime", info.st_mtime)  # Linux has no birth time


def pause_point(document: dict, word: str) -> str:
    """Where a pause that a person asked for starts, for this word of logs/PAUSE. "soon": the queue does not wait for a test. "answer":
    after the answer in progress. "step": after the step. "older": after the step too, because the queue does not know the word "part".
    "unknown": after the answer or the step, because the step did not announce a part yet."""
    step = next((s for s in document["steps"] if s["id"] == document.get("current")), None)
    if word == "now" or not step:
        return "soon"
    if word != "part":
        return "step"
    if not (document.get("runner") or {}).get("pauses_at_part"):
        return "older"
    return "answer" if kept_answers(step) else "step" if step.get("parts") else "unknown"


def announce(key: str, plan=KEEP, current=KEEP, done=KEEP, total=KEEP, resumes: bool = False) -> None:
    """Say which part of the step runs. Without a campaign it does nothing."""
    try:
        here = from_env()
        if here:
            here[0].part(here[1], key, plan, current, done, total, resumes)
    except Exception as error:
        say(f"the part is not announced: {error!r}")


def inside(campaign: Path, path: Path) -> Optional[str]:
    """The path relative to the campaign, or None."""
    for candidate in (Path(os.path.abspath(path)), path.resolve()):
        try:
            return str(candidate.relative_to(campaign))
        except ValueError:
            continue
    return None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("part")
    p.add_argument("--key", required=True)
    p.add_argument("--plan", type=lambda text: [name for name in text.split(",") if name], default=KEEP)
    p.add_argument("--current", type=lambda text: text or None, default=KEEP)
    p.add_argument("--done", type=int, default=KEEP)
    p.add_argument("--resumes", action="store_true")
    p = commands.add_parser("file")
    p.add_argument("--key", required=True)
    p.add_argument("path", type=Path)
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return 64 if stop.code else 0
    here = from_env()
    if not here:
        return 0
    if args.command == "part":
        announce(args.key, args.plan, args.current, args.done, resumes=args.resumes)
        return 0
    path = inside(here[0].campaign, args.path)
    if path is None:
        print(f"state: not a file of the campaign: {args.path}", file=sys.stderr)
        return 64
    here[0].step(here[1], files={args.key: path})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
