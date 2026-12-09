#!/usr/bin/env bash
# Serve one pack with its vision projector on Splash 1.7.8: the base flags of splash-flags.env minus --language-only,
# plus --verify-rows auto, from the local HF snapshot (--model-dir) with --mmproj. Port 8585. bash 3.2 (the rig's).
# Effort and sampling come from profiles.sh (profile geral).
# usage: serve-vision.sh <k2|q8|q6> [--print]     --print shows the command and exits 0 (no binary needed)
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FLAGS="$HERE/../qwen3.8-prefix-cache/config/splash-flags.env"
PACK="${1:?usage: $0 <k2|q8|q6> [--print]}"; PRINT="${2:-}"
case "$PACK" in
  k2) REPO=ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF; REV=0142554c963a8653912c0c8283f05f13f63653f3
      VARIANT=IQ4_XS; MMPROJ=mmproj-Swift-1.5-Qwen3.8-Flash-Next-BF16.gguf; DRAFT="" ;;
  q8|q6) REPO=unsloth/Qwen4-35B-A3B-GGUF; REV=3260a77d6f04ad2a5b227b1915b6a1d148140fad
      [[ "$PACK" == q8 ]] && VARIANT=UD-Q8_K_XL || VARIANT=UD-Q6_K_XL
      MMPROJ=mmproj-F16.gguf
      # With --model-dir the draft must be a local directory too: the pinned snapshot of the HF cache.
      DRAFT=" --draft-model $HOME/.cache/huggingface/hub/models--RadixArk--Qwen4-35B-A3B-Dflash2/snapshots/cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7" ;;
  *) echo "serve-vision: pack must be k2, q8 or q6: $PACK" >&2; exit 64 ;;
esac
# shellcheck source=../../qwen3.8-prefix-cache/config/splash-flags.env
source "$FLAGS"
BIN="$HOME/.local/opt/qwen38/splash-v1.7.8/bin/splash"
SNAP="$HOME/.cache/huggingface/hub/models--${REPO//\//--}/snapshots/$REV"
BASE="${SPLASH_EXTRA_ARGS//--language-only/}"
# shellcheck disable=SC2206
BASE_ARR=($BASE)
CMD=("$BIN" serve --model "$REPO:$VARIANT" --model-dir "$SNAP/$VARIANT" --mmproj "$SNAP/$MMPROJ"
     --host 0.0.0.0 --port 8585 --max-context "${QWEN38_CTX_SIZE:-131072}" "${BASE_ARR[@]}" --verify-rows auto)
# shellcheck disable=SC2206
[[ -n "$DRAFT" ]] && CMD+=($DRAFT)
# shellcheck source=profiles.sh
source "$HERE/scripts/profiles.sh"
# shellcheck disable=SC2207
CMD+=($(profile_xargs "$PACK" geral))
if [[ "$PRINT" == --print ]]; then echo "${CMD[*]}"; exit 0; fi
[[ -d "$SNAP/$VARIANT" && -f "$SNAP/$MMPROJ" ]] || { echo "serve-vision: missing $SNAP/$VARIANT or $MMPROJ" >&2; exit 66; }
exec "${CMD[@]}"
