#!/usr/bin/env bash
# One 256K session of the daily driver (k2j, Splash 1.7.7) with and without --max-memory 64G. Runs on the rig.
# Six boots, one rep each, in the order c m m c c m: c = control (no limit), m = --max-memory 64G. The first boot of
# each arm runs every cache_probe scenario; the others skip middle_mutation, a second full prefill.
# The queue refuses to start while another queue runs or the user server has active requests. It stops the user
# server on port 8585 and starts it again on every exit. A 64G boot that fails ends the queue: 72G is about what one
# 256K session uses without a limit, so a higher limit frees almost nothing.
# usage: chain-memcap.sh [--dry-run]
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
GATE="$REPO/bench/flashnext-next-steps-2026-10/scripts/idle-gate.sh"
LAUNCHER="$REPO/tools/scripts/serve-flashnext-splash.sh"
STATUS_URL=http://127.0.0.1:8585/status
LIMIT=64G; CTX=262144; ORDER=(c m m c c m)
DRY=""
case "${1:-}" in "") ;; --dry-run) DRY=1 ;; *) echo "usage: $0 [--dry-run]" >&2; exit 64 ;; esac

# Every arm sets its flags itself: values from the shell must not reach the control.
unset FLASHNEXT_SPLASH_XARGS FLASHNEXT_SPLASH_REVX FLASHNEXT_EFFORT QWEN38_PROBE_MAX_TOKENS QWEN38_SPLASH_EXTRA_ARGS

listener() { lsof -nP -tiTCP:8585 -sTCP:LISTEN 2>/dev/null; }
stop_user() {
  local p; p="$(listener)"
  [[ -n "$p" ]] && { echo "stopping the server on 8585 (pid $p)"; kill -INT $p; }
  for _ in $(seq 1 60); do [[ -z "$(listener)" ]] && return 0; sleep 2; done
  echo "port 8585 is still busy"; return 1
}
start_user() {  # Splash frees the port before its process ends and refuses a start until then: try again
  local pid
  stop_user || return 1
  for _ in 1 2 3 4 5; do
    sleep 10
    nohup bash "$LAUNCHER" 256k >"$HERE/logs/user-server.log" 2>&1 &
    pid=$!
    for _ in $(seq 1 200); do
      curl -fs -m 3 http://127.0.0.1:8585/health >/dev/null && { echo "user server up"; return 0; }
      kill -0 "$pid" 2>/dev/null || break
      sleep 3
    done
  done
  echo "USER SERVER DID NOT COME BACK"; return 1
}

boot() {  # $1 = c or m, $2 = queue position, $3 = 1 on the first boot of the arm
  local tag="$1$2" rc=0 sampler env=() args=(k2j "$CTX" --repeat 1 --tag "$1$2")
  [[ "$1" == m ]] && env=("FLASHNEXT_SPLASH_XARGS=--max-memory $LIMIT" "FLASHNEXT_SPLASH_REVX=-mem64g")
  [[ -z "$3" ]] && args+=(--scenarios cold,identical,append,tool_turn)
  if [[ -n "$DRY" ]]; then
    echo "### $tag"
    env ${env[@]+"${env[@]}"} bash "$HERE/scripts/run-arm.sh" "${args[@]}" --print
    return
  fi
  echo "=== $(date '+%F %T') start $tag"
  : >"$HERE/logs/status-$tag.jsonl"
  ( while :; do s="$(curl -sf -m 3 "$STATUS_URL")" && printf '%s\n' "$s" >>"$HERE/logs/status-$tag.jsonl"; sleep 5; done ) &
  sampler=$!
  env ${env[@]+"${env[@]}"} bash "$HERE/scripts/run-arm.sh" "${args[@]}" || rc=$?
  kill "$sampler" 2>/dev/null
  echo "=== $(date '+%F %T') end $tag rc=$rc"
  return "$rc"
}

if [[ -z "$DRY" ]]; then
  mkdir -p "$HERE/logs" "$HERE/results"
  if pgrep -f 'run-candidate\.sh' >/dev/null; then echo "another bench arm is running" >&2; exit 75; fi
  if [[ -n "$(listener)" ]]; then
    active="$(curl -sf -m 5 "$STATUS_URL" | python3 -c 'import json,sys; print(len(json.load(sys.stdin)["active_requests"]))')" \
      || { echo "cannot read $STATUS_URL; not stopping that server" >&2; exit 75; }
    [[ "$active" == 0 ]] || { echo "the user server has $active active request(s)" >&2; exit 75; }
  fi
  trap start_user EXIT
  trap 'exit 130' INT TERM
  stop_user || exit 75
  bash "$GATE" --minutes 10 || exit 75
fi

n=0; seen=""
for a in "${ORDER[@]}"; do
  n=$((n + 1)); first=1; [[ "$seen" == *"$a"* ]] && first=""; seen="$seen$a"
  rc=0; boot "$a" "$n" "$first" || rc=$?
  [[ -n "$DRY" ]] && continue
  if [[ "$a" == m && "$rc" -eq 69 ]]; then echo "the server did not start with --max-memory $LIMIT; end of the queue"; break; fi
  [[ $n -lt ${#ORDER[@]} ]] && sleep 120
done
[[ -n "$DRY" ]] && exit 0
python3 "$HERE/scripts/compare.py"
echo "CHAIN-memcap: done"
