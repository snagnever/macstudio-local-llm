#!/usr/bin/env bash
# Tool-call guard of one arm: 20 sessions of 4 turns, no penalty, 131072-token cap in a 262144 context.
# usage: toolcall.sh <arm> [--print]     results/toolcall/<arm>-fp0.jsonl
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARM="${1:?usage: $0 <arm> [--print]}"; shift
export TOOLCALL_CTX=262144 TOOLCALL_PROFILES=0 TOOLCALL_CAMPAIGN_DIR="$HERE"
export TOOLCALL_SAMPLING="--temperature 1.0 --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0 --repetition-penalty 1.0"
exec bash "$HERE/../stack-updates-2026-10/scripts/toolcall-probe.sh" "$ARM" --sessions 20 --max-tokens 131072 "$@"
