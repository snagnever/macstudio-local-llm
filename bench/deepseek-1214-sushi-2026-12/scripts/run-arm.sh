#!/usr/bin/env bash
# Start DeepSeek-V4.1-Flash-1214 (STQ 1.75bpw) on Sushi 2.0.0, run one test against it, and stop it.
# usage: run-arm.sh <exact|bias> <test> [options of with_server.py, for example --print]
#   exact   memory budget of 96 GiB, and each expert is the one that the model chose
#   bias    the same, with --expert-cache-bias 0.35: an expert in memory can replace a rare one on the SSD, so the answers change
#   smoke              a prompt of about 4K tokens and one session of 4 tool calls
#   speed-<ctx>-<n>    cold, identical, append and tool_turn at <ctx> tokens, start number <n>
#   tool-eval-<n>      112 scenarios of tool-eval-bench, round <n>. The seed is 41 + n
#   tool-loop          20 sessions of 4 tool calls
#   lcb-first5         the first block of lcb-hard-extra-25
#   lcb-last20         the other 20 problems of that list, in a folder of their own: bench2.py --resume refuses another set of questions
#   lcb-100            the standard list lcb-hard-100, in a folder of its own
#   tbench-5           keep the server for 5 tasks of Terminal-Bench 2.1, until tbench-client.sh on the MacBook sends the records
# The settings and the source of each one are in plan.md. Text only, one request at a time, port 8591 on 127.0.0.1.
# bash 3.2 (the rig's).
set -euo pipefail
usage() { sed -n '3,13p' "$0" >&2; exit 64; }
[[ $# -ge 2 ]] || usage
CAMPAIGN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$CAMPAIGN/../.." && pwd)"
export ARM="$1" TEST="$2"; shift 2
PRINT=""; for word in "$@"; do [[ "$word" != --print ]] || PRINT=1; done

# A variable of the shell must not change an arm.
for name in $(compgen -e); do case "$name" in SUSHI_*|HF_HUB_*) unset "$name" ;; esac; done
export TOOLS="$REPO/tools/bench" SCRIPTS="$CAMPAIGN/scripts" VERSION=2.0.0 EFFORT=high CONTEXT=262144 BUDGET=96
export REVISION=46af6eb13ef4033b1b698fcd4b743772dbb64562
PORT=8591 MODEL=deepseek-1214
HOME_DATA="$HOME/.cache/local-llms/deepseek-1214-sushi-2026-12"
SERVER=("${ENGINE_ROOT:-$HOME/.local/opt/qwen38}/sushi-v$VERSION/sushi" serve --model "$HOME_DATA/stq-1.75bpw" --alias "$MODEL"
  --host 127.0.0.1 --port "$PORT" --ctx-size "$CONTEXT" --memory-budget-gb "$BUDGET" --max-concurrent 1 --no-vision --no-update-check)
case "$ARM" in
  exact) SERVER+=(--expert-cache-bias off) ;;
  bias)  SERVER+=(--expert-cache-bias 0.35) ;;
  *) usage ;;
esac

