#!/usr/bin/env bash
# Task 4 — Qwen3.8-27B cheap quality signals (the gate before Tasks 5+6).
#
# Baseline to clear (Qwen3.6-27B MLX 6-bit, temp 0 / seed 42, thinking ON):
#   jdhodges 95% (38/40) · Veerman 83.3% · HumanEval 93%   (LCB 62% is Task 5)
#
# Config matches the 3.6 baseline exactly: thinking ON (3.8 default — terse, ~25-100
# reasoning tokens, unlike the 3.6 spirals), served in LM Studio at parallel 1.
# NO template surgery — the 3.6 jdhodges 95% was measured thinking-ON with the
# native LM Studio tool parser, so this is apples-to-apples.
#
#   Phase A (gate)      : temp 0 / seed 42  — deterministic, comparable to 3.6.
#   Phase B (vendor)    : temp 1.0 / top_p 0.95 (card best-practice, thinking),
#                         tool-calling only, seeds 1/2/3 — sampling sensitivity.
#                         top_k 20 omitted (harness sends temp/top_p/seed only);
#                         a minor refinement vs the temp axis.
#
# Detached-run pattern (long bench2 dies under Bash background — known):
#   nohup bash bench/qwen3.8-27b/scripts/run-q38-cheap-signals.sh >/dev/null 2>&1 & disown
set -u
ROOT=/Users/vitor/LocalProjects/local-llms
LOGDIR=$ROOT/bench/qwen3.8-27b/logs
URL=http://127.0.0.1:1234/v1
MODEL=qwen3.8-27b-mlx@6bit
PY=$ROOT/.venv/bin/python
DRIVER=$LOGDIR/q38-cheap-signals-driver.log
mkdir -p "$LOGDIR"
say(){ echo "=== $* $(date -Iseconds) ===" >> "$DRIVER"; }
: > "$DRIVER"
say "cheap-signals START (3.8 6bit, LM Studio, thinking ON)"

FREE_GB=$(df -g /System/Volumes/Data | awk 'NR==2{print $4}')
[ "$FREE_GB" -ge 100 ] || { say "ABORT: ${FREE_GB}GB free"; exit 1; }
curl -sf --max-time 5 "$URL/models" >/dev/null || { say "ABORT: LM Studio down on :1234"; exit 1; }

# Confirm thinking really is ON (3.8 default) before committing ~2h.
CT=$(curl -s --max-time 120 "$URL/chat/completions" -H 'Content-Type: application/json' \
  -d "{\"model\":\"$MODEL\",\"messages\":[{\"role\":\"user\",\"content\":\"What is 2+2? Answer with just the number.\"}],\"max_tokens\":2048,\"temperature\":0}" \
  | "$PY" -c "import json,sys;print(json.load(sys.stdin)['usage']['completion_tokens'])")
say "thinking-on check: completion_tokens=$CT (expect >10)"
[ "$CT" -gt 10 ] || { say "ABORT: thinking appears OFF"; exit 1; }

cd "$ROOT/tools/local-llm-bench-m4-32gb" || { say "ABORT: harness dir"; exit 1; }
export LMSTUDIO_URL=$URL BENCH_TIMEOUT=3600 TOOLBENCH_MAX_TOKENS=8192

# ---------- Phase A — gate, temp 0 / seed 42 ----------
export BENCH_TEMPERATURE=0.0 BENCH_TOP_P=1.0 BENCH_SEED=42
say "PHASE A t0 — jdhodges (baseline 95%)"
"$PY" scripts/tool_call_bench.py --model "$MODEL" --suite jdhodges --base-url "$URL" \
  --force --run-prefix toolcall_t0 > "$LOGDIR/q38-jdhodges-t0.log" 2>&1; say "jdhodges t0 rc=$?"
say "PHASE A t0 — veerman (baseline 83.3%)"
"$PY" scripts/tool_call_bench.py --model "$MODEL" --suite veerman --base-url "$URL" \
  --force --run-prefix toolcall_t0 > "$LOGDIR/q38-veerman-t0.log" 2>&1; say "veerman t0 rc=$?"
say "PHASE A t0 — humaneval 100 (baseline 93%)"
"$PY" scripts/bench2.py humaneval --examples 100 --model "$MODEL" \
  --max-tokens 16384 > "$LOGDIR/q38-humaneval-t0.log" 2>&1; say "humaneval t0 rc=$?"

# ---------- Phase B — vendor temp 1.0 / top_p 0.95, tool-calling x3 seeds ----------
export BENCH_TEMPERATURE=1.0 BENCH_TOP_P=0.95
for S in 1 2 3; do
  export BENCH_SEED=$S
  say "PHASE B t1.0 s$S — jdhodges"
  "$PY" scripts/tool_call_bench.py --model "$MODEL" --suite jdhodges --base-url "$URL" \
    --force --run-prefix toolcall_t1s$S > "$LOGDIR/q38-jdhodges-t1-s$S.log" 2>&1; say "jdhodges t1 s$S rc=$?"
  say "PHASE B t1.0 s$S — veerman"
  "$PY" scripts/tool_call_bench.py --model "$MODEL" --suite veerman --base-url "$URL" \
    --force --run-prefix toolcall_t1s$S > "$LOGDIR/q38-veerman-t1-s$S.log" 2>&1; say "veerman t1 s$S rc=$?"
done
say "cheap-signals DONE"
