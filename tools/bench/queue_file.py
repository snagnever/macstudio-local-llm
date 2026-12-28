"""Read a queue file of run_queue.py: its lines, and the titles of the phases and the steps. Python 3.9 and no dependency.

The live page of the rig uses it too, to show the queues that did not start.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

TITLE = re.compile(r"#:\s*(\S+)(?:\s+(\S+))?\s*\|\s*(\S.*?)\s*")


class BadQueue(Exception):
    pass


@dataclass
class Queue:
    lines: list[tuple[str, str, str]] = field(default_factory=list)  # phase, step ("<phase>-<id>"), command
    phase_titles: dict[str, str] = field(default_factory=dict)
    step_titles: dict[str, str] = field(default_factory=dict)


def read_queue(path: Path) -> Queue:
    queue, seen, titles = Queue(), set(), []
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if raw.lstrip().startswith("#:"):
            title = TITLE.fullmatch(raw.strip())
            if not title:
                raise BadQueue(f"line {number} of {path} is not #: <phase> [<id>] | <title>")
            titles.append((number, *title.groups()))
            continue
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        parts = raw.split(None, 2)
        if len(parts) != 3 or not all(re.fullmatch(r"[A-Za-z0-9._-]+", p) for p in parts[:2]):
            raise BadQueue(f"line {number} of {path} is not <phase> <id> <command>")
        name = f"{parts[0]}-{parts[1]}"
        if name in seen:
            raise BadQueue(f"line {number} of {path}: {name} is there twice")
        seen.add(name)
        queue.lines.append((parts[0], name, parts[2]))
    phases = {phase for phase, _, _ in queue.lines}
    for number, phase, step, title in titles:
        if phase not in phases or (step and f"{phase}-{step}" not in seen):
            raise BadQueue(f"line {number} of {path}: no line of the queue has {phase} {step or ''}".rstrip())
        if step:
            queue.step_titles[f"{phase}-{step}"] = title
        else:
            queue.phase_titles[phase] = title
    return queue
