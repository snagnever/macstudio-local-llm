# Shared by install.sh and link-cache.sh. bash 3.2 (the rig's).
RIG_DRIVERS_ROOT="${RIG_DRIVERS_ROOT:-$HOME/rig-drivers}"
HF_HUB="${HF_HOME:-$HOME/.cache/huggingface}/hub"
# rows <manifest>: print the manifest rows without comments and blank lines.
rows() { grep -v '^#' "$1" | grep -v '^[[:space:]]*$'; }
# cache_path <repo> <revision> <file>: the snapshot path of a file in the Hugging Face cache.
cache_path() { echo "$HF_HUB/models--${1//\//--}/snapshots/$2/$3"; }
