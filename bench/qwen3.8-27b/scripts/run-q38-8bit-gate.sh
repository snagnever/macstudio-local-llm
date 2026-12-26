#!/usr/bin/env bash
# Task 4b — Qwen3.8-27B 8-bit quant control for the gate.
#
# Isolates quantization: run the SAME cheap-signals gate on the 8-bit build,
# temp 0 / seed 42, thinking ON — identical conditions to the 6-bit gate and the
# 3.6 baseline. If 8-bit closes the gap to the 3.6, the 6-bit regression was
# quant-attributable; if 8-bit ~= 6-bit (both below 3.6), it is the model.
#
#   6-bit gate (temp 0): jdhodges 87.5% · Veerman 66.7% · HumanEval 84%
#   3.6 baseline:        jdhodges 95%   · Veerman 83.3% · HumanEval 93%
#
# Detached: nohup bash bench/qwen3.8-27b/scripts/run-q38-8bit-gate.sh >/dev/null 2>&1 & disown
set -u
ROOT=/Users/vitor/LocalProjects/local-llms
LOGDIR=$ROOT/bench/qwen3.8-27b/logs
URL=http://127.0.0.1:1234/v1
MODEL=qwen3.8-27b-mlx@8bit
PY=$ROOT/.venv/bin/python
DRIVER=$LOGDIR/q38-8bit-gate-driver.log
mkdir -p "$LOGDIR"; : > "$DRIVER"
say(){ echo "=== $* $(date -Iseconds) ===" >> "$DRIVER"; }
say "8bit-gate START (quant control, temp 0, thinking ON)"

curl -sf --max-time 5 "$URL/models" >/dev/null || { say "ABORT: LM Studio down"; exit 1; }
CT=$(curl -s --max-time 120 "$URL/chat/completions" -H 'Content-Type: application/json' \
  -d "{\"model\":\"$MODEL\",\"messages\":[{\"role\":\"user\",\"content\":\"What is 2+2? Answer with just the number.\"}],\"max_tokens\":2048,\"temperature\":0}" \
  | "$PY" -c "import json,sys;print(json.load(sys.stdin)['usage']['completion_tokens'])")
say "thinking-on check: completion_tokens=$CT (expect >10)"
[ "$CT" -gt 10 ] || { say "ABORT: thinking OFF"; exit 1; }

cd "$ROOT/tools/local-llm-bench-m4-32gb" || { say "ABORT: harness dir"; exit 1; }
export LMSTUDIO_URL=$URL BENCH_TIMEOUT=3600 TOOLBENCH_MAX_TOKENS=8192
export BENCH_TEMPERATURE=0.0 BENCH_TOP_P=1.0 BENCH_SEED=42

say "t0 — jdhodges (6bit 87.5% / 3.6 95%)"
"$PY" scripts/tool_call_bench.py --model "$MODEL" --suite jdhodges --base-url "$URL" \
  --force --run-prefix toolcall_8bit_t0 > "$LOGDIR/q38-8bit-jdhodges-t0.log" 2>&1; say "jdhodges rc=$?"
say "t0 — veerman (6bit 66.7% / 3.6 83.3%)"
"$PY" scripts/tool_call_bench.py --model "$MODEL" --suite veerman --base-url "$URL" \
  --force --run-prefix toolcall_8bit_t0 > "$LOGDIR/q38-8bit-veerman-t0.log" 2>&1; say "veerman rc=$?"
say "t0 — humaneval 100 (6bit 84% / 3.6 93%)"
"$PY" scripts/bench2.py humaneval --examples 100 --model "$MODEL" \
  --max-tokens 16384 > "$LOGDIR/q38-8bit-humaneval-t0.log" 2>&1; say "humaneval rc=$?"
say "8bit-gate DONE"
