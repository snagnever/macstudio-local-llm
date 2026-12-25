# Shared by the launchers, install.sh and link-cache.sh. bash 3.2 (the rig's).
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
# The command lines of the model servers of this rig, for pgrep -f. A log reader (tail -F mlx-serve.log) does not match.
MODEL_SERVERS='splash serve|-m server\.server|omlx serve|(^|/| )(omlx-server|mlx-serve|llama-server|mtplx)( |$)'
# refuse_second_model <port>: exit 69 when the port is in use or another model server runs. The rig has memory for one
# large model. LM Studio does not count, with its own engines in ~/.lmstudio: it serves the small embedding model of the
# router on port 1234. The function waits up to 15 s, because an engine exits some seconds after its port closes.
refuse_second_model() {
  if lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "port $1 is already in use; stop the running server first" >&2
    exit 69
  fi
  local other try
  for try in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16; do
    other="$(pgrep -fl "$MODEL_SERVERS" | grep -vE '/\.lmstudio/|/LM Studio' || true)"
    [[ -n "$other" ]] || return 0
    [[ "$try" == 16 ]] || sleep 1
  done
  echo "another model server is running; stop it first (process id and command):" >&2
  echo "$other" >&2
  exit 69
}
