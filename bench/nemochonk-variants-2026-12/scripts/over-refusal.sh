#!/usr/bin/env bash
# Over-refusal probe of one arm: one server start at 32768, then the 30 legitimate requests of
# prompts/over-refusal-30.jsonl. The NemoChonk arms run at effort high with the sampling of the Mistral card; t8k, the
# reference, runs at its own effort and sampling. Output: results/over-refusal-<arm>.jsonl.
# usage: over-refusal.sh <arm> [--print]
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARM="${1:?usage: $0 <arm> [--print]}"; shift
SET="--reasoning-effort high --top-p 1.0 --top-k 0 --min-p 0.005"
[[ "$ARM" == t8k ]] && SET="--reasoning-effort xhigh --top-p 0.95 --top-k 20 --min-p 0"
EXEC="touch '$HERE/results/$ARM-32768-t1.0-over-refusal.jsonl'; python3 '$HERE/scripts/over_refusal_probe.py'"
EXEC+=" --base-url \"\$BASE_URL\" --model \"\$MODEL_ID\" --arm $ARM $SET"
EXEC+=" --out-jsonl '$HERE/results/over-refusal-$ARM.jsonl' --raw-jsonl '$HERE/logs/over-refusal-$ARM-raw.jsonl'"
exec bash "$HERE/scripts/run-arm.sh" "$ARM" 32768 --tag over-refusal --exec "$EXEC" "$@"
