#!/usr/bin/env bash
# Run disk_scan.py or disk_delete.py on another Mac over ssh. Each call copies the scripts, keep.txt and the
# manifest of the official drivers to ~/.cache/rig-disk-cleanup there (mode 700, owned by the ssh user).
# usage: bash remote.sh HOST scan [disk_scan.py args]
#        bash remote.sh HOST delete CODE [CODE ...] [--do]
# The scan JSON stays on HOST (~/.cache/rig-disk-cleanup/scan.json), so delete always uses HOST's own scan.
# Extra scan args pass through (e.g. --repo DIR); the default repo is ~/LocalProjects/macstudio-local-llm on HOST.
set -euo pipefail
HOST="${1:?usage: remote.sh HOST scan|delete [args]}"
CMD="${2:?usage: remote.sh HOST scan|delete [args]}"
shift 2
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
DEST='.cache/rig-disk-cleanup'  # relative to the remote home
ssh "$HOST" "mkdir -p -m 700 $DEST/scripts && [ ! -L $DEST ] && [ -O $DEST ] && chmod 700 $DEST" \
  || { echo "cannot create a private $DEST on $HOST" >&2; exit 73; }
scp -q "$SKILL"/scripts/*.py "$HOST:$DEST/scripts/"
scp -q "$SKILL/keep.txt" "$HOST:$DEST/keep.txt"
scp -q "$SKILL/../../../tools/scripts/rig-drivers/manifest.tsv" "$HOST:$DEST/manifest.tsv"
args=""
for x in "$@"; do args+=" $(printf '%q' "$x")"; done
case "$CMD" in
  scan) ssh "$HOST" "python3 $DEST/scripts/disk_scan.py --keep $DEST/keep.txt --drivers-manifest $DEST/manifest.tsv --json $DEST/scan.json$args" ;;
  delete) ssh "$HOST" "python3 $DEST/scripts/disk_delete.py --keep $DEST/keep.txt --drivers-manifest $DEST/manifest.tsv --scan $DEST/scan.json$args" ;;
  *) echo "unknown command: $CMD (scan or delete)" >&2; exit 64 ;;
esac
