import os
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_tests


def git_repo(tmp_path, files):
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    return tmp_path


def test_discover_takes_new_suites_and_skips_sample_repos(tmp_path):
    repo = git_repo(tmp_path, {
        "bench/new-2027-01/tests/test_a.py": "",
        "tools/x/tests/test_b.py": "",
        "tools/x/tests/fixtures/repo/tests/test_c.py": "",
        "bench/c/scripts/claude-tasks/repo-a/tests/test_d.py": "",
        "bench/no-tests/tests/helper.py": ""})
    assert run_tests.discover(repo) == ["bench/new-2027-01/tests", "tools/x/tests"]


@pytest.fixture
def campaigns(tmp_path):
    """A closed and a running campaign, a page test, and the suites of tools/."""
    return git_repo(tmp_path, {
        "bench/closed/campaign.yaml": "id: closed\nstatus: done\n", "bench/closed/tests/test_a.py": "",
        "bench/running/campaign.yaml": "id: running\nstatus: running\n", "bench/running/tests/test_a.py": "",
        "bench/no-manifest/tests/test_a.py": "",
        "bench/page/campaign.yaml": "id: page\nstatus: done\n",
        "bench/page/tests/test_a.py": 'PAGE = REPO / "reports/page.html"\n',
        "bench/all-pages/campaign.yaml": "id: all-pages\nstatus: done\n",
        "bench/all-pages/tests/test_a.py": 'PAGES = REPO / "reports"\n',
        "bench/user/campaign.yaml": "id: user\nstatus: done\n",
        "bench/user/tests/test_a.py": 'RUN = REPO / "bench/closed/scripts/run.sh"\n',
        "tools/x/tests/test_b.py": ""})


ALL = ["bench/all-pages/tests", "bench/closed/tests", "bench/no-manifest/tests", "bench/page/tests",
       "bench/running/tests", "bench/user/tests", "tools/x/tests"]


@pytest.mark.parametrize("changed,campaign_suites", [
    ("README.md", []),
    ("bench/closed/results/x.json", ["closed"]),
    ("bench/closed/scripts/run.sh", ["closed", "user"]),              # user runs this script
    ("tools/scripts/serve.sh", ["no-manifest", "running"]),           # a closed campaign is frozen
    ("reports/page.html", ["all-pages", "page"]),
    ("reports/other.html", ["all-pages"]),
])
def test_select_runs_the_tools_and_the_campaigns_that_the_change_reaches(campaigns, changed, campaign_suites):
    assert run_tests.discover(campaigns) == ALL
    assert run_tests.select(campaigns, ALL, [changed]) == [f"bench/{c}/tests" for c in campaign_suites] + ["tools/x/tests"]


@pytest.mark.parametrize("changed", ["tools/ci/run_tests.py", "tools/ci/self_contained.py", "pytest.ini",
                                     ".github/workflows/tests.yml"])
def test_select_runs_everything_when_the_runner_changes(campaigns, changed):
    assert run_tests.select(campaigns, ALL, [changed]) == ALL


@pytest.mark.parametrize("changed,runs", [
    ("README.md", False), ("bench/running/campaign.yaml", False), ("tools/scripts/rig-live/index.html", False),
    ("tools/benchmark.py", False),                                    # not in the folder tools/bench/
    ("tools/bench/stats.py", True), ("tools/bench/README.md", True), ("tools/scripts/rig-drivers/lib.sh", True),
    ("bench/benchmark-standard-2026-12/results/new.jsonl", True), ("pytest.ini", True),
])
def test_the_suite_of_tools_bench_runs_only_when_its_inputs_change(campaigns, changed, runs):
    selected = run_tests.select(campaigns, ["tools/bench/tests", "tools/x/tests"], [changed])
    assert selected == ["tools/bench/tests"] * runs + ["tools/x/tests"]


def test_every_suite_with_inputs_exists_and_so_does_each_input():
    assert set(run_tests.INPUTS) <= set(run_tests.discover(run_tests.REPO))
    assert [p for paths in run_tests.INPUTS.values() for p in paths if not (run_tests.REPO / p).exists()] == []


def test_the_inputs_of_tools_bench_have_every_path_that_its_code_names():
    """A path that the code builds at run time is not seen here. The run of every night covers it."""
    repo, inputs = run_tests.REPO, run_tests.INPUTS["tools/bench/tests"]
    missing = set()
    for file in run_tests.self_contained.tracked(repo):
        if file.startswith("tools/bench/") and file.endswith((".py", ".sh")):
            for name in re.findall(r"[\w.-]+(?:/[\w.-]+)+", run_tests.self_contained.code(repo / file)):
                for path in (name, f"tools/{name}", f"bench/{name}"):
                    if (repo / path).exists() and not any(run_tests.is_named(i, path) for i in inputs):
                        missing.add(f"{file}: {path}")
    assert not missing, f"add these paths to INPUTS in tools/ci/run_tests.py: {sorted(missing)}"


