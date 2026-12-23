#!/usr/bin/env bash
# One quality probe of one arm, one server start at 262144 tokens, with the caps and suites of
# flashnext-ngram-q8-2026-12, whose t8k answers are the base. The quality queue of chain-lora.sh runs them.
# usage: quality.sh <h8k|l8k|z8k|t8k> <tools|longctx|battery> [--print | other args of the probe]
#   tools    20 sessions of 4 tool turns, no penalty, 131072-token cap      results/toolcall/<arm>-fp0.jsonl
#   longctx  longctx_probe.py at 131072 and 262144 tokens                   results/longctx/<arm>-262144-<band>.jsonl
#   battery  GPQA (50), LiveCodeBench (50), HumanEval (164), 131072-token cap, the questions and the parameters of
#            stage C of qwen4-vs-flashnext-2026-12                           results/battery/t1/<arm>/<suite>.jsonl
# t8k runs here only to repeat a suite that failed (plan: "Qualidade" rule); pass --suites "<suite>" after the probe.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARM="${1:?usage: $0 <arm> <tools|longctx|battery> [--print]}"; PROBE="${2:?probe}"; shift 2
case "$ARM" in t8k|h8k|l8k|z8k) ;; *) echo "quality: unknown arm: $ARM" >&2; exit 64 ;; esac
CTX=262144
case "$PROBE" in
  tools)
    export TOOLCALL_CTX=$CTX TOOLCALL_PROFILES=0 TOOLCALL_CAMPAIGN_DIR="$HERE"
    exec bash "$HERE/../stack-updates-2026-10/scripts/toolcall-probe.sh" "$ARM" --sessions 20 --max-tokens 131072 "$@" ;;
  longctx)
    OUT="$HERE/results/longctx"
    # run-candidate.sh attaches memory samples to results/<arm>-<ctx>-t1.0-lc-q.jsonl after the command: create it.
    # The probe appends: a second run moves the older answers to logs/.
    EXEC="mkdir -p '$OUT' && for b in 131072 262144; do f='$OUT/$ARM-$CTX-'\$b.jsonl; [[ ! -e \"\$f\" ]]"
    EXEC+=" || mv \"\$f\" '$HERE/logs/longctx-$ARM-'\$b-\$(date +%s).jsonl; done; touch '$HERE/results/$ARM-$CTX-t1.0-lc-q.jsonl' && rc=0; for b in 131072 262144; do"
    EXEC+=" python3 '$HERE/../splash-longctx-2026-10/scripts/longctx_probe.py' --base-url \"\$BASE_URL\" --model \"\$MODEL_ID\""
    EXEC+=" --context \$b --arm $ARM --output \"$OUT/$ARM-$CTX-\$b.jsonl\" || rc=\$?; done; exit \$rc"
    exec bash "$HERE/scripts/run-arm.sh" "$ARM" "$CTX" --tag lc-q --exec "$EXEC" "$@" ;;
  battery)
    export TOOLBENCH_MAX_TOKENS=131072 AB_MAX_TOKENS=131072 BATTERY_CAMPAIGN_DIR="$HERE"
    SUITES="humaneval gpqa livecodebench"; LABEL="$ARM"
    # A repeated suite goes to results/battery/t1/<arm>-r2/, so that the first answers stay.
    if [[ "${1:-}" == --suites ]]; then SUITES="$2"; LABEL="$ARM-r2"; shift 2; fi
    exec bash "$HERE/../flashnext-next-steps-2026-10/scripts/run-battery.sh" "$ARM" battery \
      --suites "$SUITES" --profiles t1 --effort xhigh --ctx "$CTX" --label "$LABEL" "$@" ;;
  *) echo "quality: unknown probe: $PROBE" >&2; exit 64 ;;
esac
