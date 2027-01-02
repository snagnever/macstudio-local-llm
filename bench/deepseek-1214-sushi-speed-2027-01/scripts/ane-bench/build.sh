#!/usr/bin/env bash
# Build ane_bench. usage: build.sh <checkout of Splash 1.9.3> <output file>
set -euo pipefail
[[ $# == 2 && -f "$1/runtime/ane/Program.mm" ]] || { sed -n 2p "$0" >&2; exit 64; }
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# HERE comes first: its metal/MetalBackend.hpp stands in for the one of Splash.
clang++ -std=c++20 -O3 -fobjc-arc -mmacosx-version-min=15.0 -DACCELERATE_NEW_LAPACK -I "$HERE" -I "$1/runtime" "$HERE/ane_bench.mm" "$1/runtime/ane/Program.mm" \
  -framework Foundation -framework IOSurface -framework Metal -framework Accelerate -o "$2"
