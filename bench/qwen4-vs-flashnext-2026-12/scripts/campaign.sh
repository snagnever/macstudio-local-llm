#!/usr/bin/env bash
# Run stages A to E of the campaign in order, unattended, on the rig (plan section 9).
#
# usage: nohup caffeinate -i bash scripts/campaign.sh > logs/campaign.log 2>&1 < /dev/null &
#
# It first waits for scripts/download.sh to end, and before each stage for any other queue.sh to end. Each stage runs scripts/queue.sh scripts/queue-<x>.txt and writes logs/stage-<x>.done when the queue ends with
# "QUEUE: done". A new start skips stages that have the marker, and queue.sh skips lines that have theirs.
# After stage C, scripts/rules.py writes results/rules-c.json and this script writes results/chosen.json:
# sph if the Sparkle rule passes, else q6h if the Quant rule passes, else q8h.
# The last line is "CAMPAIGN: done" or "CAMPAIGN: stopped <stage>".
# CAMPAIGN_TOOLENV: the Python env with the harness runtimes (default: the harness-delivery toolenv on the rig).
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
TOOLENV=${CAMPAIGN_TOOLENV:-$HOME/LocalProjects/macstudio-local-llm-swiftunc/bench/harness-delivery-2026-11/logs/toolenv}
if [ -d "$TOOLENV/bin" ]; then
  export HARNESS_TOOLS_BIN="$TOOLENV/bin" PATH="$TOOLENV/bin:$PATH"
fi
STAGES=${CAMPAIGN_STAGES:-a b c d e}
mkdir -p logs results
ts() { date '+%Y-%m-%d %H:%M:%S'; }

pick_chosen() {
  python3 scripts/rules.py --results results --out results/rules-c.json --chosen q8h || return 1
  python3 - <<'PY'
import json
r = json.load(open("results/rules-c.json"))
sp = (r.get("sparkle") or {}).get("verdict")
qu = (r.get("quant") or {}).get("verdict")
arm = "sph" if sp is True else ("q6h" if qu is True else "q8h")
json.dump({"arm": arm, "sparkle": sp, "quant": qu}, open("results/chosen.json", "w"))
print(f"chosen {arm} (sparkle={sp}, quant={qu})")
PY
}

# Wait for scripts/download.sh, if it still runs, and stop if it did not end with "DOWNLOAD: done".
while pgrep -f '^bash scripts/download[.]sh' > /dev/null; do sleep 60; done
if [ -f logs/download.log ] && ! grep -q 'DOWNLOAD: done' logs/download.log; then
  echo "$(ts) download.sh did not end with DOWNLOAD: done"
  echo "CAMPAIGN: stopped download"
  exit 1
fi

for s in $STAGES; do
  if [ -f "logs/stage-$s.done" ]; then
    echo "$(ts) stage $s: already done"
    continue
  fi
  # Another campaign's queue.sh (ours is not running between stages) owns the rig: wait for it to end.
  # The patterns are anchored at "bash" so a shell that only quotes them does not match.
  while pgrep -f '^bash [^ ]*scripts/queue[.]sh' > /dev/null; do
    [ -n "${WAITED:-}" ] || echo "$(ts) stage $s: waiting for another queue.sh to end"
    WAITED=1; sleep 120
  done
  WAITED=
  echo "$(ts) stage $s: start"
  bash scripts/queue.sh "scripts/queue-$s.txt" > "logs/queue-$s.log" 2>&1 < /dev/null
  if ! tail -n 1 "logs/queue-$s.log" | grep -q '^QUEUE: done'; then
    echo "$(ts) stage $s: $(tail -n 1 "logs/queue-$s.log")"
    echo "CAMPAIGN: stopped $s"
    exit 1
  fi
  if [ "$s" = c ] && [ ! -f results/chosen.json ]; then
    if ! pick_chosen; then
      echo "$(ts) stage c: rules.py failed"
      echo "CAMPAIGN: stopped c"
      exit 1
    fi
  fi
  date '+%Y-%m-%d %H:%M:%S' > "logs/stage-$s.done"
  echo "$(ts) stage $s: done"
done
echo "CAMPAIGN: done"
