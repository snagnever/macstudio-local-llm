#!/usr/bin/env bash
# Keep serve-embed.sh running: a service of the user that starts at login, and again when the server ends.
# Run the installed copy, ~/rig-drivers/embed-service.sh, without sudo: its lib.sh has the guard that ignores this server.
# usage: embed-service.sh [--print]         install the service and start it, or start it again after an update
#        embed-service.sh stop [--print]    stop it and remove it from the login; keeps the weights
#        --print   show each action, and change nothing
# The log is ~/Library/Logs/rig-embed.log. It has warnings and errors only, and no text of a request.
# Exit 64: unknown argument; 66: not the installed copy, or no weights; 69: the server did not start; 77: root.
# EMBED_SERVICE_TEST=1 (tests): the launchctl commands are printed and not executed.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
source "$HERE/lib.sh"
LABEL=local.rig-embed; PLIST="${EMBED_PLIST:-$HOME/Library/LaunchAgents/$LABEL.plist}"; DOMAIN="gui/$(id -u)"
TEST="${EMBED_SERVICE_TEST:-}"; ACTION=start; PRINT=""
for arg in "$@"; do
  case "$arg" in
    stop) ACTION=stop ;;
    --print) PRINT=1 ;;
    *) echo "usage: $0 [stop] [--print]" >&2; exit 64 ;;
  esac
done
[[ "$(id -u)" != 0 ]] || { echo "embed-service: run it without sudo" >&2; exit 77; }
run() { if [[ -n "$PRINT" ]]; then echo "+ $*"; else "$@"; fi; }
sys() { if [[ -n "$PRINT$TEST" ]]; then echo "+ $*"; else "$@"; fi; }
loaded() { [[ -z "$TEST" ]] && launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1; }

if [[ "$ACTION" == start && -z "$PRINT" ]]; then
  [[ "$HERE" == "$(cd "$RIG_DRIVERS_ROOT" 2>/dev/null && pwd -P)" ]] || {
    echo "embed-service: run install.sh, then $RIG_DRIVERS_ROOT/embed-service.sh" >&2; exit 66; }
  [[ -f "$HERE/embed/weights/embeddinggemma-2-Q8_0.gguf" ]] || {
    echo "embed-service: no weights in $HERE/embed/weights; run install.sh" >&2; exit 66; }
fi
if loaded; then
  sys launchctl bootout "$DOMAIN/$LABEL"
  [[ -n "$PRINT" ]] || for _ in $(seq 1 60); do loaded || break; sleep 0.5; done
fi
if [[ "$ACTION" == stop ]]; then
  run rm -f "$PLIST"
  echo "stopped. The name \`embed\` of the router gives an error until the service runs again"
  exit 0
fi
if [[ -n "$PRINT" ]]; then echo "+ write $PLIST"; else
  mkdir -p "$(dirname "$PLIST")" "$HOME/Library/Logs"
  cat > "$PLIST" <<PLIST_END
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$HERE/serve-embed.sh</string></array>
  <key>EnvironmentVariables</key><dict><key>RIG_DRIVERS_ROOT</key><string>$HERE</string></dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>15</integer>
  <key>ProcessType</key><string>Interactive</string>
  <key>StandardOutPath</key><string>$HOME/Library/Logs/rig-embed.log</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/rig-embed.log</string>
</dict></plist>
PLIST_END
fi
sys launchctl bootstrap "$DOMAIN" "$PLIST"
[[ -z "$PRINT$TEST" ]] || exit 0
for _ in $(seq 1 60); do
  if curl -fsS --max-time 2 "http://127.0.0.1:8589/v1/models" 2>/dev/null | grep -q "\"$EMBED_NAME\""; then
    echo "the embedding server answers on http://127.0.0.1:8589/v1"; exit 0
  fi
  sleep 1
done
echo "embed-service: the server did not start; read ~/Library/Logs/rig-embed.log" >&2
exit 69