def test_changed_files_include_both_names_of_a_rename(tmp_path):
    repo = git_repo(tmp_path, {"a.txt": "one\ntwo\nthree\n", "b.txt": "b"})
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run([*git, "commit", "-qm", "1"], cwd=repo, check=True)
    (repo / "a.txt").rename(repo / "c.txt")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run([*git, "commit", "-qm", "2"], cwd=repo, check=True)
    assert run_tests.changed_files(repo, "HEAD^1") == ["a.txt", "c.txt"]


def test_an_unknown_base_stops_the_run(capsys):
    with pytest.raises(subprocess.CalledProcessError):
        run_tests.main(["--changed", "no-such-commit", "--list"])


def test_the_slow_suites_start_first():
    slow = run_tests.SLOW_FIRST[0]
    assert run_tests.slow_first(["a/tests", slow, "z/tests"]) == [slow, "a/tests", "z/tests"]


def test_every_slow_suite_exists():
    assert set(run_tests.SLOW_FIRST) <= set(run_tests.discover(run_tests.REPO))


def test_only_a_split_suite_on_a_mac_runs_in_several_processes():
    command = run_tests.pytest_command("tools/tests", "darwin")
    assert command[:4] == ["uv", "run", "--with", "pytest-xdist"] and command[-2] == "-n" and int(command[-1]) >= 1
    assert run_tests.pytest_command("tools/tests", "linux") == run_tests.PYTEST
    assert run_tests.pytest_command("tools/ci/tests", "darwin") == run_tests.PYTEST


def test_every_split_suite_exists():
    assert set(run_tests.SPLIT) <= set(run_tests.discover(run_tests.REPO))


@pytest.fixture
def turns(tmp_path, monkeypatch):
    monkeypatch.setattr(run_tests, "TURN_DIR", tmp_path / "cache")
    monkeypatch.setattr(run_tests, "TURN_POLL", 0.02)
    return [tmp_path / f"cache/tests-{i}.lock" for i in range(run_tests.TURNS)]


HOLD = """import fcntl, sys, time
files = [open(name, "a") for name in sys.argv[2:]]
for file in files: fcntl.flock(file, fcntl.LOCK_EX)
print("held", flush=True)
time.sleep(float(sys.argv[1]))"""


def hold(paths, seconds):
    """Another session that has these turns."""
    paths[0].parent.mkdir(exist_ok=True)
    process = subprocess.Popen([sys.executable, "-c", HOLD, str(seconds), *map(str, paths)], stdout=subprocess.PIPE, text=True)
    assert process.stdout.readline() == "held\n"
    return process


def test_a_split_suite_waits_for_another_session_and_the_wait_is_not_in_its_time(tmp_path, turns, capsys):
    other = hold(turns, 1.5)
    start = time.monotonic()
    result = run_tests.run_suite(tmp_path, "tools/tests", 1.2, base=[sys.executable, "-c", "print('1 passed')"], platform="darwin")
    assert result.ok, result.output
    assert time.monotonic() - start > 1 and result.seconds < 1.2 and other.wait(5) == 0
    assert "tools/tests waits" in capsys.readouterr().out


def test_a_split_suite_starts_when_one_turn_is_free(tmp_path, turns, capsys):
    other = hold(turns[:-1], 30)
    try:
        assert run_tests.run_suite(tmp_path, "tools/tests", 5, base=[sys.executable, "-c", ""], platform="darwin").ok
        assert "waits" not in capsys.readouterr().out
    finally:
        other.kill()
        other.wait()


def test_one_session_never_waits_for_itself():
    assert run_tests.TURNS >= len(run_tests.SPLIT)


@pytest.mark.parametrize("suite,platform", [("tools/ci/tests", "darwin"), ("tools/tests", "linux")])
def test_the_other_suites_and_the_ci_do_not_wait(tmp_path, turns, suite, platform):
    other = hold(turns, 30)
    try:
        assert run_tests.run_suite(tmp_path, suite, 5, base=[sys.executable, "-c", ""], platform=platform).ok
        assert other.poll() is None
    finally:
        other.kill()
        other.wait()


def test_a_session_that_dies_gives_the_turn_back(tmp_path, turns):
    other = hold(turns, 30)
    other.kill()
    other.wait()
    assert run_tests.run_suite(tmp_path, "tools/tests", 5, base=[sys.executable, "-c", ""], platform="darwin").ok


def test_a_process_that_a_suite_leaves_behind_does_not_keep_the_turn(tmp_path, turns):
    left = ("import subprocess, sys; print(subprocess.Popen(['sleep', '30'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,"
            " close_fds=False).pid)")
    result = run_tests.run_suite(tmp_path, "tools/tests", 5, base=[sys.executable, "-c", left], platform="darwin")
    try:
        hold(turns, 0).wait(5)      # it needs every turn, so it does not start if the process has one
    finally:
        os.kill(int(result.output), signal.SIGKILL)


def test_a_stop_ends_the_wait(tmp_path, turns, monkeypatch):
    other = hold(turns, 30)
    stopping = threading.Event()
    monkeypatch.setattr(run_tests, "_stopping", stopping)
    threading.Timer(0.2, stopping.set).start()
    try:
        result = run_tests.run_suite(tmp_path, "tools/tests", 5, base=[sys.executable, "-c", "print('ran')"], platform="darwin")
        assert not result.ok and "ran" not in result.output
    finally:
        other.kill()
        other.wait()


