#!/usr/bin/env bash
# Run one arm of the splash178-parallel-2026-12 campaign with the 2026-09 driver. CELL picks the runtime and the
# output directories (results/<cell>/, logs/<cell>/); the other arguments are those of run-candidate.sh.
#   CELL=v178 run-arm.sh rc2s 131072 --tag r1        FLASHNEXT_CC_TASK=c CELL=mlx run-arm.sh rm1 131072 --tag r1
# cells: v178, v178c8 (--max-concurrent-requests 8), v177, v150 = Splash; mlx = mlx-serve 26.10.3 (rm* arms only).
# bash 3.2 (the rig's).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CELL="${CELL:-}"; ARM="${1:-}"; CTX="${2:-}"

# The measured sessions must not inherit settings of the shell (or of the Claude Code session) that starts the queue.
for v in $(compgen -e | grep -E '^(CLAUDE|ANTHROPIC|FLASHNEXT_SPLASH_|FLASHNEXT_EFFORT|FLASHNEXT_CC_PAIR|QWEN38_)' || true); do
  unset "$v"
done
case "$CELL" in
  v178) export FLASHNEXT_SPLASH_TAG=1.7.8 ;;
  v178c8) export FLASHNEXT_SPLASH_TAG=1.7.8 FLASHNEXT_SPLASH_XARGS="--max-concurrent-requests 8" FLASHNEXT_SPLASH_REVX=-mc8 ;;
  v177) export FLASHNEXT_SPLASH_TAG=1.7.7 ;;
  v150) export FLASHNEXT_SPLASH_TAG=1.5.0 ;;
  mlx) ;;
  *) echo "run-arm: CELL must be v178, v178c8, v177, v150 or mlx: '$CELL'" >&2; exit 64 ;;
esac
case "$CELL:$ARM" in
  mlx:rm*) ;;
  mlx:*|*:rm*) echo "run-arm: arm '$ARM' does not belong to cell $CELL" >&2; exit 64 ;;
esac

export CLAUDE_BIN="$HOME/.local/opt/harness/claude-2.1.337/claude"
# One work directory per boot: the Claude config directory lives in it, so no session reads the memory or the
# history of an earlier one that had the same tag.
export CLAUDE_PAIR_WORK="$HOME/.cache/flashnext-concurrency/claude-work/splash178/$(date +%Y%m%d-%H%M%S)"
export FLASHNEXT_RESULTS_DIR="$HERE/results/$CELL" FLASHNEXT_LOGS_DIR="$HERE/logs/$CELL"
# rc1 and rm1 run tasks c and d under one tag: one log directory per task keeps both boot logs.
case "$ARM" in rc1|rm1) FLASHNEXT_LOGS_DIR="$FLASHNEXT_LOGS_DIR/task-${FLASHNEXT_CC_TASK:-a}" ;; esac

# The k2c* probes sample /status themselves; do the same for the rc* arms, every 10 s, while this process lives
# (run-candidate.sh keeps the PID after the exec).
TAG=untagged; PRINT=""; prev=""
for a in "$@"; do
  [[ "$prev" == --tag ]] && TAG="$a"
  [[ "$a" == --print ]] && PRINT=1
  prev="$a"
done
if [[ -z "$PRINT" && "$ARM" == rc* ]]; then
  mkdir -p "$FLASHNEXT_LOGS_DIR"; OUT="$FLASHNEXT_LOGS_DIR/$ARM-$CTX-$TAG-status.jsonl"; : > "$OUT"; ME=$$
  ( while kill -0 "$ME" 2>/dev/null; do
      body="$(curl -fsS --max-time 5 http://127.0.0.1:8585/status 2>/dev/null | tr -d '\n' || true)"
      [[ "$body" == \{* ]] && printf '{"t": %s, "status": %s}\n' "$(date +%s)" "$body" >> "$OUT"
      sleep 10
    done ) </dev/null >/dev/null 2>&1 &
fi
exec bash "$HERE/../qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh" "$@"
