"""The snapshot guard of queue.sh checks the IQ4_XS pack of the user's server, not the packs downloaded beside it."""
import os
import subprocess
from pathlib import Path

import pytest

QUEUE = Path(__file__).resolve().parents[1] / "scripts" / "queue.sh"


@pytest.mark.parametrize("pack_kib,ok", [(95392420, True), (95392419, False), (0, False)])
def test_guard_measures_only_the_served_pack(tmp_path, pack_kib, ok):
    b = tmp_path / ".local" / "bin"  # queue.sh puts $HOME/.local/bin before /usr/bin
    b.mkdir(parents=True)
    for name, body in {
        "du": f'for a; do p="$a"; done; case "$p" in */IQ4_XS) printf "{pack_kib}\\t$p\\n" ;; *) printf "243799276\\t$p\\n" ;; esac',
        "df": 'echo head; echo "disk 1858 1282 539 71%"', "sysctl": 'echo "total = 1M  used = 0.00M  free = 1M"'}.items():
        (b / name).write_text(f"#!/bin/sh\n{body}\n")
        (b / name).chmod(0o755)
    camp = tmp_path / "camp"
    camp.mkdir()
    (camp / "q.txt").write_text("a line touch ran\n")
    r = subprocess.run(["bash", str(QUEUE), str(camp / "q.txt")], capture_output=True, text=True, timeout=60,
                       env=dict(os.environ, HOME=str(tmp_path), QUEUE_CAMPAIGN_DIR=str(camp), GATE="true",
                                STOP_USER="true", START_USER="true", GAP_S="0", PORTS=""))
    assert (r.returncode == 0) is ok, r.stdout + r.stderr
    assert (camp / "ran").exists() is ok


@pytest.mark.parametrize("exists", [True, False])
def test_user_launcher_brings_back_the_chosen_driver(tmp_path, exists):
    """USER_LAUNCHER: the driver of the rig can be newer than the launcher of this branch."""
    repo, b = tmp_path / "repo", tmp_path / ".local" / "bin"
    camp, default = repo / "bench" / "camp", repo / "tools" / "scripts" / "serve-flashnext-splash.sh"
    for d in (camp, default.parent, b):
        d.mkdir(parents=True)
    up = tmp_path / "up"
    default.write_text(f'echo "default $1" > "{up}"; sleep 5\n')
    chosen = tmp_path / "chosen.sh"
    if exists:
        chosen.write_text(f'echo "chosen $1" > "{up}"; sleep 5\n')
    (b / "curl").write_text(f'#!/bin/sh\n[ -s "{up}" ]\n')
    (b / "pgrep").write_text("#!/bin/sh\nexit 1\n")
    (b / "sleep").write_text("#!/bin/sh\nexec /bin/sleep 0.1\n")
    for f in b.iterdir():
        f.chmod(0o755)
    (camp / "q.txt").write_text("a line true\n")
    r = subprocess.run(["bash", str(QUEUE), str(camp / "q.txt")], capture_output=True, text=True, timeout=60,
                       env=dict(os.environ, HOME=str(tmp_path), QUEUE_CAMPAIGN_DIR=str(camp), GATE="true", GUARD="true",
                                STOP_USER="true", GAP_S="0", PORTS="", USER_LAUNCHER=str(chosen)))
    assert r.returncode == 0, r.stdout + r.stderr
    assert up.read_text() == ("chosen 256k\n" if exists else "default 256k\n")
