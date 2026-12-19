#!/usr/bin/env bash
# Quality battery of one arm: GPQA-Diamond (50), LiveCodeBench (50) and HumanEval (164), one answer per question,
# the same questions as bench/qwen4-less-thinking-2026-12 (the controls), with a 131072-token answer cap in a 262144
# context.
# usage: battery.sh <arm> [--print]      results/battery/t1/<arm>/<suite>.jsonl
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARM="${1:?usage: $0 <arm> [--print]}"; shift
export TOOLBENCH_MAX_TOKENS=131072 AB_MAX_TOKENS=131072 BATTERY_CAMPAIGN_DIR="$HERE"
exec bash "$HERE/../flashnext-next-steps-2026-10/scripts/run-battery.sh" "$ARM" battery \
  --suites "humaneval gpqa livecodebench" --profiles t1 --effort high --ctx 262144 --label "$ARM" "$@"
