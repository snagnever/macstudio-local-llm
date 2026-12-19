#!/usr/bin/env bash
# Download the candidate pack and the Kvark adapter at their pinned revisions, and check every pinned file of the
# campaign. Runs ON THE RIG.
# usage: download.sh [--hch] [--print]     --hch: also the second candidate (HauhauCS Balanced, 60.5 GB)
#   --print: one line per pack, no network and no disk check
# Needs 250 GB free (DOWNLOAD_MIN_FREE_GB). The last line is "DOWNLOAD: done" on success. bash 3.2 (the rig's).
set -uo pipefail
PY="${DOWNLOAD_PY:-$HOME/.local/opt/qwen38/splash-v1.8.2/python/bin/python3}"
HUB="${HF_HOME:-$HOME/.cache/huggingface}/hub"
MIN_FREE_GB="${DOWNLOAD_MIN_FREE_GB:-250}"
LORA_REPO=Egzakta/Kvark-Sparkle-2.1-35B-A3B-LoRA; LORA_REV=f2e9a2d33df649883b114cba0e578136f74a04b8
# pack|action|repo|revision|files|expected bytes (+-1%)
PACKS="hv|get|OS-Software/Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF|a31d2884817f3a887bf3df014d9ac4106a287b18|Qwen4-35B-A3B-Uncensored-Heretic-v3-UD-Q8_K_XL-*.gguf|62290657568
lora|get|$LORA_REPO|$LORA_REV|adapter_*|91003667
sp|have|Egzakta/Kvark-Sparkle-2.1-35B-A3B-GGUF|306a27333500b073e61e6a057afaf05f07017118|Kvark-Sparkle-2.1-35B-A3B-Q8_0-*.gguf|49930000000
q8|have|unsloth/Qwen4-35B-A3B-GGUF|3260a77d6f04ad2a5b227b1915b6a1d148140fad|UD-Q8_K_XL/*.gguf|62290000000
draft|have|RadixArk/Qwen4-35B-A3B-Dflash2|cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7|*|0"
if [[ "${1:-}" == --hch ]]; then
  shift; PACKS="$PACKS
hc|get|HauhauCS/Qwen4-35B-A3B-Uncensored-HauhauCS-Balanced|0750406588815b19857082c9c05c7ba4ba05ce21|Qwen4-35B-A3B-Uncensored-HauhauCS-Balanced-Q8_K_P.gguf|60488807232"
fi
if [[ "${1:-}" == --print ]]; then
  echo "$PACKS" | while IFS='|' read -r pack act repo rev files bytes; do echo "$pack $act $repo $rev $files"; done; exit 0
fi
[[ $# -eq 0 ]] || { echo "usage: download.sh [--hch] [--print]" >&2; exit 64; }
free_gb="$(df -Pk "$HOME" | awk 'NR==2 {print int($4 / 1048576)}')"
[[ "$free_gb" -ge "$MIN_FREE_GB" ]] || { echo "download: $free_gb GB free, need $MIN_FREE_GB GB" >&2; exit 1; }
[[ -x "$PY" ]] || { echo "download: no python at $PY" >&2; exit 1; }
fail=0
while IFS='|' read -r pack act repo rev files bytes; do
  if [[ "$act" == get ]]; then
    echo "=== $(date '+%F %T') $repo@$rev $files"
    "$PY" -c 'import sys; from huggingface_hub import snapshot_download as d; d(sys.argv[1], revision=sys.argv[2], allow_patterns=[sys.argv[3], "README.md"])' \
      "$repo" "$rev" "$files" < /dev/null || { echo "download: $pack failed" >&2; fail=1; continue; }
  fi
  snap="$HUB/models--${repo//\//--}/snapshots/$rev"
  # $files stays unquoted: it is the glob of the pack.
  kib="$(cd "$snap" 2>/dev/null && du -skL $files 2>/dev/null | awk '{s += $1} END {print s + 0}')"
  have=$((${kib:-0} * 1024))
  if [[ "$have" -le 0 || ( "$bytes" -gt 0 && ( "$have" -lt $((bytes - bytes / 100)) || "$have" -gt $((bytes + bytes / 100)) ) ) ]]; then
    echo "download: $pack: $have bytes in $snap, want $bytes +-1%" >&2; fail=1
  else echo "size ok: $pack $have bytes"; fi
done <<EOF2
$PACKS
EOF2
while read -r sha file; do
  f="$HUB/models--${LORA_REPO//\//--}/snapshots/$LORA_REV/$file"
  [[ "$(shasum -a 256 "$f" 2>/dev/null | cut -d' ' -f1)" == "$sha" ]] && echo "sha ok: $file" \
    || { echo "download: wrong SHA-256: $f" >&2; fail=1; }
done <<EOF3
a945bcee01a23a1ded4e9fd9256c26c7de5d8d8f81e0e0ecf0cd112ed3197417 adapter_model.safetensors
4bc799965903c0ed7867100b292946d89afac2343552a1c9d6ceb29f6e44b024 adapter_config.json
EOF3
[[ "$fail" -eq 0 ]] && echo "DOWNLOAD: done" || { echo "DOWNLOAD: failed"; exit 1; }
