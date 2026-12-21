#!/usr/bin/env bash
# Wait for any other queue on the rig, check the pinned files, then run the queue. Runs ON THE RIG, from this folder:
#   USER_LAUNCHER=<script of the current driver> nohup caffeinate -i bash scripts/start.sh > logs/start.log 2>&1 < /dev/null &
# The queue stops the user's server on port 8585 and brings it back at the end, with USER_LAUNCHER if it is set.
# `touch logs/STOP` ends it after the current line; remove the file and start again to continue.
# The last line is "CAMPAIGN: done" or "CAMPAIGN: stopped". Exit 75: stopped.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
mkdir -p logs results
[[ -e logs/STOP ]] && { echo "remove logs/STOP first"; echo "CAMPAIGN: stopped"; exit 75; }
OTHERS='^([^ ]*/)?bash [^ ]*scripts/(queue|campaign|chain-[^ ]+|run-candidate)[.]sh|^[^ ]*[Pp]ython[^ ]* [^ ]*scripts/cache_probe[.]py'
while pgrep -f "$OTHERS" > /dev/null; do echo "$(date '+%F %T') waiting for another queue on the rig"; sleep 300; done
# The packs and the adapter are the pinned files of qwen4-kvark-uncensored-2026-12; its download.sh checks them.
bash ../qwen4-kvark-uncensored-2026-12/scripts/download.sh || { echo "CAMPAIGN: stopped (download)"; exit 1; }
QUEUE_CAMPAIGN_DIR="$PWD" bash ../qwen4-vs-flashnext-2026-12/scripts/queue.sh scripts/queue.txt; rc=$?
[[ $rc -eq 0 ]] && echo "CAMPAIGN: done" || { echo "CAMPAIGN: stopped"; exit "$rc"; }
