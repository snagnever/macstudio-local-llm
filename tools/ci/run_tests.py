#!/usr/bin/env python3
"""Find every test suite of the repository and run each one in its own pytest process.

A suite is a tracked tests/ directory with a test_*.py file. The suites cannot share a process: their conftest.py
and helper modules have the same names.

With --changed BASE, it runs only the suites that the changes since the commit BASE can reach. See select().

On a Mac, two large suites run at a time, also when several sessions start this script. See turn().

usage: run_tests.py [--jobs N] [--timeout SECONDS] [--list] [--changed BASE | SUITE ...]
"""
import argparse
import fcntl
import os
import re
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from pathlib import Path

import self_contained

REPO = Path(__file__).resolve().parents[2]
# Python 3.12: from 3.14 on, annotations are not evaluated (PEP 649), and a grader test depends on that.
PYTEST = ["uv", "run", "--no-project", "--python", "3.12", "--with", "pytest", "--with", "pyyaml", "--with", "numpy",
          "--with", "jinja2", "--with", "openai", "pytest", "-q", "-rs", "-p", "no:cacheprovider",
          "--ignore-glob=*_live.py"]
if sys.platform != "darwin":
    PYTEST += ["-m", "not rig and not mac"]
SUITE_FILE = re.compile(r"(?P<suite>(?:.+/)?tests)/test_[^/]+\.py")
SAMPLE_REPOS = ("/fixtures/", "/claude-tasks/")  # tasks for the agents: their tests fail on purpose
# The suites that one process per suite makes too slow on a Mac, and their number of processes. The CI does not split
# them: it leaves out the slow tests, which need macOS. A suite here must pass when its tests run in any order.
SPLIT = {"tools/bench/tests": 8, "tools/tests": 8}
# The locks of turn(). They are outside the repository, because each worktree and each clone uses the same ones.
TURN_DIR = Path.home() / ".cache/macstudio-local-llm"
# One session has two large suites, so it never waits for itself. With 1, two sessions took 395 s and 508 s in place of 259 s.
TURNS = 2
TURN_POLL = 0.5  # seconds
# The suites of 15 s or more on the CI, the slowest first. A slow suite that starts last runs alone at the end.
SLOW_FIRST = ["tools/bench/tests", "tools/tests"] + [f"bench/{c}/tests" for c in (
    "nemochonk-variants-2026-12", "qwen4-vs-flashnext-2026-12", "qwen4-kvark-uncensored-2026-12", "splash16-2026-11",
    "flashnext-concurrency-2026-10", "harness-delivery-2026-11")]
# The suites outside bench/ that run only when one of these paths changes. The paths are all that the tests read.
INPUTS = {"tools/bench/tests": (
    "tools/bench", "tools/scripts/rig-drivers/lib.sh", "bench/benchmark-standard-2026-12/results",
    "bench/flashnext-ngram-q8-2026-12/results", "bench/qwen4-less-thinking-2026-12/results/battery/t1")}
RUNNER = ("tools/ci/", ".github/workflows/tests.yml", "pytest.ini")  # a change here runs every suite
CLOSED = {"done", "abandoned", "superseded"}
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


def changed_files(repo: Path, base: str) -> list[str]:
    """The files that HEAD changed since it left base. A rename gives both names."""
    out = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", f"{base}...HEAD"], cwd=repo, check=True,
                         capture_output=True, text=True).stdout
    return [f for f in out.split("\0") if f]


def is_closed(repo: Path, campaign: str) -> bool:
    manifest = repo / "bench" / campaign / "campaign.yaml"
    status = re.search(r"^status:\s*['\"]?(\w+)", manifest.read_text(), re.M) if manifest.exists() else None
    return bool(status) and status[1] in CLOSED


def is_named(path: str, changed: str) -> bool:
    """A reference to a file, to a directory above it, or to a pattern such as reports/x-*.html."""
    path, star, _ = path.partition("*")
    return changed.startswith(path) if star else changed == path or changed.startswith(path + "/")


def select(repo: Path, suites: list[str], changed: list[str]) -> list[str]:
    """The suites that a change can reach.

    A suite outside bench/ always runs, unless INPUTS has its paths: the CI never runs the Mac-only tests, so nothing
    else finds a wrong selection. INPUTS has only a slow suite with few of these tests. The suite of a campaign runs
    when the change is in the campaign, when its code names a changed file, or when tools/ changes and the campaign is
    not closed.
    This misses a path that is built at run time, so the CI runs every suite every night.
    """
    if any(f.startswith(RUNNER) for f in changed):
        return suites
    references = self_contained.references(repo)

    def reached(campaign: str) -> bool:
        return (any(f.startswith(f"bench/{campaign}/") for f in changed)
                or any(is_named(path, f) for path in references.get(campaign, ()) for f in changed)
                or (any(f.startswith("tools/") for f in changed) and not is_closed(repo, campaign)))

    def runs(suite: str) -> bool:
        if suite.startswith("bench/"):
            return reached(suite.split("/")[1])
        return suite not in INPUTS or any(is_named(path, f) for path in INPUTS[suite] for f in changed)

    return [s for s in suites if runs(s)]


