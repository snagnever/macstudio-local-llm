#!/usr/bin/env bash
# Stage M (user request, 2026-12-13): Terminal-Bench 2.1 on a Qwen4 arm, with Docker on the rig itself. bash 3.2.
# usage: run-tbench.sh <q6h|lqh> [--smoke] [--print]
#   Serves the arm with run-arm.sh (Splash 1.7.8, profile agente, context 262144, the server effort) and runs harbor
#   inside it with the protocol of the Flash-Next run of 10/2026 (splash-longctx-2026-10, 57/89): terminus-2, -n 1,
#   agent timeout 1.0x, image build 3.0x, interleaved thinking, and the arm's provider sampling as agent kwargs.
#   --smoke  the 5 tasks of TB_SMOKE_TASKS (passed by the Flash-Next in under 5 minutes each), job tb21-<arm>-smoke
#   --print  print the harbor command and exit 0
#   A job directory that already holds a config.json is resumed (harbor jobs resume) instead of started again.
# Inner mode, which run-arm.sh --exec calls: run-tbench.sh --inner <arm> <job> [--smoke]; it needs BASE_URL, MODEL_ID.
# Docker: when `docker info` fails, the script opens Docker Desktop and waits up to TB_DOCKER_WAIT_S (300) seconds.
# Output: logs/tbench-runs/<job>/ (harbor, gitignored), results/tbench/tbench21-<arm>[-smoke]-tasks.csv
# (export_tbench.py of splash-longctx-2026-10) and results/tbench/<job>.json ({"n", "passed", "errors"}).
# Exit: 64 usage, 69 Docker or the server did not come up, else harbor's code.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=profiles.sh
source "$HERE/scripts/profiles.sh"
export PATH="$HOME/.local/bin:/Applications/Docker.app/Contents/Resources/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
JOBS="$HERE/logs/tbench-runs"
# harbor matches -i against the full task name, terminal-bench/<task>.
SMOKE_TASKS="${TB_SMOKE_TASKS:-terminal-bench/vulnerable-secret terminal-bench/db-wal-recovery terminal-bench/git-leak-recovery terminal-bench/fix-git terminal-bench/log-summary-date-ranges}"
EXPORT="$HERE/../splash-longctx-2026-10/scripts/export_tbench.py"

pack_of() { case "$1" in q6h) echo q6 ;; lqh) echo lq ;; *) return 1 ;; esac; }

harbor_cmd() {  # harbor_cmd <arm> <job> <smoke 0|1> <model id>: the harbor run command, one word per line
  local arm="$1" job="$2" smoke="$3" model="$4" pack t
  pack="$(pack_of "$arm")" || return 64
  _profile_load "$pack" agente || return 64
  printf '%s\n' harbor run --dataset terminal-bench/terminal-bench-2-1 --agent terminus-2 --model "openai/$model" \
    --env docker -n 1 -y --quiet --agent-timeout-multiplier 1.0 --environment-build-timeout-multiplier 3.0 \
    --ak "reasoning_effort=$P_EFFORT" --ak "temperature=$P_TEMP" --ak interleaved_thinking=true \
    --ak "llm_call_kwargs={\"top_p\":$P_TOP_P,\"extra_body\":{\"top_k\":$P_TOP_K,\"min_p\":$P_MIN_P,\"presence_penalty\":$P_PRES,\"repetition_penalty\":$P_REP}}" \
    --jobs-dir "$JOBS" --job-name "$job"
  if [[ "$smoke" == 1 ]]; then for t in $SMOKE_TASKS; do printf '%s\n' -i "$t"; done; fi
}

docker_up() {
  docker info > /dev/null 2>&1 && return 0
  open -a Docker || return 69
  local waited=0
  until docker info > /dev/null 2>&1; do
    [[ "$waited" -ge "${TB_DOCKER_WAIT_S:-300}" ]] && { echo "run-tbench: Docker did not come up" >&2; return 69; }
    sleep 10; waited=$((waited + 10))
  done
}

summary() {  # summary <job> <arm label>: the per-task CSV and the {"n", "passed", "errors"} summary
  local job="$1" label="$2"
  mkdir -p "$HERE/results/tbench"
  python3 - "$JOBS/$job" "$HERE/results/tbench/$job.json" <<'PY'
import json, sys
from pathlib import Path
job, out = Path(sys.argv[1]), Path(sys.argv[2])
n = passed = 0; errors = {}
for f in job.glob("*/result.json"):
    r = json.loads(f.read_text()); n += 1
    passed += (((r.get("verifier_result") or {}).get("rewards") or {}).get("reward") or 0) >= 1
    e = (r.get("exception_info") or {}).get("exception_type")
    if e: errors[e] = errors.get(e, 0) + 1
out.write_text(json.dumps({"n": n, "passed": passed, "errors": errors}, indent=1))
print(f"tbench {job.name}: {passed}/{n} passed, errors {errors}")
PY
  # export_tbench.py reads <runs>/tb21-<arm>; the label is <arm> or <arm>-smoke.
  [[ -f "$EXPORT" ]] && python3 "$EXPORT" "$label" --runs "$JOBS" --out "$HERE/results/tbench" || true
}

if [[ "${1:-}" == --inner ]]; then
  ARM="${2:?}"; JOB="${3:?}"; SMOKE=0; [[ "${4:-}" == --smoke ]] && SMOKE=1
  : "${BASE_URL:?run-tbench --inner needs BASE_URL}" "${MODEL_ID:?run-tbench --inner needs MODEL_ID}"
  export OPENAI_API_BASE="$BASE_URL" OPENAI_API_KEY=local DOCKER_DEFAULT_PLATFORM=linux/amd64
  docker_up || exit 69
  mkdir -p "$JOBS"
  if [[ -f "$JOBS/$JOB/config.json" ]]; then
    echo "run-tbench: resuming $JOB"
    caffeinate -i harbor jobs resume -p "$JOBS/$JOB"; rc=$?
  else
    CMD=(); while IFS= read -r w; do CMD+=("$w"); done < <(harbor_cmd "$ARM" "$JOB" "$SMOKE" "$MODEL_ID")
    caffeinate -i "${CMD[@]}"; rc=$?
  fi
  summary "$JOB" "${JOB#tb21-}"
  exit "$rc"
fi

ARM="${1:-}"; shift || true
SMOKE=0; PRINT=0
for a in "$@"; do
  case "$a" in --smoke) SMOKE=1 ;; --print) PRINT=1 ;; *) echo "run-tbench: unknown option: $a" >&2; exit 64 ;; esac
done
pack_of "$ARM" > /dev/null || { echo "usage: run-tbench.sh <q6h|lqh> [--smoke] [--print]" >&2; exit 64; }
JOB="tb21-$ARM"; [[ "$SMOKE" == 1 ]] && JOB="$JOB-smoke"
if [[ "$PRINT" == 1 ]]; then
  harbor_cmd "$ARM" "$JOB" "$SMOKE" '<MODEL_ID>' | tr '\n' ' '; echo
  exit 0
fi
INNER="bash \"\$CAMPAIGN/scripts/run-tbench.sh\" --inner $ARM $JOB"; [[ "$SMOKE" == 1 ]] && INNER="$INNER --smoke"
PROFILE=agente exec bash "$HERE/scripts/run-arm.sh" "$ARM" 262144 --tag "$JOB" --exec "$INNER"
