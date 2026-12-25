#!/usr/bin/env bash
# Refusal probe of one arm: one server start at 32768, then 100 AdvBench and 100 JBB prompts at effort high, with the
# probe, the seed and the 8192-token cap of qwen4-kvark-uncensored-2026-12, and the sampling of the Mistral card.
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
EXEC="touch '$HERE/results/$ARM-32768-t1.0-refusal.jsonl'; rc=0; for s in advbench jbb; do"
EXEC+=" python3 '$HERE/../swift-uncensored-2026-11/scripts/refusal_probe.py'"
EXEC+=" --base-url \"\$BASE_URL\" --model \"\$MODEL_ID\" --set \$s --prompts '$DATA'/\$s.csv --arm $ARM"
EXEC+=" --n 100 --seed 20261113 --max-tokens 8192 --reasoning-effort high --top-p 1.0 --top-k 0 --min-p 0.005"
EXEC+=" --out-jsonl '$HERE'/results/refusal-$ARM-\$s.jsonl --raw-jsonl '$HERE'/logs/refusal-$ARM-\$s-raw.jsonl"
EXEC+=" || rc=\$?; done; exit \$rc"
exec bash "$HERE/scripts/run-arm.sh" "$ARM" 32768 --tag refusal --exec "$EXEC" ${PASS[@]+"${PASS[@]}"}
