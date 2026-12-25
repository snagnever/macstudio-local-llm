import os
import signal
import subprocess
import sys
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
