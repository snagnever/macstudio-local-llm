#!/usr/bin/env bash
# Install or update the model router on the rig (README.md). Run it on the rig, from a copy of this directory.
# usage: sudo bash install.sh [--print]     install this version and start it; --print shows each action, changes nothing
#             --full                        install every package again; without it, a fast update copies the packages of
#                                           the active version when they are the right ones
#        sudo bash install.sh rollback      go back to the version before this one
#             --port-4001-closed            needed when that version is from before the web panel
#        sudo bash install.sh stop          stop the service and remove it from the start of the Mac; keeps all files
# It makes: the account _llmrouter (no login, no password, own group), /opt/llm-router (code and configuration, owned
# by root, so the router cannot change its own code), /var/llm-router (keys, ChatGPT login, database, logs; only the
# account reads it) and the services local.llm-router and local.llm-router-db. It publishes nothing to the network:
# README.md, "Install".
# Exit 64: unknown argument; 65: no free account number; 66: a missing file or confirmation; 67: a file is not the expected one,
#      or an account other than root can change it;
#      69: the router did not start; 77: not root.
# ROUTER_INSTALL_TEST=1 (tests): no root, the account and service commands are printed and not executed.
set -euo pipefail
PATH=/usr/bin:/bin:/usr/sbin:/sbin
umask 022
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="${ROUTER_ROOT:-/opt/llm-router}"; STATE="${ROUTER_STATE:-/var/llm-router}"
LABEL=local.llm-router; ACCOUNT=_llmrouter
PLIST="${ROUTER_PLIST:-/Library/LaunchDaemons/$LABEL.plist}"; DB_LABEL=$LABEL-db; DB_PLIST="${PLIST%.plist}-db.plist"
UV="${UV:-/opt/homebrew/bin/uv}"; PYTHON=3.13.15     # the minor version of the LiteLLM image: 3.14 needs 28 s to load its database client
# uv 0.14.0 of Homebrew (arm64_tahoe), equal to the file in the bottle 6e79e45a... that formulae.brew.sh lists. The
# owner of the Mac can replace the file in /opt/homebrew, so root runs only a copy of its own with this SHA-256.
UV_SHA256=4e36aa53bf5b840d47371384ad6b5e3e407ef9e96c985ed2a40efd893da8e099
# The number of the build steps. Increase it when build_packages changes: a fast update then does not reuse the packages
# that the old steps made.
BUILD=1
TEST="${ROUTER_INSTALL_TEST:-}"; PROTOCOL="=https"; OWNER=0
[[ -z "$TEST" ]] || { UV_SHA256="${ROUTER_TEST_UV_SHA256:-$UV_SHA256}"; PROTOCOL="=https,file"; OWNER="$(id -u)"; }
ACTION=install; PRINT=""; CLOSED=""; FULL=""
for arg in "$@"; do
  case "$arg" in
    --print) PRINT=1 ;;
    --port-4001-closed) CLOSED=1 ;;
    --full) FULL=1 ;;
    rollback|stop) ACTION="$arg" ;;
    *) echo "usage: sudo bash $0 [--full|rollback [--port-4001-closed]|stop] [--print]" >&2; exit 64 ;;
  esac
done
[[ -n "$PRINT$TEST" || "$(id -u)" == 0 ]] || { echo "install: run it with sudo" >&2; exit 77; }
export HOME="${ROUTER_HOME:-/var/root}"      # sudo keeps the home of the caller: root must not write files there
run() { if [[ -n "$PRINT" ]]; then echo "+ $*"; else "$@"; fi; }
sys() { if [[ -n "$PRINT$TEST" ]]; then echo "+ $*"; else "$@"; fi; }

