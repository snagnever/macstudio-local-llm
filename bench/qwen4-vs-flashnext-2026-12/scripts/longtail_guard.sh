#!/usr/bin/env bash
# Stage P: memory and disk guard of the Longtail-SWE runs. bash 3.2.
# usage: longtail_guard.sh <samples.jsonl> <trip file>
#   Every GUARD_EVERY_S (5) seconds: the Mac's free memory (free + speculative pages), inactive pages, swap, free
#   disk of /, and the memory of each container (docker stats). It trips when the free memory is below
#   GUARD_MEM_MIN_GB (8) in two samples in a row, or when the free disk is below GUARD_DISK_MIN_GB (300):
#   it writes the reason to <trip file>, touches $CAMPAIGN/logs/STOP (the queue ends after the current line),
#   and sends SIGINT to every "harbor run". Run it in the background; kill it when the run ends.
set -u
OUT="${1:?usage: longtail_guard.sh <samples.jsonl> <trip file>}"; TRIP="${2:?}"
MEM_MIN="${GUARD_MEM_MIN_GB:-8}"; DISK_MIN="${GUARD_DISK_MIN_GB:-300}"; EVERY="${GUARD_EVERY_S:-5}"
STOPF="${CAMPAIGN:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}/logs/STOP"
PAGE="$(sysctl -n hw.pagesize)"
low=0
while true; do
  read -r free spec inact <<<"$(vm_stat | awk '/Pages free/{f=$3}/Pages speculative/{s=$3}/Pages inactive/{i=$3}END{gsub("\\.","",f);gsub("\\.","",s);gsub("\\.","",i);print f,s,i}')"
  fg=$(awk -v a="$free" -v b="$spec" -v p="$PAGE" 'BEGIN{printf "%.2f", (a+b)*p/1e9}')
  ig=$(awk -v a="$inact" -v p="$PAGE" 'BEGIN{printf "%.2f", a*p/1e9}')
  swap=$(sysctl -n vm.swapusage | sed -E 's/.*used = ([0-9.]+)M.*/\1/')
  disk=$(df -g / | awk 'NR==2{print $4}')
  cs=$(docker stats --no-stream --format '{{.Name}}={{.MemUsage}}' 2>/dev/null | tr '\n' ';')
  echo "{\"t\": $(date +%s), \"free_gb\": $fg, \"inactive_gb\": $ig, \"swap_used_mb\": $swap, \"disk_free_gb\": $disk, \"containers\": \"$cs\"}" >> "$OUT"
  if awk -v f="$fg" -v m="$MEM_MIN" 'BEGIN{exit !(f < m)}'; then low=$((low + 1)); else low=0; fi
  reason=""
  [[ "$low" -ge 2 ]] && reason="LOW MEMORY: free $fg GB < $MEM_MIN GB in two samples"
  [[ "$disk" -lt "$DISK_MIN" ]] && reason="LOW DISK: $disk GB < $DISK_MIN GB"
  if [[ -n "$reason" ]]; then
    echo "$(date '+%F %T') $reason" | tee -a "$TRIP" >> "$OUT"
    touch "$STOPF"
    pkill -INT -f "harbor run" || true
    # harbor 0.8.0 can ignore SIGINT during a trial (stage P, 16/12): send SIGTERM after 30 s.
    for _ in $(seq 1 6); do pgrep -f "harbor run" > /dev/null || break; sleep 5; done
    pkill -TERM -f "harbor run" || true
    exit 3
  fi
  sleep "$EVERY"
done
