#!/usr/bin/env bash
# Starts the Strata engine (Niko1221/Strata, Metal build from source) as an OpenAI- and Anthropic-compatible server
# for one arm (strata-smoke-2026-11).
# Arm: S = the config that Strata's metal/setup_mac.py wrote (strata-<tag>.json beside the checkout), with
#      --max-context replaced by QWEN38_CTX_SIZE in a per-run copy, so each band runs at its own context.
# env: STRATA_DIR (checkout, default ~/.local/opt/qwen38/strata-v0.2.13), STRATA_CONFIG (config JSON, required),
#      QWEN38_CTX_SIZE (default 32768), QWEN38_STRATA_PORT (default 8080), QWEN38_STRATA_HOST (default 0.0.0.0),
#      QWEN38_STRATA_EXPECTED_COMMIT (checked against the checkout's HEAD, optional)
# usage: run-strata.sh S [--print]
set -euo pipefail
ARM="${1:?usage: $0 S [--print]}"; shift
PRINT=""; [[ "${1:-}" == --print ]] && PRINT=1
[[ "$ARM" == S ]] || { echo "run-strata: unknown arm: $ARM" >&2; exit 64; }
DIR="${STRATA_DIR:-$HOME/.local/opt/qwen38/strata-v0.2.13}"
CFG="${STRATA_CONFIG:?STRATA_CONFIG is required}"
CTX="${QWEN38_CTX_SIZE:-32768}"; PORT="${QWEN38_STRATA_PORT:-8080}"; HOST="${QWEN38_STRATA_HOST:-0.0.0.0}"
RUN_CFG="${TMPDIR:-/tmp}/strata-run-$CTX-$$.json"
CMD=("$DIR/.venv/bin/python" "$DIR/serve/server.py" --engine strata --config "$RUN_CFG" --host "$HOST" --port "$PORT")
if [[ -n "$PRINT" ]]; then echo "config: $CFG (--max-context $CTX)"; echo "${CMD[*]}"; exit 0; fi
[[ -f "$CFG" ]] || { echo "run-strata: config not found: $CFG" >&2; exit 66; }
[[ -x "$DIR/.venv/bin/python" ]] || { echo "run-strata: no .venv in $DIR (run ./setup.sh first)" >&2; exit 66; }
if [[ -n "${QWEN38_STRATA_EXPECTED_COMMIT:-}" ]]; then
  got="$(git -C "$DIR" rev-parse HEAD)"
  [[ "$got" == "$QWEN38_STRATA_EXPECTED_COMMIT"* ]] || { echo "run-strata: HEAD $got != $QWEN38_STRATA_EXPECTED_COMMIT" >&2; exit 65; }
fi
"$DIR/.venv/bin/python" - "$CFG" "$RUN_CFG" "$CTX" <<'PY'
import json, sys
src, dst, ctx = sys.argv[1], sys.argv[2], sys.argv[3]
cfg = json.load(open(src, encoding="utf-8-sig"))
args = cfg["args"]
if "--max-context" not in args:
    sys.exit(f"run-strata: {src} has no --max-context")
args[args.index("--max-context") + 1] = ctx
cfg["open_browser"] = False
json.dump(cfg, open(dst, "w", encoding="utf-8"), indent=1)
PY
exec "${CMD[@]}"
