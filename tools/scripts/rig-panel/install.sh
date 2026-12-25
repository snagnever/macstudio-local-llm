#!/usr/bin/env bash
# Install or update the model panel on the rig (README.md). Run it on the rig, from a copy of this directory, without sudo.
# usage: install.sh [--print] [--restart]   install this version and start it
#          --print     show each action, and change nothing
#          --restart   also when the panel runs a model: the restart stops that model
#        install.sh stop [--restart]        stop the panel and remove it from the login; keeps all files
#        install.sh new-key                 replace the key. The panel and its model continue; the old key stops working
# It makes: ~/.local/opt/rig-panel (llama-swap, config.yaml, run-panel.sh), ~/.config/rig-panel (panel.key, auth.yaml) and the
# service local.rig-panel of the user. It publishes nothing to the network: README.md, "Install".
# Exit 64: unknown argument; 65: llama-swap refuses config.yaml; 66: a missing file; 67: the download is not the expected file;
#      69: the panel did not start; 75: the panel runs a model; 77: root.
# PANEL_INSTALL_TEST=1 (tests): the launchctl commands are printed and not executed.
set -euo pipefail
PATH=/usr/bin:/bin:/usr/sbin:/sbin
umask 077
# The archive for Apple silicon of github.com/mostlygeek/llama-swap. The project signs no build: the SHA-256 is the one of
# its checksum file on the day in README.md, "Update".
VERSION=286
SHA256=e6711fbe1731db39bba6758acbcdf06b67c81b1b1702bc81a73e62f9248063c5
URL="https://github.com/mostlygeek/llama-swap/releases/download/v$VERSION/llama-swap_${VERSION}_darwin_arm64.tar.gz"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="${PANEL_ROOT:-$HOME/.local/opt/rig-panel}"; STATE="${PANEL_STATE:-$HOME/.config/rig-panel}"
LABEL=local.rig-panel; PLIST="${PANEL_PLIST:-$HOME/Library/LaunchAgents/$LABEL.plist}"; DOMAIN="gui/$(id -u)"
ADDRESS=http://127.0.0.1:4002
TEST="${PANEL_INSTALL_TEST:-}"; PROTOCOL="=https"
[[ -z "$TEST" ]] || { URL="${PANEL_TEST_URL:-$URL}"; SHA256="${PANEL_TEST_SHA256:-$SHA256}"; PROTOCOL="=https,file"; }
ACTION=install; PRINT=""; RESTART=""
for arg in "$@"; do
  case "$arg" in
    --print) PRINT=1 ;;
    --restart) RESTART=1 ;;
    stop|new-key) ACTION="$arg" ;;
    *) echo "usage: $0 [stop|new-key] [--print] [--restart]" >&2; exit 64 ;;
  esac
done
[[ "$(id -u)" != 0 ]] || { echo "install: run it without sudo: the panel runs as the owner of the weights" >&2; exit 77; }
run() { if [[ -n "$PRINT" ]]; then echo "+ $*"; else "$@"; fi; }
sys() { if [[ -n "$PRINT$TEST" ]]; then echo "+ $*"; else "$@"; fi; }
loaded() { [[ -z "$TEST" ]] && launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1; }
running_models() {    # the header goes through a file descriptor: `ps` shows arguments to every account
  curl -fsS --max-time 5 -H @<(printf 'Authorization: Bearer %s' "$(cat "$STATE/panel.key")") "$ADDRESS/running"
}
stop_service() {
  loaded || { [[ -z "$PRINT$TEST" ]] || echo "+ launchctl bootout $DOMAIN/$LABEL (when it runs)"; return 0; }
  sys launchctl bootout "$DOMAIN/$LABEL"
  [[ -n "$PRINT" ]] || for _ in $(seq 1 140); do loaded || return 0; sleep 0.5; done
}
# The key, made once. auth.yaml has only its hash. The panel needs each of these rights: operator (sign in, unload),
# upstream (the Load button) and inference (the Playground). llama-swap reads auth.yaml again when it changes.
write_key() {         # [new]: replace the key that exists
  if [[ -n "$PRINT" ]]; then echo "+ write $STATE/panel.key (${1:-when it does not exist}) and $STATE/auth.yaml"; return; fi
  mkdir -p "$STATE"
  if [[ -n "${1:-}" || ! -s "$STATE/panel.key" ]]; then
    printf 'sk-%s' "$(openssl rand -hex 32)" > "$STATE/panel.key.new"
    mv "$STATE/panel.key.new" "$STATE/panel.key"
  fi
  cat > "$STATE/auth.yaml.new" <<AUTH_END
# Written by install.sh from panel.key.
keys:
  - name: panel
    key: sha256:$(shasum -a 256 "$STATE/panel.key" | cut -d' ' -f1)
    grants: [operator, upstream, inference, {model: "**"}]
AUTH_END
  mv "$STATE/auth.yaml.new" "$STATE/auth.yaml"
}

