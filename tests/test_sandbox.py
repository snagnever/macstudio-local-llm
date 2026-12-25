"""The graders run code that a model wrote. These tests pin what that code cannot reach."""
import socket
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bench2  # noqa: E402

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="sandbox-exec exists only on macOS")

HUMANEVAL_Q = {
    "entry_point": "total",
    "prompt": "def total(xs):\n    \"\"\"Sum of the items.\"\"\"\n",
    "test_code": "def check(f):\n    assert f([1, 2]) == 3\n",
}
# Right only when the grader's environment does not reach the answer.
HUMANEVAL_ANSWER = "import os\n\ndef total(xs):\n    assert 'BENCH2_SECRET' not in os.environ\n    return sum(xs)\n"
STDIN_Q = {"question_id": "echo", "testtype": "stdin",
           "test_cases": [{"testtype": "stdin", "input": "7", "output": "7"}]}
STDIN_ANSWER = "```python\nimport os\nprint('leak' if 'BENCH2_SECRET' in os.environ else input())\n```"


def _run(tmp_path, source, stdin=None):
    program = tmp_path / "program.py"
    program.write_text(source)
    return bench2.run_isolated(str(program), stdin=stdin, timeout=10)


def test_program_runs_with_the_standard_library_and_stdin(tmp_path):
    proc = _run(tmp_path, "import json, math\nprint(json.dumps(math.floor(float(input()))))\n", stdin="2.5")
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "2\n", "")


def test_program_cannot_open_a_network_connection(tmp_path):
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        server.settimeout(0.5)
        port = server.getsockname()[1]
        proc = _run(tmp_path, (
            "import socket\n"
            "try:\n"
            f"    socket.create_connection(('127.0.0.1', {port}), timeout=2)\n"
            "    print('connected')\n"
            "except OSError:\n"
            "    print('blocked')\n"))
        assert proc.stdout == "blocked\n", proc.stderr
        with pytest.raises(socket.timeout):
            server.accept()


