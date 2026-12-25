#!/usr/bin/env bash
# Runs one arm through the 2026-09 driver with results and logs inside this campaign.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# run-candidate.sh also accepts `high` (NemoChonk); no arm of this campaign has that level.
case "${FLASHNEXT_EFFORT:-xhigh}" in
  xhigh|medium|low) ;;
  *) echo "run-arm: FLASHNEXT_EFFORT must be xhigh, medium or low: $FLASHNEXT_EFFORT" >&2; exit 64 ;;
esac
export FLASHNEXT_RESULTS_DIR="$HERE/results" FLASHNEXT_LOGS_DIR="$HERE/logs"
exec bash "$HERE/../qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh" "$@"
