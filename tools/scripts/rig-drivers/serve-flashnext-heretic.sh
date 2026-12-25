#!/usr/bin/env bash
# Start slot 3/uc (uncensored concise) of Flash-Next on Splash 1.8.2: the files of slot 1/c (Swift 1.5 IQ4_XS with
# the Q8_0 n-gram table) plus the Heretic v2 adapter of jeffpeng3 at runtime. The command is the one measured in
# bench/flashnext-lora-uncensored-2026-12 (arm h8k): effort xhigh, the sampling of the provider, context 262144.
# 0 refusals in 200 harmful prompts. It has no safety behavior. Alert: peak wired memory 1.11 GB above slot 1/c.
# usage: serve-flashnext-heretic.sh [--print]
# The port is 8586, so that a client of the daily driver (8585) never reaches this model by mistake. The rig has
# memory for one model: the launcher refuses to start while another Splash model runs.
# Overrides: FLASHNEXT_SPLASH_BIN, FLASHNEXT_HERETIC_HOST (default 127.0.0.1), FLASHNEXT_HERETIC_PORT (default 8586),
#            RIG_DRIVERS_ROOT (default ~/rig-drivers).
# Exit 64: unknown argument; 66: no Splash binary or a missing file; 69: the port is in use or a Splash model runs.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/lib.sh"
PRINT=""
for arg in "$@"; do
  case "$arg" in
    --print) PRINT=1 ;;
    *) echo "usage: $0 [--print]" >&2; exit 64 ;;
  esac
done
BIN="${FLASHNEXT_SPLASH_BIN:-$HOME/.local/opt/qwen38/splash-v1.8.2/bin/splash}"
HOST="${FLASHNEXT_HERETIC_HOST:-127.0.0.1}"; PORT="${FLASHNEXT_HERETIC_PORT:-8586}"
LORA="$RIG_DRIVERS_ROOT/flashnext/lora/heretic-v2"
COMMAND=(
  "$BIN" serve
  --model rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS
  --host "$HOST" --allowed-host mac-studio --port "$PORT"
  --max-context 262144
  --revision 0142554c963a8653912c0c8283f05f13f63653f3
  --idle-release off --language-only --no-webui --offline
  --verify-rows auto
  --reasoning-effort xhigh
)
for kv in temperature=1.0 top_p=0.95 top_k=20 min_p=0 presence_penalty=0 frequency_penalty=0 repetition_penalty=1.0; do
  COMMAND+=(--sampling-default "$kv")
done
COMMAND+=(--lora "$LORA")
if [[ -n "$PRINT" ]]; then
  echo "${COMMAND[*]}"
  exit 0
fi
[[ -x "$BIN" ]] || { echo "splash binary not found: $BIN" >&2; exit 66; }
for f in adapter_config.json adapter_model.safetensors; do
  [[ -s "$LORA/$f" ]] || { echo "adapter file not found: $LORA/$f" >&2; exit 66; }
done
bash "$HERE/link-cache.sh"
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "port $PORT is already in use; stop the running server first" >&2
  exit 69
fi
if pgrep -f 'engine/splash serve-native' >/dev/null; then
  echo "another Splash model is running (the daily driver uses port 8585); stop it first" >&2
  exit 69
fi
echo "Flash-Next slot 3/uc (Swift 1.5 + Heretic v2 adapter) on http://$HOST:$PORT/v1" >&2
exec "${COMMAND[@]}"
