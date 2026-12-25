#!/usr/bin/env bash
# Start the Qwen3.8-Flash-Next rollback driver: Swift 1.5 (Dankpaws MLX-4.7bpw) on mlx-serve 26.10.3.
# Since 2026-11-12 the daily driver is serve-flashnext-splash.sh (Splash, port 8585; release 1.8.2 since 2026-12-17,
# bench/flashnext-ngram-q8-2026-12); this script was the daily driver from 2026-10-11 to 2026-11-12.
# Promoted by bench/swift15-flashnext-2026-10 (2026-10-11): same quality as the iQ-MLX-4.7bpw pack, 2-3x less
# thinking time. The iQ-MLX pack was deleted from the rig on 2026-12-23. The weights are in ~/rig-drivers
# (docs/official-drivers.md); to use another pack, set FLASHNEXT_MODEL=<folder>.
# Runtime 26.10.3 since 2026-10-24 (bench/stack-updates-2026-10, Task 1): T_turno 1.00/1.02/0.93 x 26.10.1 at
# 32K/128K/256K, tool calls 20/20. It applies frequency_penalty (#912): clients that send 1 get degenerate
# final answers, so send 0. Rollback to 26.10.1: FLASHNEXT_ROLLBACK_VERSION=26.10.1 and
# FLASHNEXT_ROLLBACK_BIN=$HOME/.local/opt/qwen38/mlx-serve-v26.10.1/mlx-serve
# Profiles (the configs measured in bench/qwen38-flashnext-daily-driver-2026-09):
#   daily  (default) 262144 tokens (native maximum), unquantized KV, MTP, prefix cache 16GB RAM / 100GB disk / 64 entries
#                    T_turno 7.9 s at 32K, 8.6 s at 128K (bench/swift15-flashnext-2026-10); 11.1 s at 256K,
#                    min free 0.01 GB, needles 26/28 over two campaigns (bench/flashnext-next-steps-2026-10, Tasks 2 and 13)
#   512k             524288 tokens via YaRN 2.0 + 4-bit KV; memory at the edge, close heavy apps first
#                    measured with Swift 1.5 in bench/flashnext-next-steps-2026-10 (Task 2, 3 reps): T_turno 13.3 s,
#                    min free 0.01 GB, needles 13/13; 8-bit KV refused some prefills at 512K (PrefillDoesNotFit)
#   256k             262144 tokens for two long sessions at once: prefix cache cut to 4GB RAM (SSD restores cost
#                    ~1 s per warm turn); measured in bench/flashnext-concurrency-2026-10 (Etapa 1b, w1c2m4).
#                    With the daily 16GB cache a second 256K prompt gets PrefillDoesNotFit.
# Concurrency: mlx-serve 26.10.1 batches decode at its default --max-concurrent 1, so two Claude Code sessions
#   already share the driver; each runs at about half the solo decode speed (bench/flashnext-concurrency-2026-10).
# --context 256k is the daily profile, and --context 512k the 512k profile. There is no 1m profile.
# Effort: mlx-serve has no default effort. The client sends it (xhigh in the measurements).
# Overrides: FLASHNEXT_ROLLBACK_BIN, FLASHNEXT_ROLLBACK_HOST (default 0.0.0.0), FLASHNEXT_ROLLBACK_PORT (default 11234),
#            FLASHNEXT_ROLLBACK_CONTEXT, FLASHNEXT_ROLLBACK_VERSION (another mlx-serve version, or any), FLASHNEXT_MODEL,
#            FLASHNEXT_MAX_CONCURRENT (opt-in --max-concurrent; no measured effect on 26.10.1; 512k forces 1).
#            Older names: FLASHNEXT_BIN, FLASHNEXT_HOST, FLASHNEXT_PORT.
#            Add --print to show the command without starting.
# Exit 64: unknown argument; 65: another mlx-serve version; 66: no binary or no model; 69: the port is in use or
#      another model server runs.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/rig-drivers/lib.sh"

