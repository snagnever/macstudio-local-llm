#!/usr/bin/env bash
# Start one model on Splash 1.9.2, run one benchmark against it, and stop it.
# usage: run-arm.sh <flashnext|qwen4> <tool-eval-short|tool-eval|lcb|lcb-3531> <round> [options of with_server.py, for example --print]
#   flashnext  Flash-Next Swift 1.5 (slot 1/c, the driver), effort xhigh
#   qwen4      Qwen4-35B-A3B base UD-Q8_K_XL (slot 0/o), effort high
#   tool-eval-short  15 scenarios of tool-eval-bench, to measure the time
#   tool-eval        its 112 scenarios, Hard Mode included. The seed of the server is 41 + round, so the rounds are not copies
#   lcb              the 100 hard problems of LiveCodeBench v6 of the first draw, with abc355_e
#   lcb-3531         the problem that replaces abc355_e in the list lcb-hard-100, alone
# The server commands are those of the official launchers, with --text-only. The port is 8591 on 127.0.0.1: the router of the rig
# sends the requests of the apps to 8585. An interrupted run goes on in its folder of logs/. Delete the folder to repeat the run.
set -euo pipefail
usage() { sed -n '3,9p' "$0" >&2; exit 64; }
[[ $# -ge 3 && "$3" =~ ^[1-9]$ ]] || usage
CAMPAIGN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$CAMPAIGN/../.." && pwd)"
VERSION=1.9.2 PORT=8591 ARM="$1" PART="$2" ROUND="$3"; shift 3
SPLASH="${ENGINE_ROOT:-$HOME/.local/opt/qwen38}/splash-v$VERSION/bin/splash"

# A variable of the shell must not change an arm.
for name in $(compgen -e); do case "$name" in FLASHNEXT_*|QWEN4_*) unset "$name" ;; esac; done
case "$ARM" in
  flashnext) export EFFORT=xhigh FLASHNEXT_BIN="$SPLASH" FLASHNEXT_HOST=127.0.0.1 FLASHNEXT_PORT=$PORT
             LAUNCHER=(serve-flashnext.sh concise); ID=flashnext-concise ;;
  qwen4)     export EFFORT=high QWEN4_BIN="$SPLASH" QWEN4_HOST=127.0.0.1 QWEN4_PORT=$PORT
             LAUNCHER=(serve-qwen4-35b.sh original); ID=qwen4-original ;;
  *) usage ;;
esac
LINE="$(bash "$REPO/tools/scripts/rig-drivers/${LAUNCHER[0]}" "${LAUNCHER[1]}" --text-only --print)"
eval "SERVER=($LINE)"  # the launcher quotes each word with printf %q

export TOOLS="$REPO/tools/bench" SEED=$((41 + ROUND)) SCENARIOS=""
LIVE=()  # tool-eval-bench sends its own requests, so it cannot write the live text
# In single quotes: with_server.py sets BASE_URL, MODEL_ID, NAME, OUT and LOGS when the server is ready.
TOOL_EVAL='python3 "$TOOLS/tool_eval.py" --base-url "$BASE_URL" --model "$MODEL_ID" --effort "$EFFORT" --seed "$SEED"'
TOOL_EVAL+=' --dir "$LOGS/$NAME-tool-eval" --out "$OUT" -- $SCENARIOS'
# bench2.py chooses the name of its file, so it writes to a folder, and the answers go to OUT also when it stops before the end.
LCB='D="$LOGS/$NAME-answers"; mkdir -p "$D"; rc=0; LMSTUDIO_URL="$BASE_URL" "$BENCH_PYTHON" "$RUNNER" livecodebench --lcb-difficulty hard'
LCB+=' --examples 100 --model "$MODEL_ID" --out-dir "$D" --resume --max-tokens 131072 --reasoning-effort "$EFFORT" --temperature 1.0'
LCB+=' --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0 --repetition-penalty 1.0 || rc=$?; cat "$D"/*.jsonl > "$OUT" || rc=1; exit $rc'
ONE="${LCB/--lcb-difficulty hard --examples 100/--lcb-list lcb-hard-100 --only 88}"  # 88 is the place of 3531 in the list
case "$PART" in
  tool-eval-short) SUITE=tool-eval-short RUN="$TOOL_EVAL"; SCENARIOS=--short ;;
  tool-eval)       SUITE=tool-eval RUN="$TOOL_EVAL"; SCENARIOS=--hardmode ;;
  lcb)             SUITE=lcb-hard RUN="$LCB"; LIVE=(--live-text) ;;
  lcb-3531)        SUITE=lcb-3531 RUN="$ONE"; LIVE=(--live-text) ;;
  *) usage ;;
esac
export RUNNER="$REPO/tools/local-llm-bench-m4-32gb/scripts/bench2.py"
# The Python environment of the runner is in the main checkout of the rig.
export BENCH_PYTHON="${BENCH_PYTHON:-$HOME/LocalProjects/local-llms/tools/local-llm-bench-m4-32gb/.venv/bin/python}"
# An answer of 131072 tokens takes about 25 minutes. Offline: the dataset is on the disk, and a run must not change it.
export BENCH_TIMEOUT=3600 HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1
exec python3 "$TOOLS/with_server.py" --campaign "$CAMPAIGN" --name "$ARM-$SUITE-r$ROUND" --port "$PORT" --model-id "$ID" \
  --expect-version "$VERSION" --status-path /status ${LIVE[@]+"${LIVE[@]}"} --run "$RUN" "$@" -- "${SERVER[@]}"
