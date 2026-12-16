#!/usr/bin/env bash
# Run one arm of the flashnext-ngram-q8-2026-12 campaign with the 2026-09 driver (run-candidate.sh, RC) on Splash
# 1.8.2, writing results/ and logs/ here. bash 3.2 (the rig's).
# usage: run-arm.sh <k2k|t8k|t5k> <ctx> [args of the RC, e.g. --tag X --exec CMD --print]
#   k2k = the daily driver's pack (IQ4_NL n-gram table)      t8k = the same pack with a Q8_0 table (build-pack.sh)
#   t5k = the Q5_K_L pack of the same model: Q5 experts, Q8_0 table (build-pack.sh q5)
# Every arm gets the sampling and the effort (xhigh) the provider recommends, from profiles.sh of the
# qwen4-vs-flashnext campaign. Effort and sampling go on the server, and AB_T1_SAMPLING / TOOLCALL_SAMPLING carry the
# same sampling to the probes that send it in the request.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARM="${1:?usage: $0 <k2k|t8k|t5k> <ctx> [args of the RC]}"; shift
case "$ARM" in k2k|t8k|t5k) ;; *) echo "run-arm: unknown arm: $ARM" >&2; exit 64 ;; esac
# shellcheck source=../../qwen4-vs-flashnext-2026-12/scripts/profiles.sh
source "$HERE/../qwen4-vs-flashnext-2026-12/scripts/profiles.sh"
XARGS="$(profile_xargs k2 geral)"
SAMPLING="$(profile_sampling k2 geral)"

# A clean slate: nothing of the caller's Claude, Anthropic or Splash settings may reach the arm.
for v in $(compgen -e); do
  case "$v" in CLAUDE*|ANTHROPIC*|FLASHNEXT_SPLASH_*|FLASHNEXT_EFFORT|QWEN38_*|QF_*) unset "$v" ;; esac
done

export FLASHNEXT_RESULTS_DIR="$HERE/results" FLASHNEXT_LOGS_DIR="$HERE/logs"
export QF_SPLASH_TAG=1.8.2 FLASHNEXT_SPLASH_XARGS="$XARGS" FLASHNEXT_SPLASH_REVX="-exhigh" FLASHNEXT_EFFORT=xhigh
export AB_T1_SAMPLING="$SAMPLING" TOOLCALL_SAMPLING="$SAMPLING"
exec bash "$HERE/../qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh" "$ARM" "$@"
