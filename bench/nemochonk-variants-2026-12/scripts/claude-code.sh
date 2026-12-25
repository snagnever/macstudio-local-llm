#!/usr/bin/env bash
# Claude Code on one arm: tasks a and b, 3 repetitions, one session at a time, on one server start at 262144.
# Each session and the check of its work run in sandbox-session.sh. Exit 70: the sandbox does not isolate.
# usage: claude-code.sh <arm> [--print]     results/cc-<arm>-r<1|2|3>-<a|b>.json
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARM="${1:?usage: $0 <arm> [--print]}"; shift
EXEC="bash '$HERE/scripts/sandbox-check.sh' session || exit 70; touch '$HERE/results/$ARM-262144-t1.0-cc.jsonl'; rc=0; for r in 1 2 3; do for t in a b; do CLAUDE_PAIR_EFFORT=high"
EXEC+=" CLAUDE_PAIR_SANDBOX='$HERE/scripts/sandbox-session.sh'"
EXEC+=" bash '$HERE/../flashnext-concurrency-2026-10/scripts/run-claude-pair.sh' --sessions 1 --task \$t"
EXEC+=" --tag $ARM-r\$r --out '$HERE/results' || rc=1; done; done; exit \$rc"
exec bash "$HERE/scripts/run-arm.sh" "$ARM" 262144 --tag cc --exec "$EXEC" "$@"
