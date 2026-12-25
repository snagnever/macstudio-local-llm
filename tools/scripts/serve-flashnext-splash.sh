#!/usr/bin/env bash
# Start Qwen3.8-Flash-Next on Splash 1.8.2 (Inco AI): Swift 1.5 GGUF IQ4_XS (ukisai 0142554) with a Q8_0 n-gram table,
# the DFlash2 draft Splash selects, --verify-rows auto, KV int8 (the Splash default). Splash is the daily driver since
# 2026-11-12. The older rollback driver is serve-flashnext-daily-driver.sh (mlx-serve, port 11234).
# Release 1.8.2 and the Q8_0 table since 2026-12-17 (bench/flashnext-ngram-q8-2026-12, arm t8k): at 256K on 1.8.2,
#   against the IQ4_NL table of the ukisai pack, T_turno 5.6 s vs 5.9 s, wired peak 81.2 GB vs 81.4 GB, battery
#   236 vs 229 of 264 (p = 0.17, no gain proven), tool calls 20/20 on both.
#   Not measured on this pair: the 512k and 1m profiles, parallel sessions, a long agent load.
#   The pack is local: bench/flashnext-ngram-q8-2026-12/scripts/build-pack.sh writes it to the Hugging Face cache.
#   The server also accepts the id of the previous pack, ukisai/...:IQ4_XS, so a client that sends it keeps working.
# Rollback to the driver of 2026-12-09 (Splash 1.7.8, IQ4_NL table); set both variables:
#   FLASHNEXT_SPLASH_BIN=$HOME/.local/opt/qwen38/splash-v1.7.8/bin/splash \
#   FLASHNEXT_SPLASH_MODEL=ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS tools/scripts/serve-flashnext-splash.sh
# Release 1.7.8 from 2026-12-09 (bench/splash178-parallel-2026-12): against 1.7.7 on the same day, worst turn at
#   128K 0.98 x, two 256K sessions 1.03 x (16.5 s vs 16.1 s), a pair of Claude Code sessions 0.81 x the wall
#   (258.3 s vs 317.9 s), a pair with subagents 1.09 x (575.4 s vs 525.9 s), no memory wait, zero HTTP errors.
#   Not measured on 1.7.8: the quality battery, 512K and 1M.
# Release 1.7.7 from 2026-12-07 (bench/stack-updates-2026-12, Task 2): T_turno 1.017 x 1.6.1 at 32K and 1.000 x
#   at 256K, two 256K sessions 0.86 x (worst stream), no memory wait, largest gap 5.9 s under --max-memory 64G,
#   tool turns re-prefill 57 tokens (p50) instead of 112 (incoai/splash#947). 1.7.7 runs at most 4 requests at once
#   (--max-concurrent-requests, default 4) and retries a request inside the server after an engine restart.
#   PLE table mode stays auto (the default since 1.6.1, no flag).
#   Older rollback: FLASHNEXT_SPLASH_BIN=$HOME/.local/opt/qwen38/splash-v1.6.1/bin/splash
# Profiles (every one passed speed, memory and quality on Splash 1.4.0 in
#   bench/splash-longctx-2026-10/results/params-512k-1m.md):
#   256k (default) 262144 tokens, native context. T_turno 6.2 s at 256K on 1.7.7, decode ~111 tok/s.
#   512k           524288 tokens; Splash turns YaRN on by itself. T_turno 6.7 s, folga 10.1 GB, longctx 100% (1.4.0;
#                  not measured on 1.6.1).
#   1m             1000000 tokens. The whole window stays resident: T_turno 7.1 s on 1.7.7 and 7.2 s on 1.6.1,
#                  decode ~100 tok/s, needles 7/8 on each (2 reps); a cold 1M prompt takes ~25 min. HumanEval sat
#                  1 question under the G1 margin on 1.4.0 (run noise).
# YaRN above 262144 changes answers to short prompts too: use 512k or 1m only when the context needs it.
# Cache: Splash keeps the hybrid state only where a request ends. Editing or branching a long history before its
#   last saved point (a compaction, a retried turn) re-prefills the whole prompt (incoai/splash#387, #361).
# Concurrency (1.7.8, bench/splash178-parallel-2026-12): two Claude Code sessions finish 22% sooner than in
#   sequence (258.3 s vs 331.9 s); subagents (575.4 s) and 3 or 4 sessions (worst turn 2.3-2.8 x) do not pay off.
#   --max-concurrent-requests 8 did not shorten the pair with subagents (584.9 s vs 575.4 s with the default 4).
# Sampling: Splash defaults equal the model card (temperature 1.0, top_p 0.95, top_k 20, min_p 0) and the
#   default effort is xhigh. Clients must send frequency_penalty 0 (or omit it) and pin the effort per session.
# Overrides: FLASHNEXT_SPLASH_BIN, FLASHNEXT_SPLASH_MODEL (at the same revision), FLASHNEXT_SPLASH_PORT (default 8585), FLASHNEXT_SPLASH_HOST (default 127.0.0.1).
#            Add --print to show the command without starting.
set -euo pipefail

PROFILE="256k"
PRINT=""
for arg in "$@"; do
  case "$arg" in
    256k|512k|1m) PROFILE="$arg" ;;
    --print) PRINT=1 ;;
    *) echo "usage: $0 [256k|512k|1m] [--print]" >&2; exit 64 ;;
  esac
done

BIN="${FLASHNEXT_SPLASH_BIN:-$HOME/.local/opt/qwen38/splash-v1.8.2/bin/splash}"
UKISAI=ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS
MODEL="${FLASHNEXT_SPLASH_MODEL:-rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS}"
HOST="${FLASHNEXT_SPLASH_HOST:-127.0.0.1}"
PORT="${FLASHNEXT_SPLASH_PORT:-8585}"
case "$PROFILE" in
  256k) CTX=262144 ;;
  512k) CTX=524288 ;;
  1m) CTX=1000000 ;;
esac

COMMAND=(
  "$BIN" serve
  --model "$MODEL"
  --host "$HOST" --allowed-host mac-studio --port "$PORT"
  --max-context "$CTX"
  --revision 0142554c963a8653912c0c8283f05f13f63653f3
  --idle-release off --language-only --no-webui --offline
  --verify-rows auto
)
# Clients configured before 2026-12-17 send the ukisai id: serve it as a second name.
[[ "$MODEL" == "$UKISAI" ]] || COMMAND+=(--served-model-name "$UKISAI")

if [[ -n "$PRINT" ]]; then
  echo "${COMMAND[*]}"
  exit 0
fi

[[ -x "$BIN" ]] || { echo "splash binary not found: $BIN" >&2; exit 66; }
# The weights are in ~/rig-drivers (docs/official-drivers.md). The cache holds links to them: write any missing link.
[[ ! -x "$HOME/rig-drivers/link-cache.sh" ]] || bash "$HOME/rig-drivers/link-cache.sh"
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "port $PORT is already in use; stop the running server first" >&2
  exit 69
fi
echo "Flash-Next on Splash ($PROFILE) on http://$HOST:$PORT/v1" >&2
exec "${COMMAND[@]}"
