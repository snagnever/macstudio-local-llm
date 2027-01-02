#!/usr/bin/env python3
"""Read the state of the rig, and stop a campaign that must not go on. Python 3.9 (the rig's) and no dependency.

usage: rig_state.py check [--port N]
       rig_state.py idle [--minutes 10] [--gpu-max 50] [--free-min 82] [--timeout-min 30] [--dry-run]
       rig_state.py guard --state DIR [--disk-min 150] [--swap-max 2] [--wired-max 118]

check  exit 69 when a model server runs, on any port. It names the process. The embedding service and LM Studio do not count:
       the rule is refuse_second_model of tools/scripts/rig-drivers/lib.sh, the same as in the launchers of the rig, plus the
       ports of the engines that only campaigns use.
idle   check, wait the minutes, then wait until the chip is cool and the memory is free. Exit 75 when that takes too long.
guard  exit 75 when the disk is almost full, when swap grew since the first guard of this state folder, or when wired
       memory is or was above the limit. The peak comes from the *-mem.jsonl samples of with_server.py in the folder.

Free memory is the total minus the wired, anonymous and compressed pages: macOS can reuse the file pages of an older run.
GB is 1e9 bytes.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Optional

LIB = Path(__file__).resolve().parents[1] / "scripts/rig-drivers/lib.sh"
# mlx-serve, oMLX and MTPLX, llama.cpp and Strata, mlx-dspark, the slots of the official drivers, and 8591: a campaign uses
# it for Splash, because the router sends the requests of the apps to 8585.
MODEL_PORTS = (11234, 8000, 8080, 8484, 8585, 8586, 8587, 8588, 8591)
EXIT_SERVER, EXIT_NOT_READY = 69, 75
CHIP_MAX_C = 50  # a test that starts a phase waits for this temperature
REAL_C = 15  # a chip that runs is not colder than this. macmon gives such numbers for a GPU that sleeps


def output(*command: str) -> str:
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def busy_ports(ports: tuple[int, ...] = MODEL_PORTS) -> list[int]:
    """The ports with a listener. An lsof that finds nothing has exit 1, so its absence must not look like that."""
    lsof = shutil.which("lsof") or shutil.which("lsof", path="/usr/sbin:/usr/bin")
    if not lsof:
        raise RuntimeError("lsof is not installed, so a running server cannot be seen")
    return [p for p in ports
            if subprocess.run([lsof, "-nP", f"-iTCP:{p}", "-sTCP:LISTEN"], capture_output=True).returncode == 0]


def running_server(port: int = 8585) -> str | None:
    """Why a new model server must not start now, or None."""
    ports = busy_ports(tuple(sorted({port, *MODEL_PORTS})))
    if ports:
        return "in use: port " + ", ".join(map(str, ports))
    guard = subprocess.run(["bash", "-c", 'source "$1" && refuse_second_model "$2"', "bash", str(LIB), str(port)],
                           capture_output=True, text=True)
    return None if guard.returncode == 0 else guard.stderr.strip() or f"refuse_second_model: exit {guard.returncode}"


def hold_file() -> Path:
    return Path(os.environ.get("BENCH_HOLD_FILE") or Path.home() / ".local/state/rig-hold.json")


def held(file: Path | None = None) -> dict[str, str] | None:
    """The campaign that holds the rig (`rig hold`, tools/scripts/rig.py), or None. A file that cannot be read still holds it."""
    file = file or hold_file()
    try:
        text = file.read_text()
    except FileNotFoundError:
        return None
    try:
        hold = json.loads(text)
        return {"campaign": str(hold["campaign"]), "since": str(hold["since"])}
    except (ValueError, KeyError, TypeError):
        return {"campaign": f"unknown, {file} is not readable", "since": "unknown"}


def pages() -> Callable[[str], float]:
    """The GB of a line of vm_stat now, by its label."""
    vm = output("vm_stat")
    page = int(re.search(r"page size of (\d+)", vm).group(1))
    return lambda label: int(re.search(rf"{label}:\s+(\d+)\.", vm).group(1)) * page / 1e9


def wired_gb() -> float:
    """The wired memory alone. It starts one process, and memory() starts three."""
    return round(pages()("Pages wired down"), 2)


def memory() -> dict[str, float]:
    gb = pages()
    wired, compressor = gb("Pages wired down"), gb("Pages occupied by compressor")
    held = wired + compressor + gb("Anonymous pages")
    swap = re.search(r"used = ([\d.]+)M", output("sysctl", "-n", "vm.swapusage"))
    return {
        "free_gb": round(int(output("sysctl", "-n", "hw.memsize")) / 1e9 - held, 2),
        "wired_gb": round(wired, 2),
        "compressor_gb": round(compressor, 2),
        "swap_used_gb": round(float(swap.group(1)) * 1048576 / 1e9, 2),
    }


def ssd_bytes() -> tuple[int, int]:
    """The bytes that the SSD read and wrote since the start of the Mac. They are the work of the SSD itself: a read from the file cache is not
    in them. A disk image and a network disk do not count."""
    found = output("ioreg", "-rlc", "IONVMeBlockStorageDevice", "-d", "2", "-w0")
    read, wrote = ([int(n) for n in re.findall(rf'"Bytes \({way}\)"=(\d+)', found)] for way in ("Read", "Write"))
    if not read or not wrote:
        raise RuntimeError("ioreg shows no counters of an SSD")
    return sum(read), sum(wrote)


class SsdSpeed:
    """The speed of the SSD since the call before, in MB/s (1e6 bytes). The first call counts from the start of the object. Never an exception:
    a speed that is not known is None, and the other sensors of the row stay."""

    def __init__(self):
        self.before = self.look()

    @staticmethod
    def look() -> Optional[tuple[float, int, int]]:
        try:
            return (time.monotonic(), *ssd_bytes())
        except Exception:  # no ioreg, or a Mac that shows other counters
            return None

    def __call__(self) -> dict[str, Optional[float]]:
        old, now = self.before, self.look()
        self.before = now
        speeds = [None, None]
        if old and now and now[0] > old[0]:  # a counter that goes back is of another disk
            speeds = [round((b - a) / 1e6 / (now[0] - old[0]), 1) if b >= a else None for a, b in zip(old[1:], now[1:])]
        return dict(zip(("ssd_read_mb_s", "ssd_write_mb_s"), speeds))


def macmon() -> str:
    return os.environ.get("MACMON_BIN") or shutil.which("macmon") or "/opt/homebrew/bin/macmon"


def chip_temperature(temp: dict) -> Optional[float]:
    """The higher one of the GPU and the CPU, which are on one chip, or None when macmon gives no possible number.

    The mean of a GPU that sleeps has sensors that read zero: macmon said 3.9 C on 2026-12-29, with the CPU at 40.8 C."""
    real = [value for value in (temp.get("gpu_temp_avg"), temp.get("cpu_temp_avg")) if isinstance(value, (int, float)) and value >= REAL_C]
    return float(max(real)) if real else None


def chip_now() -> Optional[float]:
    return chip_temperature(json.loads(output(macmon(), "pipe", "--samples", "1"))["temp"])


def check(port: int) -> int:
    reason = running_server(port)
    if reason:
        print(f"rig_state: a model server runs. {reason}\n"
              "Do not stop a server that you did not start. For a model of the panel: rig hold <campaign> stops it and "
              "locks the panel.",
              file=sys.stderr)
        return EXIT_SERVER
    return 0


def rest(seconds: float, stop: Callable[[], object] = lambda: False) -> bool:
    """Sleep. True when `stop` ended the sleep before its time."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if stop():
            return True
        time.sleep(max(0, min(1, end - time.monotonic())))
    return False


