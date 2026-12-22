#!/usr/bin/env bash
# Quality battery of one arm: GPQA-Diamond (50), LiveCodeBench (50) and HumanEval (164), one answer per question,
# the same questions as the t8k control, with a 131072-token answer cap in a 262144 context.
# usage: battery.sh <arm> [--print]      results/battery/t1/<arm>/<suite>.jsonl
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARM="${1:?usage: $0 <arm> [--print]}"; shift
EFF=xhigh; [[ "$ARM" == nch ]] && EFF=high
# run-arm.sh sets AB_T1_SAMPLING to the sampling of the Mistral card; --print shows it here.
export AB_T1_SAMPLING="--temperature 1.0 --top-p 1.0 --top-k 0 --min-p 0.005 --presence-penalty 0 --repetition-penalty 1.0"
export TOOLBENCH_MAX_TOKENS=131072 AB_MAX_TOKENS=131072 BATTERY_CAMPAIGN_DIR="$HERE"
exec bash "$HERE/../flashnext-next-steps-2026-10/scripts/run-battery.sh" "$ARM" battery \
  --suites "humaneval gpqa livecodebench" --profiles t1 --effort "$EFF" --ctx 262144 --label "$ARM" "$@" | { [[ " $* " == *" --print "* ]] && { cat; echo "sampling: $AB_T1_SAMPLING"; } || cat; }
