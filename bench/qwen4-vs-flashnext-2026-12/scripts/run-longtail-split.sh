#!/usr/bin/env bash
# Stage P, split run (user decision, 2026-12-16): the Studio serves the model, harbor and the containers run on
# the MacBook (longtail_mb.sh). This is the Studio side. bash 3.2.
# usage: run-longtail-split.sh <q6h|k2k> <job> <ids file> [--print]
#   Serves the arm with run-arm.sh (ARM_SPLASH_TAG=1.8.2, profile agente, context 262144), like run-longtail.sh,
#   and calls itself in inner mode inside it. The queue line (queue-p2.txt) runs this script.
#   --print  print the run-arm.sh command and the harbor command, and exit 0
# Inner mode (run-arm.sh --exec): run-longtail-split.sh --inner <arm> <job> <ids file>; needs BASE_URL, MODEL_ID.
#   1. Writes the harbor command for the MacBook to logs/longtail/split/<job>/harbor.args (run-longtail.sh --args,
#      jobs folder __MB_JOBS__).
#   2. server_smoke.py once per job (results/longtail/smoke-<job>.json); a failed smoke exits 3.
#   3. longtail_guard.sh in the background, trip file logs/longtail/GUARD-TRIP-<job> (Studio memory and disk).
#   4. Writes split/<job>/ready, then waits (wait mode below) for the MacBook.
#   5. When the MacBook reports "done", longtail_report.py --job writes results/longtail/<job>.json.
# Wait mode: run-longtail-split.sh --wait <job> <n tasks>. Every SPLIT_POLL_S (5) seconds:
#   - guard trip file present: write split/<job>/abort, wait up to SPLIT_STOP_WAIT_S (180) for the MacBook to
#     report "stopped" or "done", exit 3;
#   - mb-state "done rc=N": exit 0 (harbor's code is in mb-state);
#   - mb-state "stopped ...": the MacBook stopped harbor on its own, exit 3;
#   - no heartbeat (split/<job>/hb) SPLIT_START_WAIT_S (1800) after ready, a heartbeat older than SPLIT_HB_MAX_S
#     (300), or more than SPLIT_MAX_S (n tasks x 7200 + 3600) after ready: write abort, exit 3.
#   Every exit other than "done" writes abort, so the MacBook stops harbor.
# Rendezvous folder logs/longtail/split/<job>/: harbor.args, ready, abort (Studio); hb, mb-state (MacBook).
# The MacBook copies its job folders to logs/longtail-runs/ before it writes "done".
# Exit: 64 usage, 3 smoke failed, guard tripped or the MacBook was lost, else 0.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SPLIT="${SPLIT_DIR:-$HERE/logs/longtail/split}"
POLL="${SPLIT_POLL_S:-5}"; START_WAIT="${SPLIT_START_WAIT_S:-1800}"; HB_MAX="${SPLIT_HB_MAX_S:-300}"
STOP_WAIT="${SPLIT_STOP_WAIT_S:-180}"

ids_of() { grep -v '^[[:space:]]*#' "$1" | awk 'NF{print $1}'; }
mtime() { stat -f %m "$1" 2>/dev/null || echo 0; }
say() { echo "$(date '+%F %T') split: $*"; }

abort() {  # abort <reason>: tell the MacBook to stop harbor
  [[ -e "$RDV/abort" ]] || { echo "$(date '+%F %T') $1" > "$RDV/abort"; say "abort: $1"; }
}

wait_stopped() {  # after an abort: give the MacBook STOP_WAIT seconds to stop harbor and report
  local t0; t0=$(date +%s)
  while [[ $(( $(date +%s) - t0 )) -lt "$STOP_WAIT" ]]; do
    case "$(cat "$RDV/mb-state" 2>/dev/null)" in stopped*|done*) say "MacBook: $(cat "$RDV/mb-state")"; return 0 ;; esac
    sleep "$POLL"
  done
  say "the MacBook did not report a stop in ${STOP_WAIT}s"; return 1
}

wait_macbook() {  # wait_macbook <job> <n tasks>
  local job="$1" n="$2" t0 now st max
  RDV="$SPLIT/$job"; TRIP="${SPLIT_TRIP:-$HERE/logs/longtail/GUARD-TRIP-$job}"
  max="${SPLIT_MAX_S:-$(( n * 7200 + 3600 ))}"
  t0=$(mtime "$RDV/ready"); [[ "$t0" == 0 ]] && t0=$(date +%s)
  say "waiting for the MacBook (job $job, $n tasks, cap ${max}s)"
  while true; do
    now=$(date +%s); st="$(cat "$RDV/mb-state" 2>/dev/null)"
    if [[ -f "$TRIP" ]]; then
      abort "guard: $(cat "$TRIP")"; wait_stopped; return 3
    fi
    case "$st" in
      done*) say "MacBook: $st"; return 0 ;;
      stopped*) say "MacBook: $st"; abort "the MacBook stopped harbor"; return 3 ;;
    esac
    if [[ ! -f "$RDV/hb" ]]; then
      [[ $(( now - t0 )) -ge "$START_WAIT" ]] && { abort "no heartbeat from the MacBook in ${START_WAIT}s"; return 3; }
    elif [[ $(( now - $(mtime "$RDV/hb") )) -ge "$HB_MAX" ]]; then
      abort "the MacBook heartbeat is older than ${HB_MAX}s"; wait_stopped; return 3
    fi
    [[ $(( now - t0 )) -ge "$max" ]] && { abort "time cap of ${max}s"; wait_stopped; return 3; }
    sleep "$POLL"
  done
}

