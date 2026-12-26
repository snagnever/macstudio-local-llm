#!/usr/bin/env bash
# Wait for any other queue on the rig, then run a queue of this campaign. RUNS ON THE RIG, from the campaign folder:
#   mkdir -p logs && nohup caffeinate -i bash scripts/start.sh > logs/start.log 2>&1 < /dev/null &
# usage: start.sh [<queue file>]     default: scripts/queue.txt
# The queue stops the user's server on port 8585 and brings it back at the end with ~/rig-drivers/serve-flashnext.sh.
# `touch logs/STOP` ends it after the current line; remove the file and start again to continue at the first
# unfinished line. The last line is "CAMPAIGN: done" or "CAMPAIGN: stopped" (exit 75).
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
QUEUE="${1:-scripts/queue.txt}"
mkdir -p logs results
[[ -e logs/STOP ]] && { echo "CAMPAIGN: stopped (remove logs/STOP first)"; exit 75; }
# queue.sh marks a failed line as finished. A failed gate must not be skipped on the next start.
for m in logs/done/a-load-* logs/done/b-memory; do
  if [[ -e "$m" && "$(cat "$m")" != 0 ]]; then
    echo "CAMPAIGN: stopped (gate ${m##*/} failed in an earlier start; move $m away to run it again)"; exit 75
  fi
done
for v in 0.8.8 0.8.9; do
  got="$("$HOME/.local/opt/qwen38/omlx-v$v/bin/omlx" --version 2>/dev/null)"
  [[ "${got#v}" == "$v" ]] || { echo "CAMPAIGN: stopped (oMLX $v is not installed: '$got')"; exit 75; }
done
OTHERS='^([^ ]*/)?bash [^ ]*scripts/(queue|campaign|chain-[^ ]+|run-candidate)[.]sh'
while pgrep -f "$OTHERS" > /dev/null; do echo "$(date '+%F %T') waiting for another queue on the rig"; sleep 300; done
# The guard measures swap growth from the start of this queue: an empty file makes it record the swap again.
: > logs/guard-swap0
export GUARD_LOGS_DIR="$PWD/logs" GUARD_SWAP0_FILE="$PWD/logs/guard-swap0"
export PORTS="8585 11234 8000" GUARD="bash $PWD/../nemochonk-omlx-2026-12/scripts/guard.sh" USER_LAUNCHER="$HOME/rig-drivers/serve-flashnext.sh"
QUEUE_CAMPAIGN_DIR="$PWD" bash ../qwen4-vs-flashnext-2026-12/scripts/queue.sh "$QUEUE"; rc=$?
[[ $rc -eq 0 ]] && echo "CAMPAIGN: done" || { echo "CAMPAIGN: stopped"; exit "$rc"; }
