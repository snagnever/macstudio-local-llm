#!/usr/bin/env bash
# Run the tests of the Splash source on the GPU and the Neural Engine of the rig: the results against the fixture, then bit for bit.
# usage: check-engine.sh <p1706|p1699|turbo|all>
# The M5 of the MacBook runs other kernels than the M4 Max, so a pass there proves nothing here. One Metal test at a time.
set -euo pipefail
case "${1:-}" in p1706|p1699|turbo|all) ;; *) sed -n '3p' "$0" >&2; exit 64 ;; esac
DIR="${ENGINE_ROOT:-$HOME/.local/opt/qwen38}/splash-v1.9.3-$1" LIB=engine/splash.metallib
cd "$DIR"
MTL_SHADER_VALIDATION=1 checks/nemochonk-target "$LIB" checks/fixture
checks/nemochonk-target "$LIB" checks/fixture bitwise
case "$1" in turbo|all)
  MTL_SHADER_VALIDATION=1 checks/ane-mixers "$LIB" kernels
  checks/ane-mixers "$LIB" split
  checks/overlap "$LIB" ;;
esac
