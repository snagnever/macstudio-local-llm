#!/usr/bin/env bash
# Start NemoChonk-Nano base on one configuration of Splash, run one probe against it, and stop it.
# usage: run-arm.sh <configuration> <speed|decode> <context> <start> [options of with_server.py, for example --print]
#   configuration  "base", or the changes joined with "_" in this order: s<version>, a draft, a pack, kv16, st16
#     base   Splash 1.9.3, pack oQ4e, draft tlwu, and the default formats of Splash
#     s1.9.4 another version of Splash    v13, v12  another DFlash2 draft    gsq  the pack GSQ-RCO IQ3_XXS
#            v13 and v12 need the folders that complete_draft.py makes: Splash refuses their config.json as published
#     kv16   --kv-format bf16             st16      --state-format bf16
#   speed    cold, identical, append and tool_turn, at <context> tokens
#   decode   8 types of text at 32K and at <context> tokens
#   start    i<iteration>s<number>, or f<number> for the confirmation; i0s1 is the smoke
# The settings and the source of each one are in plan.md. Text only, one request at a time, port 8591 on 127.0.0.1.
# bash 3.2 (the rig's).
set -euo pipefail
usage() { sed -n '3,11p' "$0" >&2; exit 64; }
[[ $# -ge 4 && "$3" =~ ^[1-9][0-9]*$ && "$4" =~ ^(i[0-9]+s|f)[1-9]$ ]] || usage
CAMPAIGN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export TOOLS="$CAMPAIGN/../../tools/bench" ARM="$1" CTX="$3"
PROBE="$2"; START="$4"; shift 4
PORT=8591 MODEL=nemochonk-original
# A variable of the shell must not change an arm.
for name in $(compgen -e); do case "$name" in SPLASH_*|HF_HUB_*) unset "$name" ;; esac; done
HUB="${HF_HOME:-$HOME/.cache/huggingface}/hub"
snapshot() { echo "$HUB/models--${1//\//--}/snapshots/$2"; }

export EFFORT=high VERSION=1.9.3 DRAFT=tlwu/NemoChonk-Nano-95B-A7B-DFlash2 DRAFT_REVISION=9ab9d4aa5aa89e631f4f2e8b640e96e03943abd6
export REVISION=a4c320e9bbdc8185075ba58cf82cf51c6d71ca73
DRAFT_PATH="$(snapshot "$DRAFT" "$DRAFT_REVISION")"
PACK_NAME=mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp
PACK="${RIG_DRIVERS_ROOT:-$HOME/rig-drivers}/nemochonk/weights/original/${PACK_NAME//\//-}-$REVISION"
FORMATS=()
# The order is fixed, so one configuration has one name.
if [[ "$ARM" != base ]]; then
  [[ "_$ARM" =~ ^(_s[0-9]+\.[0-9]+\.[0-9]+)?(_v13|_v12)?(_gsq)?(_kv16)?(_st16)?$ ]] || usage
  [[ -z "${BASH_REMATCH[1]}" ]] || VERSION="${BASH_REMATCH[1]#_s}"
  case "${BASH_REMATCH[2]}" in
    _v13) DRAFT=andginja/NemoChonk-Nano-95B-A7B-DFlash2-v13 DRAFT_REVISION=8375e95cf68cea0799bb400d3aa26ba2b9715842 ;;
    _v12) DRAFT=andginja/NemoChonk-Nano-95B-A7B-DFlash2-v12 DRAFT_REVISION=4afc550a34ad3ccc8af2ae3c1f937b8ce724abbf ;;
  esac
  [[ -z "${BASH_REMATCH[2]}" ]] || DRAFT_PATH="$HOME/.cache/local-llms/nemochonk-speed-2026-12/${DRAFT#*/}-$DRAFT_REVISION"
  if [[ -n "${BASH_REMATCH[3]}" ]]; then
    PACK_REPO=ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF REVISION=e91443894077fb5c48c426c242fe05e277bf9137
    PACK_NAME="$PACK_REPO:IQ3_XXS"
    PACK="$(snapshot "$PACK_REPO" "$REVISION")/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-IQ3_XXS.gguf"
  fi
  [[ -z "${BASH_REMATCH[4]}" ]] || FORMATS+=(--kv-format bf16)
  [[ -z "${BASH_REMATCH[5]}" ]] || FORMATS+=(--state-format bf16)
fi
# With --model-dir the draft is a folder too, so its revision is in the path.
SERVER=("${ENGINE_ROOT:-$HOME/.local/opt/qwen38}/splash-v$VERSION/bin/splash" serve
  --model "$PACK_NAME" --model-dir "$PACK" --draft-model "$DRAFT_PATH"
  --host 127.0.0.1 --port "$PORT" --max-context 262144 --idle-release off --language-only --no-webui --offline
  --verify-rows auto ${FORMATS[@]+"${FORMATS[@]}"} --default-reasoning-effort "$EFFORT" --sampling-default temperature=1.0
  --sampling-default top_p=1.0 --sampling-default top_k=0 --sampling-default min_p=0.005 --served-model-name "$MODEL")

# In single quotes: with_server.py sets BASE_URL, MODEL_ID, NAME and OUT when the server is ready.
SAMPLING='--temperature 1.0 --top-p 1.0 --top-k 0 --min-p 0.005 --reasoning-effort "$EFFORT"'
case "$PROBE" in
  speed)
    RUN='python3 "$TOOLS/probe/cache_probe.py" --base-url "$BASE_URL" --model "$MODEL_ID" --arm "$ARM" --context "$CTX" --output "$OUT"'
    RUN+=' --session-id "$NAME" --repeat 1 --runtime splash --runtime-revision "$VERSION" --model-revision "$REVISION" --cache-enabled --mtp-enabled'
    RUN+=' --drafter-id "$DRAFT" --drafter-revision "$DRAFT_REVISION" --scenarios cold,identical,append,tool_turn '"$SAMPLING" ;;
  decode)
    RUN='python3 "$TOOLS/probe/decode_probe.py" --base-url "$BASE_URL" --model "$MODEL_ID" --arm "$ARM" --output "$OUT"'
    RUN+=' --contexts "32768,$CTX" '"$SAMPLING" ;;
  *) usage ;;
esac
# One short request before the measurement, as in the recorded runs of this model.
READY='curl -sfS --max-time 900 -H "Content-Type: application/json" "$BASE_URL/chat/completions" -d "{\"model\": \"$MODEL_ID\",'
READY+=' \"max_tokens\": 256, \"messages\": [{\"role\": \"user\", \"content\": \"Reply with OK.\"}]}" | grep -q "\"completion_tokens\""'
exec python3 "$TOOLS/with_server.py" --campaign "$CAMPAIGN" --name "$ARM-$PROBE-$CTX-$START" --port "$PORT" --model-id "$MODEL" \
  --expect-version "$VERSION" --status-path /status --ready-check "$READY" --run "$RUN" "$@" -- "${SERVER[@]}"
