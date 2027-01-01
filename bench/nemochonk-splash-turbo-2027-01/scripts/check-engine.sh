#!/usr/bin/env bash
# Run the tests of the Splash source on the GPU and the Neural Engine of the rig.
# usage: check-engine.sh <p1706|p1699|turbo|all> [gsq|oq]
#   with no pack   the results of every kernel against the fixture, then bit for bit; for turbo and all, the Neural Engine's kernels too
#   with a pack    (turbo and all) a prompt read with the Neural Engine against the GPU alone, on the real model
# The M5 of the MacBook runs other kernels than the M4 Max, so a pass there proves nothing here. One Metal test at a time.
# The test `overlap` without a model is not here: it fails on the MacBook for a small Qwen model (plan.md).
set -euo pipefail
case "${1:-}-${2:-}" in p1706-|p1699-|turbo-|all-|turbo-gsq|turbo-oq|all-gsq|all-oq) ;; *) sed -n '3,5p' "$0" >&2; exit 64 ;; esac
SCRIPTS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DIR="${ENGINE_ROOT:-$HOME/.local/opt/qwen38}/splash-v1.9.3-$1" LIB=engine/splash.metallib
if [[ -n "${2:-}" ]]; then
  ROOT="$(cd "$SCRIPTS" && python3 -c 'import sys, arms, splash_profile; print(splash_profile.model_root(arms.PACKS[sys.argv[1]], arms.DRAFT))' "$2")"
  cd "$DIR"
  # The whole projections alone, as the test asks for a large model.
  exec env SPLASH_OVERLAP_FIRST=1 checks/overlap "$LIB" "$ROOT"
fi
cd "$DIR"
MTL_SHADER_VALIDATION=1 checks/nemochonk-target "$LIB" checks/fixture
checks/nemochonk-target "$LIB" checks/fixture bitwise
case "$1" in turbo|all)
  MTL_SHADER_VALIDATION=1 checks/ane-mixers "$LIB" kernels
  checks/ane-mixers "$LIB" split ;;
esac
