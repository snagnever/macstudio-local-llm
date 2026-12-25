#!/usr/bin/env python3
"""Run a grader script, with the model-written code that it starts in a sandbox.

usage: <python of the grader> run_sandboxed.py <script.py> [its arguments]
bench2.py and regrade_humaneval.py run each answer as [sys.executable, <file>]. This runner points sys.executable at
sandbox-grade.sh, so the scripts stay as they are. The grader itself keeps its network and its files.
Exit 70 without running the script when sandbox-check.sh finds that the sandbox does not isolate.
"""
import multiprocessing.spawn  # noqa: F401  (it copies sys.executable at import: keep the real one for its workers)
import os
import runpy
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("usage: run_sandboxed.py <script.py> [arguments]")
    os.environ.update(GRADE_PYTHON=sys.executable, GRADE_PREFIX=os.path.realpath(sys.base_prefix),
                      GRADE_VENV=os.path.realpath(sys.prefix))
    if subprocess.run(["/bin/bash", str(HERE / "sandbox-check.sh"), "grade"]).returncode != 0:
        sys.exit(70)
    sys.executable = str(HERE / "sandbox-grade.sh")
    sys.argv = sys.argv[1:]
    sys.path[0] = str(Path(sys.argv[0]).resolve().parent)
    runpy.run_path(sys.argv[0], run_name="__main__")


if __name__ == "__main__":
    main()