if [[ "${1:-}" == --wait ]]; then
  [[ $# -eq 3 ]] || { echo "usage: run-longtail-split.sh --wait <job> <n tasks>" >&2; exit 64; }
  wait_macbook "$2" "$3"; exit $?
fi

if [[ "${1:-}" == --inner ]]; then
  ARM="${2:?}"; JOB="${3:?}"; IDS="${4:?}"
  : "${BASE_URL:?run-longtail-split --inner needs BASE_URL}" "${MODEL_ID:?run-longtail-split --inner needs MODEL_ID}"
  export CAMPAIGN="$HERE"
  RDV="$SPLIT/$JOB"; mkdir -p "$RDV" "$HERE/results/longtail" "$HERE/logs/longtail"
  rm -f "$RDV/ready" "$RDV/abort" "$RDV/hb"
  # A finished or stopped MacBook run of an earlier start must not end this one.
  [[ -f "$RDV/mb-state" ]] && mv "$RDV/mb-state" "$RDV/mb-state.$(date +%s)"
  LONGTAIL_JOBS=__MB_JOBS__ bash "$HERE/scripts/run-longtail.sh" --args "$ARM" "$JOB" "$IDS" "$MODEL_ID" > "$RDV/harbor.args" \
    || { echo "run-longtail-split: cannot write harbor.args"; exit 64; }
  trap '[[ -n "${GPID:-}" ]] && kill "$GPID" 2>/dev/null; [[ -f "$RDV/mb-state" ]] && grep -q "^done" "$RDV/mb-state" || abort "the Studio side ended"' EXIT
  SMOKE="$HERE/results/longtail/smoke-$JOB.json"
  if [[ ! -f "$SMOKE" ]] || ! python3 -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))["passed"] else 1)' "$SMOKE"; then
    python3 "$HERE/scripts/server_smoke.py" --base-url "$BASE_URL" --model "$MODEL_ID" --out "$SMOKE" \
      || { echo "run-longtail-split: server smoke failed ($SMOKE)"; exit 3; }
  fi
  TRIPF="$HERE/logs/longtail/GUARD-TRIP-$JOB"; rm -f "$TRIPF"
  bash "$HERE/scripts/longtail_guard.sh" "$HERE/logs/longtail/guard-$JOB.jsonl" "$TRIPF" &
  GPID=$!
  echo "$(date '+%F %T') model=$MODEL_ID studio_port=${BASE_URL##*:}" > "$RDV/ready"
  wait_macbook "$JOB" "$(ids_of "$IDS" | wc -l | tr -d ' ')"; rc=$?
  [[ "$rc" != 0 ]] && exit "$rc"
  python3 "$HERE/scripts/longtail_report.py" --job "$JOB" || true
  hrc="$(sed -nE 's/^done rc=([0-9]+).*/\1/p' "$RDV/mb-state")"
  exit "${hrc:-0}"
fi

ARM="${1:-}"; JOB="${2:-}"; IDS="${3:-}"; PRINT=0
[[ "${4:-}" == --print ]] && PRINT=1
case "$ARM" in q6h|k2k) ;; *) ARM="" ;; esac
[[ -n "$ARM" && -n "$JOB" && -f "$IDS" ]] || { echo "usage: run-longtail-split.sh <q6h|k2k> <job> <ids file> [--print]" >&2; exit 64; }
IDS="$(cd "$(dirname "$IDS")" && pwd)/$(basename "$IDS")"
INNER="bash \"\$CAMPAIGN/scripts/run-longtail-split.sh\" --inner $ARM $JOB \"$IDS\""
if [[ "$PRINT" == 1 ]]; then
  echo "run-arm: ARM_SPLASH_TAG=1.8.2 PROFILE=agente bash $HERE/scripts/run-arm.sh $ARM 262144 --tag $JOB --exec '$INNER'"
  echo "harbor (MacBook): $(LONGTAIL_JOBS=__MB_JOBS__ bash "$HERE/scripts/run-longtail.sh" --args "$ARM" "$JOB" "$IDS" '<MODEL_ID>' | tr '\n' ' ')"
  exit 0
fi
ARM_SPLASH_TAG=1.8.2 PROFILE=agente exec bash "$HERE/scripts/run-arm.sh" "$ARM" 262144 --tag "$JOB" --exec "$INNER"
