#!/usr/bin/env bash
# Stage L (user request, 2026-12-09): the pt-BR probe on the chosen Qwen4 arm with and without the LPFchan
# Multilingual-Fix LoRA v3.2, on llama.cpp b11609, because Splash has no --lora. One llama-server loads the adapter
# with scale 0 (--lora-init-without-apply). Before each run, POST /lora-adapters sets scale 0 (off) or 1 (on).
# Both conditions so share one process, one weight file, one effort and one sampling. Runs ON THE RIG. bash 3.2.
# usage: run-lora.sh <arm> [--reps N] [--out-dir D] [--print]
#   arm: q8h q6h sph (the queue passes the arm of results/chosen.json)
#   --reps N     probe runs per condition (default 3), in ABBA order: off on, on off, off on, ...
#   --out-dir D  default results/ptbr-lora; files <arm>-<off|on>-r<N>.jsonl and <arm>-meta.json
#   --print      print the server command and the run order, then exit 0 (no files needed)
# A run whose output already has 30 lines is skipped, so a new start resumes.
# Env: LORA_LLAMA_BIN (default ~/.local/opt/qwen38/llama-b11609), LORA_PORT (8585), LORA_CTX (65536),
#      LORA_BOOT_S (900), LORA_WAIT_S (5, between two health checks and before the kill),
#      LORA_SHA_WANT (tests only), HF_HOME (default ~/.cache/huggingface).
# Exit: 64 usage, 66 a missing binary, weight or adapter (or an adapter with another SHA-256), 69 the server did not come up or the scale did not hold.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=profiles.sh
source "$HERE/scripts/profiles.sh"
BIN="${LORA_LLAMA_BIN:-$HOME/.local/opt/qwen38/llama-b11609}"
PORT="${LORA_PORT:-8585}"; CTX="${LORA_CTX:-65536}"; BOOT_S="${LORA_BOOT_S:-900}"; WAIT_S="${LORA_WAIT_S:-5}"
HUB="${HF_HOME:-$HOME/.cache/huggingface}/hub"
LORA_REV=b34eb577a3a488f593a992c8f7a2f82cbf940a67
LORA_SHA=b126f7b39ce909caab34ba9ab9eb5eb5d69d360bbd56f5367326f49e48979554
LORA="$HUB/models--LPFchan--Qwen4-35B-A3B-Multilingual-Fix-LoRA/snapshots/$LORA_REV/qwen4-35b-a3b-multilingual-fix.gguf"
UNSLOTH="$HUB/models--unsloth--Qwen4-35B-A3B-GGUF/snapshots/3260a77d6f04ad2a5b227b1915b6a1d148140fad"
SPARKLE="$HUB/models--Egzakta--Kvark-Sparkle-2.1-35B-A3B-GGUF/snapshots/306a27333500b073e61e6a057afaf05f07017118"

ARM="${1:-}"; shift || true
REPS=3; OUT="$HERE/results/ptbr-lora"; PRINT=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --reps) REPS="${2:-}"; shift 2 ;;
    --out-dir) OUT="${2:-}"; shift 2 ;;
    --print) PRINT=1; shift ;;
    *) echo "run-lora: unknown option: $1" >&2; exit 64 ;;
  esac
done
case "$REPS" in ''|*[!0-9]*) echo "run-lora: --reps must be a number: $REPS" >&2; exit 64 ;; esac
case "$ARM" in
  q8h) PACK=q8; GLOB="$UNSLOTH/UD-Q8_K_XL/*-00001-of-*.gguf" ;;
  q6h) PACK=q6; GLOB="$UNSLOTH/UD-Q6_K_XL/*-00001-of-*.gguf" ;;
  sph) PACK=sp; GLOB="$SPARKLE/Kvark-Sparkle-2.1-35B-A3B-Q8_0-00001-of-*.gguf" ;;
  *) echo "usage: run-lora.sh <q8h|q6h|sph> [--reps N] [--out-dir D] [--print]" >&2; exit 64 ;;
esac
# The arm's provider profile (geral), as on Splash: the same effort and sampling, now as llama-server flags.
_profile_load "$PACK" geral || exit 64
MODEL="$(ls $GLOB 2>/dev/null | head -1)"; [[ -n "$MODEL" ]] || MODEL="$GLOB"
ALIAS="qwen4-$ARM-lora"
CMD=("$BIN/llama-server" -m "$MODEL" --lora "$LORA" --lora-init-without-apply -c "$CTX" -np 1 -ngl 999 -fa on
     --jinja --reasoning-format deepseek --chat-template-kwargs "{\"reasoning_effort\":\"$P_EFFORT\"}"
     --temp "$P_TEMP" --top-p "$P_TOP_P" --top-k "$P_TOP_K" --min-p "$P_MIN_P" --presence-penalty "$P_PRES"
     --frequency-penalty "$P_FREQ" --repeat-penalty "$P_REP" --host 127.0.0.1 --port "$PORT" -a "$ALIAS")

