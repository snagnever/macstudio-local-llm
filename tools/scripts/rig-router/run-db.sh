#!/usr/bin/env bash
# Start the database of the router in the foreground: PostgreSQL for the keys and the request log of the web panel.
# launchd runs this script as the account _llmrouter. It opens no network port: only a socket in $ROUTER_STATE/run, which
# only this account can open. Variables ROUTER_ROOT and ROUTER_STATE: as in run-router.sh.
# usage: run-db.sh           start the database
#        run-db.sh service   the same, with the output in $ROUTER_STATE/logs/db.log
set -euo pipefail
umask 077
ROOT="${ROUTER_ROOT:-/opt/llm-router}"; STATE="$(cd "${ROUTER_STATE:-/var/llm-router}" && pwd -P)"
PG="$(cd "$ROOT/current/postgres" && pwd -P)"
mkdir -p "$STATE/run" "$STATE/logs" "$STATE/tmp"
cd "$STATE"
if [[ "${1:-}" == service ]]; then
  LOG="$STATE/logs/db.log"
  [[ ! -f "$LOG" || "$(stat -f %z "$LOG")" -lt 20000000 ]] || mv -f "$LOG" "$LOG.1"
  exec >>"$LOG" 2>&1
fi
for name in $(compgen -e); do unset "$name" 2>/dev/null || true; done
export PATH=/usr/bin:/bin HOME="$STATE" TMPDIR="$STATE/tmp" LC_ALL=C
SANDBOX=(/usr/bin/sandbox-exec -D "STATE=$STATE" -D "PG=$PG" -f "$ROOT/current/sandbox-db.sb")
if [[ ! -d "$STATE/db" ]]; then      # an interrupted creation leaves only db.new
  rm -rf "$STATE/db.new"
  "${SANDBOX[@]}" -D PROGRAMS=/bin "$PG/bin/initdb" -D "$STATE/db.new" -U postgres --auth=reject --encoding=UTF8 --locale=C
  # The router signs in as `llmrouter`, which is not a superuser: it can run no program and read no file. Nobody can sign
  # in as the superuser `postgres`.
  printf '%s\n' 'CREATE ROLE llmrouter LOGIN' 'CREATE DATABASE llmrouter OWNER llmrouter' |
    "${SANDBOX[@]}" -D PROGRAMS=/var/empty "$PG/bin/postgres" --single -D "$STATE/db.new" postgres
  echo 'local llmrouter llmrouter peer map=router' > "$STATE/db.new/pg_hba.conf"
  echo "router $(id -un) llmrouter" > "$STATE/db.new/pg_ident.conf"
  mv "$STATE/db.new" "$STATE/db"
fi
exec "${SANDBOX[@]}" -D PROGRAMS=/var/empty "$PG/bin/postgres" -D "$STATE/db" -c listen_addresses= -c unix_socket_directories="$STATE/run" \
  -c unix_socket_permissions=0700 -c max_connections=30 -c shared_buffers=64MB
