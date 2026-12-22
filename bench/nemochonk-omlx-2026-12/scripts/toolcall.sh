#!/usr/bin/env bash
# Tool-call guard of one arm: 20 sessions of 4 turns, no penalty, 131072-token cap in a 262144 context.
# The effort is the arm's (nch sends high). The sampling is the Mistral card's; min_p must go in the request.
# usage: toolcall.sh <arm> [--print]     results/toolcall/<arm>-fp0.jsonl
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARM="${1:?usage: $0 <arm> [--print]}"; shift
EFF=xhigh; [[ "$ARM" == nch ]] && EFF=high
export TOOLCALL_CTX=262144 TOOLCALL_PROFILES=0 TOOLCALL_CAMPAIGN_DIR="$HERE" TOOLCALL_EFFORT="$EFF"
export TOOLCALL_SAMPLING="--temperature 1.0 --top-p 1.0 --top-k 0 --min-p 0.005 --presence-penalty 0 --repetition-penalty 1.0"
exec bash "$HERE/../stack-updates-2026-10/scripts/toolcall-probe.sh" "$ARM" --sessions 20 --max-tokens 131072 "$@"
