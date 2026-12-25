#!/usr/bin/env bash
# Start one of the official NemoChonk-Nano-95B-A7B slots on oMLX 0.8.8. The settings and the command are the ones
# measured in bench/nemochonk-variants-2026-12 (arms nch, cv1, hrc): oQ4e pack, Lightning MTP on, temperature 1.0,
# top_p 1.0, min_p 0.005, context 262144, one request at a time, text only.
# usage: serve-nemochonk.sh <original|concise|uncensored> [--print]
#   original    slot 0/o: NemoChonk-Nano-95B-A7B-Preview                 254/264
#   concise     slot 1/c: Concise v1                                     247/264, thinking 0.35 of original
#   uncensored  slot 2/u: Heretic, the thinking is not reduced           256/264, thinking 1.10 of original,
#               9 refusals in 200 harmful prompts. IT HAS NO SAFETY BEHAVIOR.
# Slot 3/uc (uncensored concise) is empty.
# --print shows settings.json, model_settings.json and the command, and changes nothing.
# Effort: high, the default of the chat template. A request can change it. The server forces temperature, top_p and
# top_k. A min_p in a request replaces the one of the server.
# The server answers on 127.0.0.1 only, because oMLX needs an API key for any other address.
# The default port is 8000, the port of the campaigns. Port 8585 is refused: the model router (tools/scripts/rig-router)
# sends the requests of Flash-Next and Qwen4 there. The ports of the other servers are refused too.
# The rig has memory for one model: the launcher refuses to start while another model server runs.
# Do not leave it running idle (jundot/omlx issue 6895).
# The state folder is ~/.cache/local-llms/nemochonk-omlx: the settings, the logs and the prompt cache (at most 100 GB).
# Overrides: NEMOCHONK_OMLX_BIN, NEMOCHONK_PORT (default 8000), RIG_DRIVERS_ROOT (default ~/rig-drivers).
# Exit 64: unknown argument or refused port; 65: another oMLX version; 66: no oMLX binary or a missing file;
#      69: the port is in use or another model server runs.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/lib.sh"
usage() { echo "usage: $0 <original|concise|uncensored> [--print]" >&2; exit 64; }
SLOT="${1:-}"; PRINT=""
for arg in "${@:2}"; do
  case "$arg" in
    --print) PRINT=1 ;;
    *) usage ;;
  esac
done
case "$SLOT" in
  original)   PACK=mlx-community-NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp-a4c320e9bbdc8185075ba58cf82cf51c6d71ca73
              LABEL=0/o ;;
  concise)    PACK=local-Mistral-5-Nano-Concise-oQ4e-mtp-e243730ec4307c1c5a2035fd74043c63f9a8d1e5; LABEL=1/c ;;
  uncensored) PACK=local-NemoChonk-Nano-95B-A7B-Heretic-oQ4e-mtp-10de1c683c072e9aa50965cd629faad8e1e76a1c
              LABEL="2/u, no safety behavior" ;;
  *) usage ;;
esac
VERSION=0.8.8
BIN="${NEMOCHONK_OMLX_BIN:-$HOME/.local/opt/qwen38/omlx-v$VERSION/bin/omlx}"
PORT="${NEMOCHONK_PORT:-8000}"
case "$PORT" in
  1234|4000|8585|8586|11234) echo "port $PORT belongs to another server of the rig" >&2; exit 64 ;;
  ''|*[!0-9]*) echo "NEMOCHONK_PORT is not a number: $PORT" >&2; exit 64 ;;
esac
MODEL_DIR="$RIG_DRIVERS_ROOT/nemochonk/weights/$SLOT"  # one pack only: oMLX offers every model of this folder
STATE="$HOME/.cache/local-llms/nemochonk-omlx"
SETTINGS='{"version": "1.0", "server": {"port": '"$PORT"'}, "model": {"model_dirs": ["'"$MODEL_DIR"'"]},'
SETTINGS+=' "cache": {"enabled": true}, "auth": {"api_key": null, "skip_api_key_verification": true}}'
MODEL_SETTINGS='{"version": 4, "models": {"'"$PACK"'": {"mtp_enabled": true, "skip_vision_encoder": true,'
MODEL_SETTINGS+=' "temperature": 1.0, "top_p": 1.0, "min_p": 0.005, "force_sampling": true, "max_context_window": 262144}}}'
COMMAND=(
  env "OMLX_BASE_PATH=$STATE" "OMLX_MODEL_DIR=$MODEL_DIR" "OMLX_PORT=$PORT" OMLX_CACHE_ENABLED=true
  "$BIN" serve --host 127.0.0.1 --port "$PORT" --headless --no-hf-cache --max-concurrent-requests 1
  --memory-guard balanced --paged-ssd-cache-max-size 100GB --base-path "$STATE"
)
if [[ -n "$PRINT" ]]; then
  printf '%s\n' "$SETTINGS" "$MODEL_SETTINGS" "${COMMAND[*]}"
  exit 0
fi
[[ -x "$BIN" ]] || { echo "oMLX binary not found: $BIN" >&2; exit 66; }
[[ -f "$MODEL_DIR/$PACK/config.json" ]] || { echo "pack not found: $MODEL_DIR/$PACK" >&2; exit 66; }
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "port $PORT is already in use; stop the running server first" >&2
  exit 69
fi
if pgrep -f 'splash serve|omlx serve|omlx-server|mlx-serve|llama-server|mtplx' >/dev/null; then
  echo "another model server is running (the daily driver uses port 8585); stop it first" >&2
  exit 69
fi
# No oMLX setting of the caller may reach the server.
for v in $(compgen -e); do case "$v" in OMLX_*) unset "$v" ;; esac; done
GOT="$("$BIN" --version)"
[[ "${GOT#v}" == "$VERSION" ]] || { echo "oMLX $VERSION expected, found $GOT" >&2; exit 65; }
bash "$HERE/link-cache.sh"
mkdir -p "$STATE"
printf '%s\n' "$SETTINGS" > "$STATE/settings.json"
printf '%s\n' "$MODEL_SETTINGS" > "$STATE/model_settings.json"
echo "NemoChonk-Nano slot $LABEL on http://127.0.0.1:$PORT/v1, model id $PACK" >&2
exec "${COMMAND[@]}"
