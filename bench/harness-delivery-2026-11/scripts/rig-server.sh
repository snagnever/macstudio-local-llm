#!/usr/bin/env bash
# Serve one pack on the rig for the harness sessions. Runs ON THE RIG.
# usage: rig-server.sh start <k2|z2|z4|q4|i2s|q8|q6|sp|lq> [--print]  stop the user's server, boot Splash $RIG_SPLASH_TAG
#                                                   (arm rc2, $RIG_CTX) with the pack, print BASE_URL= and MODEL_ID=
#        rig-server.sh stop                         stop the bench server and start the user's server again
#        rig-server.sh env                          print BASE_URL= and MODEL_ID= of the running bench server
# RIG_SPLASH_TAG is 1.6.1 (default), 1.7.7 or 1.7.8; packs q4 and i2s need 1.7.7 or 1.7.8 (stack-updates-2026-12), packs
# q8 q6 sp lq need 1.7.8 (qwen4-vs-flashnext-2026-12). RIG_SPLASH_XARGS (extra Splash flags, e.g. "--reasoning-effort high")
# and RIG_SPLASH_REVX (runtime-revision suffix) pass through as FLASHNEXT_SPLASH_XARGS and FLASHNEXT_SPLASH_REVX.
# RIG_PROFILES_SH (a profiles.sh to source) with RIG_PROFILE (geral|agente, default geral) takes the xargs and the revision
# suffix from profile_xargs <pack> <profile>, so each pack in one matrix run gets its own effort and sampling defaults
# (this replaces RIG_SPLASH_XARGS and RIG_SPLASH_REVX). RIG_SAMPLING_PROXY=<port> starts sampling_proxy.py on that port in
# front of Splash once it is up (log: $LOGS/sampling-proxy-<pack>-<timestamp>.jsonl) and BASE_URL names the proxy; stop kills
# it. Each start keeps its boot log as $LOGS/server-<pack>-<timestamp>.log and prints BOOT_LOG=. RIG_NO_USER_RESTART=1 makes
# stop leave the user's server stopped (a campaign queue owns that).
# RIG_CTX (default 131072) is the boot context of the arm.
# The arm stays up because its --exec command waits for logs/server.stop. bash 3.2 (the rig's).
set -uo pipefail
export PATH="/opt/homebrew/bin:$HOME/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
LOGS="$HERE/logs"; ENVF="$LOGS/server.env"; STOPF="$LOGS/server.stop"; PIDF="$LOGS/server.pid"
RC="$REPO/bench/qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh"
USER_SERVER="$REPO/tools/scripts/serve-flashnext-splash.sh"
PORT=8585
usage() { sed -n '2,17p' "${BASH_SOURCE[0]}" >&2; exit 64; }

port_busy() { lsof -nP -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; }
wait_port_free() { local i; for i in $(seq 1 90); do port_busy || return 0; sleep 2; done; return 1; }
PROXYPID="$LOGS/sampling-proxy.pid"
stop_proxy() { [[ -f "$PROXYPID" ]] && kill "$(cat "$PROXYPID")" 2>/dev/null; rm -f "$PROXYPID"; }
bench_alive() { [[ -f "$PIDF" ]] && kill -0 "$(cat "$PIDF")" 2>/dev/null; }

stop_bench() {
  stop_proxy
  if bench_alive; then
    touch "$STOPF"
    local i; for i in $(seq 1 90); do bench_alive || break; sleep 2; done
    bench_alive && kill "$(cat "$PIDF")" 2>/dev/null
  fi
  rm -f "$STOPF" "$ENVF" "$PIDF"
}

stop_listener() {  # whatever listens on the port: the user's server, or a stray one
  local p; p="$(lsof -nP -tiTCP:$PORT -sTCP:LISTEN 2>/dev/null)"
  [[ -n "$p" ]] && kill -INT $p 2>/dev/null
  wait_port_free
}

