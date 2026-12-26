#!/usr/bin/env bash
# Run one arm of nemochonk-omlx089-2026-12 with the 2026-09 driver (run-candidate.sh, RC), writing results/ and logs/
# here. bash 3.2 (the rig's).
# usage: run-arm.sh <nch|n89> <ctx> [args of the RC, e.g. --tag X --exec CMD --print]
#   nch  NemoChonk-Nano oQ4e-mtp on oMLX 0.8.8, effort high, Lightning MTP on (the control)
#   n89  the same pack and settings on oMLX 0.8.9
# A min_p in the request wins over the server settings, so every probe sends min_p 0.005.
# After the server is ready, pin_context.py checks the context it applies (exit 70 if it differs).
# An unknown arm exits 64.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RC="$HERE/../qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh"
ARM="${1:?usage: $0 <nch|n89> <ctx> [args of the RC]}"
CTX="${2:?usage: $0 <nch|n89> <ctx> [args of the RC]}"
case "$ARM" in nch|n89) ;; *) echo "run-arm: unknown arm: $ARM" >&2; exit 64 ;; esac

# Nothing of the caller's Claude, Anthropic, Splash or oMLX settings may reach the arm.
for v in $(compgen -e); do
  case "$v" in CLAUDE*|ANTHROPIC*|FLASHNEXT_*|QWEN38_*|QF_*|OMLX_*) unset "$v" ;; esac
done
export FLASHNEXT_RESULTS_DIR="$HERE/results" FLASHNEXT_LOGS_DIR="$HERE/logs"
export FLASHNEXT_EFFORT=high QWEN38_PROBE_TIMEOUT_S=3600
export QWEN38_PROBE_TOP_P=1.0 QWEN38_PROBE_TOP_K=0 QWEN38_PROBE_MIN_P=0.005
export FLASHNEXT_READY_CHECK="python3 '$HERE/../nemochonk-omlx-2026-12/scripts/pin_context.py' --base-url \"\$BASE_URL\" --model \"\$MODEL_ID\" --want $CTX"
exec bash "$RC" "$@"
