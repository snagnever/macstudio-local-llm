#!/usr/bin/env bash
# The Neural Engine test of stage 2 of plan-ane.md. ane-bench/build.sh made the program, on the MacBook. bash 3.2 (the rig's).
# usage: ane.sh weights            cut and decode the projections of 3 layers of the pack
#        ane.sh alone              time of each operation with no other work, then the error with the weights of 3 layers
#        ane.sh beside COMMAND...  run the command while the Neural Engine repeats the 5 operations of one layer. Sets the exit code of the command
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CACHE="$HOME/.cache/local-llms" OPT="${ENGINE_ROOT:-$HOME/.local/opt/qwen38}"
WORK="$CACHE/deepseek-1214-sushi-speed-2027-01/ane" PACK="$CACHE/deepseek-1214-sushi-2026-12/stq-1.75bpw"
BENCH="$OPT/ane-bench/ane_bench" DATA="$WORK/dense.safetensors" RESULTS="${RESULTS:-$HERE/../results}"
# Parts of 2048 inputs were the fastest on the M5 Pro. "alone" measures the other sizes on this Mac.
SEGMENT="${ANE_SEGMENT:-2048}" KIND="${ANE_KIND:-fp16}"
export ANE_BENCH_CACHE="$WORK/programs"
mkdir -p "$ANE_BENCH_CACHE"
case "${1:-}" in
  weights)
    python3 "$HERE/ane-bench/cut_weights.py" "$PACK" 5,20,35 > "$WORK/stq.safetensors"
    "$OPT/sushi-v2.0.0/bento" dequant --in "$WORK/stq.safetensors" --out "$DATA" --dtype f32 ;;
  alone)
    OUT="$RESULTS/ane-alone.jsonl"; : > "$OUT"
    "$BENCH" --data "$DATA" --layers 5 --segment "$SEGMENT" --count 20 | tee -a "$OUT"
    for segment in 0 4096 2560 1280 1024; do
      "$BENCH" --data "$DATA" --layers 5 --ops wq_a,wo_b,shared --kinds fp16,int8 --tokens 4096 --segment "$segment" --count 10 | tee -a "$OUT"
    done
    "$BENCH" --data "$DATA" --layers 20,35 --segment "$SEGMENT" --tokens 4096 --kinds fp16,int8 --count 10 | tee -a "$OUT" ;;
  beside)
    shift; GO="$WORK/go-${NAME:?}"; rm -f "${GO:?}" "$GO.ready"
    "$BENCH" --data "$DATA" --layers 5 --segment "$SEGMENT" --kinds "$KIND" --tokens 4096 --count 5 --seconds 600 --start-file "$GO" > "$RESULTS/ane-$NAME.jsonl" &
    WORKER=$!; trap 'kill "$WORKER" 2>/dev/null || true; rm -f "${GO:?}" "$GO.ready"' EXIT
    while [[ ! -e "$GO.ready" ]]; do kill -0 "$WORKER" || exit 1; sleep 0.1; done
    touch "$GO"
    code=0; "$@" || code=$?
    kill -0 "$WORKER" || { echo "ane.sh: the work of the Neural Engine stopped before the command" >&2; exit 1; }
    exit "$code" ;;
  *) sed -n '3,5p' "$0" >&2; exit 64 ;;
esac
