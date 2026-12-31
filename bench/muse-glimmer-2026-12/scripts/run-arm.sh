#!/usr/bin/env bash
# Start one arm of the screening on Splash 1.9.2, run one probe against it, and stop it.
# usage: run-arm.sh <glimmer|flashnext> <speed|tool-eval> <context> <boot> [options of with_server.py, for example --print]
#   glimmer    Muse Glimmer 1.5 30B base, INT4-Q4_K of the maker, BF16 DFlash2 draft, effort xhigh
#   flashnext  Flash-Next Swift 1.5, slot 1/c (the driver), effort xhigh
#   speed      cold, identical, append and tool_turn
#   tool-eval  112 scenarios of tool-eval-bench. The seed is 41 + boot, so start 1 has the seed 42
#   context    tokens that the probe fills. The server always has 262144
#   boot       the number of the start, or the round of tool-eval; 0 is the smoke, which the rules do not read
# Text only. The port is 8591 on 127.0.0.1: the router of the rig sends the requests of the apps to 8585.
set -euo pipefail
usage() { sed -n '3,9p' "$0" >&2; exit 64; }
[[ $# -ge 4 && "$3" =~ ^[1-9][0-9]*$ && "$4" =~ ^[0-9]+$ ]] || usage
CAMPAIGN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$CAMPAIGN/../.." && pwd)"
export TOOLS="$REPO/tools/bench" ARM="$1" CTX="$3" VERSION=1.9.2 EFFORT=xhigh
PROBE="$2"; BOOT="$4"; shift 4
PORT=8591
SPLASH="${ENGINE_ROOT:-$HOME/.local/opt/qwen38}/splash-v$VERSION/bin/splash"

# A variable of the shell must not change an arm.
for name in $(compgen -e); do case "$name" in FLASHNEXT_*|SPLASH_*) unset "$name" ;; esac; done
case "$ARM" in
  glimmer)
    MODEL=muse-glimmer REVISION=916bf4e6737f6e99751310a7d4c569f21da516aa TOP_K=64
    SERVER=("$SPLASH" serve --model meta-models/Muse-Glimmer-1.5-30B-GGUF:INT4-Q4_K --revision "$REVISION"
      --draft-model meta-models/Muse-Glimmer-1.5-30B-assistant --draft-revision f8417c127ef82fd30337acd210ea2a89c9f9f65c
      --host 127.0.0.1 --port "$PORT" --max-context 262144 --idle-release off --language-only --no-webui --offline
      --verify-rows auto --default-reasoning-effort "$EFFORT" --sampling-default temperature=1.0 --sampling-default top_p=0.95
      --sampling-default "top_k=$TOP_K" --served-model-name "$MODEL") ;;
  flashnext)
    MODEL=flashnext-concise TOP_K=20
    export FLASHNEXT_BIN="$SPLASH" FLASHNEXT_HOST=127.0.0.1 FLASHNEXT_PORT=$PORT
    LINE="$(bash "$REPO/tools/scripts/rig-drivers/serve-flashnext.sh" concise --text-only --print)"
    eval "SERVER=($LINE)"  # the launcher quotes each word with printf %q
    REVISION=""
    for ((i = 0; i < ${#SERVER[@]}; i++)); do [[ "${SERVER[$i]}" != --revision ]] || REVISION="${SERVER[$((i + 1))]}"; done
    [[ -n "$REVISION" ]] || { echo "run-arm: no --revision in the command of the launcher" >&2; exit 65; } ;;
  *) usage ;;
esac
export REVISION TOP_K

# In single quotes: with_server.py sets BASE_URL, MODEL_ID, NAME and OUT when the server is ready.
COMMON='--base-url "$BASE_URL" --model "$MODEL_ID" --arm "$ARM" --context "$CTX" --runtime splash --runtime-revision "$VERSION"'
COMMON+=' --model-revision "$REVISION" --temperature 1.0 --top-p 0.95 --top-k "$TOP_K" --reasoning-effort "$EFFORT" --output "$OUT"'
COMMON+=' --cache-enabled --mtp-enabled'
case "$PROBE" in
  speed) RUN='python3 "$TOOLS/probe/cache_probe.py" '"$COMMON"' --session-id "$NAME" --scenarios cold,identical,append,tool_turn' ;;
  tool-eval)
    [[ "$BOOT" != 0 ]] || usage
    export SEED=$((41 + BOOT))
    RUN='python3 "$TOOLS/tool_eval.py" --base-url "$BASE_URL" --model "$MODEL_ID" --effort "$EFFORT" --seed "$SEED" --top-p 0.95 --top-k "$TOP_K"'
    RUN+=' --dir "$LOGS/$NAME" --out "$OUT" -- --hardmode' ;;
  *) usage ;;
esac
exec python3 "$TOOLS/with_server.py" --campaign "$CAMPAIGN" --name "$ARM-$PROBE-$CTX-b$BOOT" --port "$PORT" --model-id "$MODEL" \
  --expect-version "$VERSION" --status-path /status --run "$RUN" "$@" -- "${SERVER[@]}"
