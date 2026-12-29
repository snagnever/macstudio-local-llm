#!/usr/bin/env python3
"""Sample the memory and the disk of Docker while a DeepSWE queue runs on this Mac.

usage: docker_memory.py --out FILE [--every SECONDS]     one JSON line per sample, until SIGTERM or Ctrl-C
       docker_memory.py --summary FILE [--since EPOCH] [--until EPOCH]

vm_gb is the resident memory of the virtual machine of Docker Desktop. The machine can keep memory that no container uses, and ps can show more
than its limit (35.8 GB with a limit of 27.9 GB on 2026-12-29), so vm_gb is not the present need. containers has the memory of each container, and wired_gb and swap_gb are of the whole Mac.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

VM = "com.apple.Virtualization.VirtualMachine"
UNITS = {"B": 1, "KB": 1e3, "MB": 1e6, "GB": 1e9, "TB": 1e12, "KIB": 2**10, "MIB": 2**20, "GIB": 2**30}


def run(*command: str) -> str:
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def gb(text: str) -> float:
    """'512MiB' or '1.2GB' in GB of 1e9 bytes."""
    found = re.match(r"\s*([\d.]+)\s*([KMGT]?i?B)", text, re.I)
    return round(float(found[1]) * UNITS[found[2].upper()] / 1e9, 3) if found else 0.0


def vm_gb(ps: str) -> float:
    return round(sum(int(line.split()[0]) for line in ps.splitlines() if VM in line) * 1024 / 1e9, 2)


def wired_gb(vm_stat: str) -> float:
    page, wired = re.search(r"page size of (\d+)", vm_stat), re.search(r"wired down:\s+(\d+)", vm_stat)
    return round(int(page[1]) * int(wired[1]) / 1e9, 2) if page and wired else 0.0


def swap_gb(sysctl: str) -> float:
    used = re.search(r"used = ([\d.]+)M", sysctl)
    return round(float(used[1]) * 2**20 / 1e9, 3) if used else 0.0


def containers(stats: str) -> dict[str, float]:
    return {name: gb(memory) for name, _, memory in (line.partition("\t") for line in stats.splitlines()) if memory}


def sample() -> dict:
    return {"time": round(time.time(), 1), "vm_gb": vm_gb(run("ps", "axo", "rss,command")), "wired_gb": wired_gb(run("vm_stat")),
            "swap_gb": swap_gb(run("sysctl", "vm.swapusage")),
            "containers": containers(run("docker", "stats", "--no-stream", "--format", "{{.Name}}\t{{.MemUsage}}")),
            "disk": dict(line.split("\t") for line in run("docker", "system", "df", "--format", "{{.Type}}\t{{.Size}}").splitlines()),
            "images": dict(line.split("\t") for line in run("docker", "images", "--format", "{{.Repository}}:{{.Tag}}\t{{.Size}}").splitlines())}


def summary(rows: list[dict]) -> dict:
    """The peaks of a list of samples. The memory of the containers is the largest sum of one moment, too."""
    peak: dict[str, float] = {}
    images: dict[str, str] = {}
    for row in rows:
        images |= row["images"]
        for name, memory in row["containers"].items():
            peak[name] = max(peak.get(name, 0), memory)
    first = rows[0]
    return {"samples": len(rows), "wall_start": first["time"], "wall_end": rows[-1]["time"], "vm_gb_before": first["vm_gb"],
            "wired_gb_before": first["wired_gb"], **{f"{k}_peak": max(r[k] for r in rows) for k in ("vm_gb", "wired_gb", "swap_gb")},
            "containers_gb_peak": max(round(sum(r["containers"].values()), 3) for r in rows), "container_gb_peak": peak,
            "docker_images_gb_before": gb(first["disk"].get("Images", "")), "docker_images_gb_peak": max(gb(r["disk"].get("Images", "")) for r in rows),
            "build_cache_gb_peak": max(gb(r["disk"].get("Build Cache", "")) for r in rows), "images": images}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--out", type=Path)
    action.add_argument("--summary", type=Path)
    parser.add_argument("--every", type=float, default=3)
    parser.add_argument("--since", type=float, default=0)
    parser.add_argument("--until", type=float, default=float("inf"))
    a = parser.parse_args(argv)
    if a.summary:
        rows = [r for r in map(json.loads, a.summary.read_text().splitlines()) if a.since <= r["time"] <= a.until]
        if not rows:
            print("docker_memory: no sample in this time", file=sys.stderr)
            return 66
        print(json.dumps(summary(rows), indent=1))
        return 0
    with a.out.open("a") as out:
        while True:
            print(json.dumps(sample()), file=out, flush=True)
            time.sleep(a.every)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(0)
