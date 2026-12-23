#!/bin/bash
# Stand-in for the Python interpreter of a grader: runs one file of model-written code in sandbox-grade.sb, with an
# empty environment. run_sandboxed.py puts it in sys.executable. usage: sandbox-grade.sh <file.py>
# Env: GRADE_PYTHON (interpreter), GRADE_PREFIX and GRADE_VENV (its folders), VARIANTS_SANDBOX_EXEC (tests).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FILE="$(cd "$(dirname "$1")" && pwd -P)/$(basename "$1")"
cd /
exec /usr/bin/env -i PATH=/usr/bin:/bin HOME=/var/empty LANG=en_US.UTF-8 "${VARIANTS_SANDBOX_EXEC:-/usr/bin/sandbox-exec}" \
  -D "PREFIX=$GRADE_PREFIX" -D "VENV=$GRADE_VENV" -D "SCRIPT=$FILE" -f "$HERE/sandbox-grade.sb" "$GRADE_PYTHON" "$FILE"
