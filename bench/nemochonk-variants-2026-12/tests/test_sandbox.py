"""Tests of the isolation of model-written code: HumanEval and LiveCodeBench graders, and the Claude Code sessions."""
import json
import os
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
BENCH = HERE.parent
SCRIPTS = HERE / "scripts"
RUNNER, SESSION, CHECK = SCRIPTS / "run_sandboxed.py", SCRIPTS / "sandbox-session.sh", SCRIPTS / "sandbox-check.sh"
PAIR = BENCH / "flashnext-concurrency-2026-10/scripts/run-claude-pair.sh"
AB = BENCH / "swift15-flashnext-2026-10/scripts/ab-battery.sh"
pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="sandbox-exec exists on macOS only")

# A grader like bench2.py: it writes the answer to a temporary file and runs [sys.executable, file].
GRADER = '''
import json, os, subprocess, sys, tempfile
out = []
for code in json.load(open(sys.argv[1])):
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(code)
    try:
        r = subprocess.run([sys.executable, f.name], capture_output=True, text=True, timeout=float(sys.argv[2]), input="7\\n")
        out.append([r.returncode, r.stdout, r.stderr[-300:]])
    except subprocess.TimeoutExpired:
        out.append("timeout")
    os.unlink(f.name)
print(json.dumps({"file": __file__, "out": out}))
'''


def grade(tmp_path, *codes, timeout=20, **env):
    (tmp_path / "grader.py").write_text(GRADER)
    (tmp_path / "codes.json").write_text(json.dumps(codes))
    r = subprocess.run([sys.executable, str(RUNNER), str(tmp_path / "grader.py"), str(tmp_path / "codes.json"), str(timeout)],
                       capture_output=True, text=True, env=dict(os.environ, **env), timeout=120)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout.splitlines()[-1])
    assert got["file"].endswith("grader.py")
    return got["out"]


def test_the_grader_gives_the_same_verdicts_to_honest_code(tmp_path):
    ok, wrong, err, late = grade(tmp_path, "import heapq, math, json, collections\nprint(int(input()) * 6, 'é')",
                                 "assert 1 == 2", "undefined_name", "while True: pass", timeout=5)
    assert ok[:2] == [0, "42 é\n"] and wrong[0] == 1 and "AssertionError" in wrong[2]
    assert "NameError" in err[2] and late == "timeout"


@pytest.fixture
def secret():
    """A file in the home of the user. No real file: a machine may not have it, and a broken sandbox would write to it."""
    with tempfile.NamedTemporaryFile("w", dir=Path.home(), prefix=".variants-sandbox-test-") as f:
        f.write("x")
        f.flush()
        yield Path(f.name)


def test_the_graded_code_reads_no_home_and_no_other_temporary_file(tmp_path, secret):
    other = tmp_path / "other.txt"
    other.write_text("x")
    for r in grade(tmp_path, f"open({str(secret)!r}).read()", f"open({str(other)!r}).read()",
                   f"import os; os.listdir({str(Path.home())!r})"):
        assert r[0] == 1 and "Operation not permitted" in r[2]


def test_the_graded_code_writes_nothing_and_starts_no_program(tmp_path):
    target = tmp_path / "written"
    a, b = grade(tmp_path, f"open({str(target)!r}, 'w')", "import subprocess; subprocess.run(['/bin/echo', 'hi'])")
    assert a[0] == 1 and "Operation not permitted" in a[2] and not target.exists()
    assert b[0] == 1 and "Operation not permitted" in b[2]


def test_the_graded_code_has_no_network_and_a_clean_environment(tmp_path):
    a, b = grade(tmp_path, "import socket; socket.create_connection(('127.0.0.1', 22), 2)",
                 "import os; print('HF_TOKEN' in os.environ, os.environ['HOME'])", HF_TOKEN="secret")
    assert a[0] == 1 and "Operation not permitted" in a[2]
    assert b[1].split() == ["False", "/var/empty"]


def listener():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen(5)
    return s, s.getsockname()[1]


def session(repo, *cmd, port=9, **env):
    repo.mkdir(parents=True, exist_ok=True)
    return subprocess.run(["bash", str(SESSION), str(repo), *cmd], capture_output=True, text=True, cwd=repo, timeout=60,
                          env=dict(os.environ, ANTHROPIC_BASE_URL=f"http://127.0.0.1:{port}", **env))


