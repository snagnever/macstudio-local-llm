#!/usr/bin/env bash
# Start one arm of splash192-quick-2026-12 on the rig, run one probe against it, and stop it.
# usage: run-arm.sh <arm> <version> <probe> <context> <boot> [options of with_server.py, for example --print]
#   arm      fn1c   Flash-Next Swift 1.5, slot 1/c (the driver), effort xhigh
#            fn3uc  Flash-Next Swift 1.5 with the Heretic v2 LoRA, slot 3/uc, effort xhigh
#            qw0o   Qwen4 base, slot 0/o, effort high (stage 9 only)
#            qw1c   Qwen4 Kvark Sparkle 2.1, slot 1/c, effort high
#            qw3uc  Qwen4 Heretic v3 with the Kvark LoRA, slot 3/uc, effort high
#   version  1.8.2, 1.9.2, or "chosen": the version that decide.py part-a wrote for the Flash-Next slots of part C
#   probe    speed     cold, identical, append and tool_turn
#            speedall  the same and middle_mutation, a second full prefill: the first start of an arm
#            sessions  two sessions at the same time (two_sessions.py). DECODE_GAP=<ms> sets --decode-gap (1.9 only)
#            tools     20 sessions of 4 tool turns
#            vision    10 requests with an image. The only probe that loads the vision projector, as the slots do
#   boot     the number of the start; 0 is the smoke, which part C does not read
#   context  tokens that the probe fills. The server always has the context of the slot, 262144
# The server command is the one of the official launcher in this repository, with --text-only (the probe "vision" is without
# it). Only the binary, the address and --decode-gap change. The port is 8591, on 127.0.0.1: the router of the rig sends the
# requests of the apps to 8585.
set -euo pipefail
usage() { sed -n '3,16p' "$0" >&2; exit 64; }
[[ $# -ge 5 ]] || usage
CAMPAIGN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$CAMPAIGN/../.." && pwd)"
export TOOLS="$REPO/tools/bench" SCRIPTS="$CAMPAIGN/scripts" ARM="$1" VERSION="$2" CTX="$4"
PROBE="$3"; BOOT="$5"; shift 5
PORT=8591
[[ "$CTX" =~ ^[1-9][0-9]*$ && "$BOOT" =~ ^[0-9]+$ ]] || usage
if [[ "$VERSION" == chosen ]]; then
  VERSION="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["flashnext_version"])' "$CAMPAIGN/results/part-a.json")"
fi
case "$VERSION" in 1.8.2|1.9.2) ;; *) usage ;; esac
SPLASH="${ENGINE_ROOT:-$HOME/.local/opt/qwen38}/splash-v$VERSION/bin/splash"

# A variable of the shell must not change an arm.
unset FLASHNEXT_CONTEXT FLASHNEXT_SPLASH_MODEL FLASHNEXT_SPLASH_BIN FLASHNEXT_SPLASH_HOST FLASHNEXT_SPLASH_PORT \
  FLASHNEXT_HERETIC_HOST FLASHNEXT_HERETIC_PORT QWEN4_CONTEXT QWEN4_SPLASH_BIN QWEN4_SPLASH_HOST QWEN4_SPLASH_PORT QWEN4_SPLASH_CTX
export FLASHNEXT_BIN="$SPLASH" FLASHNEXT_HOST=127.0.0.1 FLASHNEXT_PORT=$PORT
export QWEN4_BIN="$SPLASH" QWEN4_HOST=127.0.0.1 QWEN4_PORT=$PORT
case "$ARM" in
  fn1c)  LAUNCHER=serve-flashnext.sh SLOT=concise MODEL=flashnext-concise EFFORT=xhigh ;;
  fn3uc) LAUNCHER=serve-flashnext.sh SLOT=uncensored-concise MODEL=flashnext-uncensored-concise EFFORT=xhigh ;;
  qw0o)  LAUNCHER=serve-qwen4-35b.sh SLOT=original MODEL=qwen4-original EFFORT=high ;;
  qw1c)  LAUNCHER=serve-qwen4-35b.sh SLOT=concise MODEL=qwen4-concise EFFORT=high ;;
  qw3uc) LAUNCHER=serve-qwen4-35b.sh SLOT=uncensored-concise MODEL=qwen4-uncensored-concise EFFORT=high ;;
  *) usage ;;
