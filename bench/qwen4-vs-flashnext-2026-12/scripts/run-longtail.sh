#!/usr/bin/env bash
# Stage P (user request, 2026-12-15): Longtail-SWE on an arm served by Splash 1.8.2, with Docker on the rig. bash 3.2.
# usage: run-longtail.sh <q6h|k2k> <job> <ids file> [--print]
#   Serves the arm with run-arm.sh (ARM_SPLASH_TAG=1.8.2, profile agente, context 262144, the arm's effort) and
#   runs harbor inside it with the protocol of stage M's Terminal-Bench: terminus-2, -n 1, one attempt, the agent
#   timeout of the dataset (multiplier 1.0), interleaved thinking, and the arm's provider sampling as agent kwargs.
#   The dataset is pinned by its hash; --no-delete keeps the task images (the triage pulled them).
#   <ids file>: one instance_id per line (# comments allowed); the job runs those tasks only.
#   --print  print the harbor command and exit 0
# Args mode: run-longtail.sh --args <arm> <job> <ids file> <model id> prints the harbor command, one word per line
#   (run-longtail-split.sh writes it for the MacBook). LONGTAIL_JOBS replaces the jobs folder.
# Inner mode, which run-arm.sh --exec calls: run-longtail.sh --inner <arm> <job> <ids file>; needs BASE_URL, MODEL_ID.
#   1. server_smoke.py once per job folder (results/longtail/smoke-<job>.json); a failed smoke exits 3.
#   2. longtail_guard.sh in the background (free memory < 8 GB twice in a row, or free disk < 300 GB: STOP).
#   3. harbor run, or harbor jobs resume when the job folder already holds a config.json.
#   4. Infrastructure failures run once more, in job <job>-retry: every trial whose exception is not a model
#      failure (AgentTimeoutError, ContextLengthExceededError, OutputLengthExceededError). A timeout of the agent
#      counts as a failure and does not run again.
#   5. longtail_report.py --job writes results/longtail/<job>.json.
# Output: logs/longtail-runs/<job>/ (harbor, gitignored) and results/longtail/.
# Exit: 64 usage, 69 Docker or the server did not come up, 3 smoke failed or guard tripped, else harbor's code.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=profiles.sh
source "$HERE/scripts/profiles.sh"
export PATH="$HOME/.local/bin:/Applications/Docker.app/Contents/Resources/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
JOBS="${LONGTAIL_JOBS:-$HERE/logs/longtail-runs}"
DATASET="longtail-swe/longtail-swe@sha256:ae541b836c71a9140dc904ffa5fb0404698c5d39b703d3f77f62e37b1ec72a41"
MODEL_FAILURES="AgentTimeoutError ContextLengthExceededError OutputLengthExceededError"

pack_of() { case "$1" in q6h) echo q6 ;; k2k) echo k2 ;; *) return 1 ;; esac; }
ids_of() { grep -v '^[[:space:]]*#' "$1" | awk 'NF{print $1}'; }

harbor_cmd() {  # harbor_cmd <arm> <job> <ids file> <model id>: the harbor run command, one word per line
  local arm="$1" job="$2" ids="$3" model="$4" pack t
  pack="$(pack_of "$arm")" || return 64
  _profile_load "$pack" agente || return 64
  printf '%s\n' harbor run -d "$DATASET" --agent terminus-2 --model "openai/$model" \
    --env docker -n 1 -y --quiet --no-delete --agent-timeout-multiplier 1.0 \
    --ak "reasoning_effort=$P_EFFORT" --ak "temperature=$P_TEMP" --ak interleaved_thinking=true \
    --ak "llm_call_kwargs={\"top_p\":$P_TOP_P,\"extra_body\":{\"top_k\":$P_TOP_K,\"min_p\":$P_MIN_P,\"presence_penalty\":$P_PRES,\"repetition_penalty\":$P_REP}}" \
    --jobs-dir "$JOBS" --job-name "$job"
  for t in $(ids_of "$ids"); do printf '%s\n' -i "longtail-swe/$t"; done
}

docker_up() {
  docker info > /dev/null 2>&1 && return 0
  open -a Docker || return 69
  local waited=0
  until docker info > /dev/null 2>&1; do
    [[ "$waited" -ge 300 ]] && { echo "run-longtail: Docker did not come up" >&2; return 69; }
    sleep 10; waited=$((waited + 10))
  done
}

