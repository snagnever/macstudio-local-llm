#!/usr/bin/env bash
# Start the Flash-Next driver (Swift 1.5, slot 1/c) on Splash 1.9.2, run one suite of the quality battery, and stop it.
# usage: run-arm.sh <humaneval|gpqa|livecodebench> [options of with_server.py, for example --print]
#   The questions, the sampling, the effort and the token limit are those of the recorded battery of the driver on Splash
#   1.8.2: bench/flashnext-ngram-q8-2026-12/results/battery/t1/t8k. Splash 1.8.2 does not run again.
# The server command is the one of the official launcher in this repository, with --text-only. The
# port is 8591 on 127.0.0.1: the router of the rig sends the requests of the apps to 8585.
set -euo pipefail
usage() { sed -n '3,5p' "$0" >&2; exit 64; }
[[ $# -ge 1 ]] || usage
CAMPAIGN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$CAMPAIGN/../.." && pwd)"
VERSION=1.9.2 PART="$1"; shift
PORT=8591
case "$PART" in
  humaneval) SUITE="humaneval --examples 164" ;;
  gpqa|livecodebench) SUITE="$PART --examples 50" ;;
  *) usage ;;
esac

# A variable of the shell must not change an arm.
unset FLASHNEXT_CONTEXT FLASHNEXT_SPLASH_MODEL FLASHNEXT_SPLASH_BIN FLASHNEXT_SPLASH_HOST FLASHNEXT_SPLASH_PORT
export FLASHNEXT_BIN="${ENGINE_ROOT:-$HOME/.local/opt/qwen38}/splash-v$VERSION/bin/splash" FLASHNEXT_HOST=127.0.0.1 FLASHNEXT_PORT=$PORT
LINE="$(bash "$REPO/tools/scripts/rig-drivers/serve-flashnext.sh" concise --text-only --print)"
eval "SERVER=($LINE)"  # the launcher quotes each word with printf %q

export RUNNER="$REPO/tools/local-llm-bench-m4-32gb/scripts/bench2.py" SUITE
# The Python environment of the runner is in the main checkout of the rig.
export BENCH_PYTHON="${BENCH_PYTHON:-$HOME/LocalProjects/local-llms/tools/local-llm-bench-m4-32gb/.venv/bin/python}"
# An answer of 131072 tokens takes about 20 minutes. Offline: the datasets are on the disk, and a run must not change them.
export BENCH_TIMEOUT=3600 HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1
# In single quotes: with_server.py sets BASE_URL, MODEL_ID, NAME, OUT and LOGS when the server is ready. bench2.py chooses the
# name of its file, so it writes to a folder of its own, and the answers go to OUT also when it stops before the end. The folder
# has a fixed name: with --resume, an interrupted suite asks only the questions that have no answer there. Delete it to repeat a suite.
RUN='D="$LOGS/$NAME-answers"; mkdir -p "$D"; rc=0; LMSTUDIO_URL="$BASE_URL" "$BENCH_PYTHON" "$RUNNER" $SUITE --model "$MODEL_ID"'
RUN+=' --out-dir "$D" --resume --max-tokens 131072 --reasoning-effort xhigh --temperature 1.0 --top-p 0.95 --top-k 20 --min-p 0'
RUN+=' --presence-penalty 0 --repetition-penalty 1.0 || rc=$?; cat "$D"/*.jsonl > "$OUT" || rc=1; exit $rc'
exec python3 "$REPO/tools/bench/with_server.py" --campaign "$CAMPAIGN" --name "s${VERSION//./}-$PART" --port "$PORT" \
  --model-id flashnext-concise --expect-version "$VERSION" --status-path /status --run "$RUN" "$@" -- "${SERVER[@]}"