esac
LINE="$(bash "$REPO/tools/scripts/rig-drivers/$LAUNCHER" "$SLOT" --text-only --print)"
eval "SERVER=($LINE)"  # the launcher quotes each word with printf %q
REVISION=""
for ((i = 0; i < ${#SERVER[@]}; i++)); do [[ "${SERVER[$i]}" != --revision ]] || REVISION="${SERVER[$((i + 1))]}"; done
[[ -n "$REVISION" ]] || { echo "run-arm: no --revision in the command of $LAUNCHER" >&2; exit 65; }
if [[ "$PROBE" == vision ]]; then  # a server with a projector takes no --revision: the pack is the same
  LINE="$(bash "$REPO/tools/scripts/rig-drivers/$LAUNCHER" "$SLOT" --print)"
  eval "SERVER=($LINE)"
fi
export REVISION EFFORT GAP="${DECODE_GAP:-}" FIXTURES="$REPO/bench/qwen4-vs-flashnext-2026-12/results/vision-fixtures"
NAME="$ARM-s${VERSION//./}-$PROBE-$CTX"
if [[ -n "$GAP" ]]; then
  [[ "$PROBE" == sessions && "$VERSION" == 1.9.2 && "$GAP" =~ ^[1-9][0-9]*$ ]] || usage
  SERVER+=(--decode-gap "$GAP"); NAME+="-gap$GAP"
fi
NAME+="-b$BOOT"

# In single quotes: with_server.py sets BASE_URL, MODEL_ID, NAME and OUT when the server is ready.
COMMON='--base-url "$BASE_URL" --model "$MODEL_ID" --arm "$ARM" --context "$CTX" --runtime splash --runtime-revision "$VERSION"'
COMMON+=' --model-revision "$REVISION" --temperature 1.0 --reasoning-effort "$EFFORT" --output "$OUT"'
case "$PROBE" in
  speed|speedall)
    SCENARIOS=cold,identical,append,tool_turn; [[ "$PROBE" == speed ]] || SCENARIOS=cold,identical,append,middle_mutation,tool_turn
    RUN='python3 "$TOOLS/probe/cache_probe.py" '"$COMMON"' --session-id "$NAME" --repeat 1 --cache-enabled --mtp-enabled'
    RUN+=" --scenarios $SCENARIOS" ;;
  sessions) RUN='python3 "$SCRIPTS/two_sessions.py" '"$COMMON"' --decode-gap "$GAP"' ;;
  vision) RUN='python3 "$TOOLS/probe/vision_probe.py" --base-url "$BASE_URL" --model "$MODEL_ID" --arm "$ARM"'
    RUN+=' --runtime-revision "$VERSION" --fixtures "$FIXTURES" --output "$OUT"' ;;
  tools)  # exit 2 is a wrong session, which decide.py counts. Any other error fails the line.
    RUN='rc=0; for s in $(seq 20); do python3 "$TOOLS/probe/tool_loop.py" '"$COMMON"' --session-id "$NAME-s$s" --turns 4'
    RUN+=' --max-tokens 131072 --cache-enabled --mtp-enabled || { e=$?; [ $e = 2 ] || rc=$e; }; done; exit $rc' ;;
  *) usage ;;
esac
exec python3 "$TOOLS/with_server.py" --campaign "$CAMPAIGN" --name "$NAME" --port "$PORT" --model-id "$MODEL" \
  --expect-version "$VERSION" --status-path /status --run "$RUN" "$@" -- "${SERVER[@]}"