def idle(minutes: float, chip_max: float, free_min: float, timeout_min: float, poll_s: float = 5,
         stop: Callable[[], object] = lambda: False) -> int:
    print(f"idle: {minutes:g} min from {time.strftime('%T')}", flush=True)
    if rest(minutes * 60, stop):
        return EXIT_NOT_READY
    end = time.monotonic() + timeout_min * 60
    while True:
        chip, free = chip_now(), memory()["free_gb"]
        state = f"chip={'unknown' if chip is None else f'{chip:.1f}C'} free={free:.1f}GB"
        if chip is not None and chip < chip_max and free >= free_min:
            print(f"idle: ready {time.strftime('%T')} {state}")
            return 0
        if time.monotonic() >= end:
            print(f"idle: not ready after {timeout_min:g} min ({state}, want chip < {chip_max:g}C and free >= {free_min:g}GB)",
                  file=sys.stderr)
            return EXIT_NOT_READY
        if rest(poll_s, stop):
            return EXIT_NOT_READY


def wired_peak(folder: Path) -> float:
    peak = 0.0
    for path in folder.glob("*-mem.jsonl"):
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                peak = max(peak, float(json.loads(line)["wired_gb"]))
            except (ValueError, KeyError, TypeError):
                continue
    return peak


def guard_reasons(state: Path, disk_min: float, swap_max: float, wired_max: float) -> list[str]:
    """Why the campaign must stop: "disk", "swap" and "wired", or nothing."""
    now, disk = memory(), shutil.disk_usage(Path.home()).free / 1e9
    start_file = state / "guard-swap-start"
    if not start_file.exists():
        state.mkdir(parents=True, exist_ok=True)
        start_file.write_text(f"{now['swap_used_gb']}\n")
    grown = now["swap_used_gb"] - float(start_file.read_text())
    wired = max(now["wired_gb"], wired_peak(state))
    print(f"guard: disk free {disk:.0f} GB, swap {grown:+.2f} GB since the start, wired {wired:.1f} GB (now or peak)")
    problems = {}
    if disk < disk_min:
        problems["disk"] = f"less than {disk_min:g} GB of disk free"
    if grown > swap_max:
        problems["swap"] = f"swap grew more than {swap_max:g} GB"
    if wired > wired_max:
        problems["wired"] = f"wired memory above {wired_max:g} GB"
    for problem in problems.values():
        print(f"guard: STOP, {problem}", file=sys.stderr)
    return list(problems)


