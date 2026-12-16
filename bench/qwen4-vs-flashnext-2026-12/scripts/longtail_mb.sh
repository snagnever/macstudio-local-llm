#!/usr/bin/env bash
# Stage P, split run (user decision, 2026-12-16): the MacBook side. Harbor and the task containers run here; the
# Studio serves the model (run-longtail-split.sh) and runs the memory guard. Self-contained, so it runs from a
# copy on the MacBook. bash 3.2. It only opens SSH from the MacBook to the Studio.
# usage: longtail_mb.sh <studio ssh target> <job> [--dry-run]
#   1. Checks harbor 0.8.0, Docker and python3 on the MacBook.
#   2. Opens one SSH master connection to the Studio (control socket) with a tunnel
#      127.0.0.1:MB_PORT (18585) -> Studio 127.0.0.1:8585. Every later Studio command reuses that connection.
#   3. Waits for the Studio's split/<job>/ready (up to MB_READY_WAIT_S, 7200), touching split/<job>/hb each poll.
#   4. Runs the harbor command of split/<job>/harbor.args with OPENAI_API_BASE on the tunnel, jobs in MB_JOBS.
#   5. While harbor runs, every MB_POLL_S (5) seconds: touch hb, read abort and the guard trip file. On abort or
#      trip, or when the Studio does not answer for MB_LOST_S (60) seconds: SIGINT to harbor, SIGTERM after
#      MB_TERM_AFTER_S (30), copy what exists to the Studio, write mb-state "stopped <reason>", exit 3.
#   6. Infrastructure failures (any exception but AgentTimeoutError, ContextLengthExceededError,
#      OutputLengthExceededError) run once more, in job <job>-retry, under the same watch.
#   7. Copies the job folders to the Studio's logs/longtail-runs/, then writes mb-state "done rc=N".
# --dry-run: steps 1 and 2, then checks the tunnel (/health, /v1/models of whatever serves 8585), the round
#   trip, a write and read in the Studio's split folder, the cached task images (no pull), and prints the harbor
#   command the Studio side would write. No model swap, no harbor run, no image pull. Exit 0 when all pass.
# Env: STUDIO_CAMPAIGN (campaign folder on the Studio), MB_PORT, MB_JOBS (~/longtail-split/jobs), SPLIT_SSH (ssh).
# Exit: 64 usage, 69 a check failed, 3 stopped (abort, trip, Studio lost) or the Studio never got ready,
#   else harbor's code.
set -uo pipefail
# Appended, not prepended: the caller's PATH wins (the tests put fakes first).
export PATH="$PATH:$HOME/.local/bin:/Applications/Docker.app/Contents/Resources/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
TARGET="${1:-}"; JOB="${2:-}"; DRY=0
[[ "${3:-}" == --dry-run ]] && DRY=1
[[ -n "$TARGET" && -n "$JOB" ]] || { echo "usage: longtail_mb.sh <studio ssh target> <job> [--dry-run]" >&2; exit 64; }
CAMP="${STUDIO_CAMPAIGN:-/Users/vitor/LocalProjects/macstudio-local-llm-q4vfn/bench/qwen4-vs-flashnext-2026-12}"
RDV="$CAMP/logs/longtail/split/$JOB"; TRIP="$CAMP/logs/longtail/GUARD-TRIP-$JOB"
PORT="${MB_PORT:-18585}"; JOBS="${MB_JOBS:-$HOME/longtail-split/jobs}"; SSH="${SPLIT_SSH:-ssh}"
POLL="${MB_POLL_S:-5}"; LOST="${MB_LOST_S:-60}"; TERM_AFTER="${MB_TERM_AFTER_S:-30}"; READY_WAIT="${MB_READY_WAIT_S:-7200}"
MODEL_FAILURES="AgentTimeoutError ContextLengthExceededError OutputLengthExceededError"
SOCK="$(mktemp -d /tmp/ltmb.XXXXXX)/ctl"
HPID=""; STOPPED=0
say() { echo "$(date '+%F %T') mb: $*"; }
rcmd() { "$SSH" -S "$SOCK" -o BatchMode=yes "$TARGET" "$1"; }

cleanup() {
  [[ -n "$HPID" ]] && kill -0 "$HPID" 2>/dev/null && stop_harbor "the MacBook script ended"
  "$SSH" -S "$SOCK" -O exit "$TARGET" > /dev/null 2>&1
  rm -rf "$(dirname "$SOCK")"
}
trap cleanup EXIT
trap 'exit 3' INT TERM HUP

# 1. Local checks.
fail=0
hv="$(harbor --version 2>/dev/null | head -1)"
case "$hv" in *0.8.0*) say "harbor $hv" ;; *) say "FAIL harbor 0.8.0 needed, found '${hv:-none}'"; fail=1 ;; esac
docker info > /dev/null 2>&1 && say "docker $(docker version -f '{{.Server.Version}}' 2>/dev/null), VM $(docker info -f '{{.MemTotal}}' 2>/dev/null) bytes" \
  || { say "FAIL docker does not answer"; fail=1; }
