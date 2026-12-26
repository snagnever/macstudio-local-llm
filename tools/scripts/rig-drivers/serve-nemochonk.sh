#!/usr/bin/env bash
# Start one of the official NemoChonk-Nano-95B-A7B slots on oMLX 0.8.8. The settings and the command are the ones
# measured in bench/nemochonk-variants-2026-12 (arms nch, cv1, hrc): oQ4e pack, Lightning MTP on, the sampling of the
# model card, one request at a time, text only. The campaign forced the sampling; here a request can change it.
# usage: serve-nemochonk.sh <original|concise|uncensored> [--context 256k|512k|1m] [--print]
#   original    slot 0/o: NemoChonk-Nano-95B-A7B-Preview                 254/264
#   concise     slot 1/c: Concise v1                                     247/264, thinking 0.35 of original
#   uncensored  slot 2/u: Heretic, the thinking is not reduced           256/264, thinking 1.10 of original,
#               9 refusals in 200 harmful prompts. IT HAS NO SAFETY BEHAVIOR.
# Slot 3/uc (uncensored-concise) is empty.
# --print shows settings.json, model_settings.json and the command, and changes nothing.
# Effort: high, the default of the chat template and of the model card. A request can change it to low or max.
# The native window is 1M, so no context needs YaRN. Memory is measured up to 256k only.
# The server answers on this machine only, because oMLX needs an API key for any other address.
# The default port is 8000, the port of the campaigns, and 8588 for uncensored, so that no client of the other slots
# reaches it by mistake. The ports of the other servers of the rig are refused.
# Do not leave it running idle (jundot/omlx issue 6895).
# The state folder is ~/.cache/local-llms/nemochonk-omlx: the settings, the logs and the prompt cache (at most 100 GB).
# Overrides: NEMOCHONK_BIN, NEMOCHONK_HOST (127.0.0.1 or localhost), NEMOCHONK_PORT, NEMOCHONK_CONTEXT, NEMOCHONK_VERSION
#            (another oMLX version, or any), RIG_DRIVERS_ROOT (default ~/rig-drivers). Older name: NEMOCHONK_OMLX_BIN.
# Exit 64: unknown argument, empty slot, or refused host or port; 65: another oMLX version; 66: no oMLX binary or a
#      missing file; 69: the port is in use or another model server runs.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/lib.sh"
USAGE="$0 <original|concise|uncensored> [--context 256k|512k|1m] [--print]"
SLOT=""; CONTEXT="${NEMOCHONK_CONTEXT:-256k}"; VISION=1; PRINT=""; PORT=8000
parse_launcher_args "$@"
[[ -n "$VISION" ]] || usage  # every slot is text only
case "$SLOT" in
  original)   PACK=mlx-community-NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp-a4c320e9bbdc8185075ba58cf82cf51c6d71ca73
              LABEL=0/o ;;
  concise)    PACK=local-Mistral-5-Nano-Concise-oQ4e-mtp-e243730ec4307c1c5a2035fd74043c63f9a8d1e5; LABEL=1/c ;;
  uncensored) PACK=local-NemoChonk-Nano-95B-A7B-Heretic-oQ4e-mtp-10de1c683c072e9aa50965cd629faad8e1e76a1c
              LABEL="2/u, no safety behavior"; PORT=8588 ;;
  uncensored-concise) empty_slot NemoChonk-Nano 3/uc uncensored-concise "The Heretic pack is slot 2/u: use uncensored." ;;
  *) usage ;;
esac
VERSION="${NEMOCHONK_VERSION:-0.8.8}"
BIN="${NEMOCHONK_BIN:-${NEMOCHONK_OMLX_BIN:-$HOME/.local/opt/qwen38/omlx-v0.8.8/bin/omlx}}"
HOST="${NEMOCHONK_HOST:-127.0.0.1}"; PORT="${NEMOCHONK_PORT:-$PORT}"
case "$HOST" in
  127.0.0.1|localhost) ;;
  *) echo "NEMOCHONK_HOST=$HOST: oMLX needs an API key for an address other than 127.0.0.1" >&2; exit 64 ;;
esac
case "$PORT" in
  1234|4000|8585|8586|8587|8589|11234) echo "port $PORT belongs to another server of the rig" >&2; exit 64 ;;
  ''|*[!0-9]*) echo "NEMOCHONK_PORT is not a number: $PORT" >&2; exit 64 ;;
esac
set_context "$CONTEXT" 262144
MODEL_DIR="$RIG_DRIVERS_ROOT/nemochonk/weights/$SLOT"  # one pack only: oMLX offers every model of this folder
STATE="$HOME/.cache/local-llms/nemochonk-omlx"
SETTINGS='{"version": "1.0", "server": {"port": '"$PORT"'}, "model": {"model_dirs": ["'"$MODEL_DIR"'"]},'
SETTINGS+=' "cache": {"enabled": true}, "auth": {"api_key": null, "skip_api_key_verification": true}}'
MODEL_SETTINGS='{"version": 4, "models": {"'"$PACK"'": {"model_alias": "nemochonk-'"$SLOT"'", "mtp_enabled": true,'
MODEL_SETTINGS+=' "skip_vision_encoder": true, "temperature": 1.0, "top_p": 1.0, "top_k": 0, "min_p": 0.005,'
MODEL_SETTINGS+=' "max_context_window": '"$CTX"'}}}'
COMMAND=(
  env "OMLX_BASE_PATH=$STATE" "OMLX_MODEL_DIR=$MODEL_DIR" "OMLX_PORT=$PORT" OMLX_CACHE_ENABLED=true
  "$BIN" serve --host "$HOST" --port "$PORT" --headless --no-hf-cache --max-concurrent-requests 1
  --memory-guard balanced --paged-ssd-cache-max-size 100GB --base-path "$STATE"
)
if [[ -n "$PRINT" ]]; then printf '%s\n' "$SETTINGS" "$MODEL_SETTINGS"; print_command "${COMMAND[@]}"; exit 0; fi
[[ -x "$BIN" ]] || { echo "oMLX binary not found: $BIN" >&2; exit 66; }
[[ -f "$MODEL_DIR/$PACK/config.json" ]] || { echo "pack not found: $MODEL_DIR/$PACK" >&2; exit 66; }
refuse_second_model "$PORT"
# No oMLX setting of the caller may reach the server.
for v in $(compgen -e); do case "$v" in OMLX_*) unset "$v" ;; esac; done
require_version "$BIN" "$VERSION"
bash "$HERE/link-cache.sh"
mkdir -p "$STATE"
printf '%s\n' "$SETTINGS" > "$STATE/settings.json"
printf '%s\n' "$MODEL_SETTINGS" > "$STATE/model_settings.json"
echo "NemoChonk-Nano slot $LABEL, context $CTX, on http://$HOST:$PORT/v1, model nemochonk-$SLOT or $PACK" >&2
exec "${COMMAND[@]}"