def guard(state: Path, disk_min: float, swap_max: float, wired_max: float) -> int:
    return EXIT_NOT_READY if guard_reasons(state, disk_min, swap_max, wired_max) else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("check")
    p.add_argument("--port", type=int, default=8585)
    p = commands.add_parser("idle")
    p.add_argument("--minutes", type=float, default=10)
    p.add_argument("--gpu-max", type=float, default=CHIP_MAX_C, help="the limit of the chip: its GPU or its CPU, the hotter one")
    p.add_argument("--free-min", type=float, default=82)
    p.add_argument("--timeout-min", type=float, default=30)
    p.add_argument("--dry-run", action="store_true")
    p = commands.add_parser("guard")
    p.add_argument("--state", type=Path, required=True)
    p.add_argument("--disk-min", type=float, default=150)
    p.add_argument("--swap-max", type=float, default=2)
    p.add_argument("--wired-max", type=float, default=118)
    a = parser.parse_args(argv)
    if a.command == "check":
        return check(a.port)
    if a.command == "guard":
        return guard(a.state, a.disk_min, a.swap_max, a.wired_max)
    if a.dry_run:
        print(f"no model server may run; idle {a.minutes:g} min; then wait for chip < {a.gpu_max:g}C and "
              f"free >= {a.free_min:g}GB, {a.timeout_min:g} min at most")
        return 0
    return check(8585) or idle(a.minutes, a.gpu_max, a.free_min, a.timeout_min)


if __name__ == "__main__":
    sys.exit(main())
