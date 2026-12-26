import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import self_contained as sc


@pytest.fixture
def repo(tmp_path):
    """add(files) writes tracked files. The campaigns old-2026-01 and new-2027-01 always exist."""
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)

    def add(files):
        for name, text in files.items():
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
        return tmp_path

    add({"bench/old-2026-01/plan.md": "", "bench/new-2027-01/plan.md": ""})
    return add


@pytest.mark.parametrize("name,line,target", [
    ("a.sh", 'bash "$REPO/bench/old-2026-01/scripts/run.sh" arm', "bench/old-2026-01/scripts/run.sh"),
    ("a.sh", 'source "$HERE/../old-2026-01/scripts/lib.sh"', "bench/old-2026-01/scripts/lib.sh"),
    ("a.sh", 'P="${P:-$REPO/bench/old-2026-01/scripts/run.sh}"', "bench/old-2026-01/scripts/run.sh"),
    ("a.py", 'X = REPO / "bench" / "old-2026-01" / "scripts" / "p.py"', "bench/old-2026-01/scripts/p.py"),
    ("a.py", 'sys.path.insert(0, str(REPO / "bench/old-2026-01/scripts"))', "bench/old-2026-01/scripts"),
    ("a.py", 'HARNESS = BENCH / "old-2026-01"', "bench/old-2026-01"),
])
def test_a_script_of_another_campaign_is_found(repo, name, line, target):
    root = repo({f"bench/new-2027-01/scripts/{name}": line + "\n"})
    assert sc.executables(sc.references(root)) == {("new-2027-01", target)}


@pytest.mark.parametrize("name,text", [
    ("a.py", 'R = REPO / "bench/old-2026-01/results/x.json"\n'),           # another campaign's results are data
    ("a.py", 'LABEL = {"old-2026-01": "the old arm"}\n'),                  # a name, not a path
    ("a.py", '"""Based on bench/old-2026-01/scripts/run.sh."""\nX = 1\n'),  # docstring
    ("a.py", "X = 1  # like bench/old-2026-01/scripts/run.sh\n"),
    ("a.sh", "# like bench/old-2026-01/scripts/run.sh\nX=1  # bench/old-2026-01/scripts/b.sh\n"),
    ("a.py", 'X = REPO / "bench/new-2027-01/scripts/own.py"\n'),
    ("a.py", 'X = REPO / "bench/old-2026-01-b/scripts/own.py"\n'),         # the name is a prefix of another name
])
def test_data_names_and_comments_are_allowed(repo, name, text):
    root = repo({f"bench/new-2027-01/scripts/{name}": text})
    assert sc.executables(sc.references(root)) == set()


def test_logs_demos_and_sample_repos_are_not_read(repo):
    line = 'X = "bench/old-2026-01/scripts/run.sh"\n'
    root = repo({f"bench/new-2027-01/{d}/a.py": line for d in ("logs", "demos/x", "results", "tests/fixtures/r",
                                                               "scripts/claude-tasks/r")})
    assert sc.references(root).get("new-2027-01", set()) == set()


def test_references_outside_bench_are_found(repo):
    root = repo({"bench/new-2027-01/scripts/a.py": 'P = REPO / "reports" / "x.html"\nD = "docs/models/m.md"\n'})
    assert sc.references(root)["new-2027-01"] == {"reports/x.html", "docs/models/m.md"}


def test_check_fails_on_a_new_reference_and_names_the_rule(repo, capsys):
    root = repo({"bench/new-2027-01/scripts/a.sh": "bash bench/old-2026-01/scripts/run.sh\n", "exceptions.txt": ""})
    assert sc.check(root, root / "exceptions.txt") == 1
    out = capsys.readouterr().out
    assert "new-2027-01 bench/old-2026-01/scripts/run.sh" in out and "AGENTS.md" in out


def test_check_accepts_a_recorded_exception(repo):
    root = repo({"bench/new-2027-01/scripts/a.sh": "bash bench/old-2026-01/scripts/run.sh\n",
                 "exceptions.txt": "# why\nnew-2027-01 bench/old-2026-01/scripts/run.sh\n"})
    assert sc.check(root, root / "exceptions.txt") == 0


def test_check_fails_on_an_exception_that_nothing_uses(repo, capsys):
    root = repo({"exceptions.txt": "new-2027-01 bench/old-2026-01/scripts/run.sh\n"})
    assert sc.check(root, root / "exceptions.txt") == 1
    assert "remove" in capsys.readouterr().out
