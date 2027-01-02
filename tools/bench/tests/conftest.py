"""A rig of fake commands (vm_stat, sysctl, lsof, pgrep, macmon) and a fake model server.

The tests do not see the servers of the computer that runs them, so they pass on the rig, on the MacBook and on Linux.
"""
import json
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "probe"))

VM_STAT = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                               100000.
Pages wired down:                         {wired}.
Pages occupied by compressor:             0.
Anonymous pages:                          {anonymous}.
"""
SERVER = '''
import json, os, subprocess, sys, time
from http.server import BaseHTTPRequestHandler, HTTPServer
port, mode = int(sys.argv[1]), sys.argv[2]
if mode == "dies":
    print("no memory"); sys.exit(3)
if mode == "child":  # an engine under its launcher, as Splash has
    sys.exit(subprocess.call([sys.executable, __file__, str(port), "ok"]))
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_GET(self):
        if self.path == "/end":  # a crash
            os._exit(3)
        ids = {"/v1/models": {"data": [{"id": i} for i in (["one", "two"] if mode == "two" else ["one"])]},
               "/status": {"schema_version": 9, "metrics": {}}}
        body = json.dumps(ids.get(self.path, {})).encode()
        self.send_response(200); self.end_headers(); self.wfile.write(body)
time.sleep(0.3)
HTTPServer(("127.0.0.1", port), Handler).serve_forever()
'''

SIGNAL_IN_START = """
import importlib, os, signal, subprocess, sys
folder, module, number, pid_file = sys.argv[1:5]
sys.path.insert(0, folder)
left, Popen = int(number), subprocess.Popen

def start_then_signal(*args, **options):
    global left
    process = Popen(*args, **options)
    left -= bool(options.get("start_new_session"))
    if left == 0:
        left = -1
        open(pid_file, "w").write(str(process.pid))
        os.kill(os.getpid(), signal.SIGTERM)
    return process

subprocess.Popen = start_then_signal
sys.exit(importlib.import_module(module).main(sys.argv[5:]))
"""


class Rig:
    def __init__(self, tmp: Path):
        self.tmp, self.bin, self.campaign = tmp, tmp / "bin", tmp / "campaign"
        self.bin.mkdir()
        self.campaign.mkdir()
        self.command("lsof", f'for a in "$@"; do case "$a" in -iTCP:*) grep -qx "${{a#-iTCP:}}" "{tmp}/ports"; exit;; esac; done')
        self.command("pgrep", f'cat "{tmp}/processes"; [ -s "{tmp}/processes" ]')
        self.command("vm_stat", f'cat "{tmp}/vm"')
        self.command("sysctl", f'case "$2" in hw.memsize) echo 137438953472;; *) cat "{tmp}/swap";; esac')
        self.command("macmon", f'cat "{tmp}/macmon"')
        self.command("ioreg", f'cat "{tmp}/ioreg"')
        self.ssd(0, 0)
        (tmp / "server.py").write_text(SERVER)
        self.set()

    def command(self, name: str, body: str) -> None:
        (self.bin / name).write_text(f"#!/bin/sh\n{body}\n")
        (self.bin / name).chmod(0o755)

    def ssd(self, read: int, wrote: int) -> None:
        """The bytes that the SSD read and wrote since the start of the Mac."""
        (self.tmp / "ioreg").write_text(f'    "Statistics" = {{"Operations (Write)"=7,"Bytes (Read)"={read},"Errors (Write)"=0,"Bytes (Write)"={wrote}}}\n')

    def set(self, ports=(), processes="", wired_gb=4.0, anonymous_gb=10.0, swap_mb=0.0, gpu=40.0, cpu=None) -> None:
        (self.tmp / "ports").write_text("".join(f"{p}\n" for p in ports))
        (self.tmp / "processes").write_text(processes)
        pages = {k: int(v * 1e9 / 16384) for k, v in (("wired", wired_gb), ("anonymous", anonymous_gb))}
        (self.tmp / "vm").write_text(VM_STAT.format(**pages))
        (self.tmp / "swap").write_text(f"total = 2048.00M  used = {swap_mb:.2f}M  free = 10.00M  (encrypted)\n")
        (self.tmp / "macmon").write_text(json.dumps({"temp": {"gpu_temp_avg": gpu, **({} if cpu is None else {"cpu_temp_avg": cpu})}}))

    def env(self) -> dict:
        """The registry and the hold are temporary: a test must not write to ~/.local/state, or see who holds the rig."""
        plain = {k: v for k, v in os.environ.items() if k not in ("BENCH_STATE", "BENCH_STEP")}
        return {**plain, "PATH": f"{self.bin}:{plain['PATH']}", "MACMON_BIN": str(self.bin / "macmon"),
                "BENCH_REGISTRY": str(self.tmp / "registry"), "BENCH_HOLD_FILE": str(self.tmp / "hold.json")}

    def hold(self, campaign: str) -> None:
        """What `rig hold` writes (tools/scripts/rig.py)."""
        (self.tmp / "hold.json").write_text(json.dumps({"campaign": campaign, "since": "2026-12-27 10:00"}))

    def popen(self, script: str, *args) -> subprocess.Popen:
        return subprocess.Popen([sys.executable, str(TOOLS / script), *map(str, args)], env=self.env(), text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def wait_for_file(self, name: str, process: subprocess.Popen, seconds: float = 60) -> None:
        """Wait until the command of `process` writes the file. On a busy computer, the start can take more than 10 s."""
        end = time.monotonic() + seconds
        while not (self.tmp / name).exists():
            if process.poll() is not None or time.monotonic() > end:
                process.terminate()
                out, err = process.communicate(timeout=30)
                raise AssertionError(f"no file {name}; exit code {process.returncode}\n{out}\n{err}")
            time.sleep(0.05)

    def run_with_no_stderr(self, script: str, *args) -> int:
        """The exit code of a run whose stderr cannot be written, as on a full disk."""
        read, write = os.pipe()
        os.close(read)
        try:
            return subprocess.run([sys.executable, str(TOOLS / script), *map(str, args)], env=self.env(), timeout=60,
                                  stdout=subprocess.DEVNULL, stderr=write).returncode
        finally:
            os.close(write)

    def run(self, script: str, *args) -> subprocess.CompletedProcess:
        process = self.popen(script, *args)
        out, err = process.communicate(timeout=60)
        return subprocess.CompletedProcess(process.args, process.returncode, out, err)

    def signal_in_start(self, number: int, script: str, *args) -> tuple:
        """(exit code, True when the process still runs) after a SIGTERM that arrives while the script starts its n-th process."""
        pid_file = self.tmp / "pid"
        done = subprocess.run([sys.executable, "-c", SIGNAL_IN_START, str(TOOLS), script[:-3], str(number), str(pid_file),
                               *map(str, args)], env=self.env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        pid = int(pid_file.read_text())
        try:
            os.killpg(pid, signal.SIGKILL)  # it has its own group. A failed test must not leave it
        except (ProcessLookupError, PermissionError):  # macOS: no permission for a group of ended processes
            return done.returncode, False
        return done.returncode, True

    def server(self, port: int, mode: str = "ok") -> list:
        return [sys.executable, self.tmp / "server.py", port, mode]

    def index(self) -> dict:
        return json.loads((self.campaign / "logs/state.json").read_text())


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path)


@pytest.fixture
def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]
