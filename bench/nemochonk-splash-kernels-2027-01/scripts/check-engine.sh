#!/usr/bin/env bash
# Run the NemoChonk test of Splash on the GPU of the rig: the results of every kernel against the fixture, then bit for bit.
# usage: check-engine.sh <base|paired|floor|both>
# The M5 of the MacBook runs other kernels than the M4 Max, so a pass there proves nothing here. One Metal test at a time.
set -euo pipefail
case "${1:-}" in base|paired|floor|both) ;; *) sed -n '3p' "$0" >&2; exit 64 ;; esac
DIR="${ENGINE_ROOT:-$HOME/.local/opt/qwen38}/splash-v1.9.3-$1"
MTL_SHADER_VALIDATION=1 "$DIR/checks/nemochonk-target" "$DIR/engine/splash.metallib" "$DIR/checks/fixture"
"$DIR/checks/nemochonk-target" "$DIR/engine/splash.metallib" "$DIR/checks/fixture" bitwise
