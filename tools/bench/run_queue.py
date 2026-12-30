#!/usr/bin/env python3
"""Run the lines of a queue file one at a time, and go on where it stopped. Python 3.9 (the rig's) and no dependency.

usage: run_queue.py --campaign DIR QUEUE_FILE [--dry-run]
       [--idle-min 10] [--gap-s 120] [--disk-min 150] [--swap-max 2] [--wired-max 118] [--at-end COMMAND]
       [--no-sensors]

A line of the file is "<phase> <id> <command>", and # starts a comment line. The command runs with bash in DIR and must stop
its own server: with_server.py does. Its output goes to logs/lines/<phase>-<id>.log and its exit code to
logs/done/<phase>-<id>. A line with that file does not run again: delete the file to repeat the line. A failed line does not
stop the queue. The command gets BENCH_STATE and BENCH_STEP, so its tools can add to the run index (state.py).

"#: <phase> | <title>" gives a phase its title, and "#: <phase> <id> | <title>" a step. logs/state.json has them, with the
state of each step and what the queue does now. An older version of this script reads these lines as comments.
The queue saves the temperature of the chip, the use of the GPU and the CPU, and the wired memory every 5 s in
logs/queue-sensors.jsonl, also while a line runs: the live page shows them. It runs macmon for that, and nobody measured what macmon
costs a speed test. --no-sensors turns it off.
After each line, the files that the live page plays go to ~/.local/share/rig-recordings/<campaign>/ (recordings.py).

Before each line: no other campaign may hold the rig (`rig hold`), no model server may run, and the guard of rig_state.py must
pass. A rig that nobody holds is accepted. Before each phase: also the idle gate, --idle-min minutes and a cool chip. If one
of them fails, the queue stops, and the line stays pending.
`rig pause` lends the rig to a person: it writes logs/PAUSE. The queue then waits until `rig resume` removes the file. The word in
the file says when the wait starts: "part" after the answer in progress, "line" after the current line, "now" at once. "part" needs a
command that says that it can go on (State.part in state.py); else it is the same as "line". A line that the pause interrupts runs
again from its start, and such a command then asks only for the answers that it does not have.
touch logs/STOP ends the queue after the current line. Remove the file and start the queue again to continue.
--at-end runs a command when the queue ends for any reason, and leaves it running, for example the start of a service that
you stopped before the queue. Its output goes to logs/at-end.log.

The queue does not stop a model that someone else started. Run `rig hold <campaign>` before you start the queue.
The last line is "QUEUE: done" (exit 0, or 1 when a line failed) or "QUEUE: stopped" (exit 75).
Exit 64 usage, 65 bad queue file.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Optional

import recordings
import rig_state
import state
from queue_file import TITLE, BadQueue, Queue, read_queue  # noqa: F401 (index_past.py uses them from here)
from state import State
from with_server import Sensors, exit_on_signal, hold_signals, log, stop_tree

LINE_STOP_S = 120  # with_server.py needs up to 70 s to end its server
POLL_S = 1  # how often a line and a pause look at logs/PAUSE


def exit_code(mark: Path) -> Optional[int]:
    """The code of a finished line, or None when the line must run."""
    try:
        return int(mark.read_text())
    except (OSError, ValueError):
        return 1 if mark.exists() else None  # run_lines skips every line that has the file


SENSORS = "logs/queue-sensors.jsonl"


def add_queue(queue: Queue, file: str, logs: Path, sensors: bool = False) -> Callable[[dict], None]:
    """The change that puts the phases and the steps of this queue in the run index. The steps of an earlier queue stay."""
    def change(document: dict) -> None:
        if sensors:
            document["runner"]["sensors"] = SENSORS
        phases = {p["id"]: p for p in document["phases"]}
        for phase, name, _ in queue.lines:
            if phase not in phases:
                phases[phase] = {"id": phase}
                document["phases"].append(phases[phase])
            phases[phase].update(title=queue.phase_titles.get(phase), queue=file)
            step, code = state.find_step(document, name), exit_code(logs / "done" / name)
            if code is None and step["status"] in ("ok", "failed"):  # the person deleted the file to repeat the line
                step.update(state.new_step(name))
            if code is not None:
                step.update(status="failed" if code else "ok", exit_code=code)
            step.update(phase=phase, title=queue.step_titles.get(name))
    return change


def pause_wanted(logs: Path) -> Optional[str]:
    """What logs/PAUSE asks for: "now", "part" (after the answer in progress), "line" (after the current line), or None when there
    is no such file."""
    try:
        word = (logs / "PAUSE").read_text().strip()
        return word if word in ("now", "part") else "line"
    except FileNotFoundError:
        return None


def asked_at(logs: Path) -> Optional[float]:
    """When the person asked for the pause. `rig pause --now` can change the word later, and the birth time of the file stays."""
    try:
        info = (logs / "PAUSE").stat()
        return getattr(info, "st_birthtime", info.st_mtime)  # Linux has no birth time
    except OSError:
        return None


def wait_for_resume(logs: Path, index: State, name: str, interrupted: bool) -> None:
    """Wait before the step `name`. `interrupted`: the pause ended an earlier try of it."""
    log("paused: a person uses the rig. rig resume continues this queue")
    index.begin_pause(asked_at(logs), name, interrupted)
    try:
        while pause_wanted(logs) and not (logs / "STOP").exists():
            time.sleep(POLL_S)
            index.flush()  # rig pause waits for this activity, so a write that failed must not wait for the next step
    finally:  # a signal too
        index.end_pause()
    # The swap that the person used is not the swap of the campaign: the guard measures it again from here.
    (logs / "guard-swap-start").unlink(missing_ok=True)
    log("the pause ended")


def why_not_start(args: argparse.Namespace, logs: Path, new_phase: bool, index: State, name: Optional[str] = None,
                  since: Optional[float] = None) -> Optional[str]:
    """The reason to stop the queue, a value of activity.reason in the run index, or None. `since` is the start of the wait after the
    step before `name`: the cooldown is a part of that wait."""
    cools = new_phase and args.idle_min > 0
    if not since:  # else the page would leave the pause for one second, and then show the next step
        index.activity("check")
    hold = rig_state.held()
    if hold and hold["campaign"] != args.campaign.name:
        print(f"run_queue: another campaign holds the rig: {hold['campaign']}, since {hold['since']}. "
              f"This one is {args.campaign.name}", file=sys.stderr)
        return "held"
    if rig_state.check(8585) != 0:
        return "server_running"
    if cools:
        now = time.time()
        index.activity("cooldown", now + args.idle_min * 60, since=since or now, next=name, limit_c=rig_state.CHIP_MAX_C)
        if rig_state.idle(args.idle_min, rig_state.CHIP_MAX_C, 82, 30, stop=lambda: pause_wanted(logs)) != 0:
            return "idle_timeout"
    reasons = rig_state.guard_reasons(logs, args.disk_min, args.swap_max, args.wired_max)
    return reasons[0] if reasons else None


def kept_answers(document: dict, step_id: str) -> dict[str, int]:
    """{part: its number of answers} of a step that keeps them after an interruption, else {}. A finished part is left out: the line
    then ends by itself."""
    step = next((s for s in document["steps"] if s["id"] == step_id), {})
    if not state.goes_on(step):
        return {}
    return {key: p["done"] for key, p in step["parts"].items() if not p.get("total") or p["done"] < p["total"]}


def read_answers(env: dict[str, str]) -> dict[str, int]:
    """kept_answers() of the line that runs. The index is not necessary for a measurement, so an unreadable one gives {}."""
    try:
        return kept_answers(json.loads(Path(env["BENCH_STATE"]).read_text(encoding="utf-8")), env["BENCH_STEP"])
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def run_line(command: str, campaign: Path, logs: Path, output: Path, env: dict[str, str]) -> Optional[int]:
    """The exit code of the line, or None when a pause interrupted it."""
    before: dict[str, int] = {}  # the answers at the last look, after a request to wait for the answer in progress
    with output.open("w") as f:
        child = None
        try:
            with hold_signals():
                child = subprocess.Popen(["bash", "-c", command], cwd=campaign, env=env, stdin=subprocess.DEVNULL, stdout=f,
                                         stderr=subprocess.STDOUT, start_new_session=True)
            while True:
                try:
                    return child.wait(timeout=POLL_S)
                except subprocess.TimeoutExpired:
                    wanted = pause_wanted(logs)
                    if wanted == "now":
                        return None
                    now = read_answers(env) if wanted == "part" else {}
                    if any(n > before.get(key, n) for key, n in now.items()):
                        return None
                    before = now
        finally:
            if child and child.returncode is None:  # a pause or a signal ended the wait
                with hold_signals():  # a signal during the stop of a pause must not leave the line
                    stop_tree(child, LINE_STOP_S)


def run_lines(args: argparse.Namespace, queue: Queue, logs: Path, index: State) -> Optional[str]:
    """Why the queue stopped, or None when every line has its exit code."""
    last_phase, ran, since = None, False, None  # since: the start of the wait between two steps
    interrupted = False  # a pause ended the last step
    todo = list(queue.lines)
    while todo:
        phase, name, command = todo[0]
        mark = logs / "done" / name
        if mark.exists():
            todo.pop(0)
            continue
        if ran and not pause_wanted(logs):
            since, cools = time.time(), phase != last_phase and args.idle_min > 0
            index.activity("cooldown" if cools else "gap", since + args.gap_s + (args.idle_min * 60 if cools else 0), since=since,
                           next=name, limit_c=rig_state.CHIP_MAX_C if cools else None)
            rig_state.rest(args.gap_s, lambda: pause_wanted(logs))
        ran = False
        if pause_wanted(logs):
            wait_for_resume(logs, index, name, interrupted)
            last_phase, since = None, None  # the person used the GPU, so it cools down as before a phase
        if (logs / "STOP").exists():
            log("STOP file found")
            return "stop_file"
        reason = why_not_start(args, logs, phase != last_phase, index, name, since)
        if pause_wanted(logs):
            continue
        if reason:
            return reason
        last_phase, ran, since = phase, True, None
        log(f"start {name}")
        start, code = time.monotonic(), None
        try:
            index.begin_step(name, phase, queue.step_titles.get(name), {"line_log": f"logs/lines/{name}.log"})
            code = run_line(command, args.campaign, logs, logs / "lines" / f"{name}.log",
                            {**os.environ, "BENCH_STATE": str(index.path), "BENCH_STEP": name})
            if code is not None:
                mark.write_text(f"{code}\n")
        finally:
            index.end_step(name, code)
        interrupted = code is None
        if interrupted:
            log(f"a pause interrupted {name} after {time.monotonic() - start:.0f}s. It runs again after the pause")
            continue
        log(f"end {name} exit={code} time={time.monotonic() - start:.0f}s")
        recordings.try_save(args.campaign)
    return None


def at_end(command: str, args: argparse.Namespace, logs: Path) -> None:
    log(f"at the end: {command}")
    with (logs / "at-end.log").open("w") as f:
        child = subprocess.Popen(["bash", "-c", command], cwd=args.campaign, stdin=subprocess.DEVNULL, stdout=f,
                                 stderr=subprocess.STDOUT, start_new_session=True)
    try:
        code = child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        log(f"it runs as process {child.pid}")
        return
    log(f"it ended with exit {code}")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("queue_file", type=Path)
    parser.add_argument("--campaign", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--idle-min", type=float, default=10)
    parser.add_argument("--gap-s", type=float, default=120)
    parser.add_argument("--disk-min", type=float, default=150)
    parser.add_argument("--swap-max", type=float, default=2)
    parser.add_argument("--wired-max", type=float, default=118)
    parser.add_argument("--at-end")
    parser.add_argument("--no-sensors", action="store_true")
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return 64 if stop.code else 0
    args.campaign = args.campaign.resolve()
    logs = args.campaign / "logs"
    try:
        queue = read_queue(args.queue_file)
    except (BadQueue, OSError) as error:
        print(f"run_queue: {error}", file=sys.stderr)
        return 65
    if args.dry_run:
        for _, name, command in queue.lines:
            print("finished" if (logs / "done" / name).exists() else "pending ", name, command)
        return 0
    if not args.campaign.is_dir():
        print(f"run_queue: no such folder: {args.campaign}", file=sys.stderr)
        return 64
    for folder in ("done", "lines"):
        (logs / folder).mkdir(parents=True, exist_ok=True)

    exit_on_signal()
    file = state.inside(args.campaign, args.queue_file) or args.queue_file.name
    index, reason = State(args.campaign), "error"
    sensors = None if args.no_sensors else Sensors(args.campaign / SENSORS, lambda: {"wired_gb": rig_state.wired_gb()})
    try:
        index.start_runner("queue", file, add_queue(queue, file, logs, bool(sensors)))
        if sensors:
            sensors.start()
        reason = run_lines(args, queue, logs, index)
    except SystemExit as stop:
        reason = "signal"
        log(f"signal {stop.code - 128}")
    except Exception as error:  # the command of --at-end must run after any failure
        log(f"error: {error!r}")
    finally:
        try:
            if sensors:
                sensors.stop()
            index.end_runner("stopped" if reason else "done", reason)
            recordings.try_save(args.campaign)  # the end of the queue, and a line that a signal ended
        finally:  # a signal here must not skip the command
            if args.at_end:
                at_end(args.at_end, args, logs)
    failed = [name for _, name, _ in queue.lines
              if (logs / "done" / name).exists() and (logs / "done" / name).read_text().strip() != "0"]
    if failed:
        log(f"{len(failed)} of {len(queue.lines)} lines failed: {' '.join(failed)}")
    print(f"QUEUE: {'stopped' if reason else 'done'}", flush=True)
    return rig_state.EXIT_NOT_READY if reason else 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
