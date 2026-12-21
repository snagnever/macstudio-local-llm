#!/usr/bin/env bash
# Queues of the flashnext-ngram-q8-2026-12 campaign on the rig, all on Splash 1.8.2 with the launcher flags.
# Stage 1, only the n-gram table changes: k2k = the daily driver (IQ4_NL table), t8k = pack t8 (Q8_0 table).
#   smoke  one boot of t8k at 32768, one rep: does Splash load the Q8_0 table and answer?
#   speed  six boots at 262144, one rep each, in the order c t t c c t (c = k2k, t = t8k). The first boot of each arm
#          runs every cache_probe scenario; the others skip middle_mutation, a second full prefill.
#   quality  tool calls of both arms, long context of t8k, then the battery of k2k and t8k (quality.sh). Run it only
#          if speed passes.
# Stage 2, Q5 experts: t8k is the base and t5k = ukisai Q5_K_L (Q8_0 table too) the candidate.
#   q5-smoke    one boot of t5k at 262144: does it fit without swap? Needs a pass of speed.
#   q5-speed    six boots at 131072, then six at 262144, in the order b q q b b q (b = t8k, q = t5k). Needs a clean q5-smoke.
#   q5-quality  tool calls, long context and battery of t5k; the answers of t8k come from stage 1. Needs a pass of q5-speed.
#   These three need iogpu.wired_limit_mb=124518, which only the user sets (sudo).
# A queue refuses to start while another queue runs, the user server has active requests or a pack is missing. It
# stops the user server on port 8585 and starts it again on every exit.
# usage: chain-ngram.sh smoke|speed|quality|q5-smoke|q5-speed|q5-quality [--dry-run]
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
GATE="$REPO/bench/flashnext-next-steps-2026-10/scripts/idle-gate.sh"
LAUNCHER="$REPO/tools/scripts/serve-flashnext-splash.sh"
STATUS_URL=http://127.0.0.1:8585/status
PACK="${HF_HUB_CACHE:-$HOME/.cache/huggingface/hub}/models--rig-local--Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8"
PACK5="${HF_HUB_CACHE:-$HOME/.cache/huggingface/hub}/models--ukisai--Swift-1.5-Qwen3.8-Flash-Next-GGUF/snapshots/0142554c963a8653912c0c8283f05f13f63653f3/Q5_K_L"
WIRED_MB=124518
MODE="${1:-}"; DRY=""
case "${2:-}" in "") ;; --dry-run) DRY=1 ;; *) MODE="" ;; esac
case "$MODE" in
  smoke) CTXS=(32768); ORDER=(t) ;;
  speed) CTXS=(262144); ORDER=(c t t c c t) ;;
  quality|q5-quality) CTXS=(); ORDER=() ;;
  q5-smoke) CTXS=(262144); ORDER=(q) ;;
  q5-speed) CTXS=(131072 262144); ORDER=(b q q b b q) ;;
  *) echo "usage: $0 smoke|speed|quality|q5-smoke|q5-speed|q5-quality [--dry-run]" >&2; exit 64 ;;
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

boot() {  # $1 = c, t, b or q, $2 = queue position, $3 = 1 on the first boot of the arm, $4 = context
  local arm tag="$1$2" rc=0 sampler args CTX="$4"
  case "$1" in c) arm=k2k ;; t|b) arm=t8k ;; q) arm=t5k ;; esac
  [[ "$MODE" == *smoke ]] && tag=smoke
  args=("$arm" "$CTX" --repeat 1 --tag "$tag")
  [[ "$MODE" == *speed && -z "$3" ]] && args+=(--scenarios cold,identical,append,tool_turn)
  if [[ -n "$DRY" ]]; then
    echo "### $tag@$CTX"
    bash "$HERE/scripts/run-arm.sh" "${args[@]}" --print
    return
  fi
  echo "=== $(date '+%F %T') start $arm $tag"
  local log="$HERE/logs/status-$arm-$CTX-$tag.jsonl"
  : >"$log"
  ( while :; do s="$(curl -sf -m 3 "$STATUS_URL")" && printf '%s\n' "$s" >>"$log"; sleep 5; done ) &
  sampler=$!
  bash "$HERE/scripts/run-arm.sh" "${args[@]}" || rc=$?
  kill "$sampler" 2>/dev/null
  echo "=== $(date '+%F %T') end $arm $tag rc=$rc"
  return "$rc"
}

