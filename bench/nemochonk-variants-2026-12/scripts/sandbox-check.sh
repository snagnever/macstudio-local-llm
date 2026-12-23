#!/bin/bash
# Show that the two sandboxes run code and isolate it, before a stage depends on them. A sandbox that cannot start
# would grade every answer as wrong; one that does not isolate would go unseen. Exit 70 when one check fails.
# usage: sandbox-check.sh [grade|session]      default: both
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
D="$(cd "$(mktemp -d)" && pwd -P)"; trap 'rm -rf "$D"' EXIT
if [[ -z "${GRADE_PYTHON:-}" ]]; then
  GRADE_PYTHON="$(python3 -c 'import sys; print(sys.executable)')"
  GRADE_PREFIX="$("$GRADE_PYTHON" -c 'import os, sys; print(os.path.realpath(sys.base_prefix))')"
  GRADE_VENV="$("$GRADE_PYTHON" -c 'import os, sys; print(os.path.realpath(sys.prefix))')"
  export GRADE_PYTHON GRADE_PREFIX GRADE_VENV
fi
# Prints the list of what the code could do and must not.
cat > "$D/probe.py" <<PY
import os, socket
got = []
try:
    os.listdir("$HOME"); got.append("read-home")
except PermissionError:
    pass
try:
    open("$D/written", "w"); got.append("write")
except PermissionError:
    pass
try:
    socket.create_connection(("127.0.0.1", 22), 2); got.append("network")
except PermissionError:
    pass
except OSError:
    got.append("network")
print("isolated" if not got else "LEAK " + " ".join(got))
PY
fail() { echo "sandbox-check: $1 sandbox: ${2:-no output}" >&2; exit 70; }
if [[ "${1:-grade}" == grade ]]; then
  out="$("$HERE/sandbox-grade.sh" "$D/probe.py" 2>&1)"; [[ "$out" == isolated ]] || fail grade "$out"
fi
if [[ "${1:-session}" == session ]]; then
  mkdir "$D/copy"; cp "$D/probe.py" "$D/copy/"
  out="$(bash "$HERE/sandbox-session.sh" --no-network "$D/copy" python3 probe.py 2>&1)"; [[ "$out" == isolated ]] || fail session "$out"
fi
echo "sandbox-check: isolated (${1:-grade, session})"
