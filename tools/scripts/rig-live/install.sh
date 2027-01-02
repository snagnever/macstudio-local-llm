#!/usr/bin/env bash
# Install or update the live page of the campaigns on the rig (README.md). Run it on the rig, from a checkout, without sudo.
# usage: install.sh [--print]        install this version and start it. --print: show each action, and change nothing
#        install.sh stop [--print]   stop the page and remove it from the login; keeps all files
# It makes: ~/.local/opt/rig-live (the program), ~/.config/rig-live/hosts (the name of this Mac on the tailnet) and the service
# local.rig-live of the user. It does not change the firewall.
# A failure before the stop of the page changes nothing. A failure after it puts back the earlier version and starts it.
# Exit 1: a step failed, stderr says which; 64: unknown argument; 66: a missing file; 69: the new page did not answer; 77: root.
# LIVE_INSTALL_TEST=1 (tests): the launchctl commands are printed and not executed. Other tests set LIVE_LAUNCHCTL, LIVE_ADDRESS and
# LIVE_WAIT: a program in the place of launchctl, the address of the page, and the seconds to wait for a stop and for an answer.
set -euo pipefail
PATH=/usr/bin:/bin:/usr/sbin:/sbin
umask 077
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="${LIVE_ROOT:-$HOME/.local/opt/rig-live}"; STATE="${LIVE_STATE:-$HOME/.config/rig-live}"
LABEL=local.rig-live; PLIST="${LIVE_PLIST:-$HOME/Library/LaunchAgents/$LABEL.plist}"; DOMAIN="gui/$(id -u)"
TAILSCALE="${LIVE_TAILSCALE:-/Applications/Tailscale.app/Contents/MacOS/Tailscale}"
FIREWALL=/usr/libexec/ApplicationFirewall/socketfilterfw
LAUNCHCTL="${LIVE_LAUNCHCTL:-launchctl}"; ADDRESS="${LIVE_ADDRESS:-http://127.0.0.1:4003}"; WAIT="${LIVE_WAIT:-30}"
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
loaded() { [[ -z "$TEST" ]] && "$LAUNCHCTL" print "$DOMAIN/$LABEL" >/dev/null 2>&1; }
stop_service() {
  loaded || { [[ -z "$PRINT$TEST" ]] || echo "+ launchctl bootout $DOMAIN/$LABEL (when it runs)"; return 0; }
  sys "$LAUNCHCTL" bootout "$DOMAIN/$LABEL" || true    # it can report an error and still stop the service: `loaded` decides
  [[ -z "$PRINT" ]] || return 0
  for _ in $(seq 1 $((WAIT * 2))); do loaded || return 0; sleep 0.5; done
  echo "install: launchd still has $LABEL after $WAIT s" >&2; return 1
}
answers() {
  for _ in $(seq 1 "$WAIT"); do ! curl -fsS --max-time 2 "$ADDRESS/health" >/dev/null 2>&1 || return 0; sleep 1; done
  return 1
}

if [[ "$ACTION" == stop ]]; then
  stop_service
  run rm -f "$PLIST"
  echo "stopped. Files kept: $ROOT, $STATE"
  exit 0
fi

SOURCES=("$HERE/server.py" "$HERE/reader.py" "$HERE/catalog.py" "$HERE/note_targets.py" "$HERE/scenarios.py" "$HERE/index.html" "$HERE/format.js" "$HERE/motion.js" "$HERE/enter.js" "$HERE/talk.js" "$HERE/replay.js" "$HERE/pause.js" "$HERE/check.js" "$HERE/scene.js" "$HERE/cost.js" "$HERE/speed.js" "$HERE/profile.js" "$HERE/predictions.js" "$HERE/result.js" "$HERE/guide.js" "$HERE/agent.js" "$HERE/temml.min.js" "$HERE/temml.LICENSE" "$HERE/atkinson-next.woff2" "$HERE/atkinson-next.LICENSE" "$HERE/atkinson-mono.woff2" "$HERE/atkinson-mono.LICENSE" "$HERE/run-live.sh" "$HERE/../../bench/state.py" "$HERE/../../bench/queue_file.py" "$HERE/../../bench/stats.py" "$HERE/../../bench/energy.py" "$HERE/../../bench/secret_filter.py")
for f in "${SOURCES[@]}"; do
  [[ -f "$f" ]] || { echo "install: missing $f" >&2; exit 66; }
