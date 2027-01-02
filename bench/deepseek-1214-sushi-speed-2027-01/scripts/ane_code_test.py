#!/usr/bin/env python3
"""Run one test of the Neural Engine code of Sushi, and add its result to results/ane-code.jsonl. Python 3.9 (the rig's) and no dependency.

usage: ane_code_test.py <convert|client|release-size|pack|mode|routed|small|release|fallback>
  convert, client, release-size, pack    the client alone: no GPU. convert uses the CPU only, pack has the weights of 3 layers of the pack
  mode, routed, small, release, fallback the tests of Sushi. routed uses the GPU only, and the last three also use the Neural Engine
It never runs the whole suite of Sushi: that suite ended in a kernel panic of the MacBook on 2027-01-02.
Exit 0 the test passed. A test that was skipped did not pass.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ENGINE = Path(os.environ.get("ENGINE_ROOT", Path.home() / ".local/opt/qwen38")) / "sushi-v2.0.0-ane"
WEIGHTS = Path.home() / ".cache/local-llms/deepseek-1214-sushi-speed-2027-01/ane/dense.safetensors"
OUT = Path(__file__).resolve().parents[1] / "results/ane-code.jsonl"
LIMIT_S = 300
CLIENT = {"convert": ["convert"], "client": [], "release-size": ["release"], "pack": [str(WEIGHTS)]}
SUSHI = {"mode": "only `shared` turns the Neural Engine on", "routed": "the routed chain alone plus",
         "small": "the Neural Engine gives the GPU's shared expert, with", "release": "the Neural Engine gives the GPU's shared expert at",
         "fallback": "a block that cannot start"}
TESTS = (*CLIENT, *SUSHI)


def command(name: str) -> list[str]:
    if name in CLIENT:
        return [str(ENGINE / "tests/ane-program-test"), *CLIENT[name]]
    return [str(ENGINE / "tests/test-deepseek"), f"--env=SUSHI_METALLIB={ENGINE / 'lib/sushi.metallib'}", f"--env=SUSHI_TEST_SELECT=*dsv41 ane: {SUSHI[name]}"]


def passed(code: int, output: str) -> bool:
    return code == 0 and "SKIP" not in output and bool(re.search(r"\bOK\b|^PASS: 0 failures", output, re.M))


def run(name: str, argv: list[str]) -> dict:
    start = time.time()
    try:
        done = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=LIMIT_S)
        code, output = done.returncode, done.stdout
    except subprocess.TimeoutExpired as late:
        code, output = 124, late.stdout or b""
    text = output.decode(errors="replace")
    return {"name": name, "exit": code, "passed": passed(code, text), "wall_start": start, "wall_end": time.time(), "output": text[-4000:]}


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in TESTS:
        print(__doc__, file=sys.stderr)
        return 64
    row = run(argv[0], command(argv[0]))
    with OUT.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
    print(row["output"])
    print(f"ane_code_test: {argv[0]} {'passed' if row['passed'] else 'FAILED'}, exit {row['exit']}")
    return 0 if row["passed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
