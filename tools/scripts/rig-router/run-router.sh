#!/usr/bin/env bash
# Start the router in the foreground. launchd runs this script as the account _llmrouter (install.sh writes the
# service). bash 3.2 (the rig's).
# ROUTER_ROOT  code and configuration, owned by root (default /opt/llm-router)
# ROUTER_STATE keys, password of the panel, ChatGPT login, database and logs, readable only by the service account
#              (default /var/llm-router)
# usage: run-router.sh            start the router
#        run-router.sh service    the same, with the output in $ROUTER_STATE/logs/router.log
#        run-router.sh login      sign in to ChatGPT with a device code, then exit
# Exit 64: unknown argument; 66: a missing file.
set -euo pipefail
umask 077      # LiteLLM writes the ChatGPT login with the default permissions
ROOT="${ROUTER_ROOT:-/opt/llm-router}"; STATE="${ROUTER_STATE:-/var/llm-router}"
PORT="${ROUTER_PORT:-4000}"; HTTPS="${ROUTER_HTTPS:-*:443}"
VENV="$ROOT/current/venv"; KEY="$STATE/client.key"; LIB="$VENV/lib/python3.13/site-packages"
for f in "$VENV/bin/litellm" "$ROOT/current/config.yaml" "$ROOT/current/sandbox.sb" "$ROOT/current/query-engine" "$KEY"; do
  [[ -r "$f" ]] || { echo "run-router: missing $f" >&2; exit 66; }
done
# The interpreter of the venv is a link; the sandbox needs its real directory.
PYTHON="$(cd "$(dirname "$(readlink "$VENV/bin/python")")/.." && pwd -P)"
SANDBOX=(/usr/bin/sandbox-exec -D "STATE=$(cd "$STATE" && pwd -P)" -D "PYTHON=$PYTHON" -D "HTTPS=$HTTPS" -f "$ROOT/current/sandbox.sb")
mkdir -p "$STATE/tmp" "$STATE/chatgpt"
cd "$STATE"
MODE="${1:-}"
if [[ "$MODE" == service ]]; then
  # The account writes its own log. launchd would open the file, in a directory that the account controls.
  LOG="$STATE/logs/router.log"
  [[ ! -f "$LOG" || "$(stat -f %z "$LOG")" -lt 20000000 ]] || mv -f "$LOG" "$LOG.1"
  exec >>"$LOG" 2>&1
fi
# Secrets, made once. master.key: the administrator key, for this service only. salt.key: encrypts what the panel saves in
# the database. ui.password: the password of the user `admin` of the panel.
secret() { [[ -s "$STATE/$1" ]] || { printf '%s%s' "$2" "$(openssl rand -hex "$3")" > "$STATE/$1.new"; mv "$STATE/$1.new" "$STATE/$1"; }; }
secret master.key sk- 32; secret salt.key sk- 32; secret ui.password "" 12
TEST_API="${ROUTER_TEST_CHATGPT_API_BASE:-}"
# Clear the environment, then set only these variables: nothing from launchd or a shell reaches the router. The key
# goes through the environment and not through an argument, because every account can read arguments with `ps`.
for name in $(compgen -e); do unset "$name" 2>/dev/null || true; done
export PATH=/usr/bin:/bin HOME="$STATE" TMPDIR="$STATE/tmp" LANG=en_US.UTF-8
export CHATGPT_TOKEN_DIR="$STATE/chatgpt"
export LITELLM_OFFLINE_MODE=true LITELLM_LOCAL_MODEL_COST_MAP=True      # no download of catalogs at start
export LITELLM_TELEMETRY_DISABLED=true NO_DOCS=True NO_REDOC=True NO_OPENAPI=True
export STORE_MODEL_IN_DB=False                                          # the models come only from config.yaml
SOCKET="$(cd "$STATE" && pwd -P)/run"
export DATABASE_URL="postgresql://llmrouter@localhost/llmrouter?host=$SOCKET" DISABLE_SCHEMA_UPDATE=true      # migrate.py does it
export PRISMA_QUERY_ENGINE_BINARY="$ROOT/current/query-engine" LITELLM_UI_PATH="$ROOT/current/ui"
[[ -z "$TEST_API" ]] || export CHATGPT_API_BASE="$TEST_API"
case "$MODE" in
  ""|service)
    "${SANDBOX[@]}" "$VENV/bin/python" -I -B "$ROOT/current/migrate.py" "$LIB/litellm_proxy_extras/migrations" "$KEY"
    LITELLM_MASTER_KEY="$(cat "$STATE/master.key")"; LITELLM_SALT_KEY="$(cat "$STATE/salt.key")"
    UI_USERNAME=admin; UI_PASSWORD="$(cat "$STATE/ui.password")"
    export LITELLM_MASTER_KEY LITELLM_SALT_KEY UI_USERNAME UI_PASSWORD
    exec "${SANDBOX[@]}" "$VENV/bin/python" -I -B "$VENV/bin/litellm" \
      --config "$ROOT/current/config.yaml" --host 127.0.0.1 --port "$PORT" ;;
  login)
    exec "${SANDBOX[@]}" "$VENV/bin/python" -I -B -c \
      'from litellm.llms.chatgpt.authenticator import Authenticator; Authenticator().get_access_token(); print("signed in")' ;;
  *) echo "usage: $0 [service|login]" >&2; exit 64 ;;
esac