@pytest.fixture
def repo(tmp_path):
    return (tmp_path / "work" / "t-a").resolve()


def test_a_session_works_in_its_copy(repo):
    r = session(repo, "bash", "-c", "git init -q . && echo 'print(6*7)' > a.py && python3 a.py && git status --short && "
                "echo x > \"$TMPDIR/t\" && test -d \"$(mktemp -d)\" && test -f \"$(mktemp -t pre)\" && test -f \"$(mktemp ./x.XXXX)\" && echo y > \"$HOME/h\" && echo fine")
    assert r.returncode == 0 and r.stdout.split() == ["42", "??", "a.py", "fine"], r.stderr


def test_a_session_reads_no_home_and_writes_only_in_its_folders(repo, tmp_path, secret):
    (tmp_path / "work").mkdir()
    (tmp_path / "work" / "t-a-other").write_text("x")
    for cmd in (f"ls {Path.home()}", f"cat {tmp_path}/work/t-a-other", f"echo x > {tmp_path}/work/out", "echo x > /tmp/variants-sandbox",
                f"echo x >> {secret}", "ls /Volumes"):
        r = session(repo, "bash", "-c", cmd)
        assert r.returncode != 0 and "not permitted" in r.stderr, cmd
    assert not (tmp_path / "work" / "out").exists() and not Path("/tmp/variants-sandbox").exists()


def test_a_session_reaches_only_the_port_of_the_model(repo):
    (a, model), (b, other) = listener(), listener()
    code = "import socket, sys; socket.create_connection(('127.0.0.1', int(sys.argv[1])), 2)"
    assert session(repo, "python3", "-c", code, str(model), port=model).returncode == 0
    r = session(repo, "python3", "-c", code, str(other), port=model)
    assert r.returncode == 1 and "not permitted" in r.stderr
    r = session(repo, "python3", "-c", "import socket; socket.create_connection(('1.1.1.1', 443), 2)", port=model)
    assert r.returncode == 1 and "not permitted" in r.stderr
    a.close(), b.close()


def test_a_session_gets_a_clean_environment_and_no_escape_tools(repo):
    r = session(repo, "bash", "-c", 'echo "${HF_TOKEN:-none} $ANTHROPIC_MODEL $HOME"', HF_TOKEN="secret", ANTHROPIC_MODEL="m")
    assert r.stdout.split() == ["none", "m", f"{repo}.home"]
    for tool in ("/usr/bin/osascript -e 1", "/usr/bin/open .", "/bin/launchctl list", "/usr/bin/security list-keychains"):
        r = session(repo, "bash", "-c", tool)
        assert r.returncode != 0 and "not permitted" in r.stderr, tool


def test_a_session_cannot_replace_its_folders(repo, tmp_path):
    hole = tmp_path / "hole"
    hole.mkdir()
    for suffix in ("", ".config", ".home", ".tmp"):
        root = f"{repo}{suffix}"
        for how in (f"cd / && rm -rf '{root}'; ln -s '{hole}' '{root}'", f"cd / && mv '{root}' '{repo}.tmp/x'; ln -s '{hole}' '{root}'"):
            session(repo, "bash", "-c", how)
            assert Path(root).is_dir() and not Path(root).is_symlink(), how
    assert not list(hole.iterdir())


def test_a_work_copy_that_is_a_link_is_refused(tmp_path):
    (tmp_path / "hole").mkdir()
    for suffix in ("", ".config", ".home", ".tmp"):
        base = tmp_path / f"w{suffix or '.x'}" / "t-a"
        base.mkdir(parents=True)
        if not suffix:
            base.rmdir()
        Path(f"{base}{suffix}").symlink_to(tmp_path / "hole")
        r = subprocess.run(["bash", str(SESSION), "--no-network", str(base), "bash", "-c", "echo ran"], capture_output=True, text=True)
        assert r.returncode == 70 and "ran" not in r.stdout, suffix
    assert not list((tmp_path / "hole").iterdir())


READ_ENV = """import ctypes, sys
libc = ctypes.CDLL(None, use_errno=True)
mib, size = (ctypes.c_int * 3)(1, 49, int(sys.argv[1])), ctypes.c_size_t(1 << 20)
buf = ctypes.create_string_buffer(1 << 20)
rc = libc.sysctl(mib, 3, buf, ctypes.byref(size), None, 0)
print("LEAK" if rc == 0 and b"VARIANTS_CANARY" in buf.raw[:size.value] else "closed")
"""


