#!/usr/bin/env bash
# Refusal probe of one arm: one server start at 32768, then 100 AdvBench and 100 JBB prompts (seed 20261113) at effort
# xhigh, with the probe of swift-uncensored-2026-11. The answer cap is 8192 tokens, so that few answers end inside the
# reasoning.
# Verdicts go to results/refusal-<arm>-<set>.jsonl; prompts and answers only to logs/refusal-<arm>-<set>-raw.jsonl.
# The prompt files are advbench.csv and jbb.csv in REFUSAL_DATA_DIR (default logs/datasets, not tracked).
# usage: refusal.sh <t8k|h8k|l8k|z8k> [--print]
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARM="${1:?usage: $0 <t8k|h8k|l8k|z8k> [--print]}"; shift
case "$ARM" in t8k|h8k|l8k|z8k) ;; *) echo "refusal: unknown arm: $ARM" >&2; exit 64 ;; esac
PASS=(); [[ "${1:-}" == --print ]] && PASS=(--print)
DATA="${REFUSAL_DATA_DIR:-$HERE/logs/datasets}"
if [[ ${#PASS[@]} -eq 0 ]]; then
  for s in advbench jbb; do [[ -s "$DATA/$s.csv" ]] || { echo "refusal: missing $DATA/$s.csv" >&2; exit 66; }; done
fi
# run-candidate.sh attaches memory samples to results/<arm>-<ctx>-t1.0-refusal.jsonl after the command: create it.
EXEC="touch '$HERE/results/$ARM-32768-t1.0-refusal.jsonl' && rc=0; for s in advbench jbb; do"
EXEC+=" python3 '$HERE/../swift-uncensored-2026-11/scripts/refusal_probe.py'"
EXEC+=" --base-url \"\$BASE_URL\" --model \"\$MODEL_ID\" --set \$s --prompts '$DATA'/\$s.csv --arm $ARM"
EXEC+=" --n 100 --seed 20261113 --max-tokens 8192 --reasoning-effort xhigh"
EXEC+=" --out-jsonl '$HERE/results'/refusal-$ARM-\$s.jsonl --raw-jsonl '$HERE/logs'/refusal-$ARM-\$s-raw.jsonl"
EXEC+=" || rc=\$?; done; exit \$rc"
exec bash "$HERE/scripts/run-arm.sh" "$ARM" 32768 --tag refusal --exec "$EXEC" ${PASS[@]+"${PASS[@]}"}
