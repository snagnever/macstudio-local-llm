#!/usr/bin/env python3
"""Run tool-eval-bench against a model server, and write one record per scenario. Python 3.9 (the rig's) and no dependency.

usage: tool_eval.py --base-url URL --model ID --effort LEVEL --seed N --dir DIR --out FILE [options] [-- OPTIONS OF THE BENCHMARK]

  --dir DIR         the folder of this run. An interrupted run goes on there, and a finished one is not repeated: delete the
                    folder to repeat it. It must have the same settings
  --out FILE        the records, one JSON line per scenario, written when the run is finished
  --program PATH    the program (default: TOOL_EVAL_PROGRAM, or ~/.local/opt/tool-eval-bench/bin/tool-eval-bench)
  --max-tokens N    limit of one turn, thinking included (default 131072; the benchmark itself uses 16384)
  --timeout S       limit of one request (default 3600; the benchmark itself uses 120)
  --top-p P --top-k K --min-p P
                    the sampling that the maker of the model recommends, when it is not the one below
  -- ...            options of "tool-eval-bench run", for example --hardmode (112 scenarios) or --short (15)

Without these options, the sampling is the one that Qwen recommends: top_p 0.95, top_k 20, min_p 0. The temperature is always 1.0,
with no penalty.
The benchmark sends --seed to the server. Give two rounds of one arm different seeds, else the second can be a copy of the first.

A record has the points (2 pass, 1 partial, 0 fail), "correct" (only a pass), the tokens of all turns, wall_start, wall_end, the
trace, what the test expected and the time of each turn (turn_ms). "error" is set when the server failed or timed out. The benchmark leaves such a scenario out of its own score.

tool_eval_compare.py compares two arms and leaves out the scenarios with a wrong grader. The records here keep every point.

A score counts only against scores of the same scenarios and rubric, so this script accepts one commit of the benchmark. Install it:
  uv venv --python 3.13 ~/.local/opt/tool-eval-bench
  uv pip install --python ~/.local/opt/tool-eval-bench/bin/python \\
    'tool-eval-bench @ git+https://github.com/SeraphimSerapis/tool-eval-bench.git@6092b2e53c7447134c1638d4692050a19bab14c8'

Exit 64 usage or a folder with other settings, 65 another version, 66 no program, 70 a scenario has an error (the records are
written), 130 or 143 stopped by a signal, else the exit code of the benchmark.
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional
from urllib.parse import quote

import state

COMMIT = "6092b2e53c7447134c1638d4692050a19bab14c8"
PROGRAM = Path.home() / ".local/opt/tool-eval-bench/bin/tool-eval-bench"
SAMPLING = {"top-p": "0.95", "top-k": "20", "min-p": "0"}  # for Qwen
FIXED = {"temperature": "1.0", "repeat-penalty": "1.0"}


class Stop(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code


def check_program(program: Path) -> None:
    if not os.access(program, os.X_OK):
        raise Stop(66, f"no program {program}. The text at the start of {__file__} says how to install commit {COMMIT}")
    version = subprocess.run([str(program), "--version"], capture_output=True, text=True).stdout.strip()
    commit = version.rpartition("+g")[2].split(".")[0] if "+g" in version else ""
    if len(commit) < 7 or not COMMIT.startswith(commit):
        raise Stop(65, f"commit {COMMIT[:9]} expected, the program says: {version}")


def unfinished(folder: Path) -> Optional[str]:
    """The newest run of this folder. It is unfinished when there is no result file."""
    database = folder / "data/benchmarks.sqlite"
    if not database.exists():
        return None
    connection = sqlite3.connect(str(database))
    try:
        row = connection.execute("select run_id from scenario_runs where status != 'completed' order by created_at desc").fetchone()
    except sqlite3.OperationalError:  # it ended before it wrote its tables
        return None
    finally:
        connection.close()
    return row[0] if row else None


def read_lines(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").split("\n") if path.exists() else []:
        try:
            rows.append(json.loads(line))
        except ValueError:  # an empty line, or one that the end of the process cut
            pass
    return rows


def texts_of(item: dict) -> dict:
    """The fields of a record that the live page shows as texts, and the cost of the scenario."""
    return {"summary": item.get("summary"), "note": item.get("note"), "expected": item.get("expected_behavior"), "turn_ms": item.get("turn_latencies_ms"),
            "turns": item.get("turn_count"), "prompt_tokens": item.get("prompt_tokens"), "completion_tokens": item.get("completion_tokens"),
            "raw_response": item.get("raw_log")}


def trace_of(folder: Path, name: str) -> Optional[dict]:
    """The texts of a scenario that ended. The benchmark saves them before its event, and deletes them when the test is complete.
    The live page is not a part of the measurement, so no problem here stops the test."""
    try:
        connection = sqlite3.connect(f"file:{quote(str(folder / 'data/benchmarks.sqlite'))}?mode=ro", uri=True, timeout=1)
        try:
            row = connection.execute("select result_json from run_checkpoints where scenario_id = ? order by created_at desc", (name,)).fetchone()
        finally:
            connection.close()
        return texts_of(json.loads(row[0])) if row else None
    except (sqlite3.Error, ValueError, TypeError, AttributeError):
        return None


def measure(command: list[str], folder: Path) -> int:
    """Run the benchmark. Its events have no time and no texts, so write each result with them to times.jsonl and to stderr.

    The live page reads them in stderr, the log of the line, until the records are written. run_queue.py empties that log when the line
    runs again, so the scenarios that ended before an interruption come first."""
    times = folder / "times.jsonl"
    earlier = read_lines(times)
    done = len({row["scenario_id"] for row in earlier})
    for row in earlier:
        if row.get("event"):
            print(json.dumps(row), file=sys.stderr, flush=True)
    env = {key: value for key, value in os.environ.items() if not key.startswith("TOOL_EVAL_")}
    process = subprocess.Popen(command, cwd=folder, env=env, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8")

    def end(number, _frame):
        raise SystemExit(128 + number)

    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, end)
    def announce(current: Optional[str], event: dict, ended: bool) -> None:
        """A new start keeps the scenarios that ended. After an interruption, the total of an event can be only the ones that were left."""
        try:
            total = done + event["total"] - event["index"] - ended
        except (KeyError, TypeError):
            total = None
        state.announce("scenarios", current=current, done=done, total=total, resumes=True)

    try:
        started: dict[str, tuple[float, str]] = {}
        for line in process.stderr:
            now = time.time()
            try:
                event = json.loads(line)
                kind, name = event["event"], event.get("scenario_id")
            except (ValueError, KeyError, TypeError):
                kind = name = None
            if kind == "scenario_result" and name in started:
                start, category = started[name]
                event.update(category=category, wall_start=start, wall_end=now, trace=trace_of(folder, name))
                line = json.dumps(event) + "\n"
            sys.stderr.write(line)
            if kind == "scenario_start":
                started[name] = (now, event.get("category"))
                announce(name, event, False)
            elif kind == "scenario_result" and name in started:
                with times.open("a", encoding="utf-8") as f:
                    f.write(line)
                done += 1
                announce(None, event, True)
        return process.wait()
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()


def records(result: dict, times: list[dict], settings: dict) -> list[dict]:
    clock = {row["scenario_id"]: row for row in times}
    excluded = set(result["scores"].get("excluded_scenarios") or [])
    version = {"tool_version": result["metadata"].get("tool_version"), "eval_rubric_version": result["metadata"].get("eval_rubric_version")}
    rows = []
    for item in result["scores"]["scenario_results"]:
        name = item["scenario_id"]
        at = clock.get(name, {})
        rows.append({
            "benchmark": "tool-eval-bench", "case_id": name, "category": at.get("category"), **settings, **version,
            "wall_start": at.get("wall_start"), "wall_end": at.get("wall_end"),
            "status": item["status"], "points": item["points"], "correct": item["status"] == "pass",
            "error": (item.get("failure_kind") or "excluded") if name in excluded else None,
            "failure_kind": item.get("failure_kind"), "elapsed_s": item.get("duration_seconds"), "diagnostics": item.get("diagnostics"),
            **texts_of(item),
        })
    return rows


def run(a: argparse.Namespace, extra: list[str]) -> int:
    check_program(a.program)
    folder, out = a.dir.resolve(), a.out.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    result_file, settings_file = folder / "result.json", folder / "settings.json"
    url = a.base_url.rstrip("/")
    url = url[:-3] if url.endswith("/v1") else url
    options = ["--model", a.model, "--effort", a.effort, "--seed", str(a.seed), "--max-tokens", str(a.max_tokens), "--timeout", str(a.timeout)]
    sampling = {"temperature": FIXED["temperature"], "top-p": a.top_p, "top-k": a.top_k, "min-p": a.min_p, "repeat-penalty": FIXED["repeat-penalty"]}
    options += [word for name, value in sampling.items() for word in (f"--{name}", value)] + extra
    if settings_file.exists() and json.loads(settings_file.read_text()) != options:
        raise Stop(64, f"{folder} has a run with other settings. Use another --dir")
    settings_file.write_text(json.dumps(options) + "\n")
    if not result_file.exists():
        run_id = unfinished(folder)
        command = [str(a.program), *(["resume", run_id] if run_id else ["run"]), "--base-url", url, *options,
                   "--no-live", "--json-file", str(result_file), "--output-dir", str(folder / "reports")]
        code = measure(command, folder)
        if code or not result_file.exists():
            if result_file.exists():  # a result of a failed run must not pass for a finished one
                result_file.replace(folder / "result.failed.json")
            return code or 70
    result = json.loads(result_file.read_text(encoding="utf-8"))
    settings = {"model": a.model, "reasoning_effort": a.effort, "seed": a.seed, "temperature": float(sampling["temperature"]),
                "top_p": float(a.top_p), "top_k": int(a.top_k), "min_p": float(a.min_p), "max_tokens_sent": a.max_tokens}
    rows = records(result, read_lines(folder / "times.jsonl"), settings)
    out.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    failed = [f"{row['case_id']} ({row['error']})" for row in rows if row["error"]]
    print(f"tool_eval: {len(rows)} scenarios, {sum(row['points'] for row in rows)} of {2 * len(rows)} points, {len(failed)} errors")
    if failed:
        raise Stop(70, "no answer of the model for " + ", ".join(failed))
    return 0


def number_text(text: str) -> str:
    """The text as the person wrote it: the settings of an older folder have it in this form."""
    float(text)
    return text


def whole_text(text: str) -> str:
    int(text)
    return text


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--effort", required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--program", type=Path, default=Path(os.environ.get("TOOL_EVAL_PROGRAM") or PROGRAM))
    parser.add_argument("--max-tokens", type=int, default=131072)
    parser.add_argument("--timeout", type=int, default=3600)
    for name, value in SAMPLING.items():
        parser.add_argument(f"--{name}", default=value, type=whole_text if name == "top-k" else number_text)
    split = argv.index("--") if "--" in argv else len(argv)
    try:
        args = parser.parse_args(argv[:split])
    except SystemExit as error:
        return 64 if error.code else 0
    try:
        return run(args, argv[split + 1:])
    except Stop as stop:
        print(f"tool_eval: {stop}", file=sys.stderr)
        return stop.code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
