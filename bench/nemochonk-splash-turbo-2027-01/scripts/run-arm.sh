#!/usr/bin/env bash
# Start NemoChonk-Nano base on one build of Splash 1.9.3 and one pack, run one probe against it, and stop it.
# usage: run-arm.sh <pack>-<build>[-st16] <smoke|turn32|turn128|decode> <start> [options of with_server.py, for example --print]
#   gsq     the pack GSQ-RCO IQ3_XXS       oq      the pack oQ4e
#   base    the source of 1.9.3            paired  the experts beside the attention. Each build below has it too
#   p1706   and PR 1706                    p1699   and PR 1699
#   turbo   and the patch Splash-turbo     all     and the three of them
#   -st16   --state-format bf16
#   smoke, turn32, turn128   one agent turn at 32K or 128K, and the cold first token
#   decode                   8 types of text at 32K and at 128K
# The settings and the source of each one are in plan.md. Text only, one request at a time, port 8591 on 127.0.0.1.
# bash 3.2 (the rig's).
set -euo pipefail
usage() { sed -n '3,10p' "$0" >&2; exit 64; }
[[ $# -ge 3 && "$3" =~ ^[1-9]$ && "$1" =~ ^(gsq|oq)-(base|paired|p1706|p1699|turbo|all)(-st16)?$ ]] || usage
PACK="${BASH_REMATCH[1]}" BUILD="${BASH_REMATCH[2]}" STATE="${BASH_REMATCH[3]}"
CAMPAIGN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export TOOLS="$CAMPAIGN/../../tools/bench" ARM="$1" CTX=32768
PROBE="$2"; START="$3"; shift 3
PORT=8591 MODEL=nemochonk-original
# A variable of the shell must not change an arm.
for name in $(compgen -e); do case "$name" in SPLASH_*|HF_HUB_*) unset "$name" ;; esac; done
HUB="${HF_HOME:-$HOME/.cache/huggingface}/hub"
snapshot() { echo "$HUB/models--${1//\//--}/snapshots/$2"; }

export EFFORT=high VERSION="1.9.3+$BUILD"
export DRAFT=tlwu/NemoChonk-Nano-95B-A7B-DFlash2 DRAFT_REVISION=9ab9d4aa5aa89e631f4f2e8b640e96e03943abd6
if [[ "$PACK" == gsq ]]; then
  REPO=ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF REVISION=e91443894077fb5c48c426c242fe05e277bf9137
  MODEL_ARGS=(--model "$REPO:IQ3_XXS" --model-dir "$(snapshot "$REPO" "$REVISION")/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-IQ3_XXS.gguf")
else
  REPO=mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp REVISION=a4c320e9bbdc8185075ba58cf82cf51c6d71ca73
  MODEL_ARGS=(--model "$REPO" --model-dir "${RIG_DRIVERS_ROOT:-$HOME/rig-drivers}/nemochonk/weights/original/${REPO//\//-}-$REVISION")
fi
export REVISION
FORMATS=()
[[ -z "$STATE" ]] || FORMATS=(--state-format bf16)
SERVER=("${ENGINE_ROOT:-$HOME/.local/opt/qwen38}/splash-v1.9.3-$BUILD/bin/splash" serve
  "${MODEL_ARGS[@]}" --draft-model "$(snapshot "$DRAFT" "$DRAFT_REVISION")"
  --host 127.0.0.1 --port "$PORT" --max-context 262144 --idle-release off --language-only --no-webui --offline
  --verify-rows auto ${FORMATS[@]+"${FORMATS[@]}"} --default-reasoning-effort "$EFFORT" --sampling-default temperature=1.0
  --sampling-default top_p=1.0 --sampling-default top_k=0 --sampling-default min_p=0.005 --served-model-name "$MODEL")

# In single quotes: with_server.py sets BASE_URL, MODEL_ID, NAME and OUT when the server is ready.
SAMPLING='--temperature 1.0 --top-p 1.0 --top-k 0 --min-p 0.005 --reasoning-effort "$EFFORT"'
case "$PROBE" in
  smoke|turn32|turn128)
    [[ "$PROBE" != turn128 ]] || CTX=131072
    RUN='python3 "$TOOLS/probe/cache_probe.py" --base-url "$BASE_URL" --model "$MODEL_ID" --arm "$ARM" --context "$CTX" --output "$OUT"'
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
