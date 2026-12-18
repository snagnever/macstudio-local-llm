#!/usr/bin/env bash
# Wait for any other queue on the rig, download, then run the queue. Runs ON THE RIG, from the campaign folder:
#   nohup caffeinate -i bash scripts/start.sh > logs/start.log 2>&1 < /dev/null &
# usage: start.sh [queue file]           default scripts/queue.txt
# The queue stops the user's server on port 8585 and brings it back at the end, with USER_LAUNCHER if it is set. `touch logs/STOP` ends it after the
# current line; remove the file and start again to continue at the first unfinished line.
# The last line is "CAMPAIGN: done" or "CAMPAIGN: stopped". Exit 75: stopped.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
QUEUE="${1:-scripts/queue.txt}"
mkdir -p logs results
[[ -e logs/STOP ]] && { echo "remove logs/STOP first"; echo "CAMPAIGN: stopped"; exit 75; }
# Every queue runner of the repo (queue.sh, campaign.sh, the chain-*.sh of the Flash-Next campaigns), a single arm and a
# probe against the user's server.
OTHERS='^([^ ]*/)?bash [^ ]*scripts/(queue|campaign|chain-[^ ]+|run-candidate)[.]sh|^[^ ]*[Pp]ython[^ ]* [^ ]*scripts/cache_probe[.]py'
wait_others() {
  while pgrep -f "$OTHERS" > /dev/null; do echo "$(date '+%F %T') waiting for another queue on the rig"; sleep 300; done
}
wait_others  # before the download too: its disk and network load would change the times of the other queue
DL=(); case "$QUEUE" in *queue-hch.txt) DL=(--hch) ;; esac
bash scripts/download.sh ${DL[@]+"${DL[@]}"} || { echo "CAMPAIGN: stopped (download)"; exit 1; }
wait_others
QUEUE_CAMPAIGN_DIR="$PWD" bash ../qwen4-vs-flashnext-2026-12/scripts/queue.sh "$QUEUE"; rc=$?
[[ $rc -eq 0 ]] && echo "CAMPAIGN: done" || { echo "CAMPAIGN: stopped"; exit "$rc"; }
