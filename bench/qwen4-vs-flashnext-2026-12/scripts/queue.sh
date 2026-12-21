#!/usr/bin/env bash
# Run the lines of a queue file one at a time, with the user's Splash server (port 8585) down, and bring that
# server back on every exit: end, failure, STOP file or signal. A finished line leaves a marker with its exit
# code in $LOGS_DIR/done/, so a new start continues at the first line without one. A failed line does not stop
# the queue.
# usage: queue.sh [--dry-run] <queue file>
#   Line: <phase> <id> <command...>   (# starts a comment; the rest of the line is the command)
#   The command runs as `bash -c "$cmd"` in the campaign folder, stdin /dev/null, output in
#   $LOGS_DIR/lines/<phase>-<id>.log; the marker is $LOGS_DIR/done/<phase>-<id>. REPO and CAMPAIGN (absolute
#   paths of the repo and of the campaign folder) are exported to the command.
#   touch logs/STOP  ends the queue after the current line; remove the file and start again to continue.
# The last line is "QUEUE: done" or "QUEUE: stopped" (exit 75). Exit 64: usage; 65: bad queue file; 66: no file.
# USER_LAUNCHER: the script that brings the user's server back, when the driver of the rig is newer than this branch
# (default, also when the file is missing: tools/scripts/serve-flashnext-splash.sh of this repo).
# Env (the tests replace these): LOGS_DIR, GATE, STOP_USER, START_USER, GUARD, GAP_S, PORTS.
# bash 3.2 (the rig's).
set -uo pipefail
export PATH="/opt/homebrew/bin:$HOME/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
# QUEUE_CAMPAIGN_DIR runs the queue of another campaign from its folder, with its logs.
HERE="${QUEUE_CAMPAIGN_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"; REPO="$(cd "$HERE/../.." && pwd)"
CAMPAIGN="$HERE"; export REPO CAMPAIGN
LOGS_DIR="${LOGS_DIR:-$HERE/logs}"
GATE="${GATE:-bash $REPO/bench/flashnext-next-steps-2026-10/scripts/idle-gate.sh --minutes 10}"
STOP_USER="${STOP_USER:-stop_user}"; START_USER="${START_USER:-start_user}"; GUARD="${GUARD:-guard}"
GAP_S="${GAP_S:-120}"; PORTS="${PORTS-8585 11234}"
SNAP="$HOME/.cache/huggingface/hub/models--ukisai--Swift-1.5-Qwen3.8-Flash-Next-GGUF/snapshots/0142554c963a8653912c0c8283f05f13f63653f3"
# The IQ4_XS pack only: flashnext-ngram-q8-2026-12 downloads other packs into the same snapshot.
PACK_KIB=95392420; DISK_MIN_GB=150; SWAP_MAX_MB=2048

log() { echo "$(date '+%F %T') $*"; }
listeners() { lsof -nP -tiTCP:"$1" -sTCP:LISTEN 2>/dev/null; }
swap_mb() { sysctl -n vm.swapusage | sed -E 's/.*used = ([0-9]+).*/\1/'; }

# Wait until no port of PORTS has a listener and no Splash engine is left (the engine outlives its port).
ports_free() {
  local i p busy
  [[ -n "$PORTS" ]] || return 0
  for i in $(seq 1 60); do
    busy=""
    for p in $PORTS; do [[ -n "$(listeners "$p")" ]] && busy="$busy $p"; done
    pgrep -f "engine/splash serve-native" >/dev/null && busy="$busy engine"
    [[ -z "$busy" ]] && return 0
    sleep 2
  done
  log "still busy after 120 s:$busy"; return 1
}

stop_user() {
  local p; p="$(listeners 8585)"
  [[ -n "$p" ]] && { log "stopping the user's server on 8585 (pid $p)"; kill -INT $p; }
  ports_free
}

