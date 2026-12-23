#!/usr/bin/env bash
# Run one arm of the flashnext-lora-uncensored-2026-12 campaign with the 2026-09 driver (run-candidate.sh, RC) on
# Splash 1.8.2, writing results/ and logs/ here. bash 3.2 (the rig's).
# usage: run-arm.sh <t8k|h8k|l8k|z8k> <ctx> [args of the RC, e.g. --tag X --exec CMD --print]
#   t8k = the daily driver: ukisai Swift 1.5 IQ4_XS with the Q8_0 n-gram table (pack t8). Control; never a LoRA.
#   h8k = the same files + --lora HERETIC_LORA_DIR (default logs/lora-heretic-v2/peft-splash: Heretic v2 of
#         jeffpeng3; the same weights as peft/, with the config fields that Splash 1.8.2 requires)
#   l8k = the same files + --lora LORA_DIR (default logs/lora/peft: mrfakename abliteration, converted by Task 1)
#   z8k = pack z8: the z4 files (Swift 1.5 Heretic v2 IQ4_XS-plus) with the Q8_0 table. Never a LoRA.
# Every arm gets the sampling and the effort (xhigh) the provider recommends (profiles.sh k2 geral), like t8k in
# flashnext-ngram-q8-2026-12, whose results are the base of this campaign.
# Exit 64: unknown arm, or h8k and l8k point to the same folder; 66: no adapter in the folder of the arm.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARM="${1:?usage: $0 <t8k|h8k|l8k|z8k> <ctx> [args of the RC]}"; shift
L_DIR="${LORA_DIR:-$HERE/logs/lora/peft}"
H_DIR="${HERETIC_LORA_DIR:-$HERE/logs/lora-heretic-v2/peft-splash}"
case "$ARM" in
  t8k|z8k) LORA=""; REVX="-exhigh" ;;
  l8k) LORA="$L_DIR"; REVX="-exhigh-lucid16" ;;
  h8k) LORA="$H_DIR"; REVX="-exhigh-hereticv2" ;;
  *) echo "run-arm: unknown arm: $ARM" >&2; exit 64 ;;
esac
if [[ -n "$LORA" ]]; then
  for f in adapter_config.json adapter_model.safetensors; do
    [[ -s "$LORA/$f" ]] || { echo "run-arm: no $f in $LORA" >&2; exit 66; }
  done
  real() { (cd "$1" 2>/dev/null && pwd -P) || echo "$1"; }
  if [[ "$(real "$L_DIR")" == "$(real "$H_DIR")" ]]; then
    echo "run-arm: LORA_DIR and HERETIC_LORA_DIR are the same folder: $L_DIR" >&2; exit 64
  fi
fi
# shellcheck source=../../qwen4-vs-flashnext-2026-12/scripts/profiles.sh
source "$HERE/../qwen4-vs-flashnext-2026-12/scripts/profiles.sh"
XARGS="$(profile_xargs k2 geral)"
SAMPLING="$(profile_sampling k2 geral)"
[[ -n "$LORA" ]] && XARGS="$XARGS --lora $LORA"

# A clean slate: nothing of the caller's Claude, Anthropic or Splash settings may reach the arm.
for v in $(compgen -e); do
  case "$v" in CLAUDE*|ANTHROPIC*|FLASHNEXT_SPLASH_*|FLASHNEXT_EFFORT|QWEN38_*|QF_*) unset "$v" ;; esac
done

export FLASHNEXT_RESULTS_DIR="$HERE/results" FLASHNEXT_LOGS_DIR="$HERE/logs"
export QF_SPLASH_TAG=1.8.2 FLASHNEXT_SPLASH_XARGS="$XARGS" FLASHNEXT_SPLASH_REVX="$REVX" FLASHNEXT_EFFORT=xhigh
export AB_T1_SAMPLING="$SAMPLING" TOOLCALL_SAMPLING="$SAMPLING"
exec bash "$HERE/../qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh" "$ARM" "$@"
