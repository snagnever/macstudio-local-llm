#!/usr/bin/env bash
# Gate of phase a: the smoke answered the needle at effort high and check-lora.sh found the adapter. A failure creates
# logs/STOP, so the queue ends after this line.
# usage: gate.sh <hvh|hch|qkh>      GATE_DIR: the campaign folder (the tests replace it)
set -uo pipefail
cd "${GATE_DIR:-$(dirname "${BASH_SOURCE[0]}")/..}" || exit 1
ARM="${1:?usage: $0 <arm>}"
case "$ARM" in hvh) RC_ARM=hvk ;; hch) RC_ARM=hck ;; qkh) RC_ARM=q8k ;; *) echo "gate: unknown arm: $ARM" >&2; exit 64 ;; esac
fail() { echo "gate: $ARM: $*" >&2; mkdir -p logs; touch logs/STOP; exit 1; }
for line in smoke lora; do
  [[ "$(cat "logs/done/a-$line-$ARM" 2>/dev/null)" == 0 ]] || fail "line a-$line-$ARM failed"
done
python3 -c 'import json, sys
rows = [json.loads(x) for x in open(sys.argv[1]) if x.strip()]
sys.exit(not rows or not all(r.get("correct") for r in rows))' "results/$RC_ARM-32768-t1.0-smoke.jsonl" || fail "wrong smoke answer"
grep -ao "effort [^·]*" "logs/$RC_ARM-32768-t1.0-smoke-boot.log" \
  | awk '$NF != "high" {bad=1} END {exit (bad || NR == 0)}' || fail "wrong effort"
echo "gate: $ARM ok"