# In single quotes: with_server.py sets BASE_URL, MODEL_ID, NAME, OUT and LOGS when the server is ready.
SAMPLING='--top-p 1.0 --top-k 0 --min-p 0'
PROBE='--base-url "$BASE_URL" --model "$MODEL_ID" --arm "$ARM" --runtime sushi --runtime-revision "$VERSION" --model-revision "$REVISION"'
PROBE+=' --output "$OUT" --temperature 1.0 --reasoning-effort "$EFFORT" --cache-enabled --mtp-enabled '"$SAMPLING"
speed() { printf '%s' 'python3 "$TOOLS/probe/cache_probe.py" '"$PROBE"' --session-id "$NAME" --repeat 1 --context '"$1"' --scenarios '"$2"; }
# Exit 2 is a wrong session, which decide.py counts. Any other error fails the line.
sessions() {
  printf '%s' 'for s in $(seq '"$1"'); do python3 "$TOOLS/probe/tool_loop.py" '"$PROBE"' --session-id "$NAME-s$s" --turns 4' \
    ' --max-tokens 131072 || { e=$?; [ $e = 2 ] || rc=$e; }; done; '
}
# bench2.py chooses the name of its file, so it writes to a folder, and the answers go to OUT also when it stops before the end.
lcb() {  # lcb <list> <folder of the answers> [options]
  printf '%s' 'D="$LOGS/$ARM-'"$2"'"; mkdir -p "$D"; rc=0; LMSTUDIO_URL="$BASE_URL" "$BENCH_PYTHON" "$RUNNER" livecodebench' \
    ' --lcb-list '"$1 ${3:-}"' --model "$MODEL_ID" --out-dir "$D" --resume --max-tokens 131072 --reasoning-effort "$EFFORT"' \
    ' --temperature 1.0 '"$SAMPLING"' --presence-penalty 0 --repetition-penalty 1.0 || rc=$?; cat "$D"/*.jsonl > "$OUT" || rc=1; exit $rc'
}
MORE=()
case "$TEST" in
  smoke) RUN="$(speed 8192 cold,tool_turn)"' || exit $?; rc=0; '"$(sessions 1)"'exit $rc' ;;
  speed-32768-[1-9]|speed-131072-[1-9])
    CTX="${TEST#speed-}"; RUN="$(speed "${CTX%-*}" cold,identical,append,tool_turn)" ;;
  tool-eval-[1-9])
    export SEED=$((41 + ${TEST##*-}))
    RUN='python3 "$TOOLS/tool_eval.py" --base-url "$BASE_URL" --model "$MODEL_ID" --effort "$EFFORT" --seed "$SEED" '"$SAMPLING"
    RUN+=' --timeout 7200 --dir "$LOGS/$NAME" --out "$OUT" -- --hardmode' ;;
  tool-loop) MORE=(--parts 20); RUN='rc=0; '"$(sessions 20)"'exit $rc' ;;
  lcb-first5) MORE=(--live-text); RUN="$(lcb lcb-hard-extra-25 lcb-answers '--only 1,2,3,4,5')" ;;
  lcb-last20) MORE=(--live-text); RUN="$(lcb lcb-hard-extra-25 lcb-last20-answers "--only $(seq -s, 6 25 | sed 's/,$//')")" ;;
  lcb-100)    MORE=(--live-text); RUN="$(lcb lcb-hard-100 lcb100-answers)" ;;
  tbench-5) RUN='F="$LOGS/$NAME-client.jsonl"; rm -f "$F"; for i in $(seq 360); do [ -s "$F" ] && exec cp "$F" "$OUT"; sleep 30; done; exit 75' ;;
  *) usage ;;
esac
export RUNNER="$REPO/tools/local-llm-bench-m4-32gb/scripts/bench2.py"
# The Python environment of the runner is in the main checkout of the rig.
export BENCH_PYTHON="${BENCH_PYTHON:-$HOME/LocalProjects/local-llms/tools/local-llm-bench-m4-32gb/.venv/bin/python}"
# 2 hours: an answer of 131072 tokens takes 1.5 h at 25 tok/s. Offline: the datasets are on the disk, and a run must not change them.
export BENCH_TIMEOUT=7200 PROBE_TIMEOUT_S=7200 HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1

# Sushi keeps its prompt cache on the SSD, also after it stops, and an old one makes the cold request warm. So each start gets a new one.
export SUSHI_PREFIX_CACHE_DIR="$HOME_DATA/kv-cache/$ARM-$TEST"
if [[ -z "$PRINT" ]]; then rm -rf "${HOME_DATA:?}/kv-cache"; mkdir -p "$SUSHI_PREFIX_CACHE_DIR"; fi
exec python3 "$TOOLS/with_server.py" --campaign "$CAMPAIGN" --name "$ARM-$TEST" --port "$PORT" --model-id "$MODEL" \
  --expect-version "$VERSION" --status-path /metrics.json --ready-check 'python3 "$SCRIPTS/ready.py" "$SERVER_URL" "$MODEL_ID"' \
  ${MORE[@]+"${MORE[@]}"} --run "$RUN" "$@" -- "${SERVER[@]}"
