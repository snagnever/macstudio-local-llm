#!/usr/bin/env bash
# Run one arm of the nemochonk-omlx-2026-12 campaign with the 2026-09 driver (run-candidate.sh, RC) on oMLX 0.8.8,
# writing results/ and logs/ here. bash 3.2 (the rig's).
# usage: run-arm.sh <arm> <ctx> [args of the RC, e.g. --tag X --exec CMD --print]
#   ncx  NemoChonk-Nano oQ4e-mtp, effort max (the probes send xhigh; oMLX 0.8.7+ maps it to max), Lightning MTP on
#   nch  the same pack, effort high (the model's default), Lightning MTP on
#   ncn  the same pack, effort max, Lightning MTP off (diagnostic)
# The server forces the sampling of the Mistral card (force_sampling), so the sampling a probe sends does not apply.
# An unknown arm exits 64.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RC="$HERE/../qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh"
ARM="${1:?usage: $0 <arm> <ctx> [args of the RC]}"; shift
case "$ARM" in
  ncx|ncn) EFF=xhigh ;;
  nch) EFF=high ;;
  *) echo "run-arm: unknown arm: $ARM" >&2; exit 64 ;;
esac

# A clean slate: nothing of the caller's Claude, Anthropic, Splash or oMLX settings may reach the arm.
for v in $(compgen -e); do
  case "$v" in CLAUDE*|ANTHROPIC*|FLASHNEXT_*|QWEN38_*|QF_*|OMLX_*) unset "$v" ;; esac
done

export FLASHNEXT_RESULTS_DIR="$HERE/results" FLASHNEXT_LOGS_DIR="$HERE/logs"
export FLASHNEXT_EFFORT="$EFF" QWEN38_PROBE_TIMEOUT_S=3600
for a in "$@"; do
  [[ "$a" == --print ]] && echo "env: FLASHNEXT_EFFORT=$FLASHNEXT_EFFORT QWEN38_PROBE_TIMEOUT_S=$QWEN38_PROBE_TIMEOUT_S"
done
exec bash "$RC" "$ARM" "$@"
