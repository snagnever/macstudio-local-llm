#!/usr/bin/env bash
# Stage P: the oracle triage of the Longtail-SWE sample, with the memory and disk guard. bash 3.2.
# usage: nohup bash scripts/longtail-triage.sh > logs/longtail/triage.log 2>&1 &
# The user's server stays up: the oracle agent sends no request to a model.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; export CAMPAIGN="$HERE"
export PATH="$HOME/.local/bin:/Applications/Docker.app/Contents/Resources/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
mkdir -p "$HERE/logs/longtail"
bash "$HERE/scripts/longtail_guard.sh" "$HERE/logs/longtail/guard-triage.jsonl" "$HERE/logs/longtail/GUARD-TRIP" &
GPID=$!
trap 'kill "$GPID" 2>/dev/null' EXIT
caffeinate -i python3 "$HERE/scripts/longtail_triage.py" --order "$HERE/results/longtail/sample-order.json" \
  --prior "$HERE/results/longtail/triage-prior.json"
rc=$?
echo "$(date '+%F %T') TRIAGE: rc=$rc"
exit "$rc"