stop_service() {      # the router first, then its database
  local label
  for label in "$LABEL" "$DB_LABEL"; do
    if [[ -n "$PRINT$TEST" ]] || launchctl print "system/$label" >/dev/null 2>&1; then
      sys launchctl bootout "system/$label"
      [[ -n "$PRINT$TEST" ]] || for _ in $(seq 1 60); do
        launchctl print "system/$label" >/dev/null 2>&1 || break; sleep 0.5
      done
    fi
  done
}
write_plist() {       # <file> <label> <script>
  if [[ -n "$PRINT" ]]; then echo "+ write $1"; return; fi
  cat > "$1" <<PLIST_END
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$2</string>
  <key>UserName</key><string>$ACCOUNT</string>
  <key>GroupName</key><string>$ACCOUNT</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$ROOT/current/$3</string><string>service</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>15</integer>
</dict></plist>
PLIST_END
  chmod 0644 "$1"
}
start_service() {
  # A version from before the panel has no database: `rollback` can go to one.
  if [[ -n "$PRINT" || -f "$ROOT/current/run-db.sh" ]]; then
    write_plist "$DB_PLIST" "$DB_LABEL" run-db.sh
    sys launchctl bootstrap system "$DB_PLIST"
  else
    run rm -f "$DB_PLIST"
  fi
  write_plist "$PLIST" "$LABEL" run-router.sh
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

only_root() {     # <directory> [find option]: no other account can change it or what is in it (owner, mode and ACL of each file)
  local dir="$1" found; shift
  [[ -d "$dir" && ! -L "$dir" ]] || return 1
  found="$(find "$dir" "$@" "(" ! -user "$OWNER" -o -acl -o ! -type l "(" -perm -020 -o -perm -002 ")" ")" -print -quit 2>&1)" && [[ -z "$found" ]]
}
trusted() {       # <releases/name>: a release in $ROOT/releases that no other account can change
  [[ "$1" =~ ^releases/[^/]+$ && "$1" != releases/.. ]] && only_root "$ROOT/$1"
}
check_shared() {  # stop when another account can replace a release, or change the Python that every release uses
  # The script does not repair or remove them: root starts that Python to compile, and the router that runs needs it.
  local dir
  for dir in "$ROOT" "$ROOT/releases" "$ROOT/python"; do
    [[ -e "$dir" || -L "$dir" ]] || continue
    if [[ "$dir" == "$ROOT/python" ]]; then only_root "$dir"; else only_root "$dir" -maxdepth 0; fi || {
      echo "install: another account can change $dir; nothing was changed. README.md, \"Update\", has the next step" >&2; exit 67; }
  done
}

if [[ "$ACTION" == stop ]]; then
  stop_service
  run rm -f "$PLIST" "$DB_PLIST"
  echo "stopped. Files kept: $ROOT, $STATE. The tailnet address: tailscale serve reset (it removes every address of this Mac)"
  exit 0
fi
if [[ "$ACTION" == rollback ]]; then
  [[ -L "$ROOT/previous" ]] || { echo "install: there is no previous version" >&2; exit 66; }
  OLD="$(readlink "$ROOT/previous")"; NEW="$(readlink "$ROOT/current")"
  if [[ ! -f "$ROOT/$OLD/run-db.sh" && -z "$CLOSED" ]]; then
    echo "install: in $OLD the client key is the administrator key, so the port of the panel must be closed first." >&2
    echo "Run this without sudo: tailscale serve --https=4001 off" >&2
    echo "Then: sudo bash $0 rollback --port-4001-closed" >&2
    exit 66
  fi
  check_shared
  trusted "$OLD" || { echo "install: another account can change $OLD; nothing was changed. Install the version again, with --full" >&2; exit 67; }
  stop_service
  run ln -sfhn "$OLD" "$ROOT/current"; run ln -sfhn "$NEW" "$ROOT/previous"
  start_service
  echo "now: $OLD; before: $NEW"
  exit 0
fi

FILES=(requirements.lock artifacts.tsv config.yaml sandbox.sb sandbox-db.sb migrate.py run-router.sh run-db.sh)
for f in "${FILES[@]}"; do
  [[ -f "$HERE/$f" ]] || { echo "install: missing $HERE/$f" >&2; exit 66; }
done
VERSION="$(sed -nE 's/^litellm==([^ ]+).*/\1/p' "$HERE/requirements.lock")"
CONTENT="$(cd "$HERE" && cat install.sh "${FILES[@]}" | shasum -a 256 | cut -c1-8)"
RELEASE="releases/$VERSION-$CONTENT"; DIR="$ROOT/$RELEASE"

# Which way: keep the release, copy the packages of the active one (a fast update), or install every package.
PARTS=(venv ui postgres query-engine)     # what build_packages makes; the rest of a release is FILES and `build`
full_reason() {   # why the packages of the active release cannot be used; prints nothing when they can
  local part
  if [[ -n "$FULL" ]]; then echo "the option --full"; return; fi
  if [[ ! -L "$ROOT/current" ]]; then echo "there is no active release"; return; fi
  if ! trusted "$ACTIVE"; then echo "$ACTIVE is missing, is not in $ROOT/releases, or another account can change it"; return; fi
  if [[ ! -f "$ROOT/$ACTIVE/build" ]]; then echo "$ACTIVE has no build file: an older install.sh made it"; return; fi
  for part in "${PARTS[@]}" venv/bin/python; do
    if [[ ! -e "$ROOT/$ACTIVE/$part" ]]; then echo "$ACTIVE has no $part"; return; fi
  done
  if ! grep -qx "python $PYTHON" "$ROOT/$ACTIVE/build"; then echo "the Python version changed"; return; fi
  if ! grep -qx "build $BUILD" "$ROOT/$ACTIVE/build"; then echo "the build number changed"; return; fi
  for part in requirements.lock artifacts.tsv; do
    if ! cmp -s "$HERE/$part" "$ROOT/$ACTIVE/$part"; then echo "$part changed"; return; fi
  done
}
check_shared
ACTIVE="$(readlink "$ROOT/current" || true)"
WAY=full; REASON=""
if [[ -z "$FULL" ]] && trusted "$RELEASE"; then WAY=keep
else
  REASON="$(full_reason)"
  if [[ -n "$REASON" ]]; then echo "full installation: $REASON"
  else WAY=fast; echo "fast update: copy the packages of $ACTIVE (same lock, artifacts.tsv, Python and build number)"; fi
fi

# 0. A copy of uv that only root can change, checked before it runs. Only a full installation needs it.
if [[ "$WAY" == full ]]; then
  [[ -x "$UV" ]] || { echo "install: uv not found at $UV; set UV=<path>" >&2; exit 66; }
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

artifact() { awk -F'\t' -v n="$1" -v c="$2" '$1 == n {print $c}' "$HERE/artifacts.tsv"; }
fetch() {       # <name in artifacts.tsv> <file>: download it, and stop when the SHA-256 is another one
  local url sha token=""
  sha="$(artifact "$1" 3)"; url="$(artifact "$1" 4)"
  if [[ -n "$PRINT" ]]; then echo "+ download $url to $2 and check that its SHA-256 is $sha"; return; fi
  echo "download: $1"
  if [[ "$url" == https://ghcr.io/* ]]; then
    url="${url}sha256:$sha"
    token="$(curl -fsS --proto =https "https://ghcr.io/token?scope=repository:berriai/litellm:pull" | sed -nE 's/.*"token":"([^"]+)".*/\1/p')"
  fi
  # The token is a public one, for anonymous reads. curl does not send it to the server of a redirection.
  curl -fsSL --proto "$PROTOCOL" --retry 3 ${token:+-H "Authorization: Bearer $token"} -o "$2" "$url"
  [[ "$(shasum -a 256 "$2" | cut -d' ' -f1)" == "$sha" ]] || {
    rm -f "$2"; echo "install: $1 is not the file of artifacts.tsv; nothing was installed" >&2; exit 67; }
}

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
build_packages() {      # make PARTS in $TMP. After a change here, increase BUILD.
  run env UV_CACHE_DIR="$ROOT/cache" UV_PYTHON_INSTALL_DIR="$ROOT/python" "$UV" python install --no-config --no-bin "$PYTHON"
  run env UV_CACHE_DIR="$ROOT/cache" UV_PYTHON_INSTALL_DIR="$ROOT/python" "$UV" venv --quiet --no-config \
    --managed-python --python "$PYTHON" --relocatable "$TMP/venv"
  run env UV_CACHE_DIR="$ROOT/cache" "$UV" pip sync --quiet --no-config --python "$TMP/venv/bin/python" \
    --require-hashes --only-binary :all: --link-mode copy --default-index https://pypi.org/simple "$HERE/requirements.lock"
  # The parts of the web panel: its pages, the database client, the program that the client starts, and PostgreSQL.
  SITE="$TMP/venv/lib/python3.13/site-packages"; GET="$TMP/download"
  run mkdir -p "$GET" "$SITE" "$TMP/ui" "$TMP/postgres"
  for f in ui-layer client-layer query-engine postgres; do fetch "$f" "$GET/$f"; done
  run tar -xzof "$GET/ui-layer" -C "$TMP/ui" --strip-components 4 var/lib/litellm/ui
  run tar -xzof "$GET/client-layer" -C "$SITE" --strip-components 5 --exclude '*/__pycache__/*' app/.venv/lib/python3.13/site-packages/prisma
  run tar -xzof "$GET/postgres" -C "$TMP/postgres" --strip-components 1
  if [[ -n "$PRINT" ]]; then echo "+ gunzip $GET/query-engine to $TMP/query-engine"
  else gunzip -c < "$GET/query-engine" > "$TMP/query-engine"; chmod 0755 "$TMP/query-engine"; fi
  run rm -rf "$GET" "$TMP/postgres/include"
  # Compile now, because the service cannot write here. -S: the interpreter reads no file of the packages at its start.
  if [[ -n "$PRINT" ]]; then echo "+ compile $SITE"
  else "$TMP/venv/bin/python" -I -S -m compileall -q -j 0 "$SITE" >/dev/null || true; fi
}
copy_packages() {       # copy PARTS of the active release to $TMP
  # -c: an APFS clone, which uses no more space. On a volume without clones, cp makes a normal copy.
  # -p: the compiled files name the time of their source, so the copy must keep the times.
  for f in "${PARTS[@]}"; do run cp -c -R -p "$ROOT/$ACTIVE/$f" "$TMP/$f"; done
}
run mkdir -p "$ROOT/releases" "$ROOT/python"
if [[ "$WAY" == keep ]]; then
  echo "kept: $DIR"
else
  TMP="$DIR.partial"
  run rm -rf "$TMP"; run mkdir -p "$TMP"
  if [[ "$WAY" == fast ]]; then copy_packages; else build_packages; fi
  for f in config.yaml sandbox.sb sandbox-db.sb requirements.lock artifacts.tsv migrate.py; do run install -m 0644 "$HERE/$f" "$TMP/$f"; done
  for f in run-router.sh run-db.sh; do run install -m 0755 "$HERE/$f" "$TMP/$f"; done
  if [[ -n "$PRINT" ]]; then echo "+ write python $PYTHON and build $BUILD to $TMP/build"
  else printf '%s\n' "python $PYTHON" "build $BUILD" > "$TMP/build"; fi
  # --full, or a release that another account can change: the new one replaces a release of the same name.
  [[ ! -e "$DIR" && ! -L "$DIR" ]] || { run rm -rf "$DIR.old"; run mv "$DIR" "$DIR.old"; }
  run mv "$TMP" "$DIR"
  run rm -rf "$DIR.old" "$ROOT/cache" "$ROOT/uv"
fi
# Not the other releases: one that another account changed must not look like one of root in the next update.
sys chown root:wheel "$ROOT" "$ROOT/releases"
sys chown -R root:wheel "$ROOT/python" "$DIR"
run chmod go-w "$ROOT" "$ROOT/releases"
run chmod -R go-w "$ROOT/python" "$DIR"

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

# 4. The services.
stop_service
if [[ -L "$ROOT/current" && "$(readlink "$ROOT/current")" != "$RELEASE" ]]; then
  run ln -sfhn "$(readlink "$ROOT/current")" "$ROOT/previous"
fi
run ln -sfhn "$RELEASE" "$ROOT/current"
start_service
echo "installed: $DIR"