def slow_first(suites: list[str]) -> list[str]:
    return [s for s in SLOW_FIRST if s in suites] + [s for s in suites if s not in SLOW_FIRST]


def is_success(code: int, output: str) -> bool:
    """A suite with only rig tests runs nothing here, and that is correct. A suite that collects nothing is broken."""
    return code == 0 or (code == NO_TESTS_RAN and " deselected" in output)


def _send(kill, pid: int, number: int) -> None:
    try:
        kill(pid, number)
    except (ProcessLookupError, PermissionError):  # macOS: no permission for a group of ended processes
        pass


def _descendants(root: int) -> set[int]:
    children: dict[int, list[int]] = {}
    for line in subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True).stdout.splitlines():
        pid, parent = map(int, line.split())
        children.setdefault(parent, []).append(pid)
    found = [root]
    for pid in found:  # it grows
        found += children.get(pid, [])
    return set(found[1:])


def _kill(process: subprocess.Popen) -> None:
    """Stop a suite with every process that it started.

    A test can start a process in a session of its own, as with_server.py does with a model server. The signal to the group
    of the suite does not reach that process. The processes pause first, so that none starts another one or loses its parent
    before the list is complete.
    """
    _send(os.killpg, process.pid, signal.SIGSTOP)
    found: set[int] = set()
    while new := _descendants(process.pid) - found:
        for pid in new:
            _send(os.kill, pid, signal.SIGSTOP)
        found |= new
    _send(os.killpg, process.pid, signal.SIGKILL)
    for pid in found:
        _send(os.kill, pid, signal.SIGKILL)


def stop_all() -> None:
    """Stop the running suites. A suite that starts at the same time sees _stopping and stops itself."""
    _stopping.set()
    with _live_lock:
        for process in _live:
            _kill(process)


class Stopped(Exception):
    pass


def free_turn(files: list) -> bool:
    for file in files:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            pass
    return False


@contextmanager
def turn(suite: str):
    """Wait until less than TURNS large suites run on this Mac.

    An antivirus and macOS check each process that starts, and a Mac with Kaspersky starts about 500 processes per second,
    with 8 or with 16 tests at a time. The suites of several sessions share that rate, and each one can go over its time
    limit. The system frees a lock when this process ends, and the suite does not inherit it.
    """
    TURN_DIR.mkdir(parents=True, exist_ok=True)
    files = [open(TURN_DIR / f"tests-{i}.lock", "a") for i in range(TURNS)]
    try:
        if not free_turn(files):
            print(f"     {suite} waits: {TURNS} large suites run on this Mac", flush=True)
            while not free_turn(files):
                if _stopping.wait(TURN_POLL):
                    raise Stopped
        yield
    finally:
        for file in files:
            file.close()


def pytest_command(suite: str, platform: str = sys.platform) -> list[str]:
    if platform != "darwin" or suite not in SPLIT:
        return PYTEST
    processes = min(SPLIT[suite], os.cpu_count() or 1)
    return [*PYTEST[:2], "--with", "pytest-xdist", *PYTEST[2:], "-n", str(processes)]


def run_suite(repo: Path, suite: str, timeout: float, base: list[str] | None = None,
              platform: str = sys.platform) -> Result:
    """Run one suite. The time and the timeout start after the wait for the turn."""
    try:
        with turn(suite) if platform == "darwin" and suite in SPLIT else nullcontext():
            return _run(repo, suite, timeout, base)
    except Stopped:
        return Result(suite, False, 0, f"{suite} did not start")


def _run(repo: Path, suite: str, timeout: float, base: list[str] | None) -> Result:
    start = time.monotonic()
    base = base or pytest_command(suite)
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
    parser.add_argument("--timeout", type=float, default=300, help="seconds for each suite, without the wait for its turn (default: 300)")
    parser.add_argument("--list", action="store_true", help="print the suites and run nothing")
    parser.add_argument("--changed", metavar="BASE", help="run only the suites that the changes since BASE can reach")
    args = parser.parse_args(argv)
    if args.changed and args.suites:
        parser.error("--changed selects the suites: do not name them too")
    suites = args.suites or discover(REPO)
    if args.changed:
        every = len(suites)
        suites = select(REPO, suites, changed_files(REPO, args.changed))
        print(f"{len(suites)} of {every} suites for the changes since {args.changed}", file=sys.stderr, flush=True)
    if not args.suites:
        suites = slow_first(suites)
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
