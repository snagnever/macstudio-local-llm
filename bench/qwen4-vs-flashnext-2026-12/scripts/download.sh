#!/usr/bin/env bash
# Download the pinned weights of the campaign (plan.md section 8.1) with the Splash 1.7.8 Python, then check the
# size of each snapshot (+-1%). Runs ON THE RIG. bash 3.2 (the rig's).
# usage: download.sh [--print]
#   --print  one line per download: "<pack> <repo> <revision> <patterns>"; no network, no disk check.
# Refuses to start (exit 1) when less than $DOWNLOAD_MIN_FREE_GB (default 240) GB are free.
# Env: DOWNLOAD_PY (python with huggingface_hub), HF_HOME (default ~/.cache/huggingface).
# The last line is "DOWNLOAD: done" on success.
set -uo pipefail
export PATH="/opt/homebrew/bin:$HOME/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
PY="${DOWNLOAD_PY:-$HOME/.local/opt/qwen38/splash-v1.7.8/python/bin/python3}"
HUB="${HF_HOME:-$HOME/.cache/huggingface}/hub"
MIN_FREE_GB="${DOWNLOAD_MIN_FREE_GB:-240}"

# lora: the language LoRA of stage L (user request, 2026-12-09), for llama.cpp --lora (scripts/run-lora.sh);
# its peft/ folder is the same adapter for Splash 1.8.1 --lora (stage M).
# Its size is 0 (non-empty only): du counts blocks, which is more than 1% over 17.7 MiB; run-lora.sh checks its SHA-256.
# pack|repo|revision|allow_patterns (python list)|size glob (inside the snapshot)|expected bytes (0 = non-empty only)
PACKS='q8|unsloth/Qwen4-35B-A3B-GGUF|3260a77d6f04ad2a5b227b1915b6a1d148140fad|["UD-Q8_K_XL/*.gguf","README.md"]|UD-Q8_K_XL/*.gguf|62290000000
q6|unsloth/Qwen4-35B-A3B-GGUF|3260a77d6f04ad2a5b227b1915b6a1d148140fad|["UD-Q6_K_XL/*.gguf"]|UD-Q6_K_XL/*.gguf|52210000000
mmproj|unsloth/Qwen4-35B-A3B-GGUF|3260a77d6f04ad2a5b227b1915b6a1d148140fad|["mmproj-F16.gguf"]|mmproj-F16.gguf|900000000
sp|Egzakta/Kvark-Sparkle-2.1-35B-A3B-GGUF|306a27333500b073e61e6a057afaf05f07017118|["Kvark-Sparkle-2.1-35B-A3B-Q8_0-*.gguf","README.md"]|Kvark-Sparkle-2.1-35B-A3B-Q8_0-*.gguf|49930000000
lq|headroomlabs/LeanQwen-35B-A3B-GGUF|ac887ef4e3ca7b025d3c6b527aa85628023d6ad1|["LeanQwen-35B-A3B-Q8_0/*.gguf","README.md"]|LeanQwen-35B-A3B-Q8_0/*.gguf|60020000000
k2-mmproj|ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF|0142554c963a8653912c0c8283f05f13f63653f3|["mmproj-Swift-1.5-Qwen3.8-Flash-Next-BF16.gguf"]|mmproj-Swift-1.5-Qwen3.8-Flash-Next-BF16.gguf|0
lora|LPFchan/Qwen4-35B-A3B-Multilingual-Fix-LoRA|b34eb577a3a488f593a992c8f7a2f82cbf940a67|["qwen4-35b-a3b-multilingual-fix.gguf","README.md","peft/*"]|qwen4-35b-a3b-multilingual-fix.gguf|0'

if [[ "${1:-}" == --print ]]; then
  echo "$PACKS" | while IFS='|' read -r pack repo rev pats glob bytes; do echo "$pack $repo $rev $pats"; done
  exit 0
fi
[[ $# -eq 0 ]] || { echo "usage: download.sh [--print]" >&2; exit 64; }

log() { echo "=== $(date '+%F %T') $*"; }

free_gb="$(df -Pk "$HOME" | awk 'NR==2 {print int($4 / 1048576)}')"
if [[ "$free_gb" -lt "$MIN_FREE_GB" ]]; then
  echo "download: only $free_gb GB free, need $MIN_FREE_GB GB (DOWNLOAD_MIN_FREE_GB overrides)" >&2
  exit 1
fi
[[ -x "$PY" ]] || { echo "download: no python at $PY" >&2; exit 1; }

dl() {  # dl <repo> <revision> <patterns>
  log "$1@$2"
  "$PY" -c "from huggingface_hub import snapshot_download; print(snapshot_download('$1', revision='$2', allow_patterns=$3))"
}

# check_size <label> <snapshot dir> <glob> <expected bytes>: the files of the glob are non-empty and, with an
# expected size, within 1% of it (du -skL, KiB).
check_size() {
  local label="$1" dir="$2" glob="$3" want="$4" kib have lo hi
  kib="$(cd "$dir" 2>/dev/null && du -skL $glob 2>/dev/null | awk '{s += $1} END {print s + 0}')"
  have=$((${kib:-0} * 1024))
  if [[ "$have" -le 0 ]]; then echo "download: $label: no files for $glob in $dir" >&2; return 1; fi
  if [[ "$want" -gt 0 ]]; then
    lo=$((want - want / 100)); hi=$((want + want / 100))
    if [[ "$have" -lt "$lo" || "$have" -gt "$hi" ]]; then
      echo "download: $label: $have bytes, want $want +-1%" >&2; return 1
    fi
  fi
  echo "size ok: $label $have bytes"
}

fail=0; CHECKS=""
while IFS='|' read -r pack repo rev pats glob bytes; do
  snap="$(dl "$repo" "$rev" "$pats" | tail -1)" || { echo "download: $pack failed" >&2; fail=1; continue; }
  [[ -d "$snap" ]] || snap="$HUB/models--${repo//\//--}/snapshots/$rev"
  CHECKS="$CHECKS$pack|$snap|$glob|$bytes
"
done <<EOF2
$PACKS
EOF2
[[ "$fail" -eq 0 ]] || { echo "DOWNLOAD: failed"; exit 1; }

while IFS='|' read -r pack snap glob bytes; do
  [[ -n "$pack" ]] || continue
  check_size "$pack" "$snap" "$glob" "$bytes" || fail=1
done <<EOF3
$CHECKS
EOF3
[[ "$fail" -eq 0 ]] || { echo "DOWNLOAD: failed"; exit 1; }
echo "DOWNLOAD: done"