if [[ -z "$DRY" ]]; then
  [[ -d "$PACK" ]] || { echo "pack t8 not found: $PACK (run build-pack.sh)" >&2; exit 66; }
  mkdir -p "$HERE/logs" "$HERE/results"
  if [[ "$MODE" == q5-* ]]; then
    [[ "$(ls "$PACK5"/*-of-00005.gguf 2>/dev/null | wc -l | tr -d ' ')" == 5 ]] \
      || { echo "pack t5 not found: $PACK5 (run build-pack.sh q5)" >&2; exit 66; }
    [[ "$(sysctl -n iogpu.wired_limit_mb)" == "$WIRED_MB" ]] \
      || { echo "set the limit first: sudo sysctl iogpu.wired_limit_mb=$WIRED_MB" >&2; exit 78; }
    grep -q '^VERDICT: pass' "$HERE/results/compare.md" 2>/dev/null || { echo "stage 1 speed did not pass" >&2; exit 75; }
    if [[ "$MODE" != q5-smoke ]]; then python3 "$HERE/scripts/compare.py" --smoke || exit 75; fi
    if [[ "$MODE" == q5-quality ]]; then
      grep -q '^VERDICT: pass' "$HERE/results/compare-q5.md" 2>/dev/null || { echo "q5-speed did not pass" >&2; exit 75; }
    fi
  fi
  if pgrep -f 'run-candidate\.sh' >/dev/null; then echo "another bench arm is running" >&2; exit 75; fi
  if [[ -n "$(listener)" ]]; then
    active="$(curl -sf -m 5 "$STATUS_URL" | python3 -c 'import json,sys; print(len(json.load(sys.stdin)["active_requests"]))')" \
      || { echo "cannot read $STATUS_URL; not stopping that server" >&2; exit 75; }
    [[ "$active" == 0 ]] || { echo "the user server has $active active request(s)" >&2; exit 75; }
  fi
  trap start_user EXIT
  trap 'exit 130' INT TERM
  stop_user || exit 75
  IDLE_MIN=10; [[ "$MODE" == q5-* ]] && IDLE_MIN=0  # the user asked for no fixed wait in stage 2
  bash "$GATE" --minutes "$IDLE_MIN" || exit 75
fi

if [[ "$MODE" == *quality ]]; then
  STAGE=table; STEPS=("t8k tools" "k2k tools" "t8k longctx" "k2k battery" "t8k battery")
  [[ "$MODE" == q5-quality ]] && { STAGE=q5; STEPS=("t5k tools" "t5k longctx" "t5k battery"); }
  for step in "${STEPS[@]}"; do
    read -r arm probe <<<"$step"
    if [[ -n "$DRY" ]]; then echo "### $arm-$probe"; bash "$HERE/scripts/quality.sh" "$arm" "$probe" --print; continue; fi
    echo "=== $(date '+%F %T') start $arm $probe"
    rc=0; bash "$HERE/scripts/quality.sh" "$arm" "$probe" || rc=$?
    echo "=== $(date '+%F %T') end $arm $probe rc=$rc"
    sleep 120
  done
  [[ -n "$DRY" ]] && exit 0
  python3 "$HERE/scripts/compare_quality.py" --stage "$STAGE"
  echo "CHAIN-ngram-$MODE: done"
  exit 0
fi

last=$(( ${#CTXS[@]} * ${#ORDER[@]} )); done_n=0
for CTX in "${CTXS[@]}"; do
  n=0; seen=""
  for a in "${ORDER[@]}"; do
    n=$((n + 1)); done_n=$((done_n + 1)); first=1; [[ "$seen" == *"$a"* ]] && first=""; seen="$seen$a"
    rc=0; boot "$a" "$n" "$first" "$CTX" || rc=$?
    [[ -n "$DRY" ]] && continue
    if [[ "$a" != c && "$rc" -eq 69 ]]; then echo "Splash did not start boot $a$n at $CTX; end of the queue"; break 2; fi
    [[ $done_n -lt $last ]] && sleep 120
  done
done
[[ -n "$DRY" ]] && exit 0
case "$MODE" in
  speed) python3 "$HERE/scripts/compare.py" --stage table ;;
  q5-smoke) python3 "$HERE/scripts/compare.py" --smoke ;;
  q5-speed) python3 "$HERE/scripts/compare.py" --stage q5 ;;
esac
echo "CHAIN-ngram-$MODE: done"
