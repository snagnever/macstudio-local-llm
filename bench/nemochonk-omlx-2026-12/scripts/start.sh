#!/usr/bin/env bash
# Download, wait for any other queue on the rig, then run the queue. Runs ON THE RIG, from the campaign folder:
#   nohup caffeinate -i bash scripts/start.sh > logs/start.log 2>&1 < /dev/null &
# usage: start.sh [queue file]           default scripts/queue.txt
# The queue stops the user's server on port 8585 and brings it back at the end with ~/rig-drivers/serve-flashnext.sh.
# `touch logs/STOP` ends it after the current line; remove the file and start again to continue at the first
# unfinished line. The last line is "CAMPAIGN: done" or "CAMPAIGN: stopped".
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
QUEUE="${1:-scripts/queue.txt}"
mkdir -p logs results
# queue.sh marks a failed line as finished. A failed gate must not be skipped on the next start.
for gate in a-smoke-ncx a-load-ncx b-memory-ncx c-memory-c d-memory-d; do
  if [[ -e "logs/done/$gate" && "$(cat "logs/done/$gate")" != 0 ]]; then
    echo "CAMPAIGN: stopped (gate $gate failed in an earlier start; move logs/done/$gate away to run it again)"; exit 75
  fi
done
bash scripts/download.sh || { echo "CAMPAIGN: stopped (download)"; exit 1; }
while pgrep -f '^bash [^ ]*scripts/(queue|campaign)[.]sh' > /dev/null; do
  echo "$(date '+%F %T') waiting for another queue on the rig"; sleep 300
done
# The guard measures swap growth from the start of this queue: an empty file makes it record the swap again.
: > logs/guard-swap0
export PORTS="8585 11234 8000" GUARD="bash $PWD/scripts/guard.sh" USER_LAUNCHER="$HOME/rig-drivers/serve-flashnext.sh"
QUEUE_CAMPAIGN_DIR="$PWD" bash ../qwen4-vs-flashnext-2026-12/scripts/queue.sh "$QUEUE"; rc=$?
python3 scripts/decide.py final ncx; echo "decide final ncx: exit $?"
[[ $rc -eq 0 ]] && echo "CAMPAIGN: done" || { echo "CAMPAIGN: stopped"; exit "$rc"; }
