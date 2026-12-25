#!/usr/bin/env bash
# Install or update the model router on the rig (README.md). Run it on the rig, from a copy of this directory.
# usage: sudo bash install.sh [--print]     install this version and start it; --print shows each action, changes nothing
#        sudo bash install.sh rollback      go back to the version before this one
#        sudo bash install.sh stop          stop the service and remove it from the start of the Mac; keeps all files
# It makes: the account _llmrouter (no login, no password, own group), /opt/llm-router (code and configuration, owned
# by root, so the router cannot change its own code), /var/llm-router (client key, ChatGPT login, logs; only the
# account reads it) and the service local.llm-router. It publishes nothing to the network: README.md, "Publish".
# Exit 64: unknown argument; 65: no free account number; 66: a missing file; 67: uv is not the expected file;
#      69: the router did not start; 77: not root.
# ROUTER_INSTALL_TEST=1 (tests): no root, the account and service commands are printed and not executed.
set -euo pipefail
PATH=/usr/bin:/bin:/usr/sbin:/sbin
umask 022
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="${ROUTER_ROOT:-/opt/llm-router}"; STATE="${ROUTER_STATE:-/var/llm-router}"
LABEL=local.llm-router; ACCOUNT=_llmrouter
PLIST="${ROUTER_PLIST:-/Library/LaunchDaemons/$LABEL.plist}"
UV="${UV:-/opt/homebrew/bin/uv}"; PYTHON=3.14.7      # the version the tests used; an old uv does not know it
# uv 0.14.0 of Homebrew (arm64_tahoe), equal to the file in the bottle 6e79e45a... that formulae.brew.sh lists. The
# owner of the Mac can replace the file in /opt/homebrew, so root runs only a copy of its own with this SHA-256.
UV_SHA256=4e36aa53bf5b840d47371384ad6b5e3e407ef9e96c985ed2a40efd893da8e099
TEST="${ROUTER_INSTALL_TEST:-}"
[[ -z "$TEST" ]] || UV_SHA256="${ROUTER_TEST_UV_SHA256:-$UV_SHA256}"
ACTION=install; PRINT=""
for arg in "$@"; do
  case "$arg" in
    --print) PRINT=1 ;;
    rollback|stop) ACTION="$arg" ;;
    *) echo "usage: sudo bash $0 [rollback|stop] [--print]" >&2; exit 64 ;;
  esac
done
[[ -n "$PRINT$TEST" || "$(id -u)" == 0 ]] || { echo "install: run it with sudo" >&2; exit 77; }
export HOME="${ROUTER_HOME:-/var/root}"      # sudo keeps the home of the caller: root must not write files there
run() { if [[ -n "$PRINT" ]]; then echo "+ $*"; else "$@"; fi; }
sys() { if [[ -n "$PRINT$TEST" ]]; then echo "+ $*"; else "$@"; fi; }

stop_service() {
  if [[ -n "$PRINT$TEST" ]] || launchctl print "system/$LABEL" >/dev/null 2>&1; then
    sys launchctl bootout "system/$LABEL"
    [[ -n "$PRINT$TEST" ]] || for _ in $(seq 1 60); do
      launchctl print "system/$LABEL" >/dev/null 2>&1 || break; sleep 0.5
    done
  fi
}
start_service() {
  sys launchctl bootstrap system "$PLIST"
  if [[ -n "$PRINT$TEST" ]]; then return; fi
  for _ in $(seq 1 90); do
    if curl -fsS --max-time 2 http://127.0.0.1:4000/health/liveliness >/dev/null 2>&1; then
      echo "the router answers on http://127.0.0.1:4000"; return
    fi
    sleep 1
  done
  echo "install: the router did not start; read $STATE/logs/router.log, or go back with: sudo bash $0 rollback" >&2
  exit 69
}
free_id() {     # the first number of 450-499 (the macOS range for service accounts) that no user and no group has
  local used id
  used="$(dscl . -list /Users UniqueID | awk '{print $2}'; dscl . -list /Groups PrimaryGroupID | awk '{print $2}')"
  for id in $(seq 450 499); do grep -qx "$id" <<<"$used" || { echo "$id"; return; }; done
  echo "install: no free account number" >&2; exit 65
}

if [[ "$ACTION" == stop ]]; then
  stop_service
  run rm -f "$PLIST"
  echo "stopped. Files kept: $ROOT, $STATE. The tailnet address: tailscale serve reset (it removes every address of this Mac)"
  exit 0
fi
if [[ "$ACTION" == rollback ]]; then
  [[ -L "$ROOT/previous" ]] || { echo "install: there is no previous version" >&2; exit 66; }
  OLD="$(readlink "$ROOT/previous")"; NEW="$(readlink "$ROOT/current")"
  stop_service
  run ln -sfhn "$OLD" "$ROOT/current"; run ln -sfhn "$NEW" "$ROOT/previous"
  start_service
  echo "now: $OLD; before: $NEW"
  exit 0
fi

for f in requirements.lock config.yaml sandbox.sb run-router.sh; do
  [[ -f "$HERE/$f" ]] || { echo "install: missing $HERE/$f" >&2; exit 66; }