user_up() { curl -fs -m3 http://127.0.0.1:8585/health >/dev/null; }

start_user() {
  local try i p launcher="${USER_LAUNCHER:-}"
  [[ -s "$launcher" ]] || launcher="$REPO/tools/scripts/serve-flashnext-splash.sh"
  for try in 1 2 3 4 5; do
    user_up && break
    for i in $(seq 1 60); do pgrep -f "engine/splash serve-native" >/dev/null || break; sleep 2; done
    log "starting the user's server, try $try ($launcher)"
    nohup bash "$launcher" 256k > "$LOGS_DIR/user-server-$try.log" 2>&1 < /dev/null &
    p=$!
    for i in $(seq 1 120); do user_up && break; kill -0 "$p" 2>/dev/null || break; sleep 3; done
  done
  user_up && { log "user's server up: $(curl -s -m3 http://127.0.0.1:8585/v1/models | head -c 120)"; return 0; }
  log "USER SERVER DID NOT COME BACK"; return 1
}

# The stop conditions of plan.md that a script can see. Prints the reason and returns 1.
guard() {
  local kib disk swap
  kib="$(du -skL "$SNAP/IQ4_XS" 2>/dev/null | cut -f1)"; disk="$(df -g "$HOME" | awk 'NR==2 {print $4}')"; swap="$(swap_mb)"
  log "IQ4_XS pack ${kib:-0} KiB, disk free $disk GB, swap $swap MB (start $SWAP0)"
  [[ "${kib:-0}" == "$PACK_KIB" ]] || { log "GUARD: the IQ4_XS pack changed size (want $PACK_KIB KiB)"; return 1; }
  [[ "$disk" -ge "$DISK_MIN_GB" ]] || { log "GUARD: less than $DISK_MIN_GB GB free"; return 1; }
  [[ $((swap - SWAP0)) -le "$SWAP_MAX_MB" ]] || { log "GUARD: swap grew more than $SWAP_MAX_MB MB"; return 1; }
}

descendants() { local c; for c in $(pgrep -P "$1"); do descendants "$c"; echo "$c"; done; }

RESULT=stopped; USER_DOWN=""; LINE_PID=""
finish() {
  trap - EXIT; trap '' INT TERM HUP
  local p
  if [[ -n "$LINE_PID" ]]; then
    log "ending the current line (pid $LINE_PID)"
    kill $LINE_PID $(descendants "$LINE_PID") 2>/dev/null
    # The line's server may still listen; end it, or start_user would take it for the user's server.
    if ! ports_free; then
      for p in $PORTS; do kill -INT $(listeners "$p") 2>/dev/null; done
      ports_free
    fi
  fi
  trap - INT TERM HUP  # the user's server must not inherit ignored signals
  [[ -n "$USER_DOWN" ]] && $START_USER
  echo "QUEUE: $RESULT"
  [[ "$RESULT" == done ]]; exit $(( $? ? 75 : 0 ))
}

DRY=""; [[ "${1:-}" == --dry-run ]] && { DRY=1; shift; }
[[ $# -eq 1 ]] || { echo "usage: queue.sh [--dry-run] <queue file>" >&2; exit 64; }
QUEUE_FILE="$1"
[[ -r "$QUEUE_FILE" ]] || { echo "queue: cannot read $QUEUE_FILE" >&2; exit 66; }
marker() { echo "$LOGS_DIR/done/$1-$2"; }

# Validate the whole file before anything starts: three fields per line, unique phase-id.
SEEN=" "; n=0
while read -r phase id cmd; do
  n=$((n + 1))
  [[ -z "$phase" || "$phase" == \#* ]] && continue
  if [[ -z "$id" || -z "$cmd" ]]; then echo "queue: line $n of $QUEUE_FILE needs <phase> <id> <command>" >&2; exit 65; fi
  case "$SEEN" in *" $phase-$id "*) echo "queue: duplicate id $phase-$id (line $n)" >&2; exit 65 ;; esac
  SEEN="$SEEN$phase-$id "
done < "$QUEUE_FILE"

if [[ -n "$DRY" ]]; then
  while read -r phase id cmd; do
    [[ -z "$phase" || "$phase" == \#* ]] && continue
    state=pending; [[ -e "$(marker "$phase" "$id")" ]] && state=finished
    echo "$state $phase $id $cmd"
  done < "$QUEUE_FILE"
  exit 0
fi

mkdir -p "$LOGS_DIR/done" "$LOGS_DIR/lines"
SWAP0="$(swap_mb)"; LAST_PHASE=""
trap finish EXIT; trap 'exit 75' INT TERM HUP
USER_DOWN=1; $STOP_USER || exit 75

while read -r phase id cmd <&3; do
  [[ -z "$phase" || "$phase" == \#* ]] && continue
  name="$phase-$id"; m="$(marker "$phase" "$id")"
  [[ -e "$m" ]] && continue
  [[ -e "$LOGS_DIR/STOP" ]] && { log "STOP file found"; exit 75; }
  # A listener here is not ours (every line ends its own server): leave it alone and stop.
  ports_free || exit 75
  if [[ "$phase" != "$LAST_PHASE" ]]; then
    log "phase $phase: idle gate"; $GATE 3<&- & wait $! || log "idle gate failed; going on"
    LAST_PHASE="$phase"
    [[ -e "$LOGS_DIR/STOP" ]] && { log "STOP file found"; exit 75; }
  fi
  $GUARD || exit 75
  log "start $name"; t0="$(date +%s)"
  # In the background + wait, so a signal to the queue is handled at once and not after the line.
  ( cd "$HERE" && exec bash -c "$cmd" ) > "$LOGS_DIR/lines/$name.log" 2>&1 < /dev/null 3<&- &
  LINE_PID=$!; rc=0; wait "$LINE_PID" || rc=$?
  LINE_PID=""; echo "$rc" > "$m"
  log "end $name rc=$rc wall=$(( $(date +%s) - t0 ))s"
  [[ -e "$LOGS_DIR/STOP" ]] && { log "STOP file found"; exit 75; }
  sleep "$GAP_S" 3<&- & wait $!
done 3< "$QUEUE_FILE"
RESULT=done; exit 0
