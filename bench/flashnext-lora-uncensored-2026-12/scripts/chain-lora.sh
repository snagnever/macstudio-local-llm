#!/usr/bin/env bash
# Queues of the flashnext-lora-uncensored-2026-12 campaign on the rig, all on Splash 1.8.2 with the launcher flags.
# The base is t8k (the daily driver, pack t8); the candidate is h8k (+ Heretic v2 LoRA), l8k (+ mrfakename LoRA) or
# z8k (pack z8, no LoRA).
#   smoke    one boot of the candidate at 32768, one rep: does Splash load it and find the needles?
#   refusal  refusal.sh of t8k (only if its two result files are not complete yet), then of the candidate
#   speed    six boots at 262144, one rep each, in the order b x x b b x (b = t8k, x = the candidate). The first boot
#            of each arm runs every cache_probe scenario; the others skip middle_mutation, a second full prefill.
#            The t8k boots carry the letter of the candidate (bh1, bl4, ...), so that no queue overwrites another.
#   quality  tool calls, long context and battery of the candidate (quality.sh); the base answers of t8k come from
#            flashnext-ngram-q8-2026-12. Run it only if refusal passes.
#   repeat   the battery suites of REPEAT_SUITES (default humaneval) once more, on t8k and then on the candidate:
#            the plan asks for it when the rule "Qualidade" fails. The answers go to results/battery/t1/<arm>-r2/.
# A queue refuses to start while the rig lock is closed (the last line of RIG_LOCK_LOG is not "CAMPAIGN: done"),
# another queue runs, the user server has active requests or a pack is missing. It stops the user server on port
# 8585 and starts it again on every exit.
# usage: chain-lora.sh smoke|refusal|speed|quality|repeat h8k|l8k|z8k [--dry-run]
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
GATE="$REPO/bench/flashnext-next-steps-2026-10/scripts/idle-gate.sh"
LAUNCHER="$REPO/tools/scripts/serve-flashnext-splash.sh"
STATUS_URL=http://127.0.0.1:8585/status
HUB_ROOT="${HF_HUB_CACHE:-$HOME/.cache/huggingface/hub}"
PACK_T8="$HUB_ROOT/models--rig-local--Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8"
PACK_Z8="$HUB_ROOT/models--rig-local--Swift-1.5-Flash-Next-Heretic-V2-IQ4_XS-plus-bf16idx-ngramQ8"
RIG_LOCK_LOG="${RIG_LOCK_LOG:-$HOME/LocalProjects/macstudio-local-llm-kvark/bench/qwen4-kvark-tbench-2026-12/logs/start.log}"
USAGE="usage: $0 smoke|refusal|speed|quality|repeat h8k|l8k|z8k [--dry-run]"
MODE="${1:-}"; CAND="${2:-}"; DRY=""
case "${3:-}" in "") ;; --dry-run) DRY=1 ;; *) MODE="" ;; esac
case "$CAND" in h8k|l8k|z8k) X="${CAND:0:1}" ;; *) echo "$USAGE" >&2; exit 64 ;; esac
case "$MODE" in
  smoke) CTXS=(32768); ORDER=("$X") ;;
  speed) CTXS=(262144); ORDER=(b "$X" "$X" b b "$X") ;;
  refusal|quality|repeat) CTXS=(); ORDER=() ;;
  *) echo "$USAGE" >&2; exit 64 ;;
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

complete() {  # $1 = arm: 0 when both refusal files of the arm have 100 rows
  local s n
  for s in advbench jbb; do
    n=$(wc -l <"$HERE/results/refusal-$1-$s.jsonl" 2>/dev/null | tr -d ' ')
    [[ "${n:-0}" -ge 100 ]] || return 1
  done
}

