#!/usr/bin/env bash
# Start one of the official Qwen4-35B-A3B slots on Splash 1.8.2. The command is the one measured in
# bench/qwen4-kvark-uncensored-2026-12 and bench/qwen4-kvark-tbench-2026-12 (arms q8h, sph, hvh): Q8 weights, the
# pinned DFlash2 draft, effort high, the sampling Qwen recommends, context 262144.
# base and reduced accept images: Splash loads the vision projector of the base pack. The reduced pack has no projector
# of its own; its vision part is the one of the base model, and this pair is not tested yet. heretic is text only.
# --text-only starts without the projector: the exact command of the campaigns above, for a comparable measurement.
# The right answers use the fixed graders of bench/battery-regrade-2026-12.
# The campaigns forced the effort. Here high is the default, and a request can change it (README.md, "Effort").
# usage: serve-qwen4-35b.sh <base|reduced|heretic> [--text-only] [--print]
#   base     slot 0/o:  unsloth UD-Q8_K_XL, no adapter                          246/264, Terminal-Bench 60/89
#   reduced  slot 1/c:  Kvark-Sparkle-2.1 Q8_0 (the Kvark LoRA merged)           242/264, 53/89, thinking 0.52 of base
#   heretic  slot 3/uc: Heretic v3 UD-Q8_K_XL + the Kvark LoRA at runtime        233/264, 56/89, thinking 0.30 of base,
#                    0 refusals in 200 harmful prompts. It has no safety behavior.
# Slot 2/u (uncensored, thinking not reduced) is empty.
# Port: 8585 for base and reduced, 8587 for heretic, so that a client of the other slots never reaches it by mistake.
# One model at a time on this rig: the launcher refuses to start while another model server runs.
# Overrides: QWEN4_SPLASH_BIN, QWEN4_SPLASH_HOST (default 0.0.0.0), QWEN4_SPLASH_PORT (default: see above),
#            QWEN4_SPLASH_CTX (default 262144), RIG_DRIVERS_ROOT (default ~/rig-drivers).
# Exit 64: unknown slot; 66: no Splash binary or a missing file; 69: the port is in use or another model server runs.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/lib.sh"
SLOT="${1:-}"; PRINT=""; VISION=1; DEFAULT_PORT=8585; LORA=""; SUBDIR=""
for arg in "${@:2}"; do
  case "$arg" in
    --print) PRINT=1 ;;
    --text-only) VISION="" ;;
    *) echo "usage: $0 <base|reduced|heretic> [--text-only] [--print]" >&2; exit 64 ;;
  esac
done
case "$SLOT" in
  base)    MODEL=unsloth/Qwen4-35B-A3B-GGUF:UD-Q8_K_XL; REV=3260a77d6f04ad2a5b227b1915b6a1d148140fad
           SUBDIR=UD-Q8_K_XL ;;
  reduced) MODEL=Egzakta/Kvark-Sparkle-2.1-35B-A3B-GGUF:Q8_0; REV=306a27333500b073e61e6a057afaf05f07017118 ;;
  heretic) MODEL=OS-Software/Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF:UD-Q8_K_XL
           REV=a31d2884817f3a887bf3df014d9ac4106a287b18
           LORA="$RIG_DRIVERS_ROOT/qwen4-35b/lora/kvark-sparkle-2.1"; VISION=""; DEFAULT_PORT=8587 ;;
  *) echo "usage: $0 <base|reduced|heretic> [--text-only] [--print]" >&2; exit 64 ;;
esac
BIN="${QWEN4_SPLASH_BIN:-$HOME/.local/opt/qwen38/splash-v1.8.2/bin/splash}"
HOST="${QWEN4_SPLASH_HOST:-0.0.0.0}"; PORT="${QWEN4_SPLASH_PORT:-$DEFAULT_PORT}"; CTX="${QWEN4_SPLASH_CTX:-262144}"
DRAFT=RadixArk/Qwen4-35B-A3B-Dflash2; DRAFT_REV=cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7
# A projector needs local directories for the model and the draft, and a local directory takes no revision.
if [[ -n "$VISION" ]]; then
  WEIGHTS=(--model-dir "$(cache_path "${MODEL%%:*}" "$REV" "$SUBDIR")"
           --mmproj "$(cache_path unsloth/Qwen4-35B-A3B-GGUF 3260a77d6f04ad2a5b227b1915b6a1d148140fad mmproj-F16.gguf)")
  MODE=(--idle-release off --no-webui --offline)
  DRAFT_ARGS=(--draft-model "$(cache_path "$DRAFT" "$DRAFT_REV" "")")
else
  WEIGHTS=(--revision "$REV")
  MODE=(--idle-release off --language-only --no-webui --offline)
  DRAFT_ARGS=(--draft-model "$DRAFT" --draft-revision "$DRAFT_REV")
fi
COMMAND=(
  "$BIN" serve
  --model "$MODEL"
  --host "$HOST" --allowed-host mac-studio --port "$PORT"
  --max-context "$CTX"
  "${WEIGHTS[@]}"
  "${MODE[@]}"
  --verify-rows auto
  "${DRAFT_ARGS[@]}"
  --default-reasoning-effort high
)
for kv in temperature=1.0 top_p=0.95 top_k=20 min_p=0 presence_penalty=0 frequency_penalty=0 repetition_penalty=1.0; do
  COMMAND+=(--sampling-default "$kv")
done
[[ -z "$LORA" ]] || COMMAND+=(--lora "$LORA")
if [[ -n "$PRINT" ]]; then
  echo "${COMMAND[*]}"
  exit 0
fi
[[ -x "$BIN" ]] || { echo "splash binary not found: $BIN" >&2; exit 66; }
bash "$HERE/link-cache.sh"
[[ -z "$VISION" || -f "${WEIGHTS[3]}" ]] || { echo "missing the vision projector: ${WEIGHTS[3]}" >&2; exit 66; }
refuse_second_model "$PORT"
echo "Qwen4-35B-A3B slot $SLOT on http://$HOST:$PORT/v1" >&2
exec "${COMMAND[@]}"
