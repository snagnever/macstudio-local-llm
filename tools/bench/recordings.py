"""Keep a copy of the files that the live page plays, outside of every worktree. Python 3.9 (the rig's) and no dependency.

Git ignores the logs/ of a campaign, so `git worktree remove` deletes them with no warning, and a recording needs them. The copy is
~/.local/share/rig-recordings/<campaign>/ (state.recordings()). It has the same folders as bench/<campaign>/, with only the
campaign.yaml, the run index and the files that the index names for each step that ended.

run_queue.py and with_server.py save after each step. `rig release` and `rig save` do it for a worktree with older tools.
The sensors are one file for the whole queue, so the copy has the rows of each step in logs/sensors/<step>.jsonl.
The notes of the agent (`rig note`) are one file for the campaign, with the notes of each worktree.
Only the disk-cleanup skill deletes a copy.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Iterable, Iterator

import state

ENDED = ("ok", "failed", "interrupted")


def files_of(campaign: Path, step: dict) -> Iterator[Path]:
    """The files of a step, relative to the campaign. A file outside of the campaign is left out, also through a link."""
    files = step.get("files") or {}
    found = [campaign / str(path) for path in files.values() if path]
    found += filter(None, [state.profile_path(campaign, step)])
    if not files.get("answers") and step.get("run"):  # an older index does not name them (rig-live/reader.py)
        found += (campaign / "logs" / f"{step['run']}-answers").glob("*.jsonl")
    found += [path.with_name(f"{path.stem}_questions.json") for path in found if path.suffix == ".jsonl"]
    if files.get("records"):  # the corrected grades, when an answer was graded again
        records = campaign / str(files["records"])
        found.append(records.parent / "regraded" / records.name)
    for path in found:
        try:
            relative = Path(os.path.normpath(path)).relative_to(campaign)
            path.resolve().relative_to(campaign)
        except ValueError:
            continue
        if path.is_file():
            yield relative


def clone(source: Path, target: Path) -> None:
    """A copy with the times of the source. On APFS the two share their blocks, so it is immediate and needs no more disk."""
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(f"{target.name}.{os.getpid()}.part")
    try:
        if sys.platform != "darwin" or subprocess.run(["/bin/cp", "-c", "-p", str(source), str(part)], capture_output=True).returncode:
            shutil.copy2(source, part)
        os.replace(part, target)
    finally:
        part.unlink(missing_ok=True)


def save_sensors(campaign: Path, copy: Path, steps: Iterable[dict]) -> None:
    """Cut the file of the queue in the time of each step. Rows that were kept stay when the file has none for that step now."""
    source, waits = campaign / state.SENSORS, []
    for step in steps:
        path = state.sensors_path(copy, step["id"])
        if path and step.get("started") and step.get("ended") and not (path.exists() and path.stat().st_mtime >= step["ended"]):
            waits.append((step["started"], step["ended"], path, []))
    if not waits or not source.is_file():
        return
    with source.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                t = json.loads(line)["t"]
                for start, end, _, rows in waits:
                    if start <= t <= end:
                        rows.append(line)
            except (ValueError, KeyError, TypeError):  # a line that is not complete
                continue
    for *_, path, rows in waits:
        if rows:
            path.parent.mkdir(parents=True, exist_ok=True)
            part = path.with_name(f"{path.name}.{os.getpid()}.part")
            part.write_text("".join(rows), encoding="utf-8")
            os.replace(part, path)


def save_notes(campaign: Path, copy: Path) -> None:
    """The notes of the agent, from each worktree. A line that is not complete is left out."""
    source, target, rows = campaign / state.NOTES, copy / state.NOTES, {}
    if not source.exists():
        return
    with state.State(copy).locked():  # `rig notes --delete` changes the two files with this lock
        for path in (target, source):
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if path.exists() else ():
                try:
                    row = json.loads(line)
                    rows[float(row["t"]), str(row["text"])] = line
                except (ValueError, KeyError, TypeError):
                    continue
        text = "".join(f"{rows[key]}\n" for key in sorted(rows))
        if text and not (target.exists() and target.read_text(encoding="utf-8") == text):
            target.parent.mkdir(parents=True, exist_ok=True)
            part = target.with_name(f"{target.name}.{os.getpid()}.part")
            part.write_text(text, encoding="utf-8")
            os.replace(part, target)


def same(source: Path, target: Path) -> bool:
    try:
        a, b = source.stat(), target.stat()
    except FileNotFoundError:
        return False
    return a.st_size == b.st_size and abs(a.st_mtime - b.st_mtime) < 0.01


def save(campaign: Path) -> int:
    """Copy the steps that ended, and return how many steps the copy has. It raises OSError or ValueError.

    The copy keeps what the campaign does not have now: a step of another worktree, the earlier try of a step that runs again,
    and a log that somebody deleted."""
    campaign = Path(campaign).resolve()
    document = json.loads((campaign / "logs/state.json").read_text(encoding="utf-8"))
    if not state.valid(document):
        raise ValueError(f"not a run index: {campaign / 'logs/state.json'}")
    ended = {s["id"]: s for s in document["steps"] if s.get("status") in ENDED}
    copy = state.State(state.recordings() / campaign.name)
    if not ended:
        return len(copy.read()["steps"]) if copy.path.exists() else 0
    for path in {Path("campaign.yaml"), *(path for step in ended.values() for path in files_of(campaign, step))}:
        if (campaign / path).is_file() and not same(campaign / path, copy.campaign / path):
            clone(campaign / path, copy.campaign / path)
    for name, keep in (("sensors", lambda: save_sensors(campaign, copy.campaign, ended.values())), ("notes", lambda: save_notes(campaign, copy.campaign))):
        try:
            keep()
        except OSError as error:  # the recording is worth more than these
            state.say(f"the {name} are not in the recording: {error!r}")
    with copy.locked():  # the index is last, so it names only files that are there
        old = copy.read()
        steps = [ended.pop(s["id"], s) for s in old["steps"]] + list(ended.values())
        phases = {p["id"]: p for p in old["phases"] + document["phases"]}
        used = {s.get("phase") for s in steps}
        pauses = {p["started"]: p for p in [*(old.get("pauses") or []), *(document.get("pauses") or [])]  # of each worktree
                  if isinstance(p, dict) and isinstance(p.get("started"), (int, float))}
        state.write_json(copy.path, {**document, **({"pauses": sorted(pauses.values(), key=lambda p: p["started"])} if pauses else {}),
                                     "current": None, "steps": steps,
                                     "phases": [p for p in phases.values() if p["id"] in used]})
    return len(steps)


def try_save(campaign: Path) -> None:
    """For the queue: a copy that fails prints one line and never stops a measurement."""
    try:
        save(campaign)
    except Exception as error:
        state.say(f"the recording is not saved, and the campaign goes on. Run rig save later: {error!r}")
