#!/usr/bin/env bash
# Queues of the flashnext-ngram-q8-2026-12 campaign on the rig. Both arms run Splash 1.7.7 with the launcher flags;
# only the n-gram table changes: k2j = the daily driver (IQ4_NL table), t8j = pack t8 (Q8_0 table, build-pack.sh).
#   smoke  one boot of t8j at 32768, one rep: does Splash load the Q8_0 table and answer?
#   speed  six boots at 262144, one rep each, in the order c t t c c t (c = k2j, t = t8j). The first boot of each arm
#          runs every cache_probe scenario; the others skip middle_mutation, a second full prefill.
# A queue refuses to start while another queue runs, the user server has active requests or pack t8 is missing. It
# stops the user server on port 8585 and starts it again on every exit.
# usage: chain-ngram.sh smoke|speed [--dry-run]
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
GATE="$REPO/bench/flashnext-next-steps-2026-10/scripts/idle-gate.sh"
LAUNCHER="$REPO/tools/scripts/serve-flashnext-splash.sh"
STATUS_URL=http://127.0.0.1:8585/status
PACK="${HF_HUB_CACHE:-$HOME/.cache/huggingface/hub}/models--rig-local--Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8"
MODE="${1:-}"; DRY=""
case "${2:-}" in "") ;; --dry-run) DRY=1 ;; *) MODE="" ;; esac
case "$MODE" in
  smoke) CTX=32768; ORDER=(t) ;;
  speed) CTX=262144; ORDER=(c t t c c t) ;;
  *) echo "usage: $0 smoke|speed [--dry-run]" >&2; exit 64 ;;
esac

# Every arm sets its flags itself: values from the shell must not reach either arm.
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

boot() {  # $1 = c or t, $2 = queue position, $3 = 1 on the first boot of the arm
  local arm=k2j tag="$1$2" rc=0 sampler args
  [[ "$1" == t ]] && arm=t8j
  [[ "$MODE" == smoke ]] && tag=smoke
  args=("$arm" "$CTX" --repeat 1 --tag "$tag")
  [[ "$MODE" == speed && -z "$3" ]] && args+=(--scenarios cold,identical,append,tool_turn)
  if [[ -n "$DRY" ]]; then
    echo "### $tag"
    bash "$HERE/scripts/run-arm.sh" "${args[@]}" --print
    return
  fi
  echo "=== $(date '+%F %T') start $arm $tag"
  : >"$HERE/logs/status-$arm-$tag.jsonl"
  ( while :; do s="$(curl -sf -m 3 "$STATUS_URL")" && printf '%s\n' "$s" >>"$HERE/logs/status-$arm-$tag.jsonl"; sleep 5; done ) &
  sampler=$!
  bash "$HERE/scripts/run-arm.sh" "${args[@]}" || rc=$?
  kill "$sampler" 2>/dev/null
  echo "=== $(date '+%F %T') end $arm $tag rc=$rc"
  return "$rc"
}

if [[ -z "$DRY" ]]; then
  [[ -d "$PACK" ]] || { echo "pack t8 not found: $PACK (run build-pack.sh)" >&2; exit 66; }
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
  if [[ "$a" == t && "$rc" -eq 69 ]]; then echo "Splash did not start pack t8; end of the queue"; break; fi
  [[ $n -lt ${#ORDER[@]} ]] && sleep 120
done
[[ -n "$DRY" ]] && exit 0
[[ "$MODE" == speed ]] && python3 "$HERE/scripts/compare.py"
echo "CHAIN-ngram-$MODE: done"
