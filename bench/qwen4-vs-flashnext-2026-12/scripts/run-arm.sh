#!/usr/bin/env bash
# Run one arm of the qwen4-vs-flashnext-2026-12 campaign with the 2026-09 driver (run-candidate.sh, RC), writing
# results/ and logs/ here, on Splash 1.7.8. bash 3.2 (the rig's).
# usage: run-arm.sh <arm> <ctx> [args of the RC, e.g. --tag X --exec CMD --print]
#   arm: k2k q8h q8x q6h sph lqh q4h   campaign arms (q4h runs the RC arm q4k); the RC arm and the server effort
#                                      come from the table below, the sampling from profiles.sh
#        rc1 rc2 rc2s                  Claude Code sessions (PACK=<k2|q8|q6|sp|lq|q4>, EFFORT=<high|xhigh>; default
#                                      PACK k2, EFFORT xhigh for k2 and high for the Qwen4 packs; PAIR=a,b sets the pair)
#        k2c*                          the parallel-probe arms of the k2 pack (EFFORT, default xhigh)
# PROFILE=<geral|agente> (default geral) picks the sampling profile of the pack (profiles.sh). Effort and sampling go
# on the server (--reasoning-effort, --sampling-default), so they hold for probes, batteries and harnesses alike;
# TOOLCALL_SAMPLING and AB_T1_SAMPLING carry the same sampling to the old probes that send it in the request.
# An unknown arm or profile exits 64.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RC="${QF_RC:-$HERE/../qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh}"
ARM="${1:?usage: $0 <arm> <ctx> [args of the RC]}"; shift

# Values the campaign passes in plain names: read them before the cleaning loop.
PACK_IN="${PACK:-}"; EFFORT_IN="${EFFORT:-}"; PAIR_IN="${PAIR:-}"; PROFILE_IN="${PROFILE:-geral}"
# shellcheck source=profiles.sh
source "$HERE/scripts/profiles.sh"

RC_ARM=""; PACKV=""; EFF=""; SPACK=""
case "$ARM" in
  k2k) RC_ARM=k2k; EFF=xhigh; SPACK=k2 ;;
  q8h) RC_ARM=q8k; EFF=high; SPACK=q8 ;;
  q8x) RC_ARM=q8k; EFF=xhigh; SPACK=q8 ;;
  q6h) RC_ARM=q6k; EFF=high; SPACK=q6 ;;
  sph) RC_ARM=spk; EFF=high; SPACK=sp ;;
  lqh) RC_ARM=lqk; EFF=high; SPACK=lq ;;
  q4h) RC_ARM=q4k; EFF=high; SPACK=q4 ;;
  rc1|rc2|rc2s)
    RC_ARM="$ARM"; PACKV="${PACK_IN:-k2}"; SPACK="$PACKV"
    case "$PACKV" in
      k2) EFF="${EFFORT_IN:-xhigh}" ;;
      q8|q6|sp|lq|q4) EFF="${EFFORT_IN:-high}" ;;
      *) echo "run-arm: PACK must be k2, q8, q6, sp, lq or q4: $PACKV" >&2; exit 64 ;;
    esac ;;
  k2c*) RC_ARM="$ARM"; EFF="${EFFORT_IN:-xhigh}"; SPACK=k2 ;;
  *) echo "run-arm: unknown arm: $ARM" >&2; exit 64 ;;
