#!/usr/bin/env bash
# Cost of swapping the model on the rig: k2 -> q8h -> k2, measured --reps times. Runs inside the queue, which has
# already stopped the user's server (nothing here touches it). bash 3.2.
#
# Method (per rep n), every step is one run-arm.sh call, so each one boots its own server and stops it at the end:
#   to_q8h_s   run-arm.sh q8h 32768 --scenarios cold --tag swap<n>: seconds from the start of the call (port and
#              memory wait, boot) to the ">>> <name>: pronto." line the RC prints once /v1/models answers.
#              The line is timestamped by polling the call's output file every 0.2 s.
#   cold32k_s  the TTFT of the first cold 32K prompt: ttft_ms of the "cold" row in
#              results/<rc arm>-32768-t1.0-swap<n>.jsonl, which the same call writes.
#   back_k2_s  the same as to_q8h_s for run-arm.sh k2k 32768 --scenarios cold --tag swapk<n> (the return to k2).
#   total_s    the sum of the three.
# The stop of the previous server happens at the end of its run-arm.sh call, before the next one starts, so it is
# part of neither number; the memory wait inside run-arm.sh (wait_mem_free) is part of the boot number, as it would
# be in a real swap. Failed calls leave the field null and the script exits 1 after writing the file.
# Writes results/swap-cost.json: {"reps": [{rep, to_q8h_s, cold32k_s, back_k2_s, total_s}], "median": {...}}.
# Env: SWAP_RUN_ARM (default scripts/run-arm.sh), SWAP_OUT_DIR (default results), SWAP_LOGS_DIR (default logs).
# usage: swap_cost.sh --reps N [--print]
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_ARM="${SWAP_RUN_ARM:-$HERE/scripts/run-arm.sh}"
OUT_DIR="${SWAP_OUT_DIR:-$HERE/results}"
LOGS_DIR="${SWAP_LOGS_DIR:-$HERE/logs}"
REPS=3; PRINT=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --reps) REPS="${2:-}"; shift 2 ;;
    --print) PRINT=1; shift ;;
    *) echo "usage: $0 --reps N [--print]" >&2; exit 64 ;;
  esac
done
[[ "$REPS" =~ ^[1-9][0-9]*$ ]] || { echo "swap_cost: --reps must be a positive integer" >&2; exit 64; }

if [[ -n "$PRINT" ]]; then
  n=1
  while [[ $n -le $REPS ]]; do
    echo "rep $n: bash $RUN_ARM q8h 32768 --scenarios cold --tag swap$n"
    echo "rep $n: bash $RUN_ARM k2k 32768 --scenarios cold --tag swapk$n"
    n=$((n + 1))
  done
  echo "out: $OUT_DIR/swap-cost.json"
  exit 0
fi

now() { python3 -c 'import time; print("%.3f" % time.time())'; }

# time_to_ready <arm> <tag>: runs the arm, prints seconds to the "pronto." line (empty when it never came) and
# writes the exit code of run-arm.sh to $RC_FILE (the function runs in a subshell).
time_to_ready() {
  local arm="$1" tag="$2" log t0 ready="" pid
  mkdir -p "$LOGS_DIR"
  log="$LOGS_DIR/swap-$tag.out"; : > "$log"
  t0="$(now)"
  bash "$RUN_ARM" "$arm" 32768 --scenarios cold --tag "$tag" > "$log" 2>&1 &
  pid=$!
  while kill -0 "$pid" 2>/dev/null; do
    if [[ -z "$ready" ]] && grep -q ': pronto\.' "$log" 2>/dev/null; then ready="$(now)"; fi
    sleep 0.2
  done
  wait "$pid"; echo $? > "$RC_FILE"
  [[ -z "$ready" ]] && grep -q ': pronto\.' "$log" 2>/dev/null && ready="$(now)"
  [[ -n "$ready" ]] && python3 -c 'import sys; print("%.1f" % (float(sys.argv[2]) - float(sys.argv[1])))' "$t0" "$ready"
  return 0
}

mkdir -p "$OUT_DIR"
ROWS="$(mktemp "${TMPDIR:-/tmp}/swap-cost.XXXXXX")"; RC_FILE="$ROWS.rc"
FAIL=0
n=1
while [[ $n -le $REPS ]]; do
  to="$(time_to_ready q8h "swap$n")"; rc1="$(cat "$RC_FILE")"
  cold="$(python3 - "$OUT_DIR" "swap$n" <<'PY'
import glob, json, sys
for path in sorted(glob.glob("%s/*-32768-t*-%s.jsonl" % (sys.argv[1], sys.argv[2]))):
    for line in open(path, encoding="utf-8"):
        row = json.loads(line)
        if row.get("scenario") == "cold" and row.get("ttft_ms") is not None:
            print("%.1f" % (row["ttft_ms"] / 1000.0)); raise SystemExit
PY
)"
  back="$(time_to_ready k2k "swapk$n")"; rc2="$(cat "$RC_FILE")"
  [[ $rc1 -ne 0 || $rc2 -ne 0 || -z "$to" || -z "$back" ]] && FAIL=1
  echo "$n ${to:-null} ${cold:-null} ${back:-null}" >> "$ROWS"
  n=$((n + 1))
done

python3 - "$ROWS" "$OUT_DIR/swap-cost.json" <<'PY'
import json, statistics, sys
reps = []
for line in open(sys.argv[1]):
    n, to, cold, back = line.split()
    f = lambda v: None if v == "null" else float(v)
    to, cold, back = f(to), f(cold), f(back)
    total = round(to + cold + back, 1) if None not in (to, cold, back) else None
    reps.append({"rep": int(n), "to_q8h_s": to, "cold32k_s": cold, "back_k2_s": back, "total_s": total})
med = {}
for key in ("to_q8h_s", "cold32k_s", "back_k2_s", "total_s"):
    xs = [r[key] for r in reps if r[key] is not None]
    med[key] = round(statistics.median(xs), 1) if xs else None
with open(sys.argv[2], "w") as fh:
    json.dump({"reps": reps, "median": med}, fh, indent=1)
    fh.write("\n")
print("swap_cost:", json.dumps(med))
PY
rm -f "$ROWS" "$RC_FILE"
[[ $FAIL -eq 0 ]] || { echo "swap_cost: at least one call failed or never became ready" >&2; exit 1; }