done
[[ -x "$UV" ]] || { echo "install: uv not found at $UV; set UV=<path>" >&2; exit 66; }
VERSION="$(sed -nE 's/^litellm==([^ ]+).*/\1/p' "$HERE/requirements.lock")"
CONTENT="$(cat "$HERE/requirements.lock" "$HERE/config.yaml" "$HERE/sandbox.sb" "$HERE/run-router.sh" | shasum -a 256 | cut -c1-8)"
RELEASE="releases/$VERSION-$CONTENT"; DIR="$ROOT/$RELEASE"

# 0. A copy of uv that only root can change, checked before it runs.
if [[ ! -d "$DIR" ]]; then
  run mkdir -p "$ROOT"
  run rm -f "$ROOT/uv"
  run install -m 0755 "$UV" "$ROOT/uv"
  if [[ -n "$PRINT" ]]; then echo "+ check that the SHA-256 of $ROOT/uv is $UV_SHA256"
  elif [[ "$(shasum -a 256 "$ROOT/uv" | cut -d' ' -f1)" != "$UV_SHA256" ]]; then
    rm -f "$ROOT/uv"
    echo "install: $UV is not the uv that this script expects (UV_SHA256); nothing was installed" >&2; exit 67
  fi
  UV="$ROOT/uv"
fi

# 1. The account. It is in no other group: `staff` can open /Users/<name> on this Mac.
if [[ -n "$PRINT$TEST" ]] || ! dscl . -read "/Users/$ACCOUNT" >/dev/null 2>&1; then
  ID="$(free_id)"
  sys dscl . -create "/Groups/$ACCOUNT" PrimaryGroupID "$ID"
  sys dscl . -create "/Groups/$ACCOUNT" Password '*'
  sys dscl . -create "/Users/$ACCOUNT" UniqueID "$ID"
  sys dscl . -create "/Users/$ACCOUNT" PrimaryGroupID "$ID"
  sys dscl . -create "/Users/$ACCOUNT" UserShell /usr/bin/false
  sys dscl . -create "/Users/$ACCOUNT" NFSHomeDirectory /var/empty
  sys dscl . -create "/Users/$ACCOUNT" RealName "LLM router"
  sys dscl . -create "/Users/$ACCOUNT" IsHidden 1
  sys dscl . -create "/Users/$ACCOUNT" Password '*'
fi

# 2. Code and configuration, in a directory of their own per version. uv checks each file against its hash, and
#    takes only ready packages: no package code is executed during the installation.
run mkdir -p "$ROOT/releases" "$ROOT/python"
if [[ -d "$DIR" ]]; then
  echo "kept: $DIR"
else
  TMP="$DIR.partial"
  run rm -rf "$TMP"; run mkdir -p "$TMP"
  run env UV_CACHE_DIR="$ROOT/cache" UV_PYTHON_INSTALL_DIR="$ROOT/python" "$UV" python install --no-config --no-bin "$PYTHON"
  run env UV_CACHE_DIR="$ROOT/cache" UV_PYTHON_INSTALL_DIR="$ROOT/python" "$UV" venv --quiet --no-config \
    --managed-python --python "$PYTHON" --relocatable "$TMP/venv"
  run env UV_CACHE_DIR="$ROOT/cache" "$UV" pip sync --quiet --no-config --python "$TMP/venv/bin/python" \
    --require-hashes --only-binary :all: --link-mode copy --default-index https://pypi.org/simple "$HERE/requirements.lock"
  for f in config.yaml sandbox.sb requirements.lock; do run install -m 0644 "$HERE/$f" "$TMP/$f"; done
  run install -m 0755 "$HERE/run-router.sh" "$TMP/run-router.sh"
  run mv "$TMP" "$DIR"
  run rm -rf "$ROOT/cache" "$ROOT/uv"
fi
sys chown -R root:wheel "$ROOT"
run chmod -R go-w "$ROOT"

# 3. The state directory, once. Later the service account controls it, and root must not follow what is in it.
#    The key is made here and shown nowhere.
if [[ ! -d "$STATE" ]]; then
  if [[ -n "$PRINT" ]]; then echo "+ write a new random key to $STATE/client.key"
  else
    rm -rf "$STATE.new"
    (umask 077; mkdir -p "$STATE.new/logs" "$STATE.new/chatgpt" "$STATE.new/tmp"
     printf 'sk-%s' "$(openssl rand -hex 32)" > "$STATE.new/client.key")
    mv "$STATE.new" "$STATE"
  fi
  sys chown -R "$ACCOUNT:$ACCOUNT" "$STATE"
fi

# 4. The service.
write_plist() {
  cat > "$PLIST" <<PLIST_END
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>UserName</key><string>$ACCOUNT</string>
  <key>GroupName</key><string>$ACCOUNT</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$ROOT/current/run-router.sh</string><string>service</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>15</integer>
</dict></plist>
PLIST_END
  chmod 0644 "$PLIST"
}
stop_service
if [[ -L "$ROOT/current" && "$(readlink "$ROOT/current")" != "$RELEASE" ]]; then
  run ln -sfhn "$(readlink "$ROOT/current")" "$ROOT/previous"
fi
run ln -sfhn "$RELEASE" "$ROOT/current"
if [[ -n "$PRINT" ]]; then echo "+ write $PLIST"; else write_plist; fi
start_service
echo "installed: $DIR"
