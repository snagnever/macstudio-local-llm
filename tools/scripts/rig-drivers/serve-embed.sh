#!/usr/bin/env bash
# Start the embedding model of the router: EmbeddingGemma 2 (text only, GGUF Q8_0) on llama-server b11609. The command is
# the one measured in bench/embed-model-2026-12 (0.610 nDCG@10, 9.9 ms per question). It is no driver slot: it runs beside
# the model of the rig, and the guard of the launchers ignores it. embed-service.sh starts it at login.
# usage: serve-embed.sh [--print]
# The server adds no task prefix, so the app writes it: README.md, "Embedding service".
# It answers on this machine only, and the apps use the name `embed` of the router. A text above 8,192 tokens gives an error.
# Overrides: EMBED_BIN, EMBED_PORT (default 8589), EMBED_VERSION (another build of llama.cpp, or any), RIG_DRIVERS_ROOT
#            (default ~/rig-drivers).
# Exit 64: unknown argument; 65: another build; 66: no llama-server binary or no weights; 69: the port is in use.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/lib.sh"
PRINT=""
case "$*" in
  "") ;;
  --print) PRINT=1 ;;
  *) echo "usage: $0 [--print]" >&2; exit 64 ;;
esac
BIN="${EMBED_BIN:-$HOME/.local/opt/qwen38/llama-b11609/llama-server}"; PORT="${EMBED_PORT:-8589}"
VERSION="${EMBED_VERSION:-11609}"
MODEL="$RIG_DRIVERS_ROOT/embed/weights/embeddinggemma-2-Q8_0.gguf"
# --log-verbosity 2: warnings and errors only, because the service runs for months and writes lines for each request.
COMMAND=(
  "$BIN" --embedding --host 127.0.0.1 --port "$PORT"
  --model "$MODEL" --alias "$EMBED_NAME" --pooling mean
  -c 8192 -b 8192 -ub 8192 --parallel 4 --kv-unified --cache-ram 0
  --offline --no-ui --log-verbosity 2
)
if [[ -n "$PRINT" ]]; then print_command "${COMMAND[@]}"; exit 0; fi
[[ -x "$BIN" ]] || { echo "llama-server binary not found: $BIN" >&2; exit 66; }
[[ -f "$MODEL" ]] || { echo "missing the weights: $MODEL (run install.sh)" >&2; exit 66; }
if [[ "$VERSION" != any ]]; then
  FOUND="$("$BIN" --version 2>&1 || true)"
  [[ "$FOUND" == *"build $VERSION,"* ]] || { echo "build $VERSION expected, found: $FOUND ($BIN)" >&2; exit 65; }
fi
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "port $PORT is already in use; stop the running server first" >&2; exit 69
fi
echo "EmbeddingGemma 2 on http://127.0.0.1:$PORT/v1, model $EMBED_NAME" >&2
exec "${COMMAND[@]}"
