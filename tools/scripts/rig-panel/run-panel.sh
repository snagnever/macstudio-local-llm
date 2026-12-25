#!/usr/bin/env bash
# Start the model panel (llama-swap) in the foreground. launchd runs this script; install.sh writes the service.
# It runs as the owner of the rig, because the launchers and the weights are in that home folder.
# usage: run-panel.sh [service]    service: write the output to ~/Library/Logs/rig-panel.log
# PANEL_ROOT  the program and config.yaml (default ~/.local/opt/rig-panel)
# PANEL_STATE the key and auth.yaml (default ~/.config/rig-panel)
# PANEL_PORT  default 4002
# Exit 64: unknown argument; 66: a missing file.
set -euo pipefail
umask 077
ROOT="${PANEL_ROOT:-$HOME/.local/opt/rig-panel}"; STATE="${PANEL_STATE:-$HOME/.config/rig-panel}"
PORT="${PANEL_PORT:-4002}"
for f in "$ROOT/llama-swap" "$ROOT/config.yaml" "$STATE/auth.yaml"; do
  [[ -r "$f" ]] || { echo "run-panel: missing $f; run install.sh" >&2; exit 66; }
done
case "${1:-}" in
  "") ;;
  service)
    LOG="$HOME/Library/Logs/rig-panel.log"
    mkdir -p "$(dirname "$LOG")"
    [[ ! -f "$LOG" || "$(stat -f %z "$LOG")" -lt 20000000 ]] || mv -f "$LOG" "$LOG.1"
    exec >>"$LOG" 2>&1 ;;
  *) echo "usage: $0 [service]" >&2; exit 64 ;;
esac
# The model servers inherit this environment, so no variable of the caller reaches them.
exec env -i HOME="$HOME" USER="${USER:-$(id -un)}" LOGNAME="${USER:-$(id -un)}" SHELL=/bin/bash LANG=en_US.UTF-8 \
  PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" PANEL_STATE="$STATE" \
  "$ROOT/llama-swap" -config "$ROOT/config.yaml" -listen "127.0.0.1:$PORT"
