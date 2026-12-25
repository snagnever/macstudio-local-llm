#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
SCRIPTS="$ROOT/bench/qwen3.8-prefix-cache/scripts"
CONFIG="$ROOT/bench/qwen3.8-prefix-cache/config/omlx-arms.json"
ARM="${1:-}"
MODE="${2:-}"
OMLX_BIN="${QWEN38_OMLX_BIN:-omlx}"
EXPECTED_OMLX_VERSION="${QWEN38_OMLX_EXPECTED_VERSION:-$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["omlx_version"])' "$CONFIG")}"

case "$ARM" in
  I|J|K|L|M|N|O|T|T8R|T4R|TSW|U|W|X|FN|FR|FM|FG|NX|NH|NN|CV2|CV1|CHH|CDK|HRC|CV2N|CHHN) ;;
  *)
    echo "usage: $0 {I|J|K|L|M|N|O|T|T8R|T4R|TSW|U|W|X|FN|FR|FM|FG|NX|NH|NN|CV2|CV1|CHH|CDK|HRC|CV2N|CHHN} [--print]" >&2
    exit 64
    ;;
esac

if [[ -n "$MODE" && "$MODE" != "--print" ]]; then
  echo "unknown option: $MODE" >&2
  exit 64
fi

if [[ -z "${OMLX_MODEL_ROOT:-}" ]]; then
  echo "OMLX_MODEL_ROOT is required" >&2
  exit 64
fi

case "$ARM" in
  M)
    if [[ -z "${OMLX_DRAFT_2B_PATH:-}" ]]; then
      echo "OMLX_DRAFT_2B_PATH is required for arm M" >&2
      exit 64
    fi
    ;;
  N)
    if [[ -z "${OMLX_DRAFT_08B_PATH:-}" ]]; then
      echo "OMLX_DRAFT_08B_PATH is required for arm N" >&2
      exit 64
    fi
    ;;
  O)
    if [[ -z "${OMLX_ANE_PROFILE:-}" ]]; then
      echo "OMLX_ANE_PROFILE is required for arm O" >&2
      exit 64
    fi
    ;;
esac

# NX/NH/NN (nemochonk-omlx-2026-12) and CV2 to CHHN (nemochonk-variants-2026-12), oMLX 0.8+: the context is a per-model setting, and the global default is 32768.
OMLX_08=""
case "$ARM" in
  NX|NH|NN|CV2|CV1|CHH|CDK|HRC|CV2N|CHHN)
    OMLX_08=1
    if [[ ! "${QWEN38_CTX_SIZE:-}" =~ ^[1-9][0-9]*$ ]]; then
      echo "QWEN38_CTX_SIZE (a positive integer) is required for arm $ARM" >&2
      exit 64
    fi
    ;;
esac

RUN_ID="${QWEN38_OMLX_RUN_ID:-$(date -u +%Y%m%dT%H%M%SZ)-$ARM-$RANDOM}"
if [[ ! "$RUN_ID" =~ ^[A-Za-z0-9._-]+$ || "$RUN_ID" == "." || "$RUN_ID" == ".." ]]; then
  echo "QWEN38_OMLX_RUN_ID must be a safe single path component" >&2
  exit 64
fi
OMLX_BASE_PATH="$ROOT/bench/qwen3.8-prefix-cache/logs/omlx/$RUN_ID"
OMLX_MODEL_DIR="$OMLX_MODEL_ROOT"
OMLX_PORT=8000
DFLASH2_REVISION="dedf8df68adfb1afeaf7b7480c0a0243108177b4"
DFLASH2_PATH="${OMLX_DFLASH2_PATH:-$OMLX_MODEL_ROOT/incoai-Qwen3.8-27B-DFlash2-$DFLASH2_REVISION}"

