#!/usr/bin/env bash
# Run one arm of the qwen4-kvark-uncensored-2026-12 campaign with the 2026-09 driver (run-candidate.sh, RC) on Splash
# 1.8.2, writing results/ and logs/ here. bash 3.2 (the rig's).
# usage: run-arm.sh <arm> <ctx> [args of the RC, e.g. --tag X --exec CMD --print]
#   sph  Kvark-Sparkle-2.1 Q8_0 (control)        hvh  Heretic v3 UD-Q8_K_XL + Kvark LoRA
#   hch  HauhauCS Balanced Q8_K_P + Kvark LoRA   qkh  Qwen4-35B-A3B base UD-Q8_K_XL + Kvark LoRA (diagnosis)
#   q8h  Qwen4-35B-A3B base UD-Q8_K_XL, no adapter (reference; used by qwen4-kvark-tbench-2026-12)
# ARM_OUT_DIR: the campaign folder that gets results/ and logs/ (default: this campaign).
# Effort high and the sampling Qwen recommends, as in qwen4-less-thinking-2026-12, whose sph and q8h results are the
# controls. LORA_DIR is the folder of the PEFT adapter (default: the pinned snapshot in the Hugging Face cache).
# Exit 64: unknown arm; 66: no adapter in LORA_DIR.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RC="$HERE/../qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh"
ARM="${1:?usage: $0 <arm> <ctx> [args of the RC]}"; shift
LORA_SNAP="models--Egzakta--Kvark-Sparkle-2.1-35B-A3B-LoRA/snapshots/f2e9a2d33df649883b114cba0e578136f74a04b8"
LORA="${LORA_DIR:-${HF_HOME:-$HOME/.cache/huggingface}/hub/$LORA_SNAP}"
case "$ARM" in
  sph) RC_ARM=spk; LORA="" ;;
  q8h) RC_ARM=q8k; LORA="" ;;
  hvh) RC_ARM=hvk ;;
  hch) RC_ARM=hck ;;
  qkh) RC_ARM=q8k ;;
  *) echo "run-arm: unknown arm: $ARM" >&2; exit 64 ;;
esac
if [[ -n "$LORA" ]]; then
  for f in adapter_config.json adapter_model.safetensors; do
    [[ -s "$LORA/$f" ]] || { echo "run-arm: no $f in $LORA" >&2; exit 66; }
  done
fi

# A clean slate: nothing of the caller's Claude, Anthropic or Splash settings may reach the arm.
for v in $(compgen -e); do
  case "$v" in CLAUDE*|ANTHROPIC*|FLASHNEXT_SPLASH_*|FLASHNEXT_EFFORT|QWEN38_*|QF_*) unset "$v" ;; esac
done

XARGS="--reasoning-effort high"; REVX="-ehigh"
for kv in temperature=1.0 top_p=0.95 top_k=20 min_p=0 presence_penalty=0 frequency_penalty=0 repetition_penalty=1.0; do
  XARGS="$XARGS --sampling-default $kv"
done
[[ -n "$LORA" ]] && { XARGS="$XARGS --lora $LORA"; REVX="$REVX-kvark21"; }
SAMPLING="--temperature 1.0 --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0 --repetition-penalty 1.0"
OUT="${ARM_OUT_DIR:-$HERE}"
export FLASHNEXT_RESULTS_DIR="$OUT/results" FLASHNEXT_LOGS_DIR="$OUT/logs"
export QF_SPLASH_TAG=1.8.2 FLASHNEXT_SPLASH_XARGS="$XARGS" FLASHNEXT_SPLASH_REVX="$REVX" FLASHNEXT_EFFORT=high
export AB_T1_SAMPLING="$SAMPLING" TOOLCALL_SAMPLING="$SAMPLING"
exec bash "$RC" "$RC_ARM" "$@"
