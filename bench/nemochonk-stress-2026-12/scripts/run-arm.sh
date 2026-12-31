#!/usr/bin/env bash
# Start one model on Splash, run one test against it, and stop it.
# usage: run-arm.sh <nemochonk|flashnext|qwen4> <test> [round] [options of with_server.py, for example --print]
#   nemochonk  NemoChonk-Nano base oQ4e (slot 0/o), effort high, Splash 1.9.3 with the DFlash2 draft
#   flashnext  Flash-Next Swift 1.5 (slot 1/c, the driver), effort xhigh, Splash 1.9.2
#   qwen4      Qwen4-35B-A3B base UD-Q8_K_XL (slot 0/o), effort high, Splash 1.9.2
#   template     test 0: the prompts of the server, for template_compare.py. Only for nemochonk
#   smoke        one problem of LiveCodeBench and 2 questions of test 2
#   tool-eval    test 1a: 112 scenarios of tool-eval-bench. The seed of the server is 41 + round
#   humaneval    test 1d: 164 questions
#   lcb-100      test 1b: lcb-hard-100
#   lcb-25       test 1c: lcb-hard-extra-25
#   omniscience  test 2: the 600 public questions of AA-Omniscience and the 60 own ones
# The port is 8591 on 127.0.0.1: the router of the rig sends the requests of the apps to 8585. A run that stopped goes on in its
# folder of logs/. Delete the folder to repeat the run. bash 3.2 (the rig's).
set -euo pipefail
usage() { sed -n '3,14p' "$0" >&2; exit 64; }
[[ $# -ge 2 ]] || usage
CAMPAIGN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$CAMPAIGN/../.." && pwd)"
ARM="$1" TEST="$2" ROUND=1 PORT=8591; shift 2
if [[ $# -gt 0 && "$1" =~ ^[1-9]$ ]]; then ROUND="$1"; shift; fi
ENGINES="${ENGINE_ROOT:-$HOME/.local/opt/qwen38}"

# A variable of the shell must not change an arm.
for name in $(compgen -e); do case "$name" in FLASHNEXT_*|QWEN4_*|NEMOCHONK_*|OMLX_*|SPLASH_*|HF_HUB_*) unset "$name" ;; esac; done
export EFFORT TOP_P=0.95 TOP_K=20 MIN_P=0
VERSION=1.9.2 LAUNCHER=()
case "$ARM" in
  nemochonk)
    VERSION=1.9.3 EFFORT=high TOP_P=1.0 TOP_K=0 MIN_P=0.005 ID=nemochonk-original
    PACK="${RIG_DRIVERS_ROOT:-$HOME/rig-drivers}/nemochonk/weights/original/mlx-community-NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp-a4c320e9bbdc8185075ba58cf82cf51c6d71ca73"
    # With --model-dir the draft is a folder too, so its revision is in the path.
    DRAFT="${HF_HOME:-$HOME/.cache/huggingface}/hub/models--tlwu--NemoChonk-Nano-95B-A7B-DFlash2/snapshots/9ab9d4aa5aa89e631f4f2e8b640e96e03943abd6"
    SERVER=("$ENGINES/splash-v$VERSION/bin/splash" serve
      --model mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp --model-dir "$PACK" --draft-model "$DRAFT"
      --host 127.0.0.1 --port "$PORT" --max-context 262144 --idle-release off --language-only --no-webui --offline
      --verify-rows auto --default-reasoning-effort "$EFFORT" --sampling-default temperature=1.0 --sampling-default "top_p=$TOP_P"
      --sampling-default "top_k=$TOP_K" --sampling-default "min_p=$MIN_P" --served-model-name "$ID") ;;
  flashnext) export FLASHNEXT_BIN="$ENGINES/splash-v$VERSION/bin/splash" FLASHNEXT_HOST=127.0.0.1 FLASHNEXT_PORT=$PORT
             EFFORT=xhigh LAUNCHER=(serve-flashnext.sh concise) ID=flashnext-concise ;;
  qwen4)     export QWEN4_BIN="$ENGINES/splash-v$VERSION/bin/splash" QWEN4_HOST=127.0.0.1 QWEN4_PORT=$PORT
             EFFORT=high LAUNCHER=(serve-qwen4-35b.sh original) ID=qwen4-original ;;
  *) usage ;;