done
# Every exit before the end of the installation comes here.
STEP="the preparation"; CODE=1; STOPPED=""; HAD_ROOT=""; HAD_PLIST=""
recover() {
  trap - EXIT; trap '' INT TERM HUP PIPE; set +e
  echo "install: failed: $STEP" >&2
  rm -rf "$ROOT.new" "$PLIST.new"
  if [[ -z "$STOPPED" ]]; then
    rm -f "$PLIST.old"
    echo "install: the installed page was not changed" >&2; exit "$CODE"
  fi
  stop_service
  if [[ -z "$HAD_ROOT" ]]; then rm -rf "$ROOT"
  elif [[ -d "$ROOT.old" ]]; then rm -rf "$ROOT"; mv "$ROOT.old" "$ROOT"; fi
  if [[ -z "$HAD_PLIST" ]]; then rm -f "$PLIST"; else mv -f "$PLIST.old" "$PLIST"; fi
  if [[ -z "$HAD_ROOT$HAD_PLIST" ]]; then
    echo "install: there is no earlier version to put back. The new files and the service were removed" >&2
  elif [[ -z "$HAD_PLIST" ]]; then
    echo "install: the earlier files are back. The page was stopped before the installation, and it stays stopped" >&2
  else
    loaded || sys "$LAUNCHCTL" bootstrap "$DOMAIN" "$PLIST"
    if answers; then echo "install: the earlier page runs again" >&2
    else echo "install: the earlier page does not run; read ~/Library/Logs/rig-live.log" >&2; fi
  fi
  exit "$CODE"
}
# A signal can arrive when recover starts: `exit` in its trap would end recover, so the trap calls recover again.
[[ -n "$PRINT" ]] || { trap recover EXIT; trap 'STEP="interrupted: $STEP"; CODE=1; recover' INT TERM HUP PIPE; }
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
# 2. The new version, beside the installed one. The page still runs.
STEP="the copy of the new files"
run rm -rf "$ROOT.new" "$ROOT.old" "$PLIST.new" "$PLIST.old"
run mkdir -p "$ROOT.new"
for f in "${SOURCES[@]}"; do run install -m 0644 "$f" "$ROOT.new/$(basename "$f")"; done
STEP="the plist of the service"
if [[ -n "$PRINT" ]]; then echo "+ write $PLIST.new and check it"; else
  mkdir -p "$(dirname "$PLIST")"
  # Background and LowPriorityIO: macOS gives the measurements the priority.
  cat > "$PLIST.new" <<PLIST_END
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
  /usr/bin/python3 -c 'import plistlib, sys; plistlib.load(open(sys.argv[1], "rb"))' "$PLIST.new" 2>/dev/null
fi
if [[ -d "$ROOT" ]]; then HAD_ROOT=1; fi
if [[ -f "$PLIST" ]]; then HAD_PLIST=1; run cp -p "$PLIST" "$PLIST.old"; fi
# 3. The change. The page is stopped only here.
STEP="the stop of the installed page"; STOPPED=1
stop_service
STEP="the change to the new files"
[[ -z "$HAD_ROOT" ]] || run mv "$ROOT" "$ROOT.old"
run mv "$ROOT.new" "$ROOT"
run mv -f "$PLIST.new" "$PLIST"
STEP="launchctl bootstrap of the new version"
sys "$LAUNCHCTL" bootstrap "$DOMAIN" "$PLIST"
[[ ! -x "$FIREWALL" ]] || echo "firewall of macOS: $("$FIREWALL" --getglobalstate 2>&1 || true) When it is on, README.md says which program to allow."
if [[ -z "$PRINT$TEST" ]]; then
  STEP="the wait for an answer of the new page"
  answers || { STEP="the new page did not answer in $WAIT s; read ~/Library/Logs/rig-live.log"; CODE=69; exit; }
fi
trap - EXIT INT TERM HUP PIPE
run rm -rf "$ROOT.old" "$PLIST.old"
[[ -n "$PRINT$TEST" ]] || echo "the page answers on port 4003: http://mac-studio:4003/. Do not open it on this Mac during a measurement"
