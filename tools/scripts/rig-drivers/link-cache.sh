#!/usr/bin/env bash
# Make each file of the official drivers reachable in the Hugging Face cache, because Splash loads a model by its
# Hub ID and revision. For a file that the cache does not resolve, write a symbolic link in the snapshot folder that
# points to the file in the drivers root. The packs of NemoChonk get their links in ~/.cache/local-llms instead: the
# campaign scripts read them there. Run it after the cache is cleaned or deleted; the launchers run it at start.
# Changes nothing when every file resolves. Exit 66: a file is missing from the drivers root.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/lib.sh"
while IFS=$'\t' read -r dest repo rev file; do
  target="$RIG_DRIVERS_ROOT/$dest"; snap="$(cache_path "$repo" "$rev" "$file")"
  [[ -f "$target" ]] || { echo "link-cache: missing $target" >&2; exit 66; }
  [[ -e "$snap" ]] && continue
  [[ -d "${snap%/*}" ]] || mkdir -p "${snap%/*}"
  ln -sfn "$target" "$snap"
  echo "linked: $snap"
done < <(rows "$HERE/manifest.tsv")