command -v python3 > /dev/null || { say "FAIL python3 missing"; fail=1; }
say "disk free: $(df -g "$HOME" | awk 'NR==2{print $4}') GB"
[[ "$fail" == 0 ]] || exit 69

# 2. SSH master connection with the tunnel.
master() {  # open the SSH master connection with the tunnel
  "$SSH" -M -S "$SOCK" -fN -o BatchMode=yes -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=4 \
    -L "127.0.0.1:$PORT:127.0.0.1:8585" "$TARGET"
}
master || { say "FAIL ssh to $TARGET (tunnel on $PORT)"; exit 69; }
rcmd "test -d '$CAMP'" || { say "FAIL $CAMP does not exist on the Studio"; exit 69; }
say "tunnel 127.0.0.1:$PORT -> $TARGET:8585"

if [[ "$DRY" == 1 ]]; then
  t0=$(python3 -c 'import time;print(time.time())'); rcmd true
  say "round trip over the master connection: $(python3 -c "import time;print(round((time.time()-$t0)*1000))") ms"
  probe="$CAMP/logs/longtail/split/dry-run-$$"
  if rcmd "mkdir -p '$probe' && echo ok > '$probe/hb' && cat '$probe/hb' && rm -rf '$probe'" | grep -q ok; then
    say "write and read in the Studio split folder: ok"
  else say "FAIL write and read in $probe"; fail=1; fi
  if curl -sf -m 10 "http://127.0.0.1:$PORT/health" > /dev/null; then
    say "tunnel /health: ok; /v1/models: $(curl -s -m 10 "http://127.0.0.1:$PORT/v1/models" | python3 -c 'import json,sys; print([m["id"] for m in json.load(sys.stdin)["data"]])' 2>&1)"
  else say "FAIL no answer on the tunnel (http://127.0.0.1:$PORT/health)"; fail=1; fi
  ids="$(rcmd "grep -v '^[[:space:]]*#' '$CAMP/results/longtail/smoke.ids' | awk 'NF{print \$1}'")"
  for t in $ids; do
    n="$(docker image ls --format '{{.Repository}}' 2>/dev/null | grep -c "swerebenchv2/$t\$")"
    say "image of $t on the MacBook: $([[ "$n" -gt 0 ]] && echo cached || echo 'not cached (harbor pulls it at the start)')"
  done
  hc="$(rcmd "cd '$CAMP' && LONGTAIL_JOBS='$JOBS' bash scripts/run-longtail.sh --args k2k '$JOB' results/longtail/smoke.ids '<MODEL_ID>'" | tr '\n' ' ')"
  case "$hc" in "harbor run "*) say "harbor command the Studio would write: $hc" ;; *) say "FAIL the Studio did not print the harbor command"; fail=1 ;; esac
  say "DRY-RUN: $([[ "$fail" == 0 ]] && echo ok || echo FAILED)"
  [[ "$fail" == 0 ]] && exit 0 || exit 69
fi

poll() {  # poll: touch hb, print ABORT and TRIP flags; non-zero when the Studio does not answer
  # The master connection carries the tunnel: open it again when it dropped.
  "$SSH" -S "$SOCK" -O check "$TARGET" > /dev/null 2>&1 || { say "SSH master connection down: opening it again"; master || return 1; }
  rcmd "mkdir -p '$RDV' && touch '$RDV/hb'; test -e '$RDV/abort' && echo ABORT; test -e '$TRIP' && echo TRIP; true"
}

state() { rcmd "echo '$1' > '$RDV/mb-state'" || say "could not write mb-state '$1'"; }

copy_back() {  # copy the job folders that exist to the Studio
  local d have=""
  for d in "$JOB" "$JOB-retry"; do [[ -d "$JOBS/$d" ]] && have="$have $d"; done
  [[ -z "$have" ]] && return 0
  # shellcheck disable=SC2086
  tar -C "$JOBS" -cf - $have | rcmd "mkdir -p '$CAMP/logs/longtail-runs' && tar -C '$CAMP/logs/longtail-runs' -xf -" \
    && say "copied$have to the Studio" || say "FAIL copy of$have to the Studio"
}

stop_harbor() {  # stop_harbor <reason>: SIGINT, SIGTERM after TERM_AFTER seconds
  local reason="$1" kids i
  say "stopping harbor: $reason"
  kids="$(pgrep -P "$HPID" 2>/dev/null)"
  # shellcheck disable=SC2086
  kill -INT $kids "$HPID" 2>/dev/null
  for i in $(seq 1 "$TERM_AFTER"); do kill -0 "$HPID" 2>/dev/null || break; sleep 1; done
  if kill -0 "$HPID" 2>/dev/null; then
    say "harbor still runs after SIGINT: SIGTERM"
    kids="$(pgrep -P "$HPID" 2>/dev/null)"
    # shellcheck disable=SC2086
    kill -TERM $kids "$HPID" 2>/dev/null
    for i in $(seq 1 30); do kill -0 "$HPID" 2>/dev/null || break; sleep 1; done
  fi
  wait "$HPID" 2>/dev/null; HPID=""; STOPPED=1
  copy_back; state "stopped $reason"
}

