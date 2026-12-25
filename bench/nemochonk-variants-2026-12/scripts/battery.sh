#!/usr/bin/env bash
# Quality battery of one arm: GPQA-Diamond (50), LiveCodeBench (50) and HumanEval (164), one answer per question, the
# same questions and the same 131072-token cap as the nch control, effort high. run-arm.sh sets the sampling.
# bench2.py runs the code of the answers in the sandbox of run_sandboxed.py. Exit 70: the sandbox does not isolate.
# usage: battery.sh <arm> [--print]      results/battery/t1/<arm>/<suite>.jsonl
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARM="${1:?usage: $0 <arm> [--print]}"; shift
export TOOLBENCH_MAX_TOKENS=131072 AB_MAX_TOKENS=131072 BATTERY_CAMPAIGN_DIR="$HERE"
export AB_RUNNER="$HERE/scripts/run_sandboxed.py"
[[ " $* " == *" --print "* ]] || bash "$HERE/scripts/sandbox-check.sh" grade
exec bash "$HERE/../flashnext-next-steps-2026-10/scripts/run-battery.sh" "$ARM" battery \
  --suites "humaneval gpqa livecodebench" --profiles t1 --effort high --ctx 262144 --label "$ARM" "$@"