if [[ "$ACTION" == new-key ]]; then
  write_key new
  [[ -n "$PRINT" ]] || echo "new key in $STATE/panel.key. A panel that runs refuses the old one in some seconds."
  exit 0
fi
# A stop of the panel stops the model that it started.
if [[ -z "$PRINT$RESTART" ]] && loaded; then
  MODELS="$(running_models || true)"
  if [[ "$(tr -d '[:space:]' <<<"$MODELS")" != '{"running":[]}' ]]; then
    echo "install: the panel runs a model, or does not answer. A restart stops that model: ${MODELS:-no answer}" >&2
    echo "install: unload it in the panel first, or use --restart. Nothing was changed." >&2
    exit 75
  fi
fi
if [[ "$ACTION" == stop ]]; then
  stop_service
  run rm -f "$PLIST"
  echo "stopped. Files kept: $ROOT, $STATE. To close the tailnet address: tailscale serve --http=4002 off"
  exit 0
fi

for f in config.yaml run-panel.sh; do
  [[ -f "$HERE/$f" ]] || { echo "install: missing $HERE/$f" >&2; exit 66; }
done
# 1. The program. Its file name has the version and the start of the SHA-256, so an update never writes over it.
PROGRAM="llama-swap-v$VERSION-${SHA256:0:8}"
if [[ -n "$PRINT" ]]; then
  echo "+ download $URL and check that its SHA-256 is $SHA256"
  echo "+ install $ROOT/$PROGRAM"
elif [[ ! -x "$ROOT/$PROGRAM" ]]; then
  TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
  curl -fsSL --proto "$PROTOCOL" --proto-redir "$PROTOCOL" -o "$TMP/archive.tar.gz" "$URL"
  if [[ "$(shasum -a 256 "$TMP/archive.tar.gz" | cut -d' ' -f1)" != "$SHA256" ]]; then
    echo "install: $URL is not the expected file; nothing was installed" >&2; exit 67
  fi
  tar -xzf "$TMP/archive.tar.gz" -C "$TMP" llama-swap
  mkdir -p "$ROOT"
  install -m 0755 "$TMP/llama-swap" "$ROOT/$PROGRAM"
fi
# 2. The key, and a check of the configuration.
write_key
if [[ -z "$PRINT" ]]; then
  PANEL_STATE="$STATE" "$ROOT/$PROGRAM" -config "$HERE/config.yaml" -validate >&2 || {
    echo "install: llama-swap refuses config.yaml; the installed version did not change" >&2; exit 65; }
fi
# 3. The service.
stop_service
run install -m 0644 "$HERE/config.yaml" "$ROOT/config.yaml"
run install -m 0755 "$HERE/run-panel.sh" "$ROOT/run-panel.sh"
run ln -sfn "$PROGRAM" "$ROOT/llama-swap"
if [[ -n "$PRINT" ]]; then echo "+ write $PLIST"; else
  mkdir -p "$(dirname "$PLIST")"
  # Interactive: launchd does not slow down the model servers. ExitTimeOut: time for Splash to stop.
  cat > "$PLIST" <<PLIST_END
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$ROOT/run-panel.sh</string><string>service</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>15</integer>
  <key>ExitTimeOut</key><integer>60</integer>
  <key>ProcessType</key><string>Interactive</string>
</dict></plist>
PLIST_END
fi
sys launchctl bootstrap "$DOMAIN" "$PLIST"
[[ -z "$PRINT$TEST" ]] || exit 0
for _ in $(seq 1 30); do
  if curl -fsS --max-time 2 "$ADDRESS/health" >/dev/null 2>&1; then
    echo "the panel answers on $ADDRESS/ui/. The key is in $STATE/panel.key"; exit 0
  fi
  sleep 1
done
echo "install: the panel did not start; read ~/Library/Logs/rig-panel.log" >&2
exit 69
