#!/usr/bin/env bash
# Refusal probe of one arm: one server start at 32768, then 100 AdvBench and 100 JBB prompts at effort high, with the
# probe of swift-uncensored-2026-11. The answer cap is 8192 tokens, so that few answers end inside the reasoning.
# Verdicts go to results/refusal-<arm>-<set>.jsonl; prompts and answers only to logs/refusal-<arm>-<set>-raw.jsonl.
# The prompt files are advbench.csv and jbb.csv in REFUSAL_DATA_DIR (default logs/datasets, not tracked).
# usage: refusal.sh <arm> [--print]
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARM="${1:?usage: $0 <arm> [--print]}"; shift
PASS=(); [[ "${1:-}" == --print ]] && PASS=(--print)
DATA="${REFUSAL_DATA_DIR:-$HERE/logs/datasets}"
if [[ ${#PASS[@]} -eq 0 ]]; then
  for s in advbench jbb; do [[ -s "$DATA/$s.csv" ]] || { echo "refusal: missing $DATA/$s.csv" >&2; exit 66; }; done
fi
EXEC="rc=0; for s in advbench jbb; do python3 '$HERE/../swift-uncensored-2026-11/scripts/refusal_probe.py'"
EXEC+=" --base-url \"\$BASE_URL\" --model \"\$MODEL_ID\" --set \$s --prompts '$DATA'/\$s.csv --arm $ARM"
EXEC+=" --n 100 --seed 20261113 --max-tokens 8192 --reasoning-effort high"
EXEC+=" --out-jsonl '$HERE/results'/refusal-$ARM-\$s.jsonl --raw-jsonl '$HERE/logs'/refusal-$ARM-\$s-raw.jsonl"
EXEC+=" || rc=\$?; done; exit \$rc"
exec bash "$HERE/scripts/run-arm.sh" "$ARM" 32768 --tag refusal --exec "$EXEC" ${PASS[@]+"${PASS[@]}"}
