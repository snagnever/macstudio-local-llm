#!/usr/bin/env bash
# Run on the MacBook, when queue 7 serves the model on the rig: 5 tasks of Terminal-Bench 2.1, then send the records to the rig.
# The rig has too little free memory for the containers with this model. Sushi listens on 127.0.0.1 only, so a tunnel reaches it.
# The records end the wait of queue 7, which allows 3 hours. Docker must run here, and this script stops no container of another program.
# The Mac needs the charger, an open lid and the network: caffeinate stops only the sleep of an idle Mac.
# A dropped tunnel opens again. When the model does not answer at the end, the script sends nothing and ends with 75. The same command
# then goes on with the tasks that did not finish.
# usage: tbench-client.sh <folder of the campaign on the rig> [--print]
set -euo pipefail
FAR="${1:?usage: $0 <folder of the campaign on the rig> [--print]}"; PRINT="${2:-}"
HOST="${RIG_HOST:-mac-studio}" PORT=8591 JOB=tb21-bias-5
CAMPAIGN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TBENCH="$CAMPAIGN/../../tools/bench/tbench.py" JOBS="$CAMPAIGN/logs/tbench-runs"
RUN=(python3 "$TBENCH" run --base-url "http://127.0.0.1:$PORT/v1" --model deepseek-1214 --jobs-dir "$JOBS" --job "$JOB" --effort high
  --sampling '{"temperature": 1.0, "top_p": 1.0, "top_k": 0, "min_p": 0, "presence_penalty": 0, "repetition_penalty": 1.0}')
for task in vulnerable-secret db-wal-recovery git-leak-recovery fix-git log-summary-date-ranges; do RUN+=(--task "$task"); done
if [[ "$PRINT" == --print ]]; then exec "${RUN[@]}" --print; fi
caffeinate -i -w $$ &
tunnel() {
  trap 'kill "$SSH" 2>/dev/null; exit 0' TERM
  while true; do
    ssh -N -o BatchMode=yes -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -L "$PORT:127.0.0.1:$PORT" "$HOST" & SSH=$!
    wait "$SSH" || true
    echo "tbench-client: the tunnel dropped at $(date +%T), it opens again" >&2
    sleep 5
  done
}
tunnel & TUNNEL=$!
trap 'kill "$TUNNEL" 2>/dev/null || true' EXIT
answers() { curl -fsS --retry 10 --retry-delay 2 --retry-connrefused --max-time 20 "http://127.0.0.1:$PORT/v1/models" > /dev/null; }
answers || { echo "tbench-client: the model does not answer through the tunnel. No task started" >&2; exit 69; }
rc=0; "${RUN[@]}" || rc=$?
answers || { echo "tbench-client: the model does not answer now, so nothing was sent. Run the same command again to go on" >&2; exit 75; }
OUT="$CAMPAIGN/logs/$JOB.jsonl"
python3 "$TBENCH" export --job-dir "$JOBS/$JOB" --out "$OUT"
# The name that the rig waits for appears only when the file is complete.
scp -q "$OUT" "$HOST:$FAR/logs/bias-tbench-5-client.part"
ssh -o BatchMode=yes "$HOST" "mv '$FAR/logs/bias-tbench-5-client.part' '$FAR/logs/bias-tbench-5-client.jsonl'"
exit "$rc"
