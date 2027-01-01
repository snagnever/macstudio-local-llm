#!/usr/bin/env bash
# Start NemoChonk-Nano base on one build of Splash 1.9.3, run one probe against it, and stop it.
# usage: run-arm.sh <base|paired|floor|both> <smoke|decode> <start> [options of with_server.py, for example --print]
#   base    the source of 1.9.3            paired  the experts beside the attention (paired-experts.patch)
#   floor   fewer verified rows (PR 1465)  both    the two changes
#   smoke   one turn at 32K                decode  8 types of text at 32K and at 128K
# The settings and the source of each one are in plan.md. Text only, one request at a time, port 8591 on 127.0.0.1.
# bash 3.2 (the rig's).
set -euo pipefail
usage() { sed -n '3,6p' "$0" >&2; exit 64; }
[[ $# -ge 3 && "$3" =~ ^[1-9]$ ]] || usage
case "$1" in base|paired|floor|both) ;; *) usage ;; esac
CAMPAIGN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export TOOLS="$CAMPAIGN/../../tools/bench" ARM="$1"
PROBE="$2"; START="$3"; shift 3
PORT=8591 MODEL=nemochonk-original
# A variable of the shell must not change an arm.
for name in $(compgen -e); do case "$name" in SPLASH_*|HF_HUB_*) unset "$name" ;; esac; done
HUB="${HF_HOME:-$HOME/.cache/huggingface}/hub"
snapshot() { echo "$HUB/models--${1//\//--}/snapshots/$2"; }

export EFFORT=high VERSION="1.9.3+$ARM"
export DRAFT=tlwu/NemoChonk-Nano-95B-A7B-DFlash2 DRAFT_REVISION=9ab9d4aa5aa89e631f4f2e8b640e96e03943abd6
PACK=ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF
export REVISION=e91443894077fb5c48c426c242fe05e277bf9137
SERVER=("${ENGINE_ROOT:-$HOME/.local/opt/qwen38}/splash-v1.9.3-$ARM/bin/splash" serve
  --model "$PACK:IQ3_XXS" --model-dir "$(snapshot "$PACK" "$REVISION")/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-IQ3_XXS.gguf"
  --draft-model "$(snapshot "$DRAFT" "$DRAFT_REVISION")"
  --host 127.0.0.1 --port "$PORT" --max-context 262144 --idle-release off --language-only --no-webui --offline
  --verify-rows auto --default-reasoning-effort "$EFFORT" --sampling-default temperature=1.0
  --sampling-default top_p=1.0 --sampling-default top_k=0 --sampling-default min_p=0.005 --served-model-name "$MODEL")

# In single quotes: with_server.py sets BASE_URL, MODEL_ID, NAME and OUT when the server is ready.
SAMPLING='--temperature 1.0 --top-p 1.0 --top-k 0 --min-p 0.005 --reasoning-effort "$EFFORT"'
case "$PROBE" in
  smoke)
    RUN='python3 "$TOOLS/probe/cache_probe.py" --base-url "$BASE_URL" --model "$MODEL_ID" --arm "$ARM" --context 32768 --output "$OUT"'
    RUN+=' --session-id "$NAME" --repeat 1 --runtime splash --runtime-revision "$VERSION" --model-revision "$REVISION" --cache-enabled --mtp-enabled'
    RUN+=' --drafter-id "$DRAFT" --drafter-revision "$DRAFT_REVISION" --scenarios cold,identical,append,tool_turn '"$SAMPLING" ;;
  decode)
    RUN='python3 "$TOOLS/probe/decode_probe.py" --base-url "$BASE_URL" --model "$MODEL_ID" --arm "$ARM" --output "$OUT"'
    RUN+=' --contexts 32768,131072 '"$SAMPLING" ;;
  *) usage ;;
esac
# One short request before the measurement, as in the recorded runs of this model.
READY='curl -sfS --max-time 900 -H "Content-Type: application/json" "$BASE_URL/chat/completions" -d "{\"model\": \"$MODEL_ID\",'
READY+=' \"max_tokens\": 256, \"messages\": [{\"role\": \"user\", \"content\": \"Reply with OK.\"}]}" | grep -q "\"completion_tokens\""'
exec python3 "$TOOLS/with_server.py" --campaign "$CAMPAIGN" --name "$ARM-$PROBE-$START" --port "$PORT" --model-id "$MODEL" \
  --expect-version "$VERSION" --status-path /status --ready-check "$READY" --run "$RUN" "$@" -- "${SERVER[@]}"
