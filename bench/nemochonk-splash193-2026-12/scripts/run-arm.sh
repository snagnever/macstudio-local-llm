#!/usr/bin/env bash
# Start NemoChonk-Nano base (oQ4e, slot 0/o) on one engine, run one probe against it, and stop it.
# usage: run-arm.sh <splash|omlx> <speed|decode> <context> <boot> [options of with_server.py, for example --print]
#   splash   Splash 1.9.3 with its DFlash2 draft for this model
#   omlx     oMLX 0.8.9 with Lightning MTP, the command and the settings of the launcher of the slot
#   speed    cold, identical, append and tool_turn, at <context> tokens
#   decode   8 types of text at 32K and at <context> tokens
#   context  tokens that the probe fills. The server always has 262144
#   boot     the number of the start; 0 is the smoke, which compare.py does not read
# The parameters and the source of each one are in plan.md. Text only, one request at a time, port 8591 on 127.0.0.1.
# bash 3.2 (the rig's).
set -euo pipefail
usage() { sed -n '3,9p' "$0" >&2; exit 64; }
[[ $# -ge 4 && "$3" =~ ^[1-9][0-9]*$ && "$4" =~ ^[0-9]+$ ]] || usage
CAMPAIGN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$CAMPAIGN/../.." && pwd)"
export TOOLS="$REPO/tools/bench" SCRIPTS="$CAMPAIGN/scripts" ARM="$1" CTX="$3"
PROBE="$2"; BOOT="$4"; shift 4
case "$PROBE" in speed|decode) ;; *) usage ;; esac
PORT=8591 MODEL=nemochonk-original
ENGINES="${ENGINE_ROOT:-$HOME/.local/opt/qwen38}"
RUN_NAME="$ARM-$PROBE-$CTX-b$BOOT"
PRINT=""; for word in "$@"; do [[ "$word" != --print ]] || PRINT=1; done

# A variable of the shell must not change an arm.
for name in $(compgen -e); do case "$name" in NEMOCHONK_*|OMLX_*|SPLASH_*|HF_HUB_*) unset "$name" ;; esac; done

export REVISION=a4c320e9bbdc8185075ba58cf82cf51c6d71ca73 EFFORT=high
PACK="${RIG_DRIVERS_ROOT:-$HOME/rig-drivers}/nemochonk/weights/original/mlx-community-NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp-$REVISION"
case "$ARM" in
  splash)
    export VERSION=1.9.3 DRAFT=tlwu/NemoChonk-Nano-95B-A7B-DFlash2 DRAFT_REVISION=9ab9d4aa5aa89e631f4f2e8b640e96e03943abd6
    # With --model-dir the draft is a folder too, so its revision is in the path.
    DRAFT_DIR="${HF_HOME:-$HOME/.cache/huggingface}/hub/models--${DRAFT//\//--}/snapshots/$DRAFT_REVISION"
    SERVER=("$ENGINES/splash-v$VERSION/bin/splash" serve
      --model mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp --model-dir "$PACK" --draft-model "$DRAFT_DIR"
      --host 127.0.0.1 --port "$PORT" --max-context 262144 --idle-release off --language-only --no-webui --offline
      --verify-rows auto --default-reasoning-effort "$EFFORT" --sampling-default temperature=1.0 --sampling-default top_p=1.0
      --sampling-default top_k=0 --sampling-default min_p=0.005 --served-model-name "$MODEL")
    STATUS=(--status-path /status) ;;
  omlx)
    export VERSION=0.8.9 DRAFT="" DRAFT_REVISION=""  # the MTP head is in the pack
    PLAN="$(NEMOCHONK_BIN="$ENGINES/omlx-v$VERSION/bin/omlx" NEMOCHONK_VERSION=$VERSION NEMOCHONK_PORT=$PORT \
      bash "$REPO/tools/scripts/rig-drivers/serve-nemochonk.sh" original --context 256k --print)"
    eval "SERVER=($(sed -n 3p <<<"$PLAN"))"  # the launcher quotes each word with printf %q
    # A new state folder for each start: oMLX keeps its prompt cache on disk, and an old one makes the cold request warm.
    STATE="$CAMPAIGN/logs/omlx-state/$RUN_NAME-$(date +%s)"
    SLOT_STATE="$HOME/.cache/local-llms/nemochonk-omlx"
    for ((i = 0; i < ${#SERVER[@]}; i++)); do
      case "${SERVER[$i]}" in "$SLOT_STATE") SERVER[$i]="$STATE" ;; "OMLX_BASE_PATH=$SLOT_STATE") SERVER[$i]="OMLX_BASE_PATH=$STATE" ;; esac
    done
    [[ " ${SERVER[*]} " == *" --base-path $STATE "* && " ${SERVER[*]} " != *"$SLOT_STATE"* ]] || { echo "run-arm: the launcher has another state folder" >&2; exit 65; }
    # with_server.py asks the first word for its version, so the variables go to the environment.
    [[ "${SERVER[0]}" == env ]] && SERVER=("${SERVER[@]:1}")
    while [[ "${SERVER[0]}" == OMLX_*=* ]]; do export "${SERVER[0]}"; SERVER=("${SERVER[@]:1}"); done
    if [[ -z "$PRINT" ]]; then
      mkdir -p "$STATE"
      sed -n 1p <<<"$PLAN" > "$STATE/settings.json"
      sed -n 2p <<<"$PLAN" > "$STATE/model_settings.json"
    fi
    STATUS=() ;;
  *) usage ;;
esac

# In single quotes: with_server.py sets BASE_URL, MODEL_ID, NAME and OUT when the server is ready.
SAMPLING='--temperature 1.0 --top-p 1.0 --top-k 0 --min-p 0.005 --reasoning-effort "$EFFORT"'
case "$PROBE" in
  speed)
    RUN='python3 "$TOOLS/probe/cache_probe.py" --base-url "$BASE_URL" --model "$MODEL_ID" --arm "$ARM" --context "$CTX" --output "$OUT"'
    RUN+=' --session-id "$NAME" --repeat 1 --runtime "$ARM" --runtime-revision "$VERSION" --model-revision "$REVISION" --cache-enabled --mtp-enabled'
    RUN+=' ${DRAFT:+--drafter-id "$DRAFT" --drafter-revision "$DRAFT_REVISION"} --scenarios cold,identical,append,tool_turn '"$SAMPLING" ;;
  decode)
    RUN='python3 "$TOOLS/probe/decode_probe.py" --base-url "$BASE_URL" --model "$MODEL_ID" --arm "$ARM" --output "$OUT"'
    RUN+=' --contexts "32768,$CTX" '"$SAMPLING" ;;
esac
exec python3 "$TOOLS/with_server.py" --campaign "$CAMPAIGN" --name "$RUN_NAME" --port "$PORT" --model-id "$MODEL" \
  --expect-version "$VERSION" ${STATUS[@]+"${STATUS[@]}"} --ready-check 'python3 "$SCRIPTS/ready.py" "$ARM" "$BASE_URL" "$MODEL_ID"' \
  --run "$RUN" "$@" -- "${SERVER[@]}"
