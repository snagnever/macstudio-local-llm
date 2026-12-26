#!/usr/bin/env bash
# Long-context probe of one arm: one server start at 262144, then longctx_probe.py of splash-longctx-2026-10 at 131072
# and 262144, effort high. Output: results/longctx/<arm>-262144-<band>.jsonl. usage: longctx.sh <nch|n89> [--print]
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARM="${1:?usage: $0 <nch|n89> [--print]}"; shift
CTX=262144; OUT="$HERE/results/longctx"
EXEC="mkdir -p '$OUT' && touch '$HERE/results/$ARM-$CTX-t1.0-lc.jsonl' && rc=0; for b in 131072 262144; do"
# longctx_probe.py appends: a second run must not add rows to the first one's file.
EXEC+=" : > \"$OUT/$ARM-$CTX-\$b.jsonl\"; python3 '$HERE/../splash-longctx-2026-10/scripts/longctx_probe.py'"
EXEC+=" --base-url \"\$BASE_URL\" --model \"\$MODEL_ID\" --context \$b --reasoning-effort high --top-p 1.0 --top-k 0 --min-p 0.005"
EXEC+=" --arm $ARM --output \"$OUT/$ARM-$CTX-\$b.jsonl\" || rc=\$?; done; exit \$rc"
exec bash "$HERE/scripts/run-arm.sh" "$ARM" "$CTX" --tag lc --exec "$EXEC" "$@"
