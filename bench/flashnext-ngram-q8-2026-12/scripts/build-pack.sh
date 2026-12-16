#!/usr/bin/env bash
# Build pack t8 on the rig: the k2 pack (ukisai Swift 1.5 IQ4_XS at 0142554) with its n-gram table in Q8_0.
# 1. Download shard 2 of the ukisai Q4_K_L pack, same revision: it holds only the Q8_0 table (54.4 GB). The rig has
#    no hf CLI, so the download uses snapshot_download of the Splash 1.7.7 Python, as download-packs.sh of the
#    swift-uncensored campaign did.
# 2. Write the HF cache entry rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8 at the same revision: shard 1
#    rebuilt by gguf_swap_table.py (44.8 -> 70.4 GB), shards 2 and 3 and the top-level files cloned with cp -c (APFS:
#    no new disk space). The k2 files in the cache do not change.
# The build stops before the download if the volume has less than MIN_FREE_GB free.
# usage: build-pack.sh [--print]
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REV=0142554c963a8653912c0c8283f05f13f63653f3
HUB_ROOT="${HF_HUB_CACHE:-$HOME/.cache/huggingface/hub}"
SRC="$HUB_ROOT/models--ukisai--Swift-1.5-Qwen3.8-Flash-Next-GGUF/snapshots/$REV"
DST_ROOT="$HUB_ROOT/models--rig-local--Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8"
DST="$DST_ROOT/snapshots/$REV"
SHARD=Swift-1.5-Qwen3.8-Flash-Next-IQ4_XS
TABLE="$SRC/Q4_K_L/Swift-1.5-Qwen3.8-Flash-Next-Q4_K_L-00002-of-00004.gguf"
PY="${SPLASH_PY:-$HOME/.local/opt/qwen38/splash-v1.7.7/python/bin/python3}"
MIN_FREE_GB="${MIN_FREE_GB:-140}"
CODE="from huggingface_hub import snapshot_download; print(snapshot_download('ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF', revision='$REV', allow_patterns=['Q4_K_L/*-00002-of-00004.gguf']))"

case "${1:-}" in
  "") ;;
  --print)
    echo "download: $PY -c \"$CODE\""
    echo "swap: python3 $HERE/scripts/gguf_swap_table.py $SRC/IQ4_XS/$SHARD-00001-of-00003.gguf $TABLE $DST/IQ4_XS/$SHARD-00001-of-00003.gguf"
    echo "clone: cp -c $SRC/IQ4_XS/$SHARD-0000{2,3}-of-00003.gguf $DST/IQ4_XS/"
    exit 0 ;;
  *) echo "usage: $0 [--print]" >&2; exit 64 ;;
esac

[[ -d "$SRC/IQ4_XS" ]] || { echo "k2 pack not found: $SRC/IQ4_XS" >&2; exit 66; }
free_gb=$(df -g "$HUB_ROOT" | awk 'NR == 2 {print $4}')
echo "free: ${free_gb} GB on the volume of $HUB_ROOT"
if [[ ! -e "$TABLE" && "$free_gb" -lt "$MIN_FREE_GB" ]]; then
  echo "need ${MIN_FREE_GB} GB free for the download and the new shard 1" >&2; exit 75
fi

if [[ ! -e "$TABLE" ]]; then
  echo "=== $(date '+%F %T') download of the Q8_0 table"
  "$PY" -c "$CODE"
fi
python3 "$HERE/scripts/gguf_swap_table.py" --check "$TABLE"

mkdir -p "$DST/IQ4_XS" "$DST_ROOT/refs"
echo "$REV" > "$DST_ROOT/refs/main"
for f in "$SRC"/*; do
  [[ -f "$f" ]] && cp -cL "$f" "$DST/"
done
for n in 2 3; do
  cp -cL "$SRC/IQ4_XS/$SHARD-0000$n-of-00003.gguf" "$DST/IQ4_XS/"
done
echo "=== $(date '+%F %T') shard 1 with the Q8_0 table"
python3 "$HERE/scripts/gguf_swap_table.py" "$SRC/IQ4_XS/$SHARD-00001-of-00003.gguf" "$TABLE" \
  "$DST/IQ4_XS/$SHARD-00001-of-00003.gguf"
python3 "$HERE/scripts/gguf_swap_table.py" --check "$DST/IQ4_XS/$SHARD-00001-of-00003.gguf"
ls -lL "$DST/IQ4_XS"
echo "BUILD: done"
