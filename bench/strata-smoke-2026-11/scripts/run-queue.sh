#!/bin/bash
# ABBA queue of strata-smoke-2026-11: s6 (Strata 0.2.13) against k6h (Splash 1.6.1), same GGUF, at 32K and 128K.
# Stops the user's Splash server on 8585 first and starts it again at the end, also when a step fails.
# usage (on the rig, from the campaign dir): nohup bash scripts/run-queue.sh > logs/queue.log 2>&1 &
#        STRATA_QUEUE_BANDS="32768" bash scripts/run-queue.sh   # one band only
export PATH=/opt/homebrew/bin:$HOME/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin
C="$(cd "$(dirname "$0")/.." && pwd)"; REPO="$(cd "$C/../.." && pwd)"; cd "$C"; mkdir -p logs
GATE=$REPO/bench/flashnext-next-steps-2026-10/scripts/idle-gate.sh
BANDS="${STRATA_QUEUE_BANDS:-32768 131072}"
ts() { while IFS= read -r l; do echo "$(date "+%F %T") $l"; done; }
stop_user() {
  local p; p=$(lsof -nP -tiTCP:8585 -sTCP:LISTEN)
  [ -n "$p" ] && { echo "stopping the user server on 8585 (pid $p)"; kill -INT $p; }
  for i in $(seq 1 60); do lsof -nP -iTCP:8585 -sTCP:LISTEN >/dev/null || return 0; sleep 2; done
  echo "port 8585 still busy"; return 1
}
start_user() {
  stop_user
  nohup bash "$REPO/tools/scripts/serve-flashnext-splash.sh" 256k > "$C/logs/user-server.log" 2>&1 &
  for i in $(seq 1 200); do
    curl -fs -m3 http://127.0.0.1:8585/health >/dev/null && { echo "user server up: $(curl -s -m3 http://127.0.0.1:8585/v1/models | head -c 160)"; return 0; }
    sleep 3
  done
  echo "USER SERVER DID NOT COME BACK"; return 1
}
trap start_user EXIT
step() { echo "=== $(date "+%F %T") start $*"; local t0=$(date +%s); bash scripts/run-arm.sh "$@" 2>&1 | ts; local rc=${PIPESTATUS[0]}
  echo "=== $(date "+%F %T") end rc=$rc ($(( $(date +%s) - t0 )) s) $*"; sleep 120; }
NOMUT=cold,identical,append,tool_turn
band() { local ctx=$1; shift; local n=0 seen=" "
  for a in "$@"; do n=$((n+1)); local s=()
    case "$seen" in *" $a "*) s=(--scenarios $NOMUT) ;; *) seen="$seen$a " ;; esac
    step "$a" "$ctx" --repeat 1 --tag p$n "${s[@]}"
  done
  echo "=== gate"; bash "$GATE" --minutes 10 2>&1 | tail -1 | cut -c1-160; }
stop_user
bash "$GATE" --minutes 2 2>&1 | tail -1 | cut -c1-160
for ctx in $BANDS; do band "$ctx" s6 k6h k6h s6 s6 k6h; echo "CHECKPOINT-$ctx"; done
echo "QUEUE: done"