watch_harbor() {  # watch_harbor <args...>: run harbor in the background and watch the Studio; harbor's code or 3
  local out lost=0
  if command -v caffeinate > /dev/null; then caffeinate -i "$@" & else "$@" & fi
  HPID=$!
  while kill -0 "$HPID" 2>/dev/null; do
    if out="$(poll)"; then
      lost=0
      case "$out" in *TRIP*) stop_harbor "the Studio guard tripped"; return 3 ;; *ABORT*) stop_harbor "the Studio wrote abort"; return 3 ;; esac
    else
      lost=$((lost + POLL))
      [[ "$lost" -ge "$LOST" ]] && { stop_harbor "the Studio did not answer for ${lost}s"; return 3; }
    fi
    sleep "$POLL"
  done
  wait "$HPID"; local rc=$?; HPID=""; return "$rc"
}

infra_failures() {  # infra_failures <job dir>
  python3 - "$1" "$MODEL_FAILURES" <<'PY'
import glob, json, sys
from pathlib import Path
model = set(sys.argv[2].split())
for f in glob.glob(sys.argv[1] + "/*/result.json"):
    d = json.loads(Path(f).read_text())
    e = (d.get("exception_info") or {}).get("exception_type")
    if e and e not in model:
        print(d["task_name"].split("/")[-1])
PY
}

# 3. Wait for the Studio.
say "waiting for $RDV/ready (up to ${READY_WAIT}s)"
t0=$(date +%s); lost=0
while true; do
  if out="$(poll)"; then
    lost=0
    case "$out" in *ABORT*) say "the Studio wrote abort before ready: $(rcmd "cat '$RDV/abort'")"; exit 3 ;; esac
    rcmd "test -f '$RDV/ready' && test -f '$RDV/harbor.args'" && break
  else
    lost=$((lost + POLL)); [[ "$lost" -ge "$LOST" ]] && { say "the Studio did not answer for ${lost}s"; exit 3; }
  fi
  [[ $(( $(date +%s) - t0 )) -ge "$READY_WAIT" ]] && { say "the Studio was not ready in ${READY_WAIT}s"; exit 3; }
  sleep "$POLL"
done
say "Studio ready: $(rcmd "cat '$RDV/ready'")"

# 4. The harbor command, with the MacBook jobs folder and the tunnel.
CMD=()
while IFS= read -r w; do [[ "$w" == __MB_JOBS__ ]] && w="$JOBS"; CMD+=("$w"); done < <(rcmd "cat '$RDV/harbor.args'")
[[ "${#CMD[@]}" -gt 10 && "${CMD[0]}" == harbor ]] || { say "FAIL bad harbor.args"; state "stopped bad harbor.args"; exit 69; }
MODEL="$(printf '%s\n' "${CMD[@]}" | awk 'p{print; exit} $0=="--model"{p=1}')"; MODEL="${MODEL#openai/}"
curl -s -m 20 "http://127.0.0.1:$PORT/v1/models" | grep -qF "\"$MODEL\"" \
  || { say "FAIL the tunnel does not serve $MODEL"; state "stopped the tunnel does not serve the model"; exit 69; }
mkdir -p "$JOBS"
export OPENAI_API_BASE="http://127.0.0.1:$PORT/v1" OPENAI_API_KEY=local DOCKER_DEFAULT_PLATFORM=linux/amd64
state "running $(date '+%F %T')"
say "harbor: ${CMD[*]}"
watch_harbor "${CMD[@]}"; rc=$?
[[ "$STOPPED" == 1 ]] && exit 3

# 6. Infrastructure failures run once more.
RETRY="$(infra_failures "$JOBS/$JOB")"
if [[ -n "$RETRY" ]]; then
  say "infrastructure failures run once more: $(echo $RETRY)"
  R=(); skip=0
  for w in "${CMD[@]}"; do
    [[ "$skip" == 1 ]] && { skip=0; continue; }
    [[ "$w" == -i ]] && { skip=1; continue; }
    R+=("$w")
  done
  for i in "${!R[@]}"; do [[ "${R[$i]}" == --job-name ]] && R[$((i + 1))]="$JOB-retry"; done
  for t in $RETRY; do R+=(-i "longtail-swe/$t"); done
  watch_harbor "${R[@]}"
  [[ "$STOPPED" == 1 ]] && exit 3
fi

# 7. Results to the Studio, then done.
copy_back
state "done rc=$rc"
say "done rc=$rc"
exit "$rc"
