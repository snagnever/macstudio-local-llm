#!/usr/bin/env bash
# Start DeepSeek-V4.1-Flash-1214 (STQ 1.75bpw, cache bias 0.35) on Sushi, run one test against it, and stop it.
# usage: run-arm.sh <arm> <smoke|write|turn|read|beside> <start> [options of with_server.py, for example --print]
#   base    the release 2.0.0, budget of 96 GiB      mem100  the same with 100 GiB
#   index   SUSHI_DSV41_INDEX_SMAT=1                 rows    the two SMAT_MIN_ROWS variables at 2 (the default is 9)
#   cp16    a restore point each 16384 tokens        cp8     each 8192 tokens (the default is 32768)
#   built   our build of 2.0.0, both patches off     ahead   the build, with the read-ahead of experts
#   block   the build, with block verification       draft8  the build, with the 8-token DSpark draft of the 2.7bpw pack
#   ahead16, ahead8  the build, with the read-ahead and the points of cp16 or cp8 together
#   plain   the build with its symbols, both patches off       prof  the same, with the GPU time of each kernel in the log of the server
#   double  the same, and the GPU does the work of one kernel two times: DOUBLE_KERNEL has a piece of its name
#   ane-off  the build with the Neural Engine code, all off      ane-shared  the same, and the Neural Engine calculates the shared expert.
#           Its budget is 93 GiB, because Sushi does not count the weights of the Neural Engine
#   smoke   cold and append at 32K     write  8 types of text over 32K     turn  cold, identical, append and tool_turn at 128K     read  cold at 32K
#   beside  the same as read, and the Neural Engine works all the time beside it (ane.sh)
# The settings and the source of each one are in plan.md. Text only, one request at a time, port 8591 on 127.0.0.1.
# bash 3.2 (the rig's).
set -euo pipefail
usage() { sed -n '3,16p' "$0" >&2; exit 64; }
[[ $# -ge 3 && "$3" =~ ^[1-9]$ ]] || usage
CAMPAIGN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export SCRIPTS="$CAMPAIGN/scripts" TOOLS="$CAMPAIGN/../../tools/bench" ARM="$1" TEST="$2"; START="$3"; shift 3
PRINT=""; for word in "$@"; do [[ "$word" != --print ]] || PRINT=1; done

# A variable of the shell must not change an arm.
for name in $(compgen -e); do case "$name" in SUSHI_*|HF_HUB_*) unset "$name" ;; esac; done
export VERSION=2.0.0 EFFORT=high CONTEXT=262144 BUDGET=96 REVISION=46af6eb13ef4033b1b698fcd4b743772dbb64562
CACHE="$HOME/.cache/local-llms" ENGINE=sushi-v2.0.0 VARS=() FLAGS=()
PACK="$CACHE/deepseek-1214-sushi-2026-12/stq-1.75bpw"
case "$ARM" in
  base)   ;;
  mem100) BUDGET=100 ;;
  index)  VARS=(SUSHI_DSV41_INDEX_SMAT=1) ;;
  rows)   VARS=(SUSHI_TRELLIS_SMAT_MIN_ROWS=2 SUSHI_TRELLIS_SHARED_SMAT_MIN_ROWS=2) ;;
  cp16)   VARS=(SUSHI_DSV41_CED_CP_STRIDE=16384) ;;
  cp8)    VARS=(SUSHI_DSV41_CED_CP_STRIDE=8192) ;;
  built)  ENGINE=sushi-v2.0.0-speed ;;
  ahead)  ENGINE=sushi-v2.0.0-speed VARS=(SUSHI_DSV41_WIDE_PREFETCH=1) ;;
  block)  ENGINE=sushi-v2.0.0-speed VARS=(SUSHI_DSV41_BLOCK_VERIFY=1) ;;
  draft8) ENGINE=sushi-v2.0.0-speed PACK="$CACHE/deepseek-1214-sushi-speed-2027-01/stq-1.75bpw-draft8" ;;
  ahead16) ENGINE=sushi-v2.0.0-speed VARS=(SUSHI_DSV41_WIDE_PREFETCH=1 SUSHI_DSV41_CED_CP_STRIDE=16384) ;;
  ahead8) ENGINE=sushi-v2.0.0-speed VARS=(SUSHI_DSV41_WIDE_PREFETCH=1 SUSHI_DSV41_CED_CP_STRIDE=8192) ;;
  plain)  ENGINE=sushi-v2.0.0-speed-symbols ;;
  prof)   ENGINE=sushi-v2.0.0-speed-symbols VARS=(SUSHI_ENGINE_KERNEL_PROF=all) FLAGS=(--log-level debug) ;;
  double) ENGINE=sushi-v2.0.0-speed-symbols VARS=("SUSHI_ENGINE_KERNEL_DOUBLE=${DOUBLE_KERNEL:?a piece of the name of a kernel}") ;;
  ane-off) ENGINE=sushi-v2.0.0-ane ;;
  ane-shared) ENGINE=sushi-v2.0.0-ane BUDGET=93 VARS=(SUSHI_DSV41_ANE=shared) ;;
  *) usage ;;
