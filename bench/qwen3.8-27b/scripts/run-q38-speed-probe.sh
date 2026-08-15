#!/usr/bin/env bash
# Qwen3.8-27B campaign Task 1 — preflight + 3-question speed probe (MLX 6-bit).
#
# The 6-bit MLX build is the apples-to-apples match for the Qwen3.6-27B daily
# driver (mlx-community/Qwen3.6-27B-6bit, 22.8 GB, ~20 t/s gen, 67 s prefill
# @ 8.5k) — same format, same quant, same runtime, so the only variable is the
# model generation. MTP is explicitly OFF here: it is a separate axis (Task 3),
# and the 3.6 verdict says it is workload-dependent, not a free win.
#
# Usage: bash bench/qwen3.8-27b/scripts/run-q38-speed-probe.sh [6bit|8bit]
set -u
ROOT=/Users/vitor/LocalProjects/local-llms
LOGDIR=$ROOT/bench/qwen3.8-27b/logs
mkdir -p "$LOGDIR"
DRIVER=$LOGDIR/q38-speed-probe-driver.log
LMS=/Users/vitor/.lmstudio/bin/lms
say(){ echo "=== $* $(date -Iseconds) ===" | tee -a "$DRIVER"; }

# NOTE: `lms load` takes LM Studio's *model key* (what `lms ls` prints), not the
# HF repo path — the repo path 404s with "Model not found". Same trap as the
# `mlx-community/...` path on the 3.6 card.
QUANT=${1:-6bit}
case "$QUANT" in
  6bit) MODEL_KEY="qwen3.8-27b-mlx@6bit" ;;
  8bit) MODEL_KEY="qwen3.8-27b-mlx@8bit" ;;
  *) say "ABORT: unknown quant '$QUANT' (use 6bit|8bit)"; exit 1 ;;
esac
ALIAS="$MODEL_KEY"
say "target: $MODEL_KEY (alias $ALIAS)"

# --- disk preflight (2026-07-12 incident rule) ---
FREE_GB=$(df -g /System/Volumes/Data | awk 'NR==2{print $4}')
[ "$FREE_GB" -ge 150 ] || { say "ABORT: only ${FREE_GB}GB free (<150)"; exit 1; }
say "disk ok: ${FREE_GB}GB free"

# --- sole-model preflight ---
pgrep -f mlx_lm.server >/dev/null && { say "ABORT: mlx_lm.server running"; exit 1; }
# `lms ps` writes nothing to stdout when nothing is loaded (the "No models are
# currently loaded" hint goes to stderr) — so a non-empty stdout means a resident model.
if "$LMS" ps 2>/dev/null | grep -q .; then
  say "ABORT: LM Studio already has a model loaded — unload first (lms unload --all)"
  exit 1
fi
say "sole-model ok"

# --- load at 65,536 ctx, parallel 1 (the agentic config the 3.6 baseline used) ---
# --parallel 1: LM Studio's JIT default is 4, which splits the KV budget and is not
# what the 3.6 numbers were taken under. Explicit load, never JIT, or the probe
# silently measures a different configuration.
set -o pipefail
"$LMS" load "$MODEL_KEY" --context-length 65536 --parallel 1 --gpu max \
  --no-speculative-draft-mtp --identifier "$ALIAS" -y 2>&1 | tee -a "$DRIVER" \
  || { say "ABORT: lms load failed"; exit 1; }
set +o pipefail
curl -sf http://127.0.0.1:1234/v1/models >/dev/null || { say "ABORT: LM Studio API not reachable"; exit 1; }
"$LMS" ps 2>/dev/null | tee -a "$DRIVER"
say "loaded"

# --- thinking check: one generation, record reasoning tokens ---
# Qwen3.8 ships thinking ON by default (effort xhigh). We do NOT disable it —
# we measure it, because the reasoning tax is part of this model's real cost.
curl -s http://127.0.0.1:1234/v1/chat/completions -H 'Content-Type: application/json' \
  -d "{\"model\":\"$ALIAS\",\"messages\":[{\"role\":\"user\",\"content\":\"Why is the sky blue? One sentence.\"}],\"max_tokens\":2048,\"temperature\":0}" \
  > "$LOGDIR/q38-$QUANT-thinkcheck.json"
"$ROOT/.venv/bin/python" - "$LOGDIR/q38-$QUANT-thinkcheck.json" <<'PY' | tee -a "$DRIVER"
import json, sys
d = json.load(open(sys.argv[1]))
u = d.get("usage", {})
rt = u.get("completion_tokens_details", {}).get("reasoning_tokens", 0)
msg = d["choices"][0]["message"]
body = msg.get("content") or ""
print(f"reasoning_tokens={rt} completion_tokens={u.get('completion_tokens')}")
print(f"has_reasoning_field={'reasoning' in msg or 'reasoning_content' in msg}")
print(f"content_starts_with_think={body.lstrip().startswith('<think')}")
print("answer:", body.strip()[:160].replace("\n", " "))
PY

# --- memory snapshot while resident ---
"$ROOT/.venv/bin/python" - <<'PY' | tee -a "$DRIVER"
import subprocess
out = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
pg = {l.split(":")[0].strip(): int(l.split(":")[1].strip().rstrip(".")) for l in out.splitlines() if ":" in l and l.split(":")[1].strip().rstrip(".").isdigit()}
gb = lambda k: round(pg.get(k, 0) * 16384 / 1024**3, 1)
print(f"mem: active={gb('Pages active')}GB wired={gb('Pages wired down')}GB "
      f"compressed={gb('Pages occupied by compressor')}GB free={gb('Pages free')}GB")
sw = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True).stdout.strip()
print("swap:", sw)
PY

# --- 3-question speed probe (same questions as the ds4/llama.cpp baseline) ---
export LMSTUDIO_URL=http://127.0.0.1:1234/v1
cd "$ROOT/tools/local-llm-bench-m4-32gb"
"$ROOT/.venv/bin/python" scripts/speed_probe.py "$ALIAS" results/speed_probe 2>&1 | tee -a "$DRIVER"
say "speed probe done — raw in tools/local-llm-bench-m4-32gb/results/speed_probe/"
