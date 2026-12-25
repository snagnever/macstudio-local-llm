#!/usr/bin/env bash
# Move the files of the official drivers out of the Hugging Face cache (or out of ~/.cache/local-llms, for the packs
# of NemoChonk) into the drivers root (default ~/rig-drivers), and leave a symbolic link at the old path of each file. The move stays on one volume, so it copies
# no data and a running server keeps its open files. Then copy the launchers and the README, and set the user
# immutable flag (chflags uchg) on each weight file, so rm fails until `chflags nouchg` clears the flag.
# Idempotent: a file that is already in the drivers root is not moved again.
# usage: install.sh [--print]     --print shows each action and changes nothing.
# Exit 66: a manifest file is in neither place; 69: source and destination are on different volumes.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/lib.sh"
PRINT=""; [[ "${1:-}" == --print ]] && PRINT=1
run() { if [[ -n "$PRINT" ]]; then echo "+ $*"; else "$@"; fi; }
ROOT="$RIG_DRIVERS_ROOT"
run mkdir -p "$ROOT"
while IFS=$'\t' read -r dest repo rev file; do
  target="$ROOT/$dest"; snap="$(cache_path "$repo" "$rev" "$file")"
  if [[ -f "$target" && ! -L "$target" ]]; then
    echo "kept: $dest"
  else
    [[ -e "$snap" ]] || { echo "install: $dest is in neither $ROOT nor the cache ($snap)" >&2; exit 66; }
    # The real file: the blob that the snapshot link points to, or the snapshot file itself (a local pack).
    real="$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$snap")"
    run mkdir -p "$(dirname "$target")"
    if [[ -z "$PRINT" && "$(stat -f %d "$real")" != "$(stat -f %d "$(dirname "$target")")" ]]; then
      echo "install: $real and $ROOT are on different volumes" >&2; exit 69
    fi
    run mv "$real" "$target"
    run ln -s "$target" "$real"
    echo "moved: $dest"
  fi
  case "$dest" in *.gguf|*.safetensors|*/ngram_table.bin) run chflags uchg "$target" ;; esac
done < <(rows "$HERE/manifest.tsv")
for f in README.md DO-NOT-DELETE.md manifest.tsv lib.sh link-cache.sh serve-qwen4-35b.sh serve-flashnext.sh \
  serve-flashnext-heretic.sh serve-nemochonk.sh; do
  run install -m 0644 "$HERE/$f" "$ROOT/$f"
done
run chmod 0755 "$ROOT/link-cache.sh" "$ROOT/serve-qwen4-35b.sh" "$ROOT/serve-flashnext.sh" \
  "$ROOT/serve-flashnext-heretic.sh" "$ROOT/serve-nemochonk.sh"
[[ -n "$PRINT" ]] || bash "$ROOT/link-cache.sh"
