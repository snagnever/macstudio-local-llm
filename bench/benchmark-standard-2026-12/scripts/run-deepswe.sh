#!/usr/bin/env bash
# The DeepSWE pilot: 3 tasks, at most 3 hours each.
# usage: run-deepswe.sh oracle                 the reference solutions, with no model
#        run-deepswe.sh flashnext [options of with_server.py, for example --print]
# Installation, once: the commands are in plan.md. Docker must run. Each container gets 8 GB, one at a time.
set -euo pipefail
usage() { sed -n '3,4p' "$0" >&2; exit 64; }
[[ $# -ge 1 ]] || usage
CAMPAIGN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$CAMPAIGN/../.." && pwd)"
ARM="$1" VERSION=1.9.2 PORT=8591; shift
export PATH="$PATH:/usr/local/bin:/opt/homebrew/bin"
export PIER_PYTHON="${PIER_PYTHON:-$HOME/.local/opt/pier/bin/python}" DEEPSWE="${DEEPSWE:-$HOME/.local/opt/deep-swe}" PORT
export SCRIPT="$CAMPAIGN/scripts/deepswe.py" JOBS="$CAMPAIGN/logs/deepswe"
case "$ARM" in
  oracle)
    [[ $# -eq 0 ]] || usage
    mkdir -p "$JOBS" "$CAMPAIGN/results"
    exec "$PIER_PYTHON" "$SCRIPT" oracle --deepswe "$DEEPSWE" --jobs "$JOBS" --out "$CAMPAIGN/results/deepswe-oracle.jsonl" ;;
  flashnext) ;;
  *) usage ;;
esac
for name in $(compgen -e); do case "$name" in FLASHNEXT_*) unset "$name" ;; esac; done
export FLASHNEXT_BIN="${ENGINE_ROOT:-$HOME/.local/opt/qwen38}/splash-v$VERSION/bin/splash" FLASHNEXT_HOST=127.0.0.1 FLASHNEXT_PORT=$PORT
LINE="$(bash "$REPO/tools/scripts/rig-drivers/serve-flashnext.sh" concise --text-only --print)"
eval "SERVER=($LINE)"  # the launcher quotes each word with printf %q
SERVER+=(--allowed-host host.docker.internal)  # the name of this Mac in a container
# The virtual machine of Docker can take 27.9 GB and gives no memory back. The driver alone reached 115.4 GB of the 137.4 GB of
# this Mac. 88 GiB hold the weights (71.6 GB) and one conversation of 262144 tokens (about 10 GB): only the cache is smaller.
SERVER+=(--max-memory 88G)
RUN='"$PIER_PYTHON" "$SCRIPT" flashnext --deepswe "$DEEPSWE" --jobs "$JOBS" --out "$OUT" --port "$PORT"'
exec python3 "$REPO/tools/bench/with_server.py" --campaign "$CAMPAIGN" --name deepswe-flashnext --port "$PORT" \
  --model-id flashnext-concise --expect-version "$VERSION" --status-path /status --parts 3 --run "$RUN" "$@" -- "${SERVER[@]}"
