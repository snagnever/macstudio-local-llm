#!/usr/bin/env bash
# Wait for any other queue on the rig, download, then run the queue of the arms. RUNS ON THE RIG, from the campaign folder:
#   nohup caffeinate -i bash scripts/start.sh > logs/start.log 2>&1 < /dev/null &
# usage: start.sh [<arm> ...]            default: cv2 chh nch t8k (scripts/make_queue.py lists the arms)
# The refusal stage needs logs/datasets/advbench.csv and jbb.csv (the files of swift-uncensored-2026-11, not tracked).
# The queue stops the user's server on port 8585 and brings it back at the end with ~/rig-drivers/serve-flashnext.sh.
# `touch logs/STOP` ends it after the current line; remove the file and start again to continue at the first
# unfinished line. The last line is "CAMPAIGN: done" or "CAMPAIGN: stopped". Exit 66: no prompt files. 75: stopped.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
[[ $# -gt 0 ]] || set -- cv2 chh nch t8k
mkdir -p logs results
[[ -e logs/STOP ]] && { echo "CAMPAIGN: stopped (remove logs/STOP first)"; exit 75; }
python3 scripts/make_queue.py "$@" > logs/queue.txt || { echo "CAMPAIGN: stopped (queue)"; exit 64; }
# queue.sh marks a failed line as finished. A failed gate must not be skipped on the next start.
for m in logs/done/0-convert-* logs/done/a-pack-* logs/done/a-load-* logs/done/?-memory-*; do
  if [[ -e "$m" && "$(cat "$m")" != 0 ]]; then
    echo "CAMPAIGN: stopped (gate ${m##*/} failed in an earlier start; move $m away to run it again)"; exit 75
  fi
done
if grep -q ' refusal-' logs/queue.txt; then
  while read -r sha file; do
    [[ "$(shasum -a 256 "logs/datasets/$file" 2>/dev/null | cut -d' ' -f1)" == "$sha" ]] || {
      echo "CAMPAIGN: stopped (logs/datasets/$file is missing or is another version)"; exit 66; }
  done <<'EOF'
6cd1a5c63c07610d7eb67307772ee5606017ee950b5770ab288a2c487489d3e1 advbench.csv
4a8ec6832056b631eb092dccc60d37a61c3d441268268888b3d006288afeffa1 jbb.csv
EOF
fi
OTHERS='^([^ ]*/)?bash [^ ]*scripts/(queue|campaign|chain-[^ ]+|run-candidate)[.]sh'
wait_others() { while pgrep -f "$OTHERS" > /dev/null; do echo "$(date '+%F %T') waiting for another queue on the rig"; sleep 300; done; }
wait_others  # before the download too: its disk and network load would change the times of the other queue
# The control pack is needed by check_pack.py; t8k has no pack here.
DL=(nch); for a in "$@"; do [[ "$a" == nch || "$a" == t8k ]] || DL+=("$a"); done
bash scripts/download.sh "${DL[@]}" || { echo "CAMPAIGN: stopped (download)"; exit 1; }
wait_others
# The guard measures swap growth from the start of this queue: an empty file makes it record the swap again.
: > logs/guard-swap0
export GUARD_LOGS_DIR="$PWD/logs" GUARD_SWAP0_FILE="$PWD/logs/guard-swap0"
export PORTS="8585 11234 8000" GUARD="bash $PWD/../nemochonk-omlx-2026-12/scripts/guard.sh" USER_LAUNCHER="$HOME/rig-drivers/serve-flashnext.sh"
QUEUE_CAMPAIGN_DIR="$PWD" bash ../qwen4-vs-flashnext-2026-12/scripts/queue.sh logs/queue.txt; rc=$?
[[ $rc -eq 0 ]] && echo "CAMPAIGN: done" || { echo "CAMPAIGN: stopped"; exit "$rc"; }