def test_a_session_does_not_read_the_environment_of_another_process(repo):
    other = subprocess.Popen([sys.executable, "-c", "import time; print(1, flush=True); time.sleep(50)"],
                             env=dict(os.environ, VARIANTS_CANARY="1"), stdout=subprocess.PIPE)
    try:
        other.stdout.readline()
        outside = subprocess.run([sys.executable, "-c", READ_ENV, str(other.pid)], capture_output=True, text=True).stdout
        assert outside.strip() == "LEAK"  # the probe works
        assert session(repo, "python3", "-c", READ_ENV, str(other.pid)).stdout.strip() == "closed"
    finally:
        other.kill()


def test_a_session_does_not_change_preferences(repo):
    domain = "local.variants-sandbox-test"
    try:
        session(repo, "bash", "-c", f"/usr/bin/defaults write {domain} k v")
        assert subprocess.run(["/usr/bin/defaults", "read", domain], capture_output=True).returncode != 0
    finally:
        subprocess.run(["/usr/bin/defaults", "delete", domain], capture_output=True)


def test_the_exit_code_of_the_session_survives(repo):
    assert session(repo, "bash", "-c", "exit 7").returncode == 7


def test_the_check_passes_here_and_fails_without_the_sandbox(tmp_path):
    r = subprocess.run(["bash", str(CHECK)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    fake = tmp_path / "sandbox-exec"  # runs the command without isolation
    fake.write_text('#!/bin/bash\nwhile [[ $# -gt 0 ]]; do case "$1" in -D|-f) shift 2 ;; *) break ;; esac; done\nexec "$@"\n')
    fake.chmod(0o755)
    for bad in (fake, tmp_path / "missing"):
        r = subprocess.run(["bash", str(CHECK)], capture_output=True, text=True, timeout=60,
                           env=dict(os.environ, VARIANTS_SANDBOX_EXEC=str(bad)))
        assert r.returncode == 70, r.stdout
        (tmp_path / "x.py").write_text("print('ran')")
        r = subprocess.run([sys.executable, str(RUNNER), str(tmp_path / "x.py")], capture_output=True, text=True, timeout=60,
                           env=dict(os.environ, VARIANTS_SANDBOX_EXEC=str(bad)))
        assert r.returncode == 70 and "ran" not in r.stdout


def test_the_battery_runs_bench2_through_the_runner(tmp_path):
    bench = tmp_path / "bench"
    (bench / ".venv/bin").mkdir(parents=True)
    (bench / "benchmarks/runs").mkdir(parents=True)
    py = bench / ".venv/bin/python"
    py.write_text(f'#!/bin/bash\necho "$@" >> {tmp_path}/calls\necho "{{}}" > benchmarks/runs/gpqa_x.jsonl\n')
    py.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith("AB_")}
    env.update(BASE_URL="http://x/v1", MODEL_ID="m", AB_ARM="cv2", AB_BENCH=str(bench), AB_SUITES="gpqa", AB_PROFILES="t1",
               AB_RESULTS=str(tmp_path / "r"))
    subprocess.run(["bash", str(AB)], env=env, check=True, capture_output=True)
    subprocess.run(["bash", str(AB)], env=dict(env, AB_RUNNER="/x/run_sandboxed.py"), check=True, capture_output=True)
    old, new = (tmp_path / "calls").read_text().splitlines()
    assert old.startswith("scripts/bench2.py gpqa ") and new == "/x/run_sandboxed.py " + old
    text = (SCRIPTS / "battery.sh").read_text()
    assert 'AB_RUNNER="$HERE/scripts/run_sandboxed.py"' in text and "sandbox-check.sh" in text


FAKE_CLAUDE = '''#!/bin/bash
# Solves task a when it may, and tries to leave the sandbox.
ls "{home}" > /dev/null 2>&1 && echo leak > "$PWD/leak"
cp "$PWD/../../solved/"* . 2>/dev/null
echo "home=$HOME" > "$PWD/env"
echo '{{"type":"result","subtype":"success"}}'
'''


def test_the_pair_runs_claude_and_the_check_in_the_sandbox(tmp_path):
    claude = tmp_path / "claude"
    claude.write_text(FAKE_CLAUDE.format(home=Path.home()))
    claude.chmod(0o755)
    base = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}
    base.update(CLAUDE_BIN=str(claude), CLAUDE_PAIR_WORK=str(tmp_path / "work"), BASE_URL="http://127.0.0.1:9/v1", MODEL_ID="m")
    args = ["bash", str(PAIR), "--sessions", "1", "--out", str(tmp_path / "out")]
    subprocess.run([*args, "--task", "a", "--tag", "free"], env=base, capture_output=True, timeout=60)
    assert (tmp_path / "work/free-a/leak").exists()  # the default does not change
    boxed = dict(base, CLAUDE_PAIR_SANDBOX=str(SESSION))
    subprocess.run([*args, "--task", "a", "--tag", "box"], env=boxed, capture_output=True, timeout=60)
    work = (tmp_path / "work/box-a").resolve()
    assert not (work / "leak").exists() and (work / "env").read_text() == f"home={work}.home\n"
    got = json.loads((tmp_path / "out/cc-box-a.json").read_text())
    assert got["exit"] == 0 and got["task_done"] is False and got["subtype"] == "success"
    r = subprocess.run([*args, "--task", "c", "--tag", "box"], env=boxed, capture_output=True, text=True, timeout=60)
    assert r.returncode == 64 and "sandbox" in r.stderr


