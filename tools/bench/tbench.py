#!/usr/bin/env python3
"""Run Terminal-Bench 2.1 with Harbor against a server that runs already, and write one record per task.

usage: tbench.py run --base-url URL --model ID --jobs-dir DIR --job NAME --effort LEVEL [--sampling JSON] [--task NAME]... [--print]
       tbench.py export --job-dir DIR --out FILE

run     The protocol of the earlier results: agent terminus-2, one task at a time, one attempt, the normal agent time, 3 times the
        time for the image, and the thinking of earlier turns in the prompt. A job that exists goes on where it stopped.
        --sampling has the fields of the request, for example {"temperature": 1.0, "top_p": 0.95, "top_k": 20}.
        Without --task, all 89 tasks run. It needs `harbor` and Docker on this machine, which can be another one than that of the server.
export  One JSON line per finished task: the reward, the error, the minutes of each part, the tokens, the times in epoch seconds,
        the version of Harbor and the revision of the task, because the dataset has no fixed revision.

Exit: 64 usage, 69 Harbor or Docker is missing, else the code of Harbor. Python 3.9 and no dependency.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

DATASET = "terminal-bench/terminal-bench-2-1"
STANDARD = ("temperature", "top_p")  # the other fields go in extra_body: they are not in the API of OpenAI
DOCKER_BIN = "/Applications/Docker.app/Contents/Resources/bin"


def command(a: argparse.Namespace) -> list[str]:
    job = a.jobs_dir / a.job
    if (job / "config.json").exists():
        return ["harbor", "jobs", "resume", "-p", str(job)]
    sampling = json.loads(a.sampling)
    call = {key: sampling[key] for key in STANDARD[1:] if key in sampling}
    call["extra_body"] = {key: value for key, value in sampling.items() if key not in STANDARD}
    words = ["harbor", "run", "--dataset", DATASET, "--agent", "terminus-2", "--model", f"openai/{a.model}", "--env", "docker", "-n", "1",
             "-y", "--quiet", "--agent-timeout-multiplier", "1.0", "--environment-build-timeout-multiplier", "3.0",
             "--ak", f"reasoning_effort={a.effort}", "--ak", f"temperature={sampling.get('temperature', 1.0)}",
             "--ak", "interleaved_thinking=true", "--ak", f"llm_call_kwargs={json.dumps(call)}",
             "--jobs-dir", str(a.jobs_dir), "--job-name", a.job]
    for task in a.task:
        words += ["-i", f"terminal-bench/{task}"]  # Harbor matches the full name
    return words


def run(a: argparse.Namespace) -> int:
    words = command(a)
    if a.print:
        print(json.dumps(words))
        return 0
    env = {**os.environ, "OPENAI_API_BASE": a.base_url, "OPENAI_API_KEY": "local", "DOCKER_DEFAULT_PLATFORM": "linux/amd64",
           "PATH": f"{Path.home()}/.local/bin:{DOCKER_BIN}:/opt/homebrew/bin:/usr/local/bin:{os.environ.get('PATH', '')}"}
    for name in ("harbor", "docker"):
        if not shutil.which(name, path=env["PATH"]):
            print(f"tbench: {name} is not installed", file=sys.stderr)
            return 69
    if subprocess.run(["docker", "info"], env=env, capture_output=True).returncode:
        print("tbench: Docker does not run", file=sys.stderr)
        return 69
    a.jobs_dir.mkdir(parents=True, exist_ok=True)
    awake = ["caffeinate", "-i"] if shutil.which("caffeinate") else []
    return subprocess.run([*awake, *words], env=env).returncode


def epoch(text: str | None) -> float | None:
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp() if text else None


def minutes(span: dict | None) -> float | None:
    start, end = (epoch((span or {}).get(key)) for key in ("started_at", "finished_at"))
    return None if start is None or end is None else round((end - start) / 60, 1)


def records(job: Path, version: str | None = None) -> list[dict]:
    out = []
    for path in job.glob("*/result.json"):
        r = json.loads(path.read_text())
        agent = r.get("agent_result") or {}
        meta = agent.get("metadata") or {}
        times = meta.get("api_request_times_msec") or []
        error = (r.get("exception_info") or {}).get("exception_type")
        reward = ((r.get("verifier_result") or {}).get("rewards") or {}).get("reward") or 0.0
        out.append({"benchmark": "terminal-bench-2.1", "task": path.parent.name.split("__")[0], "reward": reward, "correct": reward >= 1, "harbor": version,
                    "task_ref": (r.get("task_id") or {}).get("ref"), "task_checksum": r.get("task_checksum"),
                    "error": error, "timeout": error == "AgentTimeoutError", "wall_start": epoch(r.get("started_at")),
                    "wall_end": epoch(r.get("finished_at")), "total_min": minutes(r), "env_min": minutes(r.get("environment_setup")),
                    "agent_min": minutes(r.get("agent_execution")), "verifier_min": minutes(r.get("verifier")),
                    "prompt_tokens": agent.get("n_input_tokens"), "cached_tokens": agent.get("n_cache_tokens"),
                    "completion_tokens": agent.get("n_output_tokens"), "episodes": meta.get("n_episodes"), "requests": len(times),
                    "median_request_s": round(statistics.median(times) / 1000, 1) if times else None})
    return sorted(out, key=lambda row: row["task"])


def export(a: argparse.Namespace) -> int:
    harbor = shutil.which("harbor", path=f"{Path.home()}/.local/bin:{os.environ.get('PATH', '')}")
    version = subprocess.run([harbor, "--version"], capture_output=True, text=True).stdout.strip() if harbor else None
    rows = records(a.job_dir, version)  # the version of this machine: export where the tasks ran
    if not rows:
        print(f"tbench: no finished task in {a.job_dir}", file=sys.stderr)
        return 1
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text("".join(json.dumps(row) + "\n" for row in rows))
    print(f"{a.out}: {sum(row['correct'] for row in rows)} of {len(rows)} tasks done")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parts = parser.add_subparsers(dest="what", required=True)
    one = parts.add_parser("run")
    for name in ("--base-url", "--model", "--job", "--effort"):
        one.add_argument(name, required=True)
    one.add_argument("--jobs-dir", type=Path, required=True)
    one.add_argument("--sampling", default="{}")
    one.add_argument("--task", action="append", default=[])
    one.add_argument("--print", action="store_true")
    two = parts.add_parser("export")
    two.add_argument("--job-dir", type=Path, required=True)
    two.add_argument("--out", type=Path, required=True)
    a = parser.parse_args(argv)
    return run(a) if a.what == "run" else export(a)


if __name__ == "__main__":
    sys.exit(main())
