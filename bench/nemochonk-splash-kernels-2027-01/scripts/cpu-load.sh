#!/usr/bin/env bash
# Record every 20 s the CPU use of mediaanalysisd and of the busiest process that is not the engine under test.
# usage: cpu-load.sh <output.jsonl>    It runs until it is stopped. The sum of a process can pass 100%: 100 is one core.
set -euo pipefail
[[ $# -eq 1 ]] || { sed -n '3p' "$0" >&2; exit 64; }
while true; do
  ps -Ao pcpu=,comm= | awk -v t="$(date +%s)" '
    { use = $1; $1 = ""; sub(/^ /, ""); n = split($0, path, "/"); name = path[n]; gsub(/["\\]/, "", name) }
    name == "mediaanalysisd" { media += use; next }
    name == "splash" || name == "decode-profile" || name == "ps" { next }
    use > top { top = use; busiest = name }
    END { printf "{\"t\": %d, \"mediaanalysisd_pct\": %.1f, \"busiest\": \"%s\", \"busiest_pct\": %.1f}\n", t, media, busiest, top }' >> "$1"
  sleep 20
done