ORDER=""
r=1
while [[ "$r" -le "$REPS" ]]; do
  if [[ $((r % 2)) -eq 1 ]]; then ORDER="$ORDER off:$r on:$r"; else ORDER="$ORDER on:$r off:$r"; fi
  r=$((r + 1))
done

if [[ "$PRINT" -eq 1 ]]; then
  echo "server: ${CMD[*]}"
  echo "order:$ORDER"
  exit 0
fi

[[ -x "$BIN/llama-server" ]] || { echo "run-lora: no llama-server in $BIN" >&2; exit 66; }
[[ -f "$MODEL" ]] || { echo "run-lora: no weight for $ARM: $GLOB" >&2; exit 66; }
[[ -f "$LORA" ]] || { echo "run-lora: no adapter at $LORA (run scripts/download.sh)" >&2; exit 66; }
[[ "$(shasum -a 256 "$LORA" | cut -d' ' -f1)" == "${LORA_SHA_WANT:-$LORA_SHA}" ]] || { echo "run-lora: adapter SHA-256 is not $LORA_SHA" >&2; exit 66; }
mkdir -p "$OUT" "$HERE/logs"
LOG="$HERE/logs/lora-$ARM-server.log"
BASE="http://127.0.0.1:$PORT"
ts() { date '+%Y-%m-%d %H:%M:%S'; }

echo "$(ts) run-lora: ${CMD[*]}"
"${CMD[@]}" > "$LOG" 2>&1 < /dev/null &
SPID=$!
stop_server() { kill -INT "$SPID" 2>/dev/null; sleep "$WAIT_S"; kill -9 "$SPID" 2>/dev/null; wait "$SPID" 2>/dev/null; }
trap stop_server EXIT

t=0
until curl -sf "$BASE/health" > /dev/null; do
  if ! kill -0 "$SPID" 2>/dev/null; then echo "run-lora: llama-server exited; tail of $LOG:" >&2; tail -20 "$LOG" >&2; exit 69; fi
  if [[ "$t" -ge "$BOOT_S" ]]; then echo "run-lora: no /health after $BOOT_S s" >&2; exit 69; fi
  sleep "$WAIT_S"; t=$((t + WAIT_S))
done
echo "$(ts) run-lora: ready after ${t}s"

set_scale() {  # set_scale <0|1>: set the adapter scale and read it back
  local want="$1" got
  curl -sf -X POST "$BASE/lora-adapters" -H 'Content-Type: application/json' -d "[{\"id\": 0, \"scale\": $want}]" > /dev/null || return 1
  got="$(curl -sf "$BASE/lora-adapters" | python3 -c 'import json,sys; print(float(json.load(sys.stdin)[0]["scale"]))')" || return 1
  python3 -c "import sys; sys.exit(0 if abs($got - $want) < 1e-6 else 1)" || { echo "run-lora: scale is $got, want $want" >&2; return 1; }
}

python3 - "$OUT/$ARM-meta.json" "$ARM" "$MODEL" "$LORA" "$LORA_REV" "$P_EFFORT" "$("$BIN/llama-server" --version 2>&1 | head -1)" \
  "$(shasum -a 256 "$LORA" | cut -d' ' -f1)" "$(curl -sf "$BASE/lora-adapters")" "${CMD[*]}" <<'PY'
import json, sys
out, arm, model, lora, rev, effort, version, sha, adapters, cmd = sys.argv[1:]
json.dump({"arm": arm, "model": model, "lora": lora, "lora_revision": rev, "lora_sha256": sha, "effort": effort,
           "llama_version": version, "adapters_at_boot": json.loads(adapters or "null"), "server_cmd": cmd},
          open(out, "w"), indent=1)
PY

for item in $ORDER; do
  cond="${item%%:*}"; rep="${item##*:}"
  f="$OUT/$ARM-$cond-r$rep.jsonl"
  if [[ -f "$f" ]] && [[ "$(wc -l < "$f" | tr -d ' ')" -ge 30 ]]; then echo "$(ts) skip $f"; continue; fi
  scale=0; [[ "$cond" == on ]] && scale=1
  set_scale "$scale" || exit 69
  echo "$(ts) run-lora: $cond r$rep (scale $scale)"
  rm -f "$f"
  python3 "$HERE/scripts/ptbr_probe.py" --base-url "$BASE/v1" --model "$ALIAS" --out "$f" || exit $?
  python3 "$HERE/scripts/script_mix.py" --jsonl "$f" --field content || true
done
echo "$(ts) run-lora: done"
