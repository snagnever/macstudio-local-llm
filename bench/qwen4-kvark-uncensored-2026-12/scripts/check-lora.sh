#!/usr/bin/env bash
# Check that the running Splash engine serves a model prepared with the pinned Kvark adapter. Splash does not name the
# adapter in its log, but the prepared folder it serves has lora/adapter_model.safetensors. Run it while the server of
# the arm is up (run-arm.sh --exec). Exit 1: no engine, no adapter or another adapter. LORA_SHA: the tests replace it.
set -uo pipefail
WANT="${LORA_SHA:-a945bcee01a23a1ded4e9fd9256c26c7de5d8d8f81e0e0ecf0cd112ed3197417}"
DIR="$(ps -axww -o command | sed -nE 's#.*engine/splash serve-native (/.*/[0-9a-f]{64}) .*#\1#p' | head -1)"
[[ -n "$DIR" ]] || { echo "check-lora: no Splash engine is running" >&2; exit 1; }
F="$DIR/lora/adapter_model.safetensors"
[[ -s "$F" ]] || { echo "check-lora: the served model has no adapter: $F" >&2; exit 1; }
GOT="$(shasum -a 256 "$F" | cut -d' ' -f1)"
[[ "$GOT" == "$WANT" ]] || { echo "check-lora: adapter $GOT, want $WANT" >&2; exit 1; }
echo "lora ok: $WANT"