infra_failures() {  # infra_failures <job dir>: the instance ids whose trial ended in an infrastructure exception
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

run_job() {  # run_job <arm> <job> <ids file>
  local arm="$1" job="$2" ids="$3" w CMD=()
  if [[ -f "$JOBS/$job/config.json" ]]; then
    echo "run-longtail: resuming $job"
    caffeinate -i harbor jobs resume -p "$JOBS/$job"; return $?
  fi
  while IFS= read -r w; do CMD+=("$w"); done < <(harbor_cmd "$arm" "$job" "$ids" "$MODEL_ID")
  caffeinate -i "${CMD[@]}"
}

if [[ "${1:-}" == --args ]]; then
  [[ $# -eq 5 && -f "$4" ]] || { echo "usage: run-longtail.sh --args <arm> <job> <ids file> <model id>" >&2; exit 64; }
  harbor_cmd "$2" "$3" "$4" "$5"; exit $?
fi

if [[ "${1:-}" == --inner ]]; then
  ARM="${2:?}"; JOB="${3:?}"; IDS="${4:?}"
  : "${BASE_URL:?run-longtail --inner needs BASE_URL}" "${MODEL_ID:?run-longtail --inner needs MODEL_ID}"
  export CAMPAIGN="$HERE" OPENAI_API_BASE="$BASE_URL" OPENAI_API_KEY=local DOCKER_DEFAULT_PLATFORM=linux/amd64
  mkdir -p "$JOBS" "$HERE/results/longtail" "$HERE/logs/longtail"
  SMOKE="$HERE/results/longtail/smoke-$JOB.json"
  if [[ ! -f "$SMOKE" ]] || ! python3 -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))["passed"] else 1)' "$SMOKE"; then
    python3 "$HERE/scripts/server_smoke.py" --base-url "$BASE_URL" --model "$MODEL_ID" --out "$SMOKE" \
      || { echo "run-longtail: server smoke failed ($SMOKE)"; exit 3; }
  fi
  docker_up || exit 69
  bash "$HERE/scripts/longtail_guard.sh" "$HERE/logs/longtail/guard-$JOB.jsonl" "$HERE/logs/longtail/GUARD-TRIP" &
  GPID=$!; trap 'kill "$GPID" 2>/dev/null' EXIT
  run_job "$ARM" "$JOB" "$IDS"; rc=$?
  if [[ -f "$HERE/logs/longtail/GUARD-TRIP" ]]; then echo "run-longtail: guard tripped"; cat "$HERE/logs/longtail/GUARD-TRIP"; exit 3; fi
  RETRY="$HERE/logs/longtail/$JOB-retry.ids"
  if [[ ! -f "$JOBS/$JOB-retry/config.json" ]]; then infra_failures "$JOBS/$JOB" > "$RETRY"; fi
  if [[ -s "$RETRY" || -f "$JOBS/$JOB-retry/config.json" ]]; then
    echo "run-longtail: infrastructure failures run once more: $(tr '\n' ' ' < "$RETRY")"
    curl -sf -m 10 "${BASE_URL%/v1}/health" > /dev/null || echo "run-longtail: the server does not answer /health"
    run_job "$ARM" "$JOB-retry" "$RETRY"
  fi
  python3 "$HERE/scripts/longtail_report.py" --job "$JOB" || true
  exit "$rc"
fi

ARM="${1:-}"; JOB="${2:-}"; IDS="${3:-}"; PRINT=0
[[ "${4:-}" == --print ]] && PRINT=1
pack_of "$ARM" > /dev/null && [[ -n "$JOB" && -f "$IDS" ]] || { echo "usage: run-longtail.sh <q6h|k2k> <job> <ids file> [--print]" >&2; exit 64; }
IDS="$(cd "$(dirname "$IDS")" && pwd)/$(basename "$IDS")"
if [[ "$PRINT" == 1 ]]; then
  harbor_cmd "$ARM" "$JOB" "$IDS" '<MODEL_ID>' | tr '\n' ' '; echo
  exit 0
fi
INNER="bash \"\$CAMPAIGN/scripts/run-longtail.sh\" --inner $ARM $JOB \"$IDS\""
ARM_SPLASH_TAG=1.8.2 PROFILE=agente exec bash "$HERE/scripts/run-arm.sh" "$ARM" 262144 --tag "$JOB" --exec "$INNER"
