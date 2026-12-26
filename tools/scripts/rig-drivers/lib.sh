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
# The API name of the embedding service (serve-embed.sh). The guard below finds that server by this name.
EMBED_NAME=embeddinggemma-2
# Two shared servers can run together, because each has a fixed memory limit. A launcher with --shared writes its process
# id and start time to SHARED_STATE before it becomes the server. The start time tells a new process with the same id apart.
SHARED_STATE="$HOME/.cache/rig-drivers"
SHARED_MEMORY=48G  # GiB. The capacities of tools/scripts/rig-panel/config.yaml use the same number.
started_at() { LC_ALL=C ps -o lstart= -p "$1" 2>/dev/null | sed 's/ *$//'; }
record_shared_server() {
  mkdir -p "$SHARED_STATE"
  echo "$$ $(started_at $$)" > "$SHARED_STATE/shared-$1"
}
# shared_server <pid>: print the id of the shared server that this process is, or is a child of. Fail when there is none.
shared_server() {
  local pid="$1" file
  while [[ "$pid" =~ ^[0-9]+$ && "$pid" -gt 1 ]]; do
    for file in "$SHARED_STATE"/shared-*; do
      if [[ -f "$file" && "$(cat "$file")" == "$pid $(started_at "$pid")" ]]; then echo "$pid"; return 0; fi
    done
    pid="$(ps -o ppid= -p "$pid" 2>/dev/null | tr -d ' ')"
  done
  return 1
}
# one_shared_server <lines of pgrep -fl>: true when all the processes belong to the same shared server.
one_shared_server() {
  local line server first=""
  while read -r line; do
    server="$(shared_server "${line%% *}")" || return 1
    [[ -z "$first" || "$server" == "$first" ]] || return 1
    first="$server"
  done <<< "$1"
}
# refuse_second_model <port> [shared]: exit 69 when the port is in use or another model server runs. The rig has memory for
# one large model. With "shared", one other shared server is accepted. Two servers do not count: the embedding service,
# which is small and runs all the time, and LM Studio, with its own engines in ~/.lmstudio. The function waits up to 15 s,
# because an engine exits some seconds after its port closes.
refuse_second_model() {
  if lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "port $1 is already in use; stop the running server first" >&2
    exit 69
  fi
  local other try
  for try in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16; do
    other="$(pgrep -fl "$MODEL_SERVERS" | grep -vE "/\.lmstudio/|/LM Studio|llama-server .*--alias $EMBED_NAME( |\$)" || true)"
    [[ -n "$other" ]] || return 0
    if [[ "${2:-}" == shared ]] && one_shared_server "$other"; then return 0; fi
    [[ "$try" == 16 ]] || sleep 1
  done
  echo "another model server is running; stop it first (process id and command):" >&2
  echo "$other" >&2
  exit 69
}
# parse_launcher_args "$@": read [slot] [--context <size>] [--text-only] [--shared] [--print] into SLOT, CONTEXT, VISION,
# SHARED and PRINT. The caller sets USAGE and the defaults, and CAN_SHARE when it accepts --shared. base, reduced and heretic are the slot names before 2026-12-25.
usage() { echo "usage: $USAGE" >&2; exit 64; }
parse_launcher_args() {
  local slot
  while [[ $# -gt 0 ]]; do
    slot=""
    case "$1" in
      original|base) slot=original ;;
      concise|reduced) slot=concise ;;
      uncensored) slot=uncensored ;;
      uncensored-concise|heretic) slot=uncensored-concise ;;
      --context) [[ $# -gt 1 ]] || usage; CONTEXT="$2"; shift ;;
      256k|512k|1m) CONTEXT="$1" ;;  # the older form
      --text-only) VISION="" ;;
      --shared) [[ -n "${CAN_SHARE:-}" ]] || usage; SHARED=shared ;;
      --print) PRINT=1 ;;
      *) usage ;;
    esac
    if [[ -n "$slot" ]]; then
      [[ -z "$SLOT" ]] || usage
      SLOT="$slot"
    fi
    shift
  done
}
# empty_slot <driver> <number> <slot> <reason>
empty_slot() { echo "$1: slot $2 ($3) is empty. $4" >&2; exit 64; }
# set_context <size> <largest measured> [yarn]: put the tokens in CTX. A size is 256k, 512k, 1m or a number of tokens.
# Warn above the largest measured context, and above 256k for a model that needs YaRN there.
set_context() {
  case "$1" in
    256k) CTX=262144 ;;
    512k) CTX=524288 ;;
    1m) CTX=1000000 ;;
    ''|0*|*[!0-9]*) echo "unknown context: $1 (use 256k, 512k or 1m)" >&2; exit 64 ;;
    *) CTX="$1" ;;
  esac
  [[ "${#CTX}" -le 7 && "$CTX" -le 1048576 ]] || { echo "context above 1048576 tokens: $1" >&2; exit 64; }
  if [[ "${3:-}" == yarn && "$CTX" -gt 262144 ]]; then
    echo "warning: $CTX tokens is above the native window (262144). YaRN is on, and it changes short answers too." >&2
  fi
  if [[ "$CTX" -gt "$2" ]]; then
    echo "warning: a context of $CTX tokens is not measured on this slot. Its memory use on this rig is not known." >&2
  fi
}
# require_version <binary> <version>: exit 65 when the engine is another version. "any" skips the check.
require_version() {
  local got word
  [[ "$2" != any ]] || return 0
  got="$("$1" --version 2>&1 || true)"
  for word in $got; do
    [[ "${word#v}" != "$2" ]] || return 0
  done
  echo "version $2 expected, found: $got ($1)" >&2
  exit 65
}
# print_command <word>...: one line that a shell reads back as the same words.
print_command() { local line; line="$(printf '%q ' "$@")"; echo "${line% }"; }
# The sampling that Qwen recommends for Flash-Next and Qwen4. A request can change each value.
QWEN_SAMPLING=()
for kv in temperature=1.0 top_p=0.95 top_k=20 min_p=0 presence_penalty=0 frequency_penalty=0 repetition_penalty=1.0; do
  QWEN_SAMPLING+=(--sampling-default "$kv")
done
