#!/usr/bin/env python3
"""Find every test suite of the repository and run each one in its own pytest process.

A suite is a tracked tests/ directory with a test_*.py file. The suites cannot share a process: their conftest.py
and helper modules have the same names.

usage: run_tests.py [--jobs N] [--timeout SECONDS] [--list] [SUITE ...]
"""
import argparse
import os
import re
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
# Python 3.12: from 3.14 on, annotations are not evaluated (PEP 649), and a grader test depends on that.
PYTEST = ["uv", "run", "--no-project", "--python", "3.12", "--with", "pytest", "--with", "pyyaml", "--with", "numpy",
          "--with", "jinja2", "--with", "openai", "pytest", "-q", "-rs", "-p", "no:cacheprovider",
          "--ignore-glob=*_live.py"]
if sys.platform != "darwin":
    PYTEST += ["-m", "not rig and not mac"]
SUITE_FILE = re.compile(r"(?P<suite>(?:.+/)?tests)/test_[^/]+\.py")
SAMPLE_REPOS = ("/fixtures/", "/claude-tasks/")  # tasks for the agents: their tests fail on purpose
NO_TESTS_RAN = 5  # pytest exit code
INTERRUPTED = 130  # the shell's exit code for Ctrl-C
_live: set[subprocess.Popen] = set()
_live_lock = threading.Lock()
_stopping = threading.Event()


@dataclass
class Result:
    suite: str
    ok: bool
    seconds: float
    output: str


def discover(repo: Path) -> list[str]:
    files = subprocess.run(["git", "ls-files", "-z"], cwd=repo, check=True, capture_output=True, text=True).stdout
    matches = (SUITE_FILE.fullmatch(f) for f in files.split("\0") if not any(s in f for s in SAMPLE_REPOS))
    return sorted({m["suite"] for m in matches if m})


def is_success(code: int, output: str) -> bool:
    """A suite with only rig tests runs nothing here, and that is correct. A suite that collects nothing is broken."""
    return code == 0 or (code == NO_TESTS_RAN and " deselected" in output)


def _kill(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def stop_all() -> None:
    """Stop the running suites. A suite that starts at the same time sees _stopping and stops itself."""
    _stopping.set()
    with _live_lock:
        for process in _live:
            _kill(process)


def run_suite(repo: Path, suite: str, timeout: float, base: list[str] = PYTEST) -> Result:
    start = time.monotonic()
    # A new session, because uv starts child processes: the timeout must stop all of them. Ctrl-C does not reach a
    # new session, so main() calls stop_all().
    process = subprocess.Popen([*base, suite], cwd=repo, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True)
    with _live_lock:
        _live.add(process)
    if _stopping.is_set():
        _kill(process)
    try:
        output, _ = process.communicate(timeout=timeout)
        ok = is_success(process.returncode, output)
    except subprocess.TimeoutExpired:
        _kill(process)
        output, _ = process.communicate()
        output += f"\n{suite} timed out after {timeout:g} s"
        ok = False
    finally:
        with _live_lock:
            _live.discard(process)
    return Result(suite, ok, time.monotonic() - start, output)


def print_line(result: Result) -> None:
    lines = result.output.strip().splitlines()
    print(f"{'ok  ' if result.ok else 'FAIL'} {result.seconds:4.0f}s {result.suite} | {lines[-1] if lines else ''}",
          flush=True)
    if result.ok:  # a failure prints its whole output at the end
        for line in lines:
            if line.startswith("SKIPPED"):
                print(f"           {line}", flush=True)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Run every test suite of the repository.")
    parser.add_argument("suites", nargs="*", metavar="SUITE", help="run only these tests/ directories")
    parser.add_argument("--jobs", type=int, default=3, help="suites at the same time (default: 3)")
    parser.add_argument("--timeout", type=float, default=300, help="seconds for each suite (default: 300)")
    parser.add_argument("--list", action="store_true", help="print the suites and run nothing")
    args = parser.parse_args(argv)
    suites = args.suites or discover(REPO)
    if args.list:
        print("\n".join(suites))
        return 0
    failed = []
    with ThreadPoolExecutor(args.jobs) as pool:
        futures = [pool.submit(run_suite, REPO, suite, args.timeout) for suite in suites]
        try:
            for future in as_completed(futures):
                result = future.result()
                print_line(result)
                if not result.ok:
                    failed.append(result)
        except KeyboardInterrupt:
            pool.shutdown(wait=False, cancel_futures=True)
            stop_all()
            print("interrupted", flush=True)
            return INTERRUPTED
    for result in failed:
        print(f"\n===== {result.suite}\n{result.output}", flush=True)
    print(f"\n{len(suites) - len(failed)} of {len(suites)} suites passed")
    return 1 if failed or not suites else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
