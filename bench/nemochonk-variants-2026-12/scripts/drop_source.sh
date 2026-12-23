#!/usr/bin/env bash
# Delete the downloaded source weights of a converted arm, to give the disk back (about 63 GB). RUNS ON THE RIG.
# It deletes one folder only: nemochonk-sources/<source of the arm>, which download.sh fetched. It refuses when the arm
# has a ready pack (exit 64), when the converted pack is missing, or when the load rule does not pass (exit 1).
# usage: drop_source.sh <arm>
# The tests replace VARIANTS_SOURCE_ROOT, VARIANTS_MODEL_ROOT and VARIANTS_DECIDE. bash 3.2 (the rig's).
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARM="${1:?usage: $0 <arm>}"
arm() { python3 "$HERE/scripts/arms.py" "$ARM" "$1"; }
[[ "$(arm convert)" == true ]] || { echo "drop_source: $ARM is not a converted arm" >&2; exit 64; }
MODEL_ROOT="${VARIANTS_MODEL_ROOT:-$HOME/.cache/local-llms/qwen3.8-prefix-cache}"
SOURCE="${VARIANTS_SOURCE_ROOT:-$HOME/.cache/local-llms/nemochonk-sources}/$(arm source)"
[[ -s "$MODEL_ROOT/$(arm pack)/config.json" ]] || { echo "drop_source: no converted pack of $ARM" >&2; exit 1; }
python3 "${VARIANTS_DECIDE:-$HERE/scripts/decide.py}" load "$ARM" > /dev/null || { echo "drop_source: the load rule of $ARM does not pass" >&2; exit 1; }
[[ -d "$SOURCE" ]] || { echo "drop_source: $SOURCE is already gone"; exit 0; }
echo "drop_source: deleting $SOURCE"
rm -r -- "$SOURCE"
