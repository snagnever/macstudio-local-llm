#!/bin/bash
# Run one command of a Claude Code session in sandbox-session.sb, with a clean environment, a scratch HOME and a
# scratch TMPDIR beside the work copy. It reaches only the port of ANTHROPIC_BASE_URL.
# usage: sandbox-session.sh [--no-network] <work copy> <command> [args]     (the CLAUDE_PAIR_SANDBOX of run-claude-pair.sh)
# Env: VARIANTS_SANDBOX_EXEC (tests). bash 3.2 (the rig's).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT=none; NET=1
[[ "${1:-}" == --no-network ]] && { NET=""; shift; }
REPO="$(cd "${1:?usage: $0 [--no-network] <work copy> <command> [args]}" && pwd -P)"; shift
if [[ -n "$NET" ]]; then
  PORT="${ANTHROPIC_BASE_URL:?}"; PORT="${PORT##*:}"; PORT="${PORT%%/*}"
  [[ "$PORT" =~ ^[0-9]+$ ]] || { echo "sandbox-session: no port in ANTHROPIC_BASE_URL" >&2; exit 64; }
fi
mkdir -p "$REPO.config" "$REPO.home" "$REPO.tmp" "$REPO.bin"
# $REPO.bin is not writable from the sandbox: this script writes to it from outside, before each command.
# The macOS mktemp ignores TMPDIR when it gets no template or a -t prefix.
rm -f "$REPO.bin/mktemp"
cat > "$REPO.bin/mktemp" <<'MKTEMP'
#!/bin/bash
flags=(); prefix=tmp; own=1
args=("$@")
while [[ $# -gt 0 ]]; do
  case "$1" in
    -t) prefix="${2:-tmp}"; shift; [[ $# -gt 0 ]] && shift ;;
    -[dqu]*) flags+=("$1"); shift ;;
    *) own=""; break ;;
  esac
done
[[ -n "$own" ]] || exec /usr/bin/mktemp "${args[@]}"
exec /usr/bin/mktemp ${flags[@]+"${flags[@]}"} "$TMPDIR/$prefix.XXXXXXXX"
MKTEMP
chmod 755 "$REPO.bin/mktemp"
# The real git comes before the /usr/bin one, which writes a cache outside the folders of the session.
CLEAN_PATH=/opt/homebrew/bin:/Library/Developer/CommandLineTools/usr/bin:/usr/bin:/bin:/usr/sbin:/sbin
CMD="$(PATH="$CLEAN_PATH:$PATH" command -v "$1")" || { echo "sandbox-session: no command $1" >&2; exit 127; }; shift
CMD="$(/usr/bin/python3 -I -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$CMD")"
KEEP=(); for v in $(compgen -e); do case "$v" in ANTHROPIC_*|CLAUDE_CODE_EFFORT_LEVEL|DISABLE_*) KEEP+=("$v=${!v}") ;; esac; done
cd "$REPO"
exec /usr/bin/env -i PATH="$REPO.bin:$CLEAN_PATH" HOME="$REPO.home" TMPDIR="$REPO.tmp" CLAUDE_CODE_TMPDIR="$REPO.tmp" \
  CLAUDE_CONFIG_DIR="$REPO.config" USER="${USER:-bench}" LANG=en_US.UTF-8 SHELL=/bin/bash TERM=dumb \
  ${KEEP[@]+"${KEEP[@]}"} "${VARIANTS_SANDBOX_EXEC:-/usr/bin/sandbox-exec}" -D "REPO=$REPO" -D "PORT=$PORT" -D "CMD=$CMD" \
  -f "$HERE/sandbox-session.sb" "$CMD" "$@"
