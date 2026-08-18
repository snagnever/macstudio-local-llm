#!/usr/bin/env bash
# Task 6 — Terminal-Bench 2.0 for Qwen3.8-27B (MLX 6-bit) served with MTP, at
# the vendor's recommended thinking sampling.
#
# WHY THIS RUN EXISTS: Tasks 4/4b closed the cheap-signals gate as NO-GO, but
# they measure single-shot tool-calling and code — NOT the agentic-loop axis the
# vendor actually claims to have improved (T-Bench 2.1 73 vs 63). This is the
# honest test of that claim on this rig.
#
# CONFIG (and why):
#   dataset/agent  terminal-bench-2 + terminus-2, --agent-timeout-multiplier 0.5
#                  → identical to the 3.6 baseline (31.5 %, 28/61 of 89, 18.9 h)
#                  so the numbers are comparable.
#   serving        mlx_vlm.server on :8080 with the MTP draft head (block 3).
#                  LM Studio cannot speculate on MLX (batched engine), so MTP
#                  requires this server. ~43 t/s code / ~30 t/s prose vs ~21 off.
#   sampling       vendor thinking preset: temp 1.0, top_p 0.95, top_k 20
#                  (top_k rides in extra_body; the server accepts it).
#
# CAVEATS TO READ THE RESULT WITH:
#   1. terminus-2 is NOT the vendor's harness. The vendor's 73 comes from their
#      own elaborate scaffold; the 3.6 scored 59.3 (vendor) vs 31.5 % here. The
#      meaningful comparison is 3.8 vs the 3.6's 31.5 % ON THIS HARNESS, not 73.
#   2. MTP SPEED IS A CONFOUND, and it favours 3.8. The agent timeout is
#      wall-clock (900 s at 0.5x), so ~2x decode buys the 3.8 more turns. MEASURED
#      AFTER THE RUN: the effect is ~18 %, not ~2x, because prefill dominates the
#      loop (9.2 M input vs 0.41 M output tokens) and MTP does not speed prefill.
#      A win must be discounted for this; a LOSS under this advantage is a very
#      strong signal. RESULT: 21.3 % vs the 3.6's 31.5 % — a loss.
#   3. Sampling differs from the 3.6 baseline (which used terminus-2 defaults).
#   4. terminus-2's JSON action parser logs "Extra text detected before JSON
#      object" against this model — thinking prose leaks ahead of the action
#      block. Harness mismatch, counts against the score.
#
# PREREQ: the MTP server must be up:
#   .venv/bin/python -m mlx_vlm.server \
#     --model  ~/.lmstudio/models/lmstudio-community/Qwen3.8-27B-MLX-6bit \
#     --draft-model ~/.lmstudio/models/mlx-community/Qwen3.8-27B-MTP-8bit \
#     --draft-kind mtp --draft-block-size 3 --host 127.0.0.1 --port 8080
# And Docker must be healthy — if pulls hang with no output, restart Docker
# Desktop (that wedge cost this campaign two failed smokes).
#
# Detached: nohup bash bench/qwen3.8-27b/scripts/run-q38-tbench-mtp.sh >/dev/null 2>&1 & disown
set -u
REPO=/Users/vitor/LocalProjects/local-llms
MODELPATH=/Users/vitor/.lmstudio/models/lmstudio-community/Qwen3.8-27B-MLX-6bit
SERVER=http://127.0.0.1:8080/v1
LOGDIR=$REPO/bench/qwen3.8-27b/logs
DRIVER=$LOGDIR/q38-tbench-mtp-driver.log
RUNLOG=$LOGDIR/q38-tbench-mtp.log

export PATH="$HOME/.local/bin:/Applications/Docker.app/Contents/Resources/bin:/usr/local/bin:$PATH"
export OPENAI_API_BASE="$SERVER"
export OPENAI_API_KEY="mlx-vlm"
export DOCKER_DEFAULT_PLATFORM=linux/amd64

cd "$REPO" || exit 1
mkdir -p "$LOGDIR/tbench-runs"
: > "$DRIVER"
say(){ echo "=== $* $(date -Iseconds) ===" >> "$DRIVER"; }
say "T-Bench 2.0 START — q38 6bit + MTP, vendor sampling (temp 1.0/top_p .95/top_k 20)"

# pre-flight 1: model server up and speculating
curl -s --max-time 10 "$SERVER/models" >/dev/null 2>&1 \
  || { say "ABORT: mlx_vlm.server not reachable at $SERVER"; exit 1; }
grep -q "speculative decoding enabled" "$LOGDIR/mlxvlm-server.log" 2>/dev/null \
  && say "server up, MTP drafter enabled" || say "WARN: could not confirm MTP in server log"

# pre-flight 2: docker healthy (a wedged daemon silently eats the whole run)
docker info >/dev/null 2>&1 || { say "ABORT: docker daemon down"; exit 1; }
docker pull --platform linux/amd64 hello-world:latest >/dev/null 2>&1 \
  || { say "ABORT: docker pull wedged — restart Docker Desktop"; exit 1; }
say "docker healthy (pull works)"

# pre-flight 3: disk
FREE_GB=$(df -g /System/Volumes/Data | awk 'NR==2{print $4}')
[ "$FREE_GB" -ge 100 ] || { say "ABORT: only ${FREE_GB}GB free (89 task images need room)"; exit 1; }
say "disk ${FREE_GB}GB free"

say "launching 89 tasks, -n 1 sequential (expect 15-22 h)"
harbor run \
  --dataset terminal-bench/terminal-bench-2 \
  --agent terminus-2 \
  --model "openai/$MODELPATH" \
  --ak temperature=1.0 \
  --ak 'llm_call_kwargs={"top_p":0.95,"extra_body":{"top_k":20}}' \
  --env docker -n 1 -y --quiet \
  --agent-timeout-multiplier 0.5 \
  --environment-build-timeout-multiplier 3.0 \
  --jobs-dir "$LOGDIR/tbench-runs" \
  --job-name q38-mtp-tbench \
  > "$RUNLOG" 2>&1
RC=$?
say "T-Bench DONE rc=$RC"
grep -E "Mean:|Trials|Exception" "$RUNLOG" | tail -6 >> "$DRIVER"
