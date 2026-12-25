#!/usr/bin/env bash
# Smoke of one arm: one server start at 262144, then smoke_checks.py of nemochonk-omlx-2026-12 at effort high.
# Output: results/smoke-<arm>.json. The checks read the boot log and the newest oMLX server.log.
# usage: smoke.sh <arm> [--print]
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
ARM="${1:?usage: $0 <arm> [--print]}"; shift
CTX=262144
PACK="$HOME/.cache/local-llms/qwen3.8-prefix-cache/$(python3 "$HERE/scripts/arms.py" "$ARM" pack)"
MTP=on; case "$ARM" in cv2n|chhn) MTP=off ;; esac
# run-candidate.sh attaches memory samples to results/<arm>-<ctx>-t1.0-smoke.jsonl after the command: create it.
EXEC="touch '$HERE/results/$ARM-$CTX-t1.0-smoke.jsonl'"
EXEC+=" && SLOG=\"\$(ls -t '$REPO'/bench/qwen3.8-prefix-cache/logs/omlx/*/logs/server.log 2>/dev/null | head -1)\""
EXEC+=" && python3 '$HERE/../nemochonk-omlx-2026-12/scripts/smoke_checks.py' --base-url \"\$BASE_URL\" --model \"\$MODEL_ID\""
EXEC+=" --arm $ARM --want-ctx $CTX --pack-dir '$PACK' --mtp $MTP --effort high --out '$HERE/results/smoke-$ARM.json'"
EXEC+=" --log '$HERE/logs/$ARM-$CTX-t1.0-smoke-boot.log' \${SLOG:+--log \"\$SLOG\"}"
mkdir -p "$HERE/results"
exec bash "$HERE/scripts/run-arm.sh" "$ARM" "$CTX" --tag smoke --exec "$EXEC" "$@"
