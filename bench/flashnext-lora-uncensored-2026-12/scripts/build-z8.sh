#!/usr/bin/env bash
# Build pack z8 on the rig (Task 5b): the z4 files (Swift 1.5 Heretic v2 IQ4_XS-plus) with the Q8_0 n-gram table of t8.
# The table sits in shard 2 of z4. gguf_swap_table.py writes a new shard 2; the other files are cloned with cp -c
# (APFS: no new disk space). The z4 and t8 files are only read. The build stops if the z8 entry already exists.
# usage: build-z8.sh
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SWAP="$HERE/../flashnext-ngram-q8-2026-12/scripts/gguf_swap_table.py"
HUB="${HF_HUB_CACHE:-$HOME/.cache/huggingface/hub}"
REV=bd3bca068a544d459cf42902bf21a0fac00ec853
SRC="$HUB/models--rig-local--Swift-1.5-Flash-Next-Heretic-V2-IQ4_XS-plus-bf16idx/snapshots/$REV"
DST_ROOT="$HUB/models--rig-local--Swift-1.5-Flash-Next-Heretic-V2-IQ4_XS-plus-bf16idx-ngramQ8"
DST="$DST_ROOT/snapshots/$REV"
TABLE="$HUB/models--rig-local--Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8/snapshots/0142554c963a8653912c0c8283f05f13f63653f3/IQ4_XS/Swift-1.5-Qwen3.8-Flash-Next-IQ4_XS-00001-of-00003.gguf"
SHARD=Swift-1.5-Qwen3.8-Flash-Next-Heretic-V2-IQ4_XS-plus

[[ -e "$DST_ROOT" ]] && { echo "already there: $DST_ROOT" >&2; exit 73; }
free_gb=$(df -g "$HUB" | awk 'NR == 2 {print $4}')
echo "free: ${free_gb} GB"
[[ "$free_gb" -ge 140 ]] || { echo "need 140 GB free" >&2; exit 75; }
python3 "$SWAP" --check "$SRC/IQ4_XS/$SHARD-00002-of-00006.gguf"
python3 "$SWAP" --check "$TABLE"
mkdir -p "$DST/IQ4_XS" "$DST_ROOT/refs"
printf %s "$REV" > "$DST_ROOT/refs/main"
for f in "$SRC"/*; do [[ -f "$f" ]] && cp -cL "$f" "$DST/"; done
for n in 1 3 4 5 6; do cp -cL "$SRC/IQ4_XS/$SHARD-0000$n-of-00006.gguf" "$DST/IQ4_XS/"; done
echo "=== $(date '+%F %T') shard 2 with the Q8_0 table"
python3 "$SWAP" "$SRC/IQ4_XS/$SHARD-00002-of-00006.gguf" "$TABLE" "$DST/IQ4_XS/$SHARD-00002-of-00006.gguf"
python3 "$SWAP" --check "$DST/IQ4_XS/$SHARD-00002-of-00006.gguf"
ls -lL "$DST/IQ4_XS"
echo "=== $(date '+%F %T') sha256"
( cd "$DST/IQ4_XS" && printf '%s\n' *.gguf | xargs -P 3 -n 1 shasum -a 256 | sort -k 2 )
echo "=== $(date '+%F %T') BUILD-z8: done"
