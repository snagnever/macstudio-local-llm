#!/usr/bin/env python3
"""GPU time of each part of a prompt read, from the log of the arm `prof`. Python 3.9, and atos of macOS.

usage: ane_profile.py <server log> <sushi binary with symbols>    writes results/ane-profile.json and prints it. Exit 66: the log has no such read

Sushi prints the totals since the load at the end of each request, so the last list minus the one before it is the last request. The stack of each call
gives the place in the code. The lines of dsv41_macro.zig are those of Sushi 2.0.0 (a7696d70): change MACRO with another version.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / "results"
LINE = re.compile(r"\[engine-prof\] (\S+): ([\d.]+) dispatches, ([\d.]+) ms total.*? at (.*)$")
WIDTH = re.compile(r"\[dsv41-macro\] (?:state-only|final) N=(\d+) .*?total=([\d.]+)ms")
# First line of: the attention of the 20 layers, their experts, and the layers that read only the last tokens.
MACRO = (941, 1078, 1251)
TOKENS = 16384
# {projection: (function of the stack, text of the kernel name)}. The shared expert has the one kernel of its size with no "tm".
PROJECTIONS = {"wq_a": ("dsv41_mla.attnIn", ",i2=1280,"), "wq_b": ("dsv41_mla.qProj", ""), "wo_a": ("dsv41_mla.woaApply", ""),
               "wo_b": ("dsv41_mla.attnOutGrouped", ""), "shared": ("moePrefillShared", "gemm_simdmat_32_")}


def lists(text: str) -> list[dict]:
    """One {(kernel, addresses): (calls, ms)} for each list of the log."""
    found, last = [], -2
    for number, line in enumerate(text.splitlines()):
        match = LINE.search(line)
        if match:
            if number != last + 1:
                found.append({})
            found[-1][match[1], tuple(match[4].split())] = float(match[2]), float(match[3])
            last = number
    return found


def part(stack: str) -> str:
    line = re.search(r"runWithAhead \(.*?dsv41_macro\.zig:(\d+)\)", stack)
    if not line:
        return "outside"
    number = int(line[1])
    return "start" if number < MACRO[0] else "attention" if number < MACRO[1] else "experts" if number < MACRO[2] else "last tokens"


def projection(kernel: str, stack: str) -> str | None:
    return next((name for name, (function, text) in PROJECTIONS.items() if function in stack and text in kernel), None)


def summary(text: str, names: dict[str, str]) -> dict:
    """names: {address: functions at it}."""
    found = lists(text)
    widths = [(int(n), float(ms)) for n, ms in WIDTH.findall(text)]
    if len(found) < 2 or not widths:
        raise ValueError("the log needs two lists of [engine-prof] and the lines of [dsv41-macro]")
    parts: dict[str, float] = {}
    moved = dict.fromkeys(PROJECTIONS, 0.0)
    for (kernel, addresses), (_, ms) in found[-1].items():
        ms -= found[-2].get((kernel, addresses), (0, 0))[1]
        stack = "\n".join(names.get(a, "") for a in addresses)
        where = part(stack)
        parts[where] = parts.get(where, 0) + ms
        name = projection(kernel, stack) if where in ("attention", "experts") else None
        if name:
            moved[name] += ms
    tokens = sum(n for n, _ in widths)
    scale = TOKENS / tokens / 1000
    return {"tokens": tokens, "attention": parts["attention"] * scale, "experts": parts["experts"] * scale,
            "projections": {name: ms * scale for name, ms in moved.items()}, "whole read, ms": parts,
            "clock of the same read, ms": sum(ms for _, ms in widths)}


def functions(binary: str, addresses: list[str]) -> dict[str, str]:
    out = subprocess.run(["atos", "-i", "-o", binary, *addresses], capture_output=True, text=True, check=True).stdout
    found = out.strip("\n").split("\n\n")
    if len(found) != len(addresses):
        raise ValueError(f"atos gave {len(found)} places for {len(addresses)} addresses")
    return dict(zip(addresses, found))


def main(args: list[str]) -> int:
    if len(args) != 2:
        print(__doc__, file=sys.stderr)
        return 64
    text = Path(args[0]).read_text(encoding="utf-8", errors="replace")
    try:
        found = summary(text, functions(args[1], sorted({a for one in lists(text) for _, stack in one for a in stack})))
    except (ValueError, KeyError) as error:
        print(f"ane_profile: {error}", file=sys.stderr)
        return 66
    output = json.dumps(found, indent=2)
    (RESULTS / "ane-profile.json").write_text(output + "\n", encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
