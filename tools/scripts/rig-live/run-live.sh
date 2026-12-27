#!/usr/bin/env bash
# Start the live page of the campaigns in the foreground. launchd runs this script; install.sh writes the service.
# usage: run-live.sh [service]    service: write the output to ~/Library/Logs/rig-live.log
# LIVE_HOST  default 0.0.0.0
# LIVE_PORT  default 4003
# LIVE_VISITORS_PORT  default 4004: the door for visitors, on 127.0.0.1 only. Each request needs a key (share.py)
# Exit 64: unknown argument; 69: the port is in use.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
case "${1:-}" in
  "") ;;
  service)
    LOG="$HOME/Library/Logs/rig-live.log"
    mkdir -p "$(dirname "$LOG")"
    [[ ! -f "$LOG" || "$(wc -c <"$LOG")" -lt 20000000 ]] || mv -f "$LOG" "$LOG.1"
    exec >>"$LOG" 2>&1 ;;
  *) echo "usage: $0 [service]" >&2; exit 64 ;;
esac
# -B: no __pycache__ beside the program.
exec env -i HOME="$HOME" LANG=en_US.UTF-8 PATH=/usr/bin:/bin:/usr/sbin:/sbin \
  /usr/bin/python3 -B -s "$HERE/server.py" --host "${LIVE_HOST:-0.0.0.0}" --port "${LIVE_PORT:-4003}" \
  --visitors-port "${LIVE_VISITORS_PORT:-4004}"
