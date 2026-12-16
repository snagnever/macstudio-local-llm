#!/usr/bin/env bash
# Run a command with sampling_proxy.py between it and the arm's server (run inside a run-arm.sh --exec).
# usage: with-proxy.sh <port> <log.jsonl> <command...>
# BASE_URL (set by run-candidate.sh: http://HOST:8585/v1) is the upstream; the command gets BASE_URL pointing at the proxy.
# The command's exit code is returned. bash 3.2 (the rig's).
set -uo pipefail
PORT="${1:?usage: $0 <port> <log.jsonl> <command...>}"; LOG="${2:?log}"; shift 2
[[ $# -gt 0 ]] || { echo "with-proxy: no command" >&2; exit 64; }
: "${BASE_URL:?with-proxy: BASE_URL not set}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UP="${BASE_URL%/}"; UP="${UP%/v1}"
mkdir -p "$(dirname "$LOG")"
python3 "$HERE/sampling_proxy.py" --listen "$PORT" --upstream "$UP" --log "$LOG" --host 127.0.0.1 &
PX=$!
trap 'kill $PX 2>/dev/null' EXIT
for i in $(seq 20); do
  (exec 3<>"/dev/tcp/127.0.0.1/$PORT") 2>/dev/null && break
  kill -0 $PX 2>/dev/null || { echo "with-proxy: the proxy died" >&2; exit 1; }
  sleep 0.5
done
BASE_URL="http://127.0.0.1:$PORT/v1" "$@"