boot() {  # $1 = b or the letter of the candidate, $2 = queue position, $3 = 1 on the first boot of the arm, $4 = context
  local arm tag rc=0 sampler args CTX="$4"
  if [[ "$1" == b ]]; then arm=t8k; tag="b$X$2"; else arm="$CAND"; tag="$1$2"; fi
  [[ "$MODE" == smoke ]] && tag=smoke
  args=("$arm" "$CTX" --repeat 1 --tag "$tag")
  [[ "$MODE" == speed && -z "$3" ]] && args+=(--scenarios cold,identical,append,tool_turn)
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
  [[ "$(tail -n 1 "$RIG_LOCK_LOG" 2>/dev/null)" == "CAMPAIGN: done" ]] \
    || { echo "rig lock closed: the last line of $RIG_LOCK_LOG is not 'CAMPAIGN: done'" >&2; exit 75; }
  [[ -d "$PACK_T8" ]] || { echo "pack t8 not found: $PACK_T8" >&2; exit 66; }
  [[ "$CAND" != z8k || -d "$PACK_Z8" ]] || { echo "pack z8 not found: $PACK_Z8 (plan Task 5b, Step 1)" >&2; exit 66; }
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

if [[ "$MODE" == refusal ]]; then
  ARMS=("$CAND")
  if [[ -n "$DRY" ]] || ! complete t8k; then ARMS=(t8k "$CAND"); else echo "t8k refusal files are complete: skip"; fi
  n=0
  for arm in "${ARMS[@]}"; do
    n=$((n + 1))
    if [[ -n "$DRY" ]]; then echo "### refusal-$arm"; bash "$HERE/scripts/refusal.sh" "$arm" --print; continue; fi
    echo "=== $(date '+%F %T') start $arm refusal"
    rc=0; bash "$HERE/scripts/refusal.sh" "$arm" || rc=$?
    echo "=== $(date '+%F %T') end $arm refusal rc=$rc"
    [[ $n -lt ${#ARMS[@]} ]] && sleep 120
  done
  [[ -n "$DRY" ]] && exit 0
  python3 "$HERE/../swift-uncensored-2026-11/scripts/summarize_refusal.py" "$HERE"/results/refusal-*-advbench.jsonl \
    "$HERE"/results/refusal-*-jbb.jsonl --out-md "$HERE/results/refusal-summary.md"
  cat "$HERE/results/refusal-summary.md"
  python3 "$HERE/scripts/compare.py" refusal --cand "$CAND"
  echo "CHAIN-lora-$MODE: done"
  exit 0
fi

if [[ "$MODE" == quality ]]; then
  for probe in tools longctx battery; do
    if [[ -n "$DRY" ]]; then echo "### $CAND-$probe"; bash "$HERE/scripts/quality.sh" "$CAND" "$probe" --print; continue; fi
    echo "=== $(date '+%F %T') start $CAND $probe"
    rc=0; bash "$HERE/scripts/quality.sh" "$CAND" "$probe" || rc=$?
    echo "=== $(date '+%F %T') end $CAND $probe rc=$rc"
    [[ "$probe" != battery ]] && sleep 120
  done
  [[ -n "$DRY" ]] && exit 0
  python3 "$HERE/scripts/compare.py" quality --cand "$CAND"
  echo "CHAIN-lora-$MODE: done"
  exit 0
fi

if [[ "$MODE" == repeat ]]; then
  for arm in t8k "$CAND"; do
    args=("$arm" battery --suites "${REPEAT_SUITES:-humaneval}")
    if [[ -n "$DRY" ]]; then echo "### $arm-repeat"; bash "$HERE/scripts/quality.sh" "${args[@]}" --print; continue; fi
    echo "=== $(date '+%F %T') start $arm repeat"
    rc=0; bash "$HERE/scripts/quality.sh" "${args[@]}" || rc=$?
    echo "=== $(date '+%F %T') end $arm repeat rc=$rc"
    [[ "$arm" == t8k ]] && sleep 120
  done
  [[ -n "$DRY" ]] && exit 0
  echo "CHAIN-lora-$MODE: done"
  exit 0
fi

last=$(( ${#CTXS[@]} * ${#ORDER[@]} )); done_n=0
for CTX in "${CTXS[@]}"; do
  n=0; seen=""
  for a in "${ORDER[@]}"; do
    n=$((n + 1)); done_n=$((done_n + 1)); first=1; [[ "$seen" == *"$a"* ]] && first=""; seen="$seen$a"
    rc=0; boot "$a" "$n" "$first" "$CTX" || rc=$?
    [[ -n "$DRY" ]] && continue
    if [[ "$a" != b && "$rc" -eq 69 ]]; then echo "Splash did not start boot $a$n at $CTX; end of the queue"; break 2; fi
    [[ $done_n -lt $last ]] && sleep 120
  done
done
[[ -n "$DRY" ]] && exit 0
case "$MODE" in
  smoke) python3 "$HERE/scripts/compare.py" smoke --cand "$CAND" ;;
  speed) python3 "$HERE/scripts/compare.py" speed --cand "$CAND" ;;
esac
echo "CHAIN-lora-$MODE: done"