cmd="${1:-}"; [[ -n "$cmd" ]] || usage; shift
case "$cmd" in
  start)
    pack="${1:-}"; print="${2:-}"
    tag="${RIG_SPLASH_TAG:-1.6.1}"
    case "$tag" in 1.6.1|1.7.7|1.7.8) ;; *) echo "rig-server: RIG_SPLASH_TAG must be 1.6.1, 1.7.7 or 1.7.8" >&2; exit 64 ;; esac
    case "$pack" in
      k2|z2|z4) ;;
      q4|i2s) [[ "$tag" == 1.7.7 || "$tag" == 1.7.8 ]] || { echo "rig-server: pack $pack needs RIG_SPLASH_TAG=1.7.7 or 1.7.8" >&2; exit 64; } ;;
      q8|q6|sp|lq) [[ "$tag" == 1.7.8 ]] || { echo "rig-server: pack $pack needs RIG_SPLASH_TAG=1.7.8" >&2; exit 64; } ;;
      *) usage ;;
    esac
    hold="printf 'BASE_URL=%s\nMODEL_ID=%s\n' \"\$BASE_URL\" \"\$MODEL_ID\" > '$ENVF'; while [ ! -e '$STOPF' ]; do sleep 2; done"
    envs="FLASHNEXT_SPLASH_TAG=$tag FLASHNEXT_SPLASH_PACK=$pack FLASHNEXT_RESULTS_DIR=$LOGS/server-results FLASHNEXT_LOGS_DIR=$LOGS"
    # Flags with spaces cannot ride in $envs (word-split by env); they go through the environment of the launch.
    export FLASHNEXT_SPLASH_XARGS="${RIG_SPLASH_XARGS:-}" FLASHNEXT_SPLASH_REVX="${RIG_SPLASH_REVX:-}"
    if [[ -n "${RIG_PROFILES_SH:-}" ]]; then
      prof="${RIG_PROFILE:-geral}"
      # shellcheck disable=SC1090
      . "$RIG_PROFILES_SH"
      FLASHNEXT_SPLASH_XARGS="$(profile_xargs "$pack" "$prof")" || { echo "rig-server: no provider profile for $pack/$prof" >&2; exit 64; }
      FLASHNEXT_SPLASH_REVX="-e$(profile_effort "$pack")"; [[ "$prof" == agente ]] && FLASHNEXT_SPLASH_REVX="$FLASHNEXT_SPLASH_REVX-pagente"
    fi
    ctx="${RIG_CTX:-131072}"
    [[ "$ctx" =~ ^[0-9]+$ ]] || { echo "rig-server: RIG_CTX must be a number of tokens" >&2; exit 64; }
    proxy="${RIG_SAMPLING_PROXY:-}"
    [[ -z "$proxy" || "$proxy" =~ ^[0-9]+$ ]] || { echo "rig-server: RIG_SAMPLING_PROXY must be a port" >&2; exit 64; }
    ts="$(date +%Y%m%d-%H%M%S)"; BOOT="$LOGS/server-$pack-$ts.log"
    PROXYLOG="$LOGS/sampling-proxy-$pack-$ts.jsonl"
    PROXY_PY="$REPO/bench/qwen4-vs-flashnext-2026-12/scripts/sampling_proxy.py"
    [[ -n "$FLASHNEXT_SPLASH_XARGS" ]] || unset FLASHNEXT_SPLASH_XARGS
    [[ -n "$FLASHNEXT_SPLASH_REVX" ]] || unset FLASHNEXT_SPLASH_REVX
    if [[ "$print" == "--print" ]]; then
      x=""; [[ -n "${FLASHNEXT_SPLASH_XARGS:-}" ]] && x=" FLASHNEXT_SPLASH_XARGS='$FLASHNEXT_SPLASH_XARGS'"
      [[ -n "${FLASHNEXT_SPLASH_REVX:-}" ]] && x="$x FLASHNEXT_SPLASH_REVX='$FLASHNEXT_SPLASH_REVX'"
      echo "$envs$x bash $RC rc2 $ctx --tag hd-$pack --exec \"$hold\""
      [[ -n "$proxy" ]] && echo "python3 $PROXY_PY --listen $proxy --upstream http://127.0.0.1:$PORT --log $PROXYLOG"
      exit 0; fi
    mkdir -p "$LOGS/server-results"
    stop_bench
    stop_listener || { echo "rig-server: port $PORT still busy" >&2; exit 1; }
    # shellcheck disable=SC2086
    nohup env $envs bash "$RC" rc2 $ctx --tag "hd-$pack" --exec "$hold" < /dev/null > "$BOOT" 2>&1 &
    echo $! > "$PIDF"
    for i in $(seq 1 300); do
      if [[ -s "$ENVF" ]]; then
        if [[ -n "$proxy" ]]; then
          nohup python3 "$PROXY_PY" --listen "$proxy" --upstream "http://127.0.0.1:$PORT" --log "$PROXYLOG" < /dev/null > "$LOGS/sampling-proxy.out" 2>&1 &
          echo $! > "$PROXYPID"; sleep 1
          kill -0 "$(cat "$PROXYPID")" 2>/dev/null || { echo "rig-server: the sampling proxy died; see $LOGS/sampling-proxy.out" >&2; exit 1; }
          sed -i.bak "s#:[0-9]*/v1#:$proxy/v1#" "$ENVF"; rm -f "$ENVF.bak"
        fi
        cat "$ENVF"; echo "BOOT_LOG=$BOOT"; [[ -n "$proxy" ]] && echo "PROXY_LOG=$PROXYLOG"
        exit 0
      fi
      bench_alive || { echo "rig-server: the arm died at boot; see $BOOT" >&2; tail -5 "$BOOT" >&2; exit 1; }
      sleep 2
    done
    echo "rig-server: no server after 600 s" >&2; exit 1 ;;
  stop)
    stop_bench
    if [[ "${RIG_NO_USER_RESTART:-}" == 1 ]]; then wait_port_free || stop_listener; echo "bench server stopped; user server left to the caller"; exit 0; fi
    wait_port_free || stop_listener
    # The port frees before the old Splash process exits, and the launcher then refuses to start
    # ("already serving"). So: watch the launcher, and start it again when it dies before /health answers.
    for try in 1 2 3 4 5; do
      nohup bash "$USER_SERVER" 256k < /dev/null > "$LOGS/user-server.log" 2>&1 &
      upid=$!
      for i in $(seq 1 200); do
        curl -fs -m3 "http://127.0.0.1:$PORT/health" >/dev/null && { echo "user server up"; exit 0; }
        kill -0 "$upid" 2>/dev/null || port_busy || break
        sleep 3
      done
      echo "rig-server: user server start $try failed: $(tail -1 "$LOGS/user-server.log")" >&2
      sleep 10
    done
    echo "rig-server: USER SERVER DID NOT COME BACK" >&2; exit 1 ;;
  env) [[ -s "$ENVF" ]] && cat "$ENVF" || { echo "rig-server: no bench server" >&2; exit 1; } ;;
  *) usage ;;
esac