USAGE="$0 [daily|256k|512k] [--context 256k|512k] [--print]"
PRINT=""
profile_of() {  # the profile of a --context value
  case "$1" in
    256k) echo daily ;;
    512k) echo 512k ;;
    *) echo "the rollback driver has no context $1 (use 256k or 512k)" >&2; exit 64 ;;
  esac
}
PROFILE="$(profile_of "${FLASHNEXT_ROLLBACK_CONTEXT:-256k}")"
while [[ $# -gt 0 ]]; do
  case "$1" in
    daily|256k|512k) PROFILE="$1" ;;
    --context) [[ $# -gt 1 ]] || usage; PROFILE="$(profile_of "$2")"; shift ;;
    --print) PRINT=1 ;;
    *) usage ;;
  esac
  shift
done

BIN="${FLASHNEXT_ROLLBACK_BIN:-${FLASHNEXT_BIN:-$HOME/.local/opt/qwen38/mlx-serve-v26.10.3/mlx-serve}}"
MODEL="${FLASHNEXT_MODEL:-${RIG_DRIVERS_ROOT:-$HOME/rig-drivers}/flashnext/weights/Dankpaws-Swift1.5-Qwen3.8-Flash-Next-MLX-4.7bpw-13839b7191e0973ff9fea58232267c395b76c6c0}"
HOST="${FLASHNEXT_ROLLBACK_HOST:-${FLASHNEXT_HOST:-0.0.0.0}}"
PORT="${FLASHNEXT_ROLLBACK_PORT:-${FLASHNEXT_PORT:-11234}}"
MAX_CONCURRENT="${FLASHNEXT_MAX_CONCURRENT:-}"
PREFIX_CACHE_MEM=16GB
case "$PROFILE" in
  256k) PREFIX_CACHE_MEM=4GB; MAX_CONCURRENT=2 ;;
  512k) MAX_CONCURRENT=1 ;;
esac

COMMAND=(
  "$BIN"
  --model "$MODEL"
  --serve --host "$HOST" --port "$PORT"
  --metrics
  --mtp
  --temp 1.0 --top-p 0.95 --top-k 20
  --ssm-checkpoint-max 16
  --prefix-cache-mem "$PREFIX_CACHE_MEM" --prefix-cache-disk 100GB --prefix-cache-entries 64
)

case "$PROFILE" in
  daily)
    COMMAND+=(--ctx-size 262144)
    ;;
  256k)
    COMMAND+=(--ctx-size 262144)
    ;;
  512k)
    COMMAND+=(
      --ctx-size 524288
      --kv-quant 4
      --config-overrides '{"text_config":{"rope_parameters":{"rope_type":"yarn","factor":2.0,"original_max_position_embeddings":262144},"max_position_embeddings":524288}}'
    )
    ;;
esac
[[ -n "$MAX_CONCURRENT" ]] && COMMAND+=(--max-concurrent "$MAX_CONCURRENT")

[[ "$PROFILE" != 512k ]] || set_context 512k 524288 yarn  # only for its warning
if [[ -n "$PRINT" ]]; then
  print_command "${COMMAND[@]}"
  exit 0
fi

[[ -x "$BIN" ]] || { echo "mlx-serve binary not found: $BIN" >&2; exit 66; }
[[ -f "$MODEL/config.json" ]] || { echo "model not found: $MODEL" >&2; exit 66; }
require_version "$BIN" "${FLASHNEXT_ROLLBACK_VERSION:-26.10.3}"
refuse_second_model "$PORT"
if [[ "$PROFILE" == "512k" ]]; then
  echo "512k profile: memory runs at the edge (min free ~0.01-0.05 GB measured). Close heavy apps." >&2
fi
echo "Flash-Next daily driver ($PROFILE) on http://$HOST:$PORT/v1" >&2
exec "${COMMAND[@]}"