def test_program_cannot_read_a_file_of_the_home_directory(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    (home / "notes.txt").write_text("private")
    monkeypatch.setenv("HOME", str(home))
    proc = _run(tmp_path, (
        "try:\n"
        f"    print(open({str(home / 'notes.txt')!r}).read())\n"
        "except OSError:\n"
        "    print('blocked')\n"))
    assert proc.stdout == "blocked\n", proc.stderr


def test_program_cannot_list_the_real_home_directory(tmp_path):
    # The interpreter of uv lives below the home directory: its rule must not open the rest.
    proc = _run(tmp_path, (
        "import os\n"
        "try:\n"
        f"    os.listdir({str(Path.home())!r})\n"
        "    print('listed')\n"
        "except OSError:\n"
        "    print('blocked')\n"))
    assert proc.stdout == "blocked\n", proc.stderr


def test_program_cannot_read_a_file_outside_the_home_directory(tmp_path):
    # The temporary directories of the user hold files of other programs.
    assert Path.home() not in tmp_path.resolve().parents
    (tmp_path / "other.txt").write_text("private")
    proc = _run(tmp_path, (
        "try:\n"
        f"    print(open({str(tmp_path / 'other.txt')!r}).read())\n"
        "except OSError:\n"
        "    print('blocked')\n"))
    assert proc.stdout == "blocked\n", proc.stderr


def test_program_cannot_run_another_program(tmp_path):
    # A program such as /usr/bin/open asks the system to start a process with no sandbox.
    proc = _run(tmp_path, (
        "import subprocess\n"
        "try:\n"
        "    subprocess.run(['/usr/bin/true'], check=True)\n"
        "    print('ran')\n"
        "except (OSError, subprocess.SubprocessError):\n"
        "    print('blocked')\n"))
    assert proc.stdout == "blocked\n", proc.stderr


def test_program_cannot_reach_the_service_that_starts_applications(tmp_path):
    proc = _run(tmp_path, (
        "import ctypes\n"
        "libc = ctypes.CDLL(None)\n"
        "bootstrap = ctypes.c_uint.in_dll(libc, 'bootstrap_port')\n"
        "port = ctypes.c_uint()\n"
        "status = libc.bootstrap_look_up(bootstrap, b'com.apple.coreservices.launchservicesd', ctypes.byref(port))\n"
        "print('reached' if status == 0 else 'blocked')\n"))
    assert proc.stdout == "blocked\n", proc.stderr


@pytest.mark.xfail(reason="known limit: sandbox-exec has no rule that blocks KERN_PROCARGS2")
def test_program_cannot_read_the_arguments_and_environment_of_the_grader(tmp_path):
    # KERN_PROCARGS2 returns the arguments and the start environment of a process of the same user.
    # These rules do not block it on macOS 26.6: sysctl-read, process-info*, syscall-unix.
    proc = _run(tmp_path, (
        "import ctypes, os\n"
        "libc = ctypes.CDLL(None)\n"
        "mib = (ctypes.c_int * 3)(1, 49, os.getppid())  # CTL_KERN, KERN_PROCARGS2\n"
        "size = ctypes.c_size_t(1 << 20)\n"
        "data = ctypes.create_string_buffer(size.value)\n"
        "status = libc.sysctl(mib, 3, data, ctypes.byref(size), None, 0)\n"
        "print('read' if status == 0 and size.value else 'blocked')\n"))
    assert proc.stdout == "blocked\n", proc.stderr


def test_program_cannot_write_outside_its_working_directory(tmp_path):
    target = tmp_path / "out.txt"
    proc = _run(tmp_path, (
        "try:\n"
        f"    open({str(target)!r}, 'w').write('x')\n"
        "    print('written')\n"
        "except OSError:\n"
        "    print('blocked')\n"))
    assert proc.stdout == "blocked\n", proc.stderr
    assert not target.exists()


def test_program_can_write_in_its_working_directory(tmp_path):
    proc = _run(tmp_path, "open('scratch.txt', 'w').write('x')\nprint(open('scratch.txt').read())\n")
    assert (proc.returncode, proc.stdout) == (0, "x\n"), proc.stderr


def test_program_does_not_get_the_environment_of_the_grader(tmp_path, monkeypatch):
    monkeypatch.setenv("BENCH2_SECRET", "token")
    proc = _run(tmp_path, "import os\nprint(os.environ.get('BENCH2_SECRET'))\n")
    assert proc.stdout == "None\n", proc.stderr


def test_humaneval_answer_runs_isolated(monkeypatch):
    monkeypatch.setenv("BENCH2_SECRET", "token")
    ok, _, reason = bench2.grade("humaneval", HUMANEVAL_Q, HUMANEVAL_ANSWER, "stop")
    assert ok and reason == "pass", reason


def test_livecodebench_answer_runs_isolated(monkeypatch):
    monkeypatch.setenv("BENCH2_SECRET", "token")
    ok, _, reason = bench2.grade_livecodebench(STDIN_Q, STDIN_ANSWER)
    assert ok and reason == "pass", reason


def test_grader_stops_when_the_sandbox_is_missing(monkeypatch):
    monkeypatch.setattr(bench2, "SANDBOX_EXEC", "/nonexistent/sandbox-exec")
    with pytest.raises(bench2.SandboxUnavailable):
        bench2.grade("humaneval", HUMANEVAL_Q, HUMANEVAL_ANSWER, "stop")
    with pytest.raises(bench2.SandboxUnavailable):
        bench2.grade_livecodebench(STDIN_Q, STDIN_ANSWER)


def test_grader_runs_without_the_sandbox_only_when_told_to(monkeypatch):
    monkeypatch.setattr(bench2, "SANDBOX_EXEC", "/nonexistent/sandbox-exec")
    monkeypatch.setattr(bench2, "SANDBOX_ENABLED", False)
    ok, _, reason = bench2.grade("humaneval", HUMANEVAL_Q, HUMANEVAL_ANSWER, "stop")
    assert ok and reason == "pass", reason
