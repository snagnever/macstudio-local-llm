#!/usr/bin/env bash
# Start the official Flash-Next slot on Splash 1.8.2: Swift 1.5 IQ4_XS with the Q8_0 n-gram table. This is slot 1/c
# (concise) of Flash-Next and the daily driver of the rig since 2026-12-17. Slot 3/uc (uncensored concise) is
# serve-flashnext-heretic.sh. Slots 0/o (original) and 2/u (uncensored) have no file.
# It accepts images: Splash loads the vision projector of the pack (0.9 GB more memory, measured on Splash 1.7.8 in
# bench/qwen4-vs-flashnext-2026-12; not measured on 1.8.2). --text-only starts it without the projector; that command
# equals tools/scripts/serve-flashnext-splash.sh, which holds the measurement notes of each profile. Use --text-only
# for a speed or memory measurement that is compared with an older one.
# Effort: xhigh for a Chat or Responses request that sets none. The request can change it (README.md, "Effort").
# usage: serve-flashnext.sh [256k|512k|1m] [--text-only] [--print]
# Overrides: FLASHNEXT_SPLASH_BIN, FLASHNEXT_SPLASH_HOST (default 0.0.0.0), FLASHNEXT_SPLASH_PORT (default 8585),
#            RIG_DRIVERS_ROOT (default ~/rig-drivers).
# Exit 64: unknown argument; 66: no Splash binary or a missing file; 69: the port is in use or another model server runs.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/lib.sh"
PROFILE="256k"; PRINT=""; VISION=1
for arg in "$@"; do
  case "$arg" in
    256k|512k|1m) PROFILE="$arg" ;;
    --print) PRINT=1 ;;
    --text-only) VISION="" ;;
    *) echo "usage: $0 [256k|512k|1m] [--text-only] [--print]" >&2; exit 64 ;;
  esac
done
case "$PROFILE" in 256k) CTX=262144 ;; 512k) CTX=524288 ;; 1m) CTX=1000000 ;; esac
BIN="${FLASHNEXT_SPLASH_BIN:-$HOME/.local/opt/qwen38/splash-v1.8.2/bin/splash}"
HOST="${FLASHNEXT_SPLASH_HOST:-0.0.0.0}"; PORT="${FLASHNEXT_SPLASH_PORT:-8585}"
REPO=rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8; REV=0142554c963a8653912c0c8283f05f13f63653f3
# A projector needs a local model directory, and a local directory takes no --revision.
if [[ -n "$VISION" ]]; then
  WEIGHTS=(--model-dir "$(cache_path "$REPO" "$REV" IQ4_XS)"
           --mmproj "$(cache_path "$REPO" "$REV" mmproj-Swift-1.5-Qwen3.8-Flash-Next-BF16.gguf)")
  MODE=(--idle-release off --no-webui --offline)
else
  WEIGHTS=(--revision "$REV")
  MODE=(--idle-release off --language-only --no-webui --offline)
fi
COMMAND=(
  "$BIN" serve
  --model "$REPO:IQ4_XS"
  --host "$HOST" --allowed-host mac-studio --port "$PORT"
  --max-context "$CTX"
  "${WEIGHTS[@]}"
  "${MODE[@]}"
  --verify-rows auto
  --default-reasoning-effort xhigh
  --served-model-name ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS
)
if [[ -n "$PRINT" ]]; then
  echo "${COMMAND[*]}"
  exit 0
fi
[[ -x "$BIN" ]] || { echo "splash binary not found: $BIN" >&2; exit 66; }
bash "$HERE/link-cache.sh"
[[ -z "$VISION" || -f "${WEIGHTS[3]}" ]] || { echo "missing the vision projector: ${WEIGHTS[3]}" >&2; exit 66; }
refuse_second_model "$PORT"
echo "Flash-Next slot 1/c (Swift 1.5, $PROFILE) on http://$HOST:$PORT/v1" >&2
exec "${COMMAND[@]}"
