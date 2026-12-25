import subprocess
import sys
from pathlib import Path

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