esac
# The replies of decode_probe.py share a prompt of about 30K tokens and differ at its end. With the default distance Sushi reads the
# whole prompt again for each one (41 s). So every arm of this test has the near points, and the arms still differ in one thing.
[[ "$TEST" != write ]] || VARS+=(SUSHI_DSV41_CED_CP_STRIDE=8192)
for pair in ${VARS[@]+"${VARS[@]}"}; do export "${pair?}"; done

PORT=8591 MODEL=deepseek-1214
SERVER=("${ENGINE_ROOT:-$HOME/.local/opt/qwen38}/$ENGINE/sushi" serve --model "$PACK" --alias "$MODEL"
  --host 127.0.0.1 --port "$PORT" --ctx-size "$CONTEXT" --memory-budget-gb "$BUDGET" --max-concurrent 1 --no-vision --no-update-check
  --expert-cache-bias 0.35 ${FLAGS[@]+"${FLAGS[@]}"})

# In single quotes: with_server.py sets BASE_URL, MODEL_ID, NAME and OUT when the server is ready.
COMMON='--base-url "$BASE_URL" --model "$MODEL_ID" --arm "$ARM" --output "$OUT" --reasoning-effort "$EFFORT"'
COMMON+=' --temperature 1.0 --top-p 1.0 --top-k 0 --min-p 0'
cache() { printf '%s' 'python3 "$TOOLS/probe/cache_probe.py" '"$COMMON"' --runtime sushi --runtime-revision "$VERSION"' \
  ' --model-revision "$REVISION" --session-id "$NAME" --repeat 1 --cache-enabled --mtp-enabled --context '"$1"' --scenarios '"$2"; }
case "$TEST" in
  smoke) RUN="$(cache 32768 cold,append)" ;;
  read)  RUN="$(cache 32768 cold)" ;;
  beside) RUN='bash "$SCRIPTS/ane.sh" beside '"$(cache 32768 cold)" ;;
  turn)  RUN="$(cache 131072 cold,identical,append,tool_turn)" ;;
  write) RUN='python3 "$TOOLS/probe/decode_probe.py" '"$COMMON"' --contexts 32768 --no-seed' ;;
  *) usage ;;
esac
# runs.jsonl keeps the command of the server and not its variables, so the command of the test says them.
RUN=": ${VARS[*]-}; $RUN"
export PROBE_TIMEOUT_S=1800 HF_HUB_OFFLINE=1

# Sushi keeps its prompt cache on the SSD, also after it stops, and an old one makes the cold request warm. So each start gets a new one.
KV="$CACHE/deepseek-1214-sushi-speed-2027-01/kv-cache"
export SUSHI_PREFIX_CACHE_DIR="$KV/$ARM-$TEST-$START"
if [[ -z "$PRINT" ]]; then rm -rf "${KV:?}"; mkdir -p "$SUSHI_PREFIX_CACHE_DIR"; fi
exec python3 "$TOOLS/with_server.py" --campaign "$CAMPAIGN" --name "$ARM-$TEST-$START" --port "$PORT" --model-id "$MODEL" \
  --expect-version "$VERSION" --status-path /metrics.json --ready-check 'python3 "$TOOLS/sushi_ready.py" "$SERVER_URL" "$MODEL_ID"' \
  --run "$RUN" "$@" -- "${SERVER[@]}"
