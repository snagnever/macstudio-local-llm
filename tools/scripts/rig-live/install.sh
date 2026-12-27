#!/usr/bin/env bash
# Install or update the live page of the campaigns on the rig (README.md). Run it on the rig, from a checkout, without sudo.
# usage: install.sh [--print]        install this version and start it. --print: show each action, and change nothing
#        install.sh stop [--print]   stop the page and remove it from the login; keeps all files
# It makes: ~/.local/opt/rig-live (the program), ~/.config/rig-live/hosts (the name of this Mac on the tailnet) and the service
# local.rig-live of the user. It does not change the firewall.
# Exit 64: unknown argument; 66: a missing file; 69: the page did not start; 77: root.
# LIVE_INSTALL_TEST=1 (tests): the launchctl commands are printed and not executed.
set -euo pipefail
PATH=/usr/bin:/bin:/usr/sbin:/sbin
umask 077
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="${LIVE_ROOT:-$HOME/.local/opt/rig-live}"; STATE="${LIVE_STATE:-$HOME/.config/rig-live}"
LABEL=local.rig-live; PLIST="${LIVE_PLIST:-$HOME/Library/LaunchAgents/$LABEL.plist}"; DOMAIN="gui/$(id -u)"
TAILSCALE="${LIVE_TAILSCALE:-/Applications/Tailscale.app/Contents/MacOS/Tailscale}"
FIREWALL=/usr/libexec/ApplicationFirewall/socketfilterfw
ADDRESS=http://127.0.0.1:4003
TEST="${LIVE_INSTALL_TEST:-}"; ACTION=install; PRINT=""
for arg in "$@"; do
  case "$arg" in
    --print) PRINT=1 ;;
    stop) ACTION=stop ;;
    *) echo "usage: $0 [stop] [--print]" >&2; exit 64 ;;
  esac
done
[[ "$(id -u)" != 0 ]] || { echo "install: run it without sudo: the page reads the campaigns of the owner" >&2; exit 77; }
run() { if [[ -n "$PRINT" ]]; then echo "+ $*"; else "$@"; fi; }
sys() { if [[ -n "$PRINT$TEST" ]]; then echo "+ $*"; else "$@"; fi; }
loaded() { [[ -z "$TEST" ]] && launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1; }
stop_service() {
  loaded || { [[ -z "$PRINT$TEST" ]] || echo "+ launchctl bootout $DOMAIN/$LABEL (when it runs)"; return 0; }
  sys launchctl bootout "$DOMAIN/$LABEL"
  [[ -n "$PRINT" ]] || for _ in $(seq 1 60); do loaded || return 0; sleep 0.5; done
}

if [[ "$ACTION" == stop ]]; then
  stop_service
  run rm -f "$PLIST"
  echo "stopped. Files kept: $ROOT, $STATE"
  exit 0
fi

SOURCES=("$HERE/server.py" "$HERE/reader.py" "$HERE/index.html" "$HERE/run-live.sh" "$HERE/../../bench/state.py")
for f in "${SOURCES[@]}"; do
  [[ -f "$f" ]] || { echo "install: missing $f" >&2; exit 66; }
done
# 1. The name of this Mac on the tailnet. The page answers only to names that it knows. The name is private: do not print it.
if [[ -e "$STATE/hosts" ]]; then
  echo "kept $STATE/hosts"
elif [[ -n "$PRINT" ]]; then
  echo "+ write $STATE/hosts with the name of this Mac on the tailnet"
else
  NAME="$("$TAILSCALE" status --json --peers=false 2>/dev/null \
    | /usr/bin/python3 -c 'import json, sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip(".").lower())' 2>/dev/null || true)"
  if [[ -n "$NAME" ]]; then
    mkdir -p "$STATE"
    printf '# Names of this Mac that a browser can use for the live page, one on each line.\n%s\n' "$NAME" > "$STATE/hosts"
  else
    echo "Tailscale gave no name. To open the page with the full name of the tailnet, write that name in $STATE/hosts"
  fi
fi
# 2. The program and the service.
stop_service
run mkdir -p "$ROOT"
for f in "${SOURCES[@]}"; do run install -m 0644 "$f" "$ROOT/$(basename "$f")"; done
if [[ -n "$PRINT" ]]; then echo "+ write $PLIST"; else
  mkdir -p "$(dirname "$PLIST")"
  # Background and LowPriorityIO: macOS gives the measurements the priority.
  cat > "$PLIST" <<PLIST_END
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$ROOT/run-live.sh</string><string>service</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>15</integer>
  <key>ProcessType</key><string>Background</string>
  <key>LowPriorityIO</key><true/>
</dict></plist>
PLIST_END
fi
sys launchctl bootstrap "$DOMAIN" "$PLIST"
[[ ! -x "$FIREWALL" ]] || echo "firewall of macOS: $("$FIREWALL" --getglobalstate 2>&1 || true) When it is on, README.md says which program to allow."
[[ -z "$PRINT$TEST" ]] || exit 0
for _ in $(seq 1 30); do
  if curl -fsS --max-time 2 "$ADDRESS/health" >/dev/null 2>&1; then
    echo "the page answers on port 4003: http://mac-studio:4003/. Do not open it on this Mac during a measurement"; exit 0
  fi
  sleep 1
done
echo "install: the page did not start; read ~/Library/Logs/rig-live.log" >&2
exit 69
