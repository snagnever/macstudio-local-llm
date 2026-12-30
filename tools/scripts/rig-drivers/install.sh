#!/usr/bin/env bash
# Move the files of the official drivers out of the Hugging Face cache (or out of ~/.cache/local-llms, for the packs
# of NemoChonk and the embedding model) into the drivers root (default ~/rig-drivers), and leave a symbolic link at the old path of each file.
# The move stays on one volume, so it copies no data and a running server keeps its open files. Then copy the launchers
# and the README, and set the user immutable flag (chflags uchg) on each weight file, so rm fails until
# `chflags nouchg` clears the flag.
# Idempotent: a file that is already in the drivers root is not moved again.
# It stops before any change when an installed script differs from the one here, because someone may have edited it in
# the drivers root. It shows the difference: copy a change you want into this folder, then use --replace-scripts.
# usage: install.sh [--print] [--replace-scripts]
#   --print            show each action, and change nothing
#   --replace-scripts  overwrite the installed scripts that differ
# Exit 64: unknown argument; 73: an installed script differs; 66: a manifest file is in neither place; 69: source and destination are on different volumes.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/lib.sh"
PRINT=""; REPLACE=""
for arg in "$@"; do
  case "$arg" in
    --print) PRINT=1 ;;
    --replace-scripts) REPLACE=1 ;;
    *) echo "usage: $0 [--print] [--replace-scripts]" >&2; exit 64 ;;
  esac
done
SCRIPTS=(lib.sh link-cache.sh serve-qwen4-35b.sh serve-flashnext.sh serve-flashnext-heretic.sh serve-nemochonk.sh
         serve-embed.sh embed-service.sh)
run() { if [[ -n "$PRINT" ]]; then echo "+ $*"; else "$@"; fi; }
ROOT="$RIG_DRIVERS_ROOT"
DIFFERENT=""
for f in "${SCRIPTS[@]}"; do
  [[ -e "$ROOT/$f" ]] || continue
  diff -u "$ROOT/$f" "$HERE/$f" >&2 || DIFFERENT+=" $f"
done
if [[ -n "$DIFFERENT" && -z "$REPLACE" ]]; then
  echo "install: these installed scripts differ from $HERE:$DIFFERENT" >&2
  echo "install: read the difference above, then use --replace-scripts to overwrite them" >&2
  [[ -n "$PRINT" ]] || exit 73
fi
run mkdir -p "$ROOT"
while IFS=$'\t' read -r dest repo rev file; do
  target="$ROOT/$dest"; snap="$(cache_path "$repo" "$rev" "$file")"
  if [[ -f "$target" && ! -L "$target" ]]; then
    echo "kept: $dest"
  else
    [[ -e "$snap" ]] || { echo "install: $dest is in neither $ROOT nor the cache ($snap)" >&2; exit 66; }
    # The real file: the blob that the snapshot link points to, or the snapshot file itself (a local pack).
    real="$(/bin/realpath "$snap")"; folder="${target%/*}"
    [[ -d "$folder" ]] || run mkdir -p "$folder"
    if [[ -z "$PRINT" ]]; then
      volumes=($(stat -f %d "$real" "$folder"))
      [[ "${volumes[0]}" == "${volumes[1]}" ]] || { echo "install: $real and $ROOT are on different volumes" >&2; exit 69; }
    fi
    run mv "$real" "$target"
    run ln -s "$target" "$real"
    echo "moved: $dest"
  fi
  case "$dest" in *.gguf|*.safetensors|*/ngram_table.bin) run chflags uchg "$target" ;; esac
done < <(rows "$HERE/manifest.tsv")
for f in README.md DO-NOT-DELETE.md manifest.tsv "${SCRIPTS[@]}"; do
  run install -m 0644 "$HERE/$f" "$ROOT/$f"
done
for f in "${SCRIPTS[@]}"; do
  [[ "$f" == lib.sh ]] || run chmod 0755 "$ROOT/$f"
done
[[ -n "$PRINT" ]] || bash "$ROOT/link-cache.sh"
