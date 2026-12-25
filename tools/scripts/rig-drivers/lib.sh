# Shared by install.sh and link-cache.sh. bash 3.2 (the rig's).
RIG_DRIVERS_ROOT="${RIG_DRIVERS_ROOT:-$HOME/rig-drivers}"
HF_HUB="${HF_HOME:-$HOME/.cache/huggingface}/hub"
# rows <manifest>: print the manifest rows without comments and blank lines.
rows() { grep -v '^#' "$1" | grep -v '^[[:space:]]*$'; }
# cache_path <repo> <revision> <file>: the snapshot path of a file in the Hugging Face cache. A repo that starts with
# local-llms/ is a pack that oMLX served from ~/.cache/local-llms/<folder>-<revision>/, outside that cache.
cache_path() {
  case "$1" in
    local-llms/*) echo "$HOME/.cache/$1-$2/$3" ;;
    *) echo "$HF_HUB/models--${1//\//--}/snapshots/$2/$3" ;;
  esac
}
