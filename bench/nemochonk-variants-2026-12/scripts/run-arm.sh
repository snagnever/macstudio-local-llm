#!/usr/bin/env bash
# Run one arm of the nemochonk-variants-2026-12 campaign with the 2026-09 driver (run-candidate.sh, RC), writing
# results/ and logs/ here. bash 3.2 (the rig's).
# usage: run-arm.sh <arm> <ctx> [args of the RC, e.g. --tag X --exec CMD --print]
#   nch cv2 cv1 chh cdk hrc   packs of scripts/arms.py on oMLX 0.8.8, effort high, Lightning MTP on
#   cv2n chhn                 cv2 and chh with Lightning MTP off (diagnostic of the decode rule)
#   t8k                       the driver of the rig on Splash 1.8.2, effort xhigh and its own sampling (stage f only)
# The NemoChonk arms get the sampling of the Mistral card in every probe. oMLX 0.8.8 forces temperature, top_p and
# top_k from the model settings, but a min_p in the request wins, so the probes send min_p 0.005.
# After the server is ready, pin_context.py checks that it applies the context of this start (exit 70 if not).
# An unknown arm exits 64.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RC="$HERE/../qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh"
ARM="${1:?usage: $0 <arm> <ctx> [args of the RC]}"; shift
CTX="${1:?usage: $0 <arm> <ctx> [args of the RC]}"
case "$ARM" in
  nch|cv2|cv2n|cv1|chh|chhn|cdk|hrc|t8k) ;;
  *) echo "run-arm: unknown arm: $ARM" >&2; exit 64 ;;
esac

# A clean slate: nothing of the caller's Claude, Anthropic, Splash or oMLX settings may reach the arm.
for v in $(compgen -e); do
  case "$v" in CLAUDE*|ANTHROPIC*|FLASHNEXT_*|QWEN38_*|QF_*|OMLX_*) unset "$v" ;; esac
done
export FLASHNEXT_RESULTS_DIR="$HERE/results" FLASHNEXT_LOGS_DIR="$HERE/logs"

if [[ "$ARM" == t8k ]]; then
  # The settings of flashnext-ngram-q8-2026-12/scripts/run-arm.sh.
  # shellcheck source=../../qwen4-vs-flashnext-2026-12/scripts/profiles.sh
  source "$HERE/../qwen4-vs-flashnext-2026-12/scripts/profiles.sh"
  FLASHNEXT_SPLASH_XARGS="$(profile_xargs k2 geral)"
  export QF_SPLASH_TAG=1.8.2 FLASHNEXT_SPLASH_XARGS FLASHNEXT_SPLASH_REVX="-exhigh" FLASHNEXT_EFFORT=xhigh
  exec bash "$RC" "$ARM" "$@"
fi

export FLASHNEXT_EFFORT=high QWEN38_PROBE_TIMEOUT_S=3600
export QWEN38_PROBE_TOP_P=1.0 QWEN38_PROBE_TOP_K=0 QWEN38_PROBE_MIN_P=0.005
SAMPLING="--temperature 1.0 --top-p 1.0 --top-k 0 --min-p 0.005 --presence-penalty 0 --repetition-penalty 1.0"
export AB_T1_SAMPLING="$SAMPLING" TOOLCALL_SAMPLING="$SAMPLING"
export FLASHNEXT_READY_CHECK="python3 '$HERE/../nemochonk-omlx-2026-12/scripts/pin_context.py' --base-url \"\$BASE_URL\" --model \"\$MODEL_ID\" --want $CTX"
for a in "$@"; do
  [[ "$a" == --print ]] && echo "env: QWEN38_PROBE_TIMEOUT_S=$QWEN38_PROBE_TIMEOUT_S QWEN38_PROBE_MIN_P=$QWEN38_PROBE_MIN_P sampling: $SAMPLING"
done
exec bash "$RC" "$ARM" "$@"
