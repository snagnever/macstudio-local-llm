#!/usr/bin/env bash
# One block of the A/B: one server start at 131072, then decode_ab.py at 32K and 128K.
# Output: results/decode/<arm>-<block>.jsonl. usage: decode-block.sh <nch|n89> <block> [--print]
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARM="${1:?usage: $0 <nch|n89> <block> [--print]}"; BLOCK="${2:?block}"; shift 2
[[ "$BLOCK" =~ ^[0-9]+$ ]] || { echo "decode-block: bad block $BLOCK" >&2; exit 64; }
CTX=131072; OUT="$HERE/results/decode"
EXEC="mkdir -p '$OUT' && touch '$HERE/results/$ARM-$CTX-t1.0-d$BLOCK.jsonl'"
EXEC+=" && python3 '$HERE/scripts/decode_ab.py' --base-url \"\$BASE_URL\" --model \"\$MODEL_ID\" --arm $ARM --block $BLOCK"
EXEC+=" --out '$OUT/$ARM-$BLOCK.jsonl'"
exec bash "$HERE/scripts/run-arm.sh" "$ARM" "$CTX" --tag "d$BLOCK" --exec "$EXEC" "$@"