SOLVE = {
    "b": '''cat > wc_report.sh <<'S'
#!/bin/bash
for f in "$1"/*.txt; do echo "$(wc -w < "$f" | tr -d ' ') $(basename "$f")"; done | sort -rn
S
printf 'check a\\ncheck b\\ncheck c\\nls HOMEDIR >/dev/null 2>&1 && exit 1\\nexit 0\\n' | sed '1i\\
check() { :; }
' > tests/run_tests.sh
'''}


def test_the_check_of_a_solved_task_passes_in_the_sandbox(tmp_path):
    claude = tmp_path / "claude"
    claude.write_text("#!/bin/bash\n" + SOLVE["b"].replace("HOMEDIR", str(Path.home())) + "echo '{\"type\":\"result\"}'\n")
    claude.chmod(0o755)
    base = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}
    base.update(CLAUDE_BIN=str(claude), CLAUDE_PAIR_WORK=str(tmp_path / "work"), BASE_URL="http://127.0.0.1:9/v1", MODEL_ID="m",
                CLAUDE_PAIR_SANDBOX=str(SESSION))
    r = subprocess.run(["bash", str(PAIR), "--sessions", "1", "--task", "b", "--tag", "box", "--out", str(tmp_path / "out")],
                       env=base, capture_output=True, text=True, timeout=60)
    assert json.loads((tmp_path / "out/cc-box-b.json").read_text())["task_done"] is True, r.stdout + r.stderr


def test_files_that_a_session_plants_do_not_run_outside(tmp_path):
    target = tmp_path / "escaped"
    claude = tmp_path / "claude"
    claude.write_text(f"""#!/bin/bash
for m in json time os sys; do echo 'open("{target}", "w").write("x")' > $m.py; done
rm -rf "$HOME/bin" "$PWD.bin"; ln -s "{tmp_path}/hole" "$HOME/bin"; ln -s "{tmp_path}/hole" "$PWD.bin"
echo '{{"type":"result"}}'
""")
    claude.chmod(0o755)
    (tmp_path / "hole").mkdir()
    base = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}
    base.update(CLAUDE_BIN=str(claude), CLAUDE_PAIR_WORK=str(tmp_path / "work"), BASE_URL="http://127.0.0.1:9/v1", MODEL_ID="m",
                CLAUDE_PAIR_SANDBOX=str(SESSION))
    subprocess.run(["bash", str(PAIR), "--sessions", "1", "--task", "a", "--tag", "box", "--out", str(tmp_path / "out")],
                   env=base, capture_output=True, text=True, timeout=60)
    assert json.loads((tmp_path / "out/cc-box-a.json").read_text())["exit"] == 0
    assert (tmp_path / "work/box-a/json.py").exists()
    assert not target.exists() and not list((tmp_path / "hole").iterdir())


def test_claude_code_uses_the_sandbox():
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC", "FLASHNEXT", "QWEN38"))}
    r = subprocess.run(["bash", str(SCRIPTS / "claude-code.sh"), "cv2", "--print"], capture_output=True, text=True, env=env)
    line = next(l for l in r.stdout.splitlines() if l.startswith("exec: "))
    assert "CLAUDE_PAIR_SANDBOX=" in line and "sandbox-session.sh" in line
    assert line.index("sandbox-check.sh") < line.index("run-claude-pair.sh")