esac
case "$EFF" in high|xhigh) ;; *) echo "run-arm: EFFORT must be high or xhigh: $EFF" >&2; exit 64 ;; esac
# The provider profile of the arm: a missing pack or profile in profiles.sh is a failure, never a silent default.
XARGS="$(profile_xargs "$SPACK" "$PROFILE_IN" "$EFF")" || { echo "run-arm: no provider profile for $SPACK/$PROFILE_IN" >&2; exit 64; }
SAMPLING="$(profile_sampling "$SPACK" "$PROFILE_IN")" || exit 64
REVX="-e$EFF"; [[ "$PROFILE_IN" == agente ]] && REVX="$REVX-pagente"
# Stage M: ARM_SPLASH_TAG=1.8.1 runs a Qwen4 arm on Splash 1.8.1 (the RC reads QF_SPLASH_TAG); ARM_LORA=DIR adds
# that Splash's --lora DIR (a PEFT adapter directory). The revision label carries both, so outputs do not mix.
SPLASH_TAG_IN="${ARM_SPLASH_TAG:-1.7.8}"; LORA_IN="${ARM_LORA:-}"
case "$SPLASH_TAG_IN" in
  1.7.8) ;;
  1.8.1) [[ "$SPACK" == k2 ]] && { echo "run-arm: Splash 1.8.1 is for the Qwen4 arms only" >&2; exit 64; }
         REVX="$REVX-s181" ;;
  # Stage P: the Longtail-SWE run serves k2k and q6h on Splash 1.8.2.
  1.8.2) [[ "$ARM" == k2k || "$ARM" == q6h ]] || { echo "run-arm: Splash 1.8.2 is for k2k and q6h only" >&2; exit 64; }
         REVX="$REVX-s182" ;;
  *) echo "run-arm: ARM_SPLASH_TAG must be 1.7.8, 1.8.1 or 1.8.2: $SPLASH_TAG_IN" >&2; exit 64 ;;
esac
if [[ -n "$LORA_IN" ]]; then
  [[ "$SPLASH_TAG_IN" == 1.8.1 ]] || { echo "run-arm: ARM_LORA needs ARM_SPLASH_TAG=1.8.1" >&2; exit 64; }
  [[ -f "$LORA_IN/adapter_config.json" ]] || { echo "run-arm: no PEFT adapter in $LORA_IN" >&2; exit 66; }
  XARGS="$XARGS --lora $LORA_IN"; REVX="$REVX-lora"
fi
# Stage O: ARM_VISION=1 serves k2k or q6h with its vision projector on Splash 1.7.8 (the RC reads QF_SPLASH_VISION
# and runs scripts/splash-vision.sh in place of the binary).
VISION_IN="${ARM_VISION:-0}"
case "$VISION_IN" in
  0) ;;
  1) [[ "$ARM" == k2k || "$ARM" == q6h ]] || { echo "run-arm: ARM_VISION is for k2k and q6h only" >&2; exit 64; }
     [[ "$SPLASH_TAG_IN" == 1.7.8 ]] || { echo "run-arm: ARM_VISION needs Splash 1.7.8" >&2; exit 64; } ;;
  *) echo "run-arm: ARM_VISION must be 0 or 1: $VISION_IN" >&2; exit 64 ;;
esac

# A clean slate: nothing of the caller's Claude, Anthropic or Splash settings may reach the arm.
for v in $(compgen -e); do
  case "$v" in CLAUDE*|ANTHROPIC*|FLASHNEXT_SPLASH_*|FLASHNEXT_EFFORT|FLASHNEXT_CC_PAIR|QWEN38_*) unset "$v" ;; esac
done

export FLASHNEXT_RESULTS_DIR="$HERE/results" FLASHNEXT_LOGS_DIR="$HERE/logs"
export FLASHNEXT_SPLASH_TAG=1.7.8 QF_SPLASH_TAG="$SPLASH_TAG_IN" QF_SPLASH_VISION="$VISION_IN"
export FLASHNEXT_SPLASH_XARGS="$XARGS"
export FLASHNEXT_SPLASH_REVX="$REVX"
export TOOLCALL_SAMPLING="$SAMPLING" AB_T1_SAMPLING="$SAMPLING"
export FLASHNEXT_EFFORT="$EFF"
[[ -n "$PACKV" ]] && export FLASHNEXT_SPLASH_PACK="$PACKV"
[[ -n "$PAIR_IN" ]] && export FLASHNEXT_CC_PAIR="$PAIR_IN"
# After the cleaning loop, or the loop would erase them.
export CLAUDE_BIN="$HOME/.local/opt/harness/claude-2.1.337/claude"
export CLAUDE_CODE_MAX_OUTPUT_TOKENS=131072
exec bash "$RC" "$RC_ARM" "$@"
