#!/usr/bin/env python3
"""Write the run index of a campaign that ran before the index existed. Python 3.9 (the rig's) and no dependency.

usage: index_past.py --campaign DIR [--titles FILE] [--print] QUEUE_FILE...

The live page (tools/scripts/rig-live/) shows only what logs/state.json has. This command finds the steps of the queue files in
the logs of the campaign, and adds the ones that the index does not have or has with no start time. It reads:
  logs/done/<step>          the exit code
  logs/lines/<step>.log     the name of the run, from the line "<name>: starting the server" of with_server.py
  results/runs.jsonl        the start, the end and the model of the run
It changes no result and no log. A step with no run in runs.jsonl stays without times, so the page has no recording of it.

--titles  a file with "#: <phase> | <title>" and "#: <phase> <id> | <title>", for a queue file that has no titles
--print   show the index and write nothing
Exit 64 usage, 65 bad queue file, 75 the campaign runs now.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Optional

import run_queue
import state

FILES = {"records": "results/{}.jsonl", "memory": "logs/{}-mem.jsonl", "server_log": "logs/{}-server.log",
         "engine_status": "logs/{}-status.jsonl"}


def runs_of(campaign: Path) -> dict[str, dict]:
    """The last record of each run."""
    runs = {}
    try:
        lines = (campaign / "results/runs.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        return runs
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("name") and row.get("wall_start") and row.get("wall_end"):
            runs[row["name"]] = row
    return runs


def run_name(log: Path) -> Optional[str]:
    try:
        found = re.findall(r"^>>> \S+ \S+ (\S+): starting the server", log.read_text(encoding="utf-8", errors="replace"), re.M)
    except OSError:
        return None
    return found[-1] if found else None


def titles_of(path: Path) -> dict[str, str]:
    """{phase or step: title}"""
    titles = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        title = run_queue.TITLE.fullmatch(line.strip())
        if not title:
            raise run_queue.BadQueue(f"line {number} of {path} is not #: <phase> [<id>] | <title>")
        phase, step, words = title.groups()
        titles[f"{phase}-{step}" if step else phase] = words
    return titles


def add_past(document: dict, campaign: Path, queue: run_queue.Queue, file: str, titles: dict[str, str], runs: dict[str, dict]) -> int:
    """Add what the logs say about the steps of this queue. The answer is the number of steps that got their times."""
    run_queue.add_queue(queue, file, campaign / "logs")(document)
    found = 0
    for phase in document["phases"]:
        phase["title"] = titles.get(phase["id"]) or phase.get("title")
    for _, name, _ in queue.lines:
        step = state.find_step(document, name)
        step["title"] = titles.get(name) or step["title"]
        log = f"logs/lines/{name}.log"
        run = run_name(campaign / log)
        if step["started"] or step["exit_code"] is None or run not in runs:
            continue
        files = {key: path.format(run) for key, path in FILES.items()}
        step.update(started=runs[run]["wall_start"], ended=runs[run]["wall_end"], run=run, model_id=runs[run].get("model_id"),
                    server_command=runs[run].get("server_command"),
                    files={"line_log": log, **{key: path for key, path in files.items() if (campaign / path).is_file()}})
        found += 1
    return found


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--campaign", type=Path, required=True)
    parser.add_argument("--titles", type=Path)
    parser.add_argument("--print", action="store_true", dest="show")
    parser.add_argument("queues", nargs="+", type=Path)
    try:
        args = parser.parse_args(argv)
    except SystemExit as error:
        return 64 if error.code else 0
    index = state.State(args.campaign)
    campaign = index.campaign
    if not (campaign / "logs").is_dir():
        print(f"index_past: {campaign} has no logs/", file=sys.stderr)
        return 64
    try:
        titles = titles_of(args.titles) if args.titles else {}
        queues = [(path, run_queue.read_queue(path)) for path in args.queues]
    except (OSError, run_queue.BadQueue) as error:
        print(f"index_past: {error}", file=sys.stderr)
        return 65
    with index.locked():
        document = index.read()
        if state.alive(document):
            print("index_past: the campaign runs now", file=sys.stderr)
            return 75
        runs = runs_of(campaign)
        found = sum(add_past(document, campaign, queue, f"scripts/{path.name}", titles, runs) for path, queue in queues)
        times = [step[key] for step in document["steps"] for key in ("started", "ended") if step[key]]
        if not document["runner"] and times:
            document.update(updated=max(times), activity={**state.activity_of("done"), "since": max(times)}, runner={
                "kind": "queue", "file": f"scripts/{args.queues[-1].name}", "pid": None, "pid_started": None, "started": min(times),
                "ended": max(times), "can_pause": False})
        if args.show:
            print(json.dumps(document, ensure_ascii=False, indent=1))
            return 0
        if not times:
            print("index_past: no run of these queues is in results/runs.jsonl. Nothing is written", file=sys.stderr)
            return 0
        state.write_json(index.path, document)
        pointer = state.registry() / f"{campaign.name}.json"
        if not pointer.exists():
            pointer.parent.mkdir(parents=True, exist_ok=True)
            state.write_json(pointer, {"schema": state.SCHEMA, "campaign": campaign.name, "state": str(index.path), "updated": time.time()})
    print(f"index_past: {found} steps have their times and files now, in {index.path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