def test_exit_code_5_is_ok_only_when_tests_were_deselected():
    assert run_tests.is_success(0, "3 passed in 0.1s")
    assert run_tests.is_success(5, "2 deselected in 0.01s")
    assert not run_tests.is_success(5, "no tests ran in 0.01s")
    assert not run_tests.is_success(1, "1 failed, 2 passed in 0.1s")


def test_run_suite_reports_the_exit_code_and_the_output(tmp_path):
    ok = run_tests.run_suite(tmp_path, "a/tests", 30, base=[sys.executable, "-c", "print('1 passed')"])
    bad = run_tests.run_suite(tmp_path, "a/tests", 30, base=[sys.executable, "-c", "import sys; sys.exit('boom')"])
    assert ok.ok and "1 passed" in ok.output
    assert not bad.ok and "boom" in bad.output


def test_timeout_is_a_failure_with_the_suite_name(tmp_path):
    # The grandchild inherits the output pipe: killing only the direct child would hang until it exits.
    code = "import subprocess, sys; subprocess.run([sys.executable, '-c', 'import time; time.sleep(30)'])"
    result = run_tests.run_suite(tmp_path, "slow/tests", 0.5, base=[sys.executable, "-c", code])
    assert not result.ok and result.seconds < 5
    assert "slow/tests" in result.output and "timed out" in result.output


def is_running(pid):
    return subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()[:1] not in ("", "Z")


def test_timeout_stops_a_process_that_has_its_own_session(tmp_path):
    """with_server.py starts its model server in a new session, and that server starts an engine."""
    engine = "import os, time; open('engine', 'w').write(str(os.getpid())); time.sleep(30)"
    server = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {engine!r}])"
    code = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {server!r}], start_new_session=True)"
    other = subprocess.Popen(["sleep", "30"], start_new_session=True)  # not of the suite
    try:
        result = run_tests.run_suite(tmp_path, "slow/tests", 3, base=[sys.executable, "-c", code])
        assert "timed out" in result.output
        pid = int((tmp_path / "engine").read_text())
        deadline = time.monotonic() + 5
        while (left := is_running(pid)) and time.monotonic() < deadline:
            time.sleep(0.05)
        if left:
            os.kill(pid, signal.SIGKILL)  # a failed test must not leave it
        assert not left
        assert other.poll() is None
    finally:
        other.kill()
        other.wait()


def test_main_runs_every_suite_and_reports_the_failure(monkeypatch, capsys):
    ran = []

    def fake(repo, suite, timeout, base=None):
        ran.append(suite)
        return run_tests.Result(suite, suite != "b/tests", 0.1, f"output of {suite}\nsummary")

    monkeypatch.setattr(run_tests, "run_suite", fake)
    assert run_tests.main(["--jobs", "1", "a/tests", "b/tests", "c/tests"]) == 1
    out = capsys.readouterr().out
    assert ran == ["a/tests", "b/tests", "c/tests"]
    assert "output of b/tests" in out and "output of a/tests" not in out
    assert run_tests.main(["--jobs", "1", "a/tests"]) == 0


def test_main_refuses_a_suite_that_does_not_exist(capsys):
    assert run_tests.main(["bench/typo/tests"]) == 1
    assert "bench/typo/tests" in capsys.readouterr().out


def test_main_shows_the_skipped_tests_of_a_passing_suite(monkeypatch, capsys):
    output = "s\nSKIPPED [1] a/tests/test_page.py:10: node is not installed\n3 passed, 1 skipped in 0.1s"
    monkeypatch.setattr(run_tests, "run_suite", lambda repo, suite, timeout: run_tests.Result(suite, True, 0.1, output))
    assert run_tests.main(["a/tests"]) == 0
    assert "node is not installed" in capsys.readouterr().out


def test_ctrl_c_stops_the_running_suite_and_the_queue(tmp_path):
    # Each fake suite writes its pid to a file and sleeps.
    child = "import os, sys, time; open(sys.argv[1], 'w').write(str(os.getpid())); time.sleep(30)"
    code = (f"import sys; sys.path.insert(0, {str(Path(run_tests.__file__).parent)!r}); import run_tests\n"
            "real = run_tests.run_suite\n"
            f"run_tests.run_suite = lambda repo, suite, timeout: real(repo, suite, timeout, [sys.executable, '-c', {child!r}])\n"
            "sys.exit(run_tests.main(['--jobs', '1', *sys.argv[1:]]))")
    first, second = tmp_path / "first", tmp_path / "second"
    runner = subprocess.Popen([sys.executable, "-c", code, str(first), str(second)], start_new_session=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        deadline = time.monotonic() + 10
        while not (first.exists() and first.read_text()) and time.monotonic() < deadline:
            time.sleep(0.05)
        runner.send_signal(signal.SIGINT)
        output, _ = runner.communicate(timeout=5)
    finally:
        runner.kill()
    assert runner.returncode == 130, output
    assert not second.exists()
    with pytest.raises(ProcessLookupError):
        os.kill(int(first.read_text()), 0)