CONFIG_COMMAND=(
  python3 "$SCRIPTS/omlx_config.py"
  --config "$CONFIG"
  --arm "$ARM"
  --base-path "$OMLX_BASE_PATH"
  --model-root "$OMLX_MODEL_ROOT"
)
case "$ARM" in
  M) CONFIG_COMMAND+=(--draft-2b-path "$OMLX_DRAFT_2B_PATH") ;;
  N) CONFIG_COMMAND+=(--draft-08b-path "$OMLX_DRAFT_08B_PATH") ;;
  O) CONFIG_COMMAND+=(--ane-profile "$OMLX_ANE_PROFILE") ;;
  X) CONFIG_COMMAND+=(--dflash2-path "$DFLASH2_PATH") ;;
  NX|NH|NN|CV2|CV1|CHH|CDK|HRC|CV2N|CHHN) CONFIG_COMMAND+=(--skip-auth --max-context-window "$QWEN38_CTX_SIZE") ;;
esac

if [[ "$MODE" == "--print" ]]; then
  # --print on a host without the packs (the MacBook): fall back to an unvalidated profile instead of failing.
  if ! PROFILE="$("${CONFIG_COMMAND[@]}" --print-profile 2>/dev/null)"; then
    echo "run-omlx: local model paths missing; printing an unvalidated profile" >&2
    PROFILE="$("${CONFIG_COMMAND[@]}" --dry-run)"
  fi
else
  PROFILE="$("${CONFIG_COMMAND[@]}" --print-profile)"
fi
OMLX_CACHE_ENABLED="$(python3 -c 'import json, sys; print(str(json.loads(sys.stdin.read())["cache_enabled"]).lower())' <<<"$PROFILE")"
export OMLX_BASE_PATH OMLX_MODEL_DIR OMLX_PORT OMLX_CACHE_ENABLED

COMMAND=(env "OMLX_BASE_PATH=$OMLX_BASE_PATH" "OMLX_MODEL_DIR=$OMLX_MODEL_DIR" "OMLX_PORT=$OMLX_PORT" "OMLX_CACHE_ENABLED=$OMLX_CACHE_ENABLED" "$OMLX_BIN" serve)

# Optional memory-guard tier (off|safe|balanced|aggressive) for big models that
# barely fit under the Metal wired cap (e.g. Flash-Next oQ4e ~99.6G on a 128G Mac).
if [[ -n "$OMLX_08" ]]; then
  # Fixed for these arms; QWEN38_OMLX_MEMORY_GUARD does not apply. One request at a time (omlx issue 6613).
  COMMAND+=(--host 127.0.0.1 --port "$OMLX_PORT" --headless --no-hf-cache --max-concurrent-requests 1
            --memory-guard balanced --paged-ssd-cache-max-size 100GB --base-path "$OMLX_BASE_PATH")
elif [[ -n "${QWEN38_OMLX_MEMORY_GUARD:-}" ]]; then
  COMMAND+=(--memory-guard "$QWEN38_OMLX_MEMORY_GUARD")
fi

if [[ "$MODE" == "--print" ]]; then
  printf 'profile=%s\n' "$PROFILE"
  [[ -n "$OMLX_08" ]] && printf 'max_context_window=%s\n' "$QWEN38_CTX_SIZE"
  printf '%q ' "${COMMAND[@]}"
  printf '\n'
  exit 0
fi

ALLOWED_OMLX_PIN="${QWEN38_OMLX_EXPECTED_VERSION:-0.6.3rc2}"
if [[ "${EXPECTED_OMLX_VERSION#v}" != "${ALLOWED_OMLX_PIN#v}" ]]; then
  echo "campaign configuration must pin oMLX ${ALLOWED_OMLX_PIN}" >&2
  exit 65
fi
if ! ACTUAL_OMLX_VERSION="$("$OMLX_BIN" --version)"; then
  echo "failed to determine oMLX runtime version" >&2
  exit 69
fi
if [[ "${ACTUAL_OMLX_VERSION#v}" != "${EXPECTED_OMLX_VERSION#v}" ]]; then
  echo "oMLX version mismatch: expected $EXPECTED_OMLX_VERSION, got $ACTUAL_OMLX_VERSION" >&2
  exit 65
fi

exec "${COMMAND[@]}"
