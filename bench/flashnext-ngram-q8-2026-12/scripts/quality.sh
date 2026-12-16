#!/usr/bin/env bash
# One quality probe of one arm, one server start at 262144 tokens. The quality and q5-quality queues of chain-ngram.sh run them.
# usage: quality.sh <k2k|t8k|t5k> <tools|longctx|battery> [--print]
#   tools    20 sessions of 4 tool turns, no penalty, 131072-token cap      results/toolcall/<arm>-fp0.jsonl
#   longctx  longctx_probe.py at 131072 and 262144 tokens                   results/longctx/<arm>-262144-<band>.jsonl
#   battery  GPQA (50), LiveCodeBench (50), HumanEval (164), 131072-token cap, the questions and the parameters of
#            stage C of qwen4-vs-flashnext-2026-12                           results/battery/t1/<arm>/<suite>.jsonl
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARM="${1:?usage: $0 <arm> <tools|longctx|battery> [--print]}"; PROBE="${2:?probe}"; shift 2
CTX=262144
case "$PROBE" in
  tools)
    export TOOLCALL_CTX=$CTX TOOLCALL_PROFILES=0 TOOLCALL_CAMPAIGN_DIR="$HERE"
    exec bash "$HERE/../stack-updates-2026-10/scripts/toolcall-probe.sh" "$ARM" --sessions 20 --max-tokens 131072 "$@" ;;
  longctx)
    OUT="$HERE/results/longctx"
    # run-candidate.sh attaches memory samples to results/<arm>-<ctx>-t1.0-lc-q.jsonl after the command: create it.
    EXEC="mkdir -p '$OUT' && touch '$HERE/results/$ARM-$CTX-t1.0-lc-q.jsonl' && rc=0; for b in 131072 262144; do"
    EXEC+=" python3 '$HERE/../splash-longctx-2026-10/scripts/longctx_probe.py' --base-url \"\$BASE_URL\" --model \"\$MODEL_ID\""
    EXEC+=" --context \$b --arm $ARM --output \"$OUT/$ARM-$CTX-\$b.jsonl\" || rc=\$?; done; exit \$rc"
    exec bash "$HERE/scripts/run-arm.sh" "$ARM" "$CTX" --tag lc-q --exec "$EXEC" "$@" ;;
  battery)
    export TOOLBENCH_MAX_TOKENS=131072 AB_MAX_TOKENS=131072 BATTERY_CAMPAIGN_DIR="$HERE"
    exec bash "$HERE/../flashnext-next-steps-2026-10/scripts/run-battery.sh" "$ARM" battery \
      --suites "humaneval gpqa livecodebench" --profiles t1 --effort xhigh --ctx "$CTX" --label "$ARM" "$@" ;;
  *) echo "quality: unknown probe: $PROBE" >&2; exit 64 ;;
esac
