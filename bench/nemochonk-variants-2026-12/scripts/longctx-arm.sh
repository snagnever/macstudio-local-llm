#!/usr/bin/env bash
# Long-context probe of one arm: one server start at <server-ctx>, then longctx_probe.py of splash-longctx-2026-10 at
# each band, smallest first, effort high. Output: results/longctx/<arm>-<server-ctx>-<band>.jsonl.
# usage: longctx-arm.sh <arm> <server-ctx> <band> [<band> ...] [--print]
set -euo pipefail
ARM="${1:?usage: $0 <arm> <server-ctx> <band> [...] [--print]}"; CTX="${2:?server-ctx}"; shift 2
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BANDS=(); PASS=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --print) PASS+=(--print); shift ;;
    *) [[ "$1" =~ ^[0-9]+$ && "$1" -le "$CTX" ]] || { echo "longctx-arm: bad band $1" >&2; exit 64; }; BANDS+=("$1"); shift ;;
  esac
done
[[ ${#BANDS[@]} -gt 0 ]] || { echo "longctx-arm: no band" >&2; exit 64; }
OUT="$HERE/results/longctx"
# run-candidate.sh attaches memory samples to results/<arm>-<ctx>-t1.0-lc-q.jsonl after the command: create it.
EXEC="mkdir -p '$OUT' && touch '$HERE/results/$ARM-$CTX-t1.0-lc-q.jsonl' && rc=0; for b in ${BANDS[*]}; do"
# longctx_probe.py appends: a second run of the line must not add rows to the first one's file.
EXEC+=" : > \"$OUT/$ARM-$CTX-\$b.jsonl\"; python3 '$HERE/../splash-longctx-2026-10/scripts/longctx_probe.py'"
EXEC+=" --base-url \"\$BASE_URL\" --model \"\$MODEL_ID\" --context \$b --reasoning-effort high --top-p 1.0 --top-k 0 --min-p 0.005"
EXEC+=" --arm $ARM --output \"$OUT/$ARM-$CTX-\$b.jsonl\" || rc=\$?; done; exit \$rc"
exec bash "$HERE/scripts/run-arm.sh" "$ARM" "$CTX" --tag lc-q --exec "$EXEC" ${PASS[@]+"${PASS[@]}"}
