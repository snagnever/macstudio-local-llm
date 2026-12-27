#!/usr/bin/env bash
# Start one of the official Flash-Next slots on Splash 1.9.2. Both slots use Swift 1.5 IQ4_XS with the Q8_0 n-gram table.
# usage: serve-flashnext.sh [concise|uncensored-concise] [--context 256k|512k|1m] [--text-only] [--print]
#   concise             slot 1/c, the default: the daily driver of the rig since 2026-12-17. Port 8585. It reads images.
#   uncensored-concise  slot 3/uc: slot 1/c plus the Heretic v2 adapter of jeffpeng3 at runtime. Port 8586. It reads images.
#                       0 refusals in 200 harmful prompts. IT HAS NO SAFETY BEHAVIOR. Peak wired memory 1.11 GB higher.
# Slots 0/o (original) and 2/u (uncensored) are empty. heretic is the older name of uncensored-concise.
# Both slots load the vision projector of the pack (0.9 GB more memory, measured on Splash 1.7.8 in
# bench/qwen4-vs-flashnext-2026-12; 1.1 GB on 1.8.2, one start). Use --text-only for a speed or memory measurement that is
# compared with an older one. tools/scripts/serve-flashnext-splash.sh holds the measurement notes of each context.
# uncensored-concise is the arm h8k of bench/flashnext-lora-uncensored-2026-12.
# Effort xhigh and the sampling are defaults: a request can change them (README.md, "Effort").
# Overrides: FLASHNEXT_BIN, FLASHNEXT_HOST (default 0.0.0.0), FLASHNEXT_PORT, FLASHNEXT_CONTEXT, FLASHNEXT_VERSION
#            (another Splash version, or any), RIG_DRIVERS_ROOT (default ~/rig-drivers), FLASHNEXT_SPLASH_MODEL (another
#            pack at the same revision). Older names: FLASHNEXT_SPLASH_BIN/_HOST/_PORT, FLASHNEXT_HERETIC_HOST/_PORT.
# Exit 64: unknown argument or empty slot; 65: another Splash version; 66: no Splash binary or a missing file;
#      69: the port is in use or another model server runs.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/lib.sh"
USAGE="$0 [concise|uncensored-concise] [--context 256k|512k|1m] [--text-only] [--print]"
SLOT=""; CONTEXT="${FLASHNEXT_CONTEXT:-256k}"; VISION=1; PRINT=""; LORA=""
parse_launcher_args "$@"
case "${SLOT:=concise}" in
  concise) LABEL="1/c (Swift 1.5)"; MEASURED=1000000
           HOST="${FLASHNEXT_SPLASH_HOST:-0.0.0.0}"; PORT="${FLASHNEXT_SPLASH_PORT:-8585}" ;;
  uncensored-concise) LABEL="3/uc (Swift 1.5 + Heretic v2 adapter, no safety behavior)"; MEASURED=262144
           HOST="${FLASHNEXT_HERETIC_HOST:-0.0.0.0}"; PORT="${FLASHNEXT_HERETIC_PORT:-8586}"
           LORA="$RIG_DRIVERS_ROOT/flashnext/lora/heretic-v2" ;;
  original) empty_slot Flash-Next 0/o original "Swift 1.5 (concise) replaced the base model on 2026-10-11." ;;
  uncensored) empty_slot Flash-Next 2/u uncensored "Use uncensored-concise, slot 3/uc." ;;
esac
HOST="${FLASHNEXT_HOST:-$HOST}"; PORT="${FLASHNEXT_PORT:-$PORT}"
BIN="${FLASHNEXT_BIN:-${FLASHNEXT_SPLASH_BIN:-$HOME/.local/opt/qwen38/splash-v1.9.2/bin/splash}}"
set_context "$CONTEXT" "$MEASURED" yarn
UKISAI=ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS
MODEL="${FLASHNEXT_SPLASH_MODEL:-rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS}"
REV=0142554c963a8653912c0c8283f05f13f63653f3
# A projector needs a local model directory, and a local directory takes no --revision.
if [[ -n "$VISION" ]]; then
  MMPROJ="$(cache_path "${MODEL%%:*}" "$REV" mmproj-Swift-1.5-Qwen3.8-Flash-Next-BF16.gguf)"
  WEIGHTS=(--model-dir "$(cache_path "${MODEL%%:*}" "$REV" IQ4_XS)" --mmproj "$MMPROJ" --idle-release off)
else
  WEIGHTS=(--revision "$REV" --idle-release off --language-only)
fi
COMMAND=(
  "$BIN" serve
  --model "$MODEL"
  --host "$HOST" --allowed-host mac-studio --port "$PORT"
  --max-context "$CTX"
  "${WEIGHTS[@]}" --no-webui --offline
  --verify-rows auto
  --default-reasoning-effort xhigh
  "${QWEN_SAMPLING[@]}"
  --served-model-name "flashnext-$SLOT"
)
# Clients configured before 2026-12-17 send the ukisai id: slot 1/c serves it as another name.
[[ "$SLOT" != concise || "$MODEL" == "$UKISAI" ]] || COMMAND+=(--served-model-name "$UKISAI")
[[ -z "$LORA" ]] || COMMAND+=(--lora "$LORA")
if [[ -n "$PRINT" ]]; then print_command "${COMMAND[@]}"; exit 0; fi
[[ -x "$BIN" ]] || { echo "splash binary not found: $BIN" >&2; exit 66; }
if [[ -n "$LORA" ]]; then
  for f in adapter_config.json adapter_model.safetensors; do
    [[ -s "$LORA/$f" ]] || { echo "adapter file not found: $LORA/$f" >&2; exit 66; }
  done
fi
require_version "$BIN" "${FLASHNEXT_VERSION:-1.9.2}"
bash "$HERE/link-cache.sh"
[[ -z "$VISION" || -f "$MMPROJ" ]] || { echo "missing the vision projector: $MMPROJ" >&2; exit 66; }
refuse_second_model "$PORT"
echo "Flash-Next slot $LABEL, context $CTX, on http://$HOST:$PORT/v1" >&2
exec "${COMMAND[@]}"
