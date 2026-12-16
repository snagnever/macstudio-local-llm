#!/usr/bin/env bash
# Run one arm of the qwen4-less-thinking-2026-12 campaign with the 2026-09 driver (run-candidate.sh, RC) on Splash
# 1.8.2, writing results/ and logs/ here. bash 3.2 (the rig's).
# usage: run-arm.sh <arm> <ctx> [args of the RC, e.g. --tag X --exec CMD --print]
#   q8h  Qwen4-35B-A3B base, UD-Q8_K_XL, effort high      tch  ThinkingCap Q8_0, effort high
#   sph  Kvark-Sparkle-2.1 Q8_0, effort high              swh  Swift Q8_K_XL, effort high
#   swx  Swift Q8_K_XL, effort xhigh (optional stage x: the effort UkisAI trained Swift for)
# Every arm uses the sampling Qwen recommends for Qwen4-35B-A3B in thinking mode. Effort and sampling go on the
# server, and AB_T1_SAMPLING / TOOLCALL_SAMPLING carry the same sampling to the probes that send it in the request.
# An unknown arm exits 64.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RC="$HERE/../qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh"
ARM="${1:?usage: $0 <arm> <ctx> [args of the RC]}"; shift
EFF=high
case "$ARM" in
  q8h) RC_ARM=q8k ;;
  sph) RC_ARM=spk ;;
  tch) RC_ARM=tck ;;
  swh) RC_ARM=swk ;;
  swx) RC_ARM=swk; EFF=xhigh ;;
  *) echo "run-arm: unknown arm: $ARM" >&2; exit 64 ;;
esac

# A clean slate: nothing of the caller's Claude, Anthropic or Splash settings may reach the arm.
for v in $(compgen -e); do
  case "$v" in CLAUDE*|ANTHROPIC*|FLASHNEXT_SPLASH_*|FLASHNEXT_EFFORT|QWEN38_*|QF_*) unset "$v" ;; esac
done

XARGS="--reasoning-effort $EFF"
for kv in temperature=1.0 top_p=0.95 top_k=20 min_p=0 presence_penalty=0 frequency_penalty=0 repetition_penalty=1.0; do
  XARGS="$XARGS --sampling-default $kv"
done
SAMPLING="--temperature 1.0 --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0 --repetition-penalty 1.0"
export FLASHNEXT_RESULTS_DIR="$HERE/results" FLASHNEXT_LOGS_DIR="$HERE/logs"
export QF_SPLASH_TAG=1.8.2 FLASHNEXT_SPLASH_XARGS="$XARGS" FLASHNEXT_SPLASH_REVX="-e$EFF" FLASHNEXT_EFFORT="$EFF"
export AB_T1_SAMPLING="$SAMPLING" TOOLCALL_SAMPLING="$SAMPLING"
exec bash "$RC" "$RC_ARM" "$@"