esac
if [[ ${#LAUNCHER[@]} -gt 0 ]]; then
  LINE="$(bash "$REPO/tools/scripts/rig-drivers/${LAUNCHER[0]}" "${LAUNCHER[1]}" --text-only --print)"
  eval "SERVER=($LINE)"  # the launcher quotes each word with printf %q
fi

export TOOLS="$REPO/tools/bench" SCRIPTS="$CAMPAIGN/scripts" SEED=$((41 + ROUND))
export RUNNER="$REPO/tools/local-llm-bench-m4-32gb/scripts/bench2.py"
# The Python environment of the runner is in the main checkout of the rig.
export BENCH_PYTHON="${BENCH_PYTHON:-$HOME/LocalProjects/local-llms/tools/local-llm-bench-m4-32gb/.venv/bin/python}"
# An answer of 131072 tokens takes about 25 minutes. Offline: the datasets are on the disk, and a run must not change them.
export BENCH_TIMEOUT=3600 HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1

LIVE=(--live-text)
# In single quotes: with_server.py sets BASE_URL, MODEL_ID, NAME, OUT and LOGS when the server is ready.
SAMPLING='--top-p "$TOP_P" --top-k "$TOP_K" --min-p "$MIN_P"'
# bench2.py chooses the name of its file, so it writes to a folder, and the answers go to OUT also when it stops before the end.
bench2() {
  printf '%s' 'D="$LOGS/$NAME-answers"; mkdir -p "$D"; rc=0; LMSTUDIO_URL="$BASE_URL" "$BENCH_PYTHON" "$RUNNER" '"$1"' --model "$MODEL_ID" --out-dir "$D" --resume' \
    ' --max-tokens 131072 --reasoning-effort "$EFFORT" --temperature 1.0 '"$SAMPLING"' --presence-penalty 0 --repetition-penalty 1.0' \
    ' || rc=$?; cat "$D"/*.jsonl > "$OUT" || rc=1; '
}
OMNISCIENCE='python3 "$SCRIPTS/omniscience.py" --base-url "$BASE_URL" --model "$MODEL_ID" --effort "$EFFORT" --data "$LOGS/omniscience/public.csv"'
OMNISCIENCE+=" --dir \"\$LOGS/\$NAME-omniscience\" $SAMPLING"
case "$TEST" in
  template)
    [[ "$ARM" == nemochonk ]] || usage
    LIVE=(); RUN='python3 "$SCRIPTS/template_cases.py" --base-url "$BASE_URL" --model "$MODEL_ID" --out "$OUT"' ;;
  smoke)
    RUN="$(bench2 'livecodebench --lcb-list lcb-hard-100 --only 1')"'[[ $rc -eq 0 ]] || exit $rc; '"$OMNISCIENCE"' --limit 2 --out "$LOGS/$NAME-omniscience.jsonl"' ;;
  tool-eval)  # it sends its own requests, so it cannot write the live text
    LIVE=(); RUN='python3 "$TOOLS/tool_eval.py" --base-url "$BASE_URL" --model "$MODEL_ID" --effort "$EFFORT" --seed "$SEED" '"$SAMPLING"
    RUN+=' --dir "$LOGS/$NAME-tool-eval" --out "$OUT" -- --hardmode' ;;
  humaneval)   RUN="$(bench2 'humaneval --examples 164')"'exit $rc' ;;
  lcb-100)     RUN="$(bench2 'livecodebench --lcb-list lcb-hard-100')"'exit $rc' ;;
  lcb-25)      RUN="$(bench2 'livecodebench --lcb-list lcb-hard-extra-25')"'exit $rc' ;;
  omniscience) RUN="$OMNISCIENCE"' --out "$OUT"' ;;
  *) usage ;;
esac
exec python3 "$TOOLS/with_server.py" --campaign "$CAMPAIGN" --name "$ARM-$TEST-r$ROUND" --port "$PORT" --model-id "$ID" \
  --expect-version "$VERSION" --status-path /status ${LIVE[@]+"${LIVE[@]}"} --run "$RUN" "$@" -- "${SERVER[@]}"
