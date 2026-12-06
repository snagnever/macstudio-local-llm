import subprocess
import sys

from su_helpers import BENCH

import matrix
from matrix import Session, order

H = ("claude", "opencode", "dsh", "pi")
MATRIX = BENCH / "harness-delivery-2026-11" / "scripts" / "matrix.py"


def _two_pack_order_of_harness_delivery(packs, harnesses):
    """The order() of the harness-delivery campaign (two packs), written out here as the reference."""
    import tasks
    out = []
    for rep, block in ((1, packs), (2, packs[::-1])):
        for pack in block:
            for i, task in enumerate(tasks.TASKS):
                for j in range(len(harnesses)):
                    out.append(Session(pack, harnesses[(i + j) % len(harnesses)], task, rep))
    return out


def test_order_three_packs_mirrors(tmp_path):
    o = order(("k2", "q4", "i2s"), H, tmp_path)
    assert len(o) == 168 and len(set(o)) == 168
    assert [s.pack for s in o[::28]] == ["k2", "q4", "i2s", "i2s", "q4", "k2"]
    assert [s.rep for s in o[::28]] == [1, 1, 1, 2, 2, 2]


def test_order_two_packs_unchanged(tmp_path):
    assert order(("k2", "z4"), H, tmp_path) == _two_pack_order_of_harness_delivery(("k2", "z4"), H)


def test_order_drops_failed_harnesses(tmp_path):
    o = order(("k2", "q4", "i2s"), H, tmp_path, dropped=frozenset({"dsh"}))
    assert len(o) == 126 and not any(s.harness == "dsh" for s in o)
    assert o == [s for s in order(("k2", "q4", "i2s"), ("claude", "opencode", "pi"), tmp_path)]


def test_cli_dry_run_takes_three_packs_and_drop(tmp_path):
    r = subprocess.run([sys.executable, str(MATRIX), "--packs", "k2,q4,i2s", "--drop", "dsh", "--dry-run", "--out",
                        str(tmp_path)], capture_output=True, text=True, cwd=MATRIX.parent)
    assert r.returncode == 0, r.stderr
    lines = r.stdout.splitlines()
    assert len(lines) == 126 and lines[0] == "k2 claude a r1" and not any(" dsh " in ln for ln in lines)


def test_cli_refuses_one_pack(tmp_path):
    r = subprocess.run([sys.executable, str(MATRIX), "--packs", "k2", "--dry-run", "--out", str(tmp_path)],
                       capture_output=True, text=True, cwd=MATRIX.parent)
    assert r.returncode == 2


def test_cli_refuses_an_unknown_drop(tmp_path):
    r = subprocess.run([sys.executable, str(MATRIX), "--packs", "k2,q4", "--drop", "codex", "--dry-run", "--out",
                        str(tmp_path)], capture_output=True, text=True, cwd=MATRIX.parent)
    assert r.returncode == 2


def test_ssh_passes_the_splash_tag(monkeypatch):
    monkeypatch.setenv("RIG_SSH", "vitor@mac-studio")
    monkeypatch.setenv("RIG_REPO", "LocalProjects/x")
    monkeypatch.setenv("RIG_SPLASH_TAG", "1.7.7")
    argv = matrix.rig_argv("start", "q4")
    assert argv[4:7] == ["env", "RIG_SPLASH_TAG=1.7.7", "bash"]
    assert argv[-2:] == ["start", "q4"]


def test_ssh_without_a_tag_is_unchanged(monkeypatch):
    monkeypatch.setenv("RIG_SSH", "vitor@mac-studio")
    monkeypatch.setenv("RIG_REPO", "LocalProjects/x")
    monkeypatch.delenv("RIG_SPLASH_TAG", raising=False)
    assert matrix.rig_argv("stop")[4] == "bash"
