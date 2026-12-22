#!/usr/bin/env bash
# Smoke of one arm: one server start at 262144, then scripts/smoke_checks.py (the checks of the "Carga" rule).
# Output: results/smoke-<arm>.json. The checks read the boot log and the newest oMLX server.log.
# usage: smoke.sh <arm> [--print]
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
ARM="${1:?usage: $0 <arm> [--print]}"; shift
CTX=262144
PACK="$HOME/.cache/local-llms/qwen3.8-prefix-cache/mlx-community-NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp-764746fac552478b10594a3bd6989e3b6e26b608"
MTP=on; [[ "$ARM" == ncn ]] && MTP=off
# run-candidate.sh attaches memory samples to results/<arm>-<ctx>-t1.0-smoke.jsonl after the command: create it.
EXEC="touch '$HERE/results/$ARM-$CTX-t1.0-smoke.jsonl'"
EXEC+=" && SLOG=\"\$(ls -t '$REPO'/bench/qwen3.8-prefix-cache/logs/omlx/*/logs/server.log 2>/dev/null | head -1)\""
EXEC+=" && python3 '$HERE/scripts/smoke_checks.py' --base-url \"\$BASE_URL\" --model \"\$MODEL_ID\" --arm $ARM"
EXEC+=" --want-ctx $CTX --pack-dir '$PACK' --mtp $MTP --out '$HERE/results/smoke-$ARM.json'"
EXEC+=" --log '$HERE/logs/$ARM-$CTX-t1.0-smoke-boot.log' \${SLOG:+--log \"\$SLOG\"}"
mkdir -p "$HERE/results"
exec bash "$HERE/scripts/run-arm.sh" "$ARM" "$CTX" --tag smoke --exec "$EXEC" "$@"
