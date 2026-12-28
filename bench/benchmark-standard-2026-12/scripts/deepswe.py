#!/usr/bin/env python3
"""Run the 3 tasks of the DeepSWE pilot with Pier, and write one record per task. It runs with the Python of Pier's environment.

usage: deepswe.py <oracle|flashnext> --deepswe DIR --jobs DIR --out FILE [--port N] [--print]
  oracle     the reference solution of each task, with no model: do the images, the tests and the grader work on this Mac?
  flashnext  mini-swe-agent with the model server on port N of this Mac
  --print    the options of Pier, and no run

The tasks came from "--n-tasks 3 --sample-seed 42" on 2026-12-27. Their names are here, because the draw depends on the order in
which the file system lists the folder. The images are for amd64: Docker emulates them on this Mac, so the times are longer than
those of an amd64 machine.

Pier gives the agent a network with one way out, a proxy that opens ports 80 and 443 only. allow_port() adds the port of the model
server. The container sees this Mac as host.docker.internal, and the server must accept that name (--allowed-host).
A job folder with the same options goes on where it stopped. Exit: the code of Pier, 65 a wrong version, 70 a task has no result.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

TASKS = ("expr-try-catch-errors", "geo-shapeindex-serialization", "arktype-json-schema-refs-dependencies")
COMMIT = "0b9fabbb63b9104d678fe965e1632f2dd9eaa2ea"
PIER, AGENT = "0.3.1", "3.1.0"
CONFIG = Path(__file__).resolve().with_name("mini-swe-agent.yaml")
SAFE = "acl Safe_ports port 80 443"


def pier_options(arm: str, deepswe: Path, jobs: Path, port: int) -> list[str]:
    options = ["run", "--path", str(deepswe / "tasks"), "--jobs-dir", str(jobs), "--job-name", arm, "--n-concurrent", "1", "--quiet", "--yes"]
    for task in TASKS:
        options += ["--include-task-name", task]
    if arm == "oracle":
        return options + ["--agent", "oracle"]
    # litellm: the default class for openai/ uses the Responses API. The sampling is the default of the server.
    return options + ["--agent", "mini-swe-agent", "--model", "openai/flashnext-concise", "--agent-kwarg", f"version={AGENT}",
                      "--agent-kwarg", "model_class=litellm", "--agent-kwarg", "reasoning_effort=xhigh",
                      "--agent-kwarg", f"config_file={CONFIG}",
                      "--agent-env", f"OPENAI_BASE_URL=http://host.docker.internal:{port}/v1", "--agent-env", "OPENAI_API_KEY=local"]


def allow_port(setup, port: int) -> None:
    """Let the proxy of Pier reach the model server. setup is pier.environments.agent_setup."""
    text = setup.squid_bootstrap_command()
    if text.count(SAFE) != 1:
        raise SystemExit("deepswe: the proxy of this Pier is not the one that this script knows")
    setup.squid_bootstrap_command = lambda: text.replace(SAFE, f"{SAFE} {port}")


def seconds(text: str | None) -> float | None:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp() if text else None


def record(result: dict, arm: str) -> dict:
    """One line from the result.json of a trial. The time is that of the agent; the tests come after it."""
    agent, part = result.get("agent_result") or {}, result.get("agent_execution") or {}
    rewards = (result.get("verifier_result") or {}).get("rewards") or {}
    failure = result.get("exception_info") or {}
    tests = result.get("verifier") or {}
    test_time = [seconds(tests.get(k)) for k in ("started_at", "finished_at")]
    return {
        "benchmark": "deepswe-v1.1", "case_id": result["task_name"].split("/")[-1], "arm": arm, "deepswe_commit": COMMIT, "pier": PIER,
        "agent": f"mini-swe-agent {AGENT}" if arm != "oracle" else "oracle", "reasoning_effort": "xhigh" if arm != "oracle" else None,
        "wall_start": seconds(part.get("started_at") or result.get("started_at")),
        "wall_end": seconds(part.get("finished_at") or result.get("finished_at")),
        "test_s": round(test_time[1] - test_time[0], 1) if all(test_time) else None,
        "correct": rewards.get("reward") == 1, "rewards": rewards, "error": failure.get("exception_type"),
        "turns": agent.get("n_agent_steps"), "peak_context_tokens": agent.get("peak_context_tokens"),
        "prompt_tokens": agent.get("n_input_tokens"), "cached_tokens": agent.get("n_cache_tokens"), "completion_tokens": agent.get("n_output_tokens"),
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("arm", choices=("oracle", "flashnext"))
    parser.add_argument("--deepswe", type=Path, required=True)
    parser.add_argument("--jobs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8591)
    parser.add_argument("--print", action="store_true")
    a = parser.parse_args(argv)
    options = pier_options(a.arm, a.deepswe, a.jobs, a.port)
    if a.print:
        print(json.dumps(options))
        return 0
    commit = subprocess.run(["git", "-C", str(a.deepswe), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    from importlib.metadata import version
    if (commit, version("datacurve-pier")) != (COMMIT, PIER):
        print(f"deepswe: DeepSWE {COMMIT} and Pier {PIER} expected, found {commit or 'nothing'} and {version('datacurve-pier')}", file=sys.stderr)
        return 65
    from pier.cli.main import app
    from pier.environments import agent_setup
    allow_port(agent_setup, a.port)
    code = 0
    try:
        app(options)
    except SystemExit as end:
        code = end.code if isinstance(end.code, int) else int(end.code is not None)
    rows = [record(json.loads(path.read_text()), a.arm) for path in sorted((a.jobs / a.arm).glob("*/result.json"))]
    a.out.write_text("".join(json.dumps(row) + "\n" for row in rows))
    for row in rows:
        print(f"{row['case_id']}: {'solved' if row['correct'] else 'not solved'} {row['rewards']} {row['error'] or ''}")
    return code or (0 if len(rows) == len(TASKS) else 70)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
