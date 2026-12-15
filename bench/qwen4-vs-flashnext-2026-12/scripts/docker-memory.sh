#!/usr/bin/env bash
# Stage P: set the memory of the Docker Desktop VM. bash 3.2.
# usage: docker-memory.sh <MiB> | --restore <saved settings-store.json>
#   Refuses (exit 3) while a container runs. Stops Docker Desktop, writes MemoryMiB in its settings-store.json
#   (or, with --restore, copies the saved file back byte for byte), starts Docker Desktop again and prints the
#   VM's memory. Stage P raised it from 4096 to 12288 MiB for the Longtail-SWE runs; the last line of its queue
#   restores logs/longtail/docker-settings-orig-p.json (the user's original file, MemoryMiB 4096).
set -uo pipefail
export PATH="/Applications/Docker.app/Contents/Resources/bin:/opt/homebrew/bin:$PATH"
MIB="${1:?usage: docker-memory.sh <MiB> | --restore FILE}"; SAVED=""
if [[ "$MIB" == --restore ]]; then
  SAVED="${2:?docker-memory: --restore needs a file}"
  [[ -f "$SAVED" ]] || { echo "docker-memory: no file $SAVED"; exit 66; }
fi
S="$HOME/Library/Group Containers/group.com.docker/settings-store.json"
if docker info > /dev/null 2>&1; then
  n="$(docker ps -q | wc -l | tr -d ' ')"
  [[ "$n" == 0 ]] || { echo "docker-memory: $n containers run; not changing the VM"; docker ps; exit 3; }
  docker desktop stop || exit 1
fi
if [[ -n "$SAVED" ]]; then
  cp "$SAVED" "$S" && echo "docker-memory: settings restored from $SAVED"
else
  python3 -c '
import json, sys
p, mib = sys.argv[1], int(sys.argv[2])
d = json.load(open(p)); old = d.get("MemoryMiB"); d["MemoryMiB"] = mib
json.dump(d, open(p, "w"), indent=2)
print("docker-memory: MemoryMiB %s -> %s" % (old, mib))
' "$S" "$MIB"
fi
docker desktop start || exit 1
docker info --format 'docker-memory: VM memory {{.MemTotal}} bytes'
