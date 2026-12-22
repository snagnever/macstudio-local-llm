#!/usr/bin/env bash
# Stop conditions of plan.md that a script can see; the GUARD of queue.sh, run before every queue line.
# Exit 1 when the disk has less than 150 GB free, swap grew more than 2048 MB since the first call, or wired
# memory is above 118 GB (omlx issue 6613: a prefill can jump past the memory guard). Exit 0 otherwise.
# The first call records the swap in logs/guard-swap0; start.sh empties that file before a queue.
# Tests replace the readings: GUARD_VM_STAT (file with vm_stat output), GUARD_DF (file with the free GB),
# GUARD_SWAP_MB (value), GUARD_SWAP0_FILE. bash 3.2 (the rig's).
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DISK_MIN_GB=150; SWAP_MAX_MB=2048; WIRED_MAX_GB=118
SWAP0_FILE="${GUARD_SWAP0_FILE:-$HERE/logs/guard-swap0}"

if [[ -n "${GUARD_VM_STAT:-}" ]]; then vm="$(cat "$GUARD_VM_STAT")"; else vm="$(vm_stat)"; fi
wired="$(echo "$vm" | awk '/page size of/ {for (i = 1; i <= NF; i++) if ($i == "of") ps = $(i + 1)}
  /Pages wired down/ {gsub(/[^0-9]/, "", $NF); w = $NF} END {if (ps && w != "") printf "%.1f", w * ps / 1e9}')"
if [[ -n "${GUARD_DF:-}" ]]; then disk="$(tr -dc '0-9' < "$GUARD_DF")"; else disk="$(df -g "$HOME" | awk 'NR==2 {print $4}')"; fi
if [[ -n "${GUARD_SWAP_MB:-}" ]]; then swap="$GUARD_SWAP_MB"; else swap="$(sysctl -n vm.swapusage | sed -E 's/.*used = ([0-9]+).*/\1/')"; fi
if [[ ! "$wired" =~ ^[0-9.]+$ || ! "$disk" =~ ^[0-9]+$ || ! "$swap" =~ ^[0-9]+$ ]]; then
  echo "GUARD: cannot read the machine (wired='$wired' disk='$disk' swap='$swap')"; exit 1
fi
if [[ ! -s "$SWAP0_FILE" ]]; then mkdir -p "$(dirname "$SWAP0_FILE")"; echo "$swap" > "$SWAP0_FILE"; fi
swap0="$(tr -dc '0-9' < "$SWAP0_FILE")"
echo "$(date '+%F %T') guard: wired $wired GB, disk free $disk GB, swap $swap MB (start ${swap0:-?})"
[[ "$disk" -ge "$DISK_MIN_GB" ]] || { echo "GUARD: less than $DISK_MIN_GB GB free"; exit 1; }
[[ $((swap - ${swap0:-0})) -le "$SWAP_MAX_MB" ]] || { echo "GUARD: swap grew more than $SWAP_MAX_MB MB"; exit 1; }
awk "BEGIN {exit !($wired <= $WIRED_MAX_GB)}" || { echo "GUARD: wired memory above $WIRED_MAX_GB GB"; exit 1; }
exit 0
