#!/usr/bin/env bash
# Start the official Flash-Next slot on Splash 1.8.2: Swift 1.5 IQ4_XS with the Q8_0 n-gram table. This is slot 1/c
# (concise) of Flash-Next and the daily driver of the rig since 2026-12-17. Slot 3/uc (uncensored concise) is
# serve-flashnext-heretic.sh. Slots 0/o (original) and 2/u (uncensored) have no file.
# The command equals tools/scripts/serve-flashnext-splash.sh, which holds the measurement notes of each profile.
# usage: serve-flashnext.sh [256k|512k|1m] [--print]
# Overrides: FLASHNEXT_SPLASH_BIN, FLASHNEXT_SPLASH_HOST (default 0.0.0.0), FLASHNEXT_SPLASH_PORT (default 8585),
#            RIG_DRIVERS_ROOT (default ~/rig-drivers).
# Exit 64: unknown argument; 66: no Splash binary or a missing file; 69: the port is in use.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/lib.sh"
PROFILE="256k"; PRINT=""
for arg in "$@"; do
  case "$arg" in
    256k|512k|1m) PROFILE="$arg" ;;
    --print) PRINT=1 ;;
    *) echo "usage: $0 [256k|512k|1m] [--print]" >&2; exit 64 ;;
  esac
done
case "$PROFILE" in 256k) CTX=262144 ;; 512k) CTX=524288 ;; 1m) CTX=1000000 ;; esac
BIN="${FLASHNEXT_SPLASH_BIN:-$HOME/.local/opt/qwen38/splash-v1.8.2/bin/splash}"
HOST="${FLASHNEXT_SPLASH_HOST:-0.0.0.0}"; PORT="${FLASHNEXT_SPLASH_PORT:-8585}"
COMMAND=(
  "$BIN" serve
  --model rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS
  --host "$HOST" --port "$PORT"
  --max-context "$CTX"
  --revision 0142554c963a8653912c0c8283f05f13f63653f3
  --idle-release off --language-only --no-webui --offline
  --verify-rows auto
  --served-model-name ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS
)
if [[ -n "$PRINT" ]]; then
  echo "${COMMAND[*]}"
  exit 0
fi
[[ -x "$BIN" ]] || { echo "splash binary not found: $BIN" >&2; exit 66; }
bash "$HERE/link-cache.sh"
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "port $PORT is already in use; stop the running server first" >&2
  exit 69
fi
echo "Flash-Next slot 1/c (Swift 1.5, $PROFILE) on http://$HOST:$PORT/v1" >&2
exec "${COMMAND[@]}"
