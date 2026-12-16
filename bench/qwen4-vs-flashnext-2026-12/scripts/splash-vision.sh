#!/usr/bin/env bash
# Stage O: Splash with the vision projector, in place of the Splash binary. run-candidate.sh uses this script as
# QWEN38_SPLASH_BIN when QF_SPLASH_VISION=1 and puts the real binary in QF_SPLASH_REAL_BIN.
# For `serve`, it changes the arguments as serve-vision.sh does (the vision path of stage D):
#   --language-only          dropped (the rig base flag that refuses image input)
#   --model HUB:VARIANT --revision R
#                            kept as the API model ID, plus --model-dir <snapshot R>/<VARIANT> and
#                            --mmproj <snapshot R>/<projector of HUB>; --revision is dropped (it needs the Hub)
#   --draft-model D --draft-revision R
#                            --draft-model <snapshot R of D>; --draft-revision is dropped (with --model-dir the draft
#                            must be a local directory too)
# Every other argument, and every other subcommand (--version), goes to the real binary unchanged.
# usage: QF_SPLASH_REAL_BIN=<splash> splash-vision.sh <splash args...>
#        QF_SPLASH_VISION_PRINT=1 prints the final command and exits 0 (no file checks).
# bash 3.2 (the rig's).
set -euo pipefail
REAL="${QF_SPLASH_REAL_BIN:?splash-vision: QF_SPLASH_REAL_BIN is not set}"
[[ "${1:-}" == serve ]] || exec "$REAL" "$@"
HUB_CACHE="${HF_HUB_CACHE:-$HOME/.cache/huggingface/hub}"
snap() { echo "$HUB_CACHE/models--${1//\//--}/snapshots/$2"; }

MODEL=""; REVISION=""; DRAFT=""; DRAFT_REV=""; REST=()
shift
while [[ $# -gt 0 ]]; do
  case "$1" in
    --language-only) shift ;;
    --model) MODEL="${2:?}"; shift 2 ;;
    --revision) REVISION="${2:?}"; shift 2 ;;
    --draft-model) DRAFT="${2:?}"; shift 2 ;;
    --draft-revision) DRAFT_REV="${2:?}"; shift 2 ;;
    *) REST+=("$1"); shift ;;
  esac
done
[[ -n "$MODEL" && -n "$REVISION" ]] || { echo "splash-vision: needs --model HUB:VARIANT and --revision" >&2; exit 64; }
HUB="${MODEL%%:*}"; VARIANT="${MODEL#*:}"
[[ "$VARIANT" != "$MODEL" ]] || { echo "splash-vision: --model needs a :VARIANT" >&2; exit 64; }
case "$HUB" in
  ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF) MMPROJ=mmproj-Swift-1.5-Qwen3.8-Flash-Next-BF16.gguf ;;
  unsloth/Qwen4-35B-A3B-GGUF) MMPROJ=mmproj-F16.gguf ;;
  *) echo "splash-vision: no projector known for $HUB" >&2; exit 64 ;;
esac
SNAP="$(snap "$HUB" "$REVISION")"
CMD=("$REAL" serve --model "$MODEL" --model-dir "$SNAP/$VARIANT" --mmproj "$SNAP/$MMPROJ")
if [[ -n "$DRAFT" ]]; then
  if [[ -n "$DRAFT_REV" ]]; then CMD+=(--draft-model "$(snap "$DRAFT" "$DRAFT_REV")"); else CMD+=(--draft-model "$DRAFT"); fi
fi
CMD+=(${REST[@]+"${REST[@]}"})
if [[ "${QF_SPLASH_VISION_PRINT:-}" == 1 ]]; then echo "${CMD[*]}"; exit 0; fi
[[ -d "$SNAP/$VARIANT" && -f "$SNAP/$MMPROJ" ]] || { echo "splash-vision: missing $SNAP/$VARIANT or $SNAP/$MMPROJ" >&2; exit 66; }
echo "splash-vision: ${CMD[*]}" >&2
exec "${CMD[@]}"
