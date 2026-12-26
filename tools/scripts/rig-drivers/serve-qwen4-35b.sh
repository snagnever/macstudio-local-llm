#!/usr/bin/env bash
# Start one of the official Qwen4-35B-A3B slots on Splash 1.8.2: Q8 weights, the pinned DFlash2 draft, effort high, the
# sampling Qwen recommends. The commands are the ones measured in bench/qwen4-kvark-uncensored-2026-12 and
# bench/qwen4-kvark-tbench-2026-12 (arms q8h, sph, hvh) with --text-only. The campaigns forced the effort.
# usage: serve-qwen4-35b.sh <original|concise|uncensored-concise> [--context 256k|512k|1m] [--text-only] [--shared] [--print]
#   original            slot 0/o:  unsloth UD-Q8_K_XL, no adapter                    246/264, Terminal-Bench 60/89
#   concise             slot 1/c:  Kvark-Sparkle-2.1 Q8_0 (the Kvark LoRA merged)    242/264, 53/89, thinking 0.52 of 0/o
#   uncensored-concise  slot 3/uc: Heretic v3 UD-Q8_K_XL + the Kvark LoRA at runtime 233/264, 56/89, thinking 0.30 of 0/o,
#                       0 refusals in 200 harmful prompts. IT HAS NO SAFETY BEHAVIOR. Port 8587. Text only.
# Slot 2/u (uncensored) is empty. base, reduced and heretic are the older names of the three slots.
# The right answers use the fixed graders of bench/battery-regrade-2026-12.
# original and concise use port 8585 and read images, with the vision projector of the base pack. The concise pack has no
# projector of its own; its vision part is the one of the base model, and this pair is not tested yet.
# --shared limits Splash to 48 GiB, and then uncensored-concise can run beside original or concise. Without it, Splash uses
# the free memory of the Mac for its cache (108.6 GB wired in a campaign), and no other model fits. The quality and the
# speed of the campaigns are without this limit.
# The native window is 1M, so no context needs YaRN. Memory is measured up to 256k only.
# Effort and sampling are defaults: a request can change them (README.md, "Effort"). For a coding agent, the card of Kvark
# (concise, and the adapter of uncensored-concise) recommends temperature 0.6: the client sends it.
# Overrides: QWEN4_BIN, QWEN4_HOST (default 0.0.0.0), QWEN4_PORT, QWEN4_CONTEXT, QWEN4_VERSION (another Splash version, or
#            any), RIG_DRIVERS_ROOT (default ~/rig-drivers). Older names: QWEN4_SPLASH_BIN/_HOST/_PORT/_CTX.
# Exit 64: unknown argument or empty slot; 65: another Splash version; 66: no Splash binary or a missing file;
#      69: the port is in use or another model server runs.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/lib.sh"
USAGE="$0 <original|concise|uncensored-concise> [--context 256k|512k|1m] [--text-only] [--shared] [--print]"
CAN_SHARE=1; SHARED=""; SLOT=""; CONTEXT="${QWEN4_CONTEXT:-${QWEN4_SPLASH_CTX:-256k}}"; VISION=1; PRINT=""; LORA=""; SUBDIR=""; PORT=8585
parse_launcher_args "$@"
BASE_REV=3260a77d6f04ad2a5b227b1915b6a1d148140fad
case "$SLOT" in
  original) LABEL=0/o; MODEL=unsloth/Qwen4-35B-A3B-GGUF:UD-Q8_K_XL; REV=$BASE_REV; SUBDIR=UD-Q8_K_XL ;;
  concise)  LABEL=1/c; MODEL=Egzakta/Kvark-Sparkle-2.1-35B-A3B-GGUF:Q8_0; REV=306a27333500b073e61e6a057afaf05f07017118 ;;
  uncensored-concise) LABEL="3/uc, no safety behavior"; PORT=8587; VISION=""
            MODEL=OS-Software/Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF:UD-Q8_K_XL
            REV=a31d2884817f3a887bf3df014d9ac4106a287b18
            LORA="$RIG_DRIVERS_ROOT/qwen4-35b/lora/kvark-sparkle-2.1" ;;
  uncensored) empty_slot Qwen4-35B-A3B 2/u uncensored "Use uncensored-concise, slot 3/uc." ;;
  *) usage ;;
esac
BIN="${QWEN4_BIN:-${QWEN4_SPLASH_BIN:-$HOME/.local/opt/qwen38/splash-v1.8.2/bin/splash}}"
HOST="${QWEN4_HOST:-${QWEN4_SPLASH_HOST:-0.0.0.0}}"; PORT="${QWEN4_PORT:-${QWEN4_SPLASH_PORT:-$PORT}}"
set_context "$CONTEXT" 262144
DRAFT=RadixArk/Qwen4-35B-A3B-Dflash2; DRAFT_REV=cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7
# A projector needs local directories for the model and the draft, and a local directory takes no revision.
if [[ -n "$VISION" ]]; then
  MMPROJ="$(cache_path unsloth/Qwen4-35B-A3B-GGUF "$BASE_REV" mmproj-F16.gguf)"
  WEIGHTS=(--model-dir "$(cache_path "${MODEL%%:*}" "$REV" "$SUBDIR")" --mmproj "$MMPROJ" --idle-release off)
  DRAFT_ARGS=(--draft-model "$(cache_path "$DRAFT" "$DRAFT_REV" "")")
else
  WEIGHTS=(--revision "$REV" --idle-release off --language-only)
  DRAFT_ARGS=(--draft-model "$DRAFT" --draft-revision "$DRAFT_REV")
fi
COMMAND=(
  "$BIN" serve
  --model "$MODEL"
  --host "$HOST" --allowed-host mac-studio --port "$PORT"
  --max-context "$CTX"
  "${WEIGHTS[@]}" --no-webui --offline
  --verify-rows auto
  "${DRAFT_ARGS[@]}"
  --default-reasoning-effort high
  "${QWEN_SAMPLING[@]}"
  --served-model-name "qwen4-$SLOT"
)
[[ -z "$LORA" ]] || COMMAND+=(--lora "$LORA")
[[ -z "$SHARED" ]] || COMMAND+=(--max-memory "$SHARED_MEMORY")
if [[ -n "$PRINT" ]]; then print_command "${COMMAND[@]}"; exit 0; fi
[[ -x "$BIN" ]] || { echo "splash binary not found: $BIN" >&2; exit 66; }
require_version "$BIN" "${QWEN4_VERSION:-1.8.2}"
bash "$HERE/link-cache.sh"
[[ -z "$VISION" || -f "$MMPROJ" ]] || { echo "missing the vision projector: $MMPROJ" >&2; exit 66; }
refuse_second_model "$PORT" "$SHARED"
[[ -z "$SHARED" ]] || record_shared_server "$PORT"
echo "Qwen4-35B-A3B slot $LABEL${SHARED:+, shared ($SHARED_MEMORY)}, context $CTX, on http://$HOST:$PORT/v1" >&2
exec "${COMMAND[@]}"
