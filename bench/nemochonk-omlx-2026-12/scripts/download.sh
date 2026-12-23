#!/usr/bin/env bash
# Install oMLX 0.8.8 from its pinned wheel and download the pinned NemoChonk pack. Runs ON THE RIG.
# usage: download.sh                    install (when missing), download, check
#        download.sh --print            the pins, no network and no disk change
#        download.sh --check            check the pack that is on disk, nothing else
#        download.sh --check-wheel F    check the SHA-256 of a wheel file, nothing else
# Exit 65: wrong SHA-256 of the wheel. 66: model_type of the pack is not mistral_large5. 67: the pack is not
# 58472961943 bytes. 1: any other failure. It never touches ~/.local/bin/omlx (0.6.4) or ~/.omlx.
# The wheel stays in logs/wheel/ (gitignored). This script deletes nothing.
# The last line is "DOWNLOAD: done" on success. bash 3.2 (the rig's).
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TAG=v0.8.8; COMMIT=9e7ef0703f902d0bbcdd5e61f707aef590cc9359
WHEEL=omlx-0.8.8-cp313-cp313-macosx_15_0_universal2.whl
WHEEL_SHA=17c319bcf6a4c91a31ef36e4799a61bca11b00fb467c45bc8fe9bafe8dbeb939
WHEEL_URL="https://github.com/jundot/omlx/releases/download/$TAG/$WHEEL"
REPO_ID=mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp
REV=a4c320e9bbdc8185075ba58cf82cf51c6d71ca73
PACK_BYTES=58472961943; MIN_FREE_GB="${DOWNLOAD_MIN_FREE_GB:-220}"
DEST="${DOWNLOAD_OPT:-$HOME/.local/opt/qwen38}/omlx-$TAG"
ROOT="${DOWNLOAD_MODEL_ROOT:-$HOME/.cache/local-llms/qwen3.8-prefix-cache}"
PACK="$ROOT/${REPO_ID//\//-}-$REV"
FETCH="$HERE/../flashnext-next-steps-2026-10/scripts/fetch_pack.py"

check_wheel() {
  local got; got="$(shasum -a 256 "$1" | awk '{print $1}')"
  [[ "$got" == "$WHEEL_SHA" ]] || { echo "download: wheel SHA-256 is $got, want $WHEEL_SHA" >&2; return 65; }
}

check_pack() {
  local mt bytes
  mt="$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1], encoding="utf-8")).get("model_type"))' "$PACK/config.json" 2>/dev/null)"
  [[ "$mt" == mistral_large5 ]] || { echo "download: model_type is '${mt:-unreadable}', want mistral_large5 ($PACK)" >&2; return 66; }
  # Logical size of every file of the pack; hidden files and folders (the download metadata) do not count.
  bytes="$(python3 -c 'import os, sys
total = 0
for base, dirs, files in os.walk(sys.argv[1]):
    dirs[:] = [d for d in dirs if not d.startswith(".")]
    total += sum(os.path.getsize(os.path.join(base, f)) for f in files if not f.startswith("."))
print(total)' "$PACK")"
  [[ "$bytes" == "$PACK_BYTES" ]] || { echo "download: the pack has $bytes bytes, want $PACK_BYTES ($PACK)" >&2; return 67; }
  echo "pack ok: model_type $mt, $bytes bytes"
}

install_omlx() {
  if [[ -e "$DEST/.installed-ok" ]]; then echo "oMLX $TAG already at $DEST"; return 0; fi
  [[ ! -e "$DEST" ]] || { echo "download: $DEST exists without .installed-ok (a failed install); remove it by hand and start again" >&2; return 1; }
  local dir="$HERE/logs/wheel" got
  mkdir -p "$dir" || return 1
  echo "=== $(date '+%F %T') $WHEEL_URL"
  curl -fL --retry 3 -o "$dir/$WHEEL" "$WHEEL_URL" || { echo "download: cannot fetch the wheel" >&2; return 1; }
  check_wheel "$dir/$WHEEL" || return $?
  uv venv --seed --python 3.13 "$DEST" || return 1
  # pip 24.1 to 25.3 fails on this wheel with "Invalid version: 'music'".
  "$DEST/bin/python" -m pip install --quiet --upgrade 'pip>=26.0' || return 1
  "$DEST/bin/python" -m pip install --quiet "$dir/$WHEEL" || return 1
  got="$("$DEST/bin/omlx" --version 2>&1 | tail -1)"
  [[ "${got#v}" == "${TAG#v}" || "$got" == *" ${TAG#v}" ]] || { echo "download: $DEST/bin/omlx reports '$got', want ${TAG#v}" >&2; return 1; }
  echo "$TAG $COMMIT $WHEEL_SHA" > "$DEST/.installed-ok"
  echo "oMLX $TAG installed at $DEST"
}

case "${1:-}" in
  --print)
    echo "runtime omlx $TAG $COMMIT -> $DEST"
    echo "wheel $WHEEL sha256 $WHEEL_SHA"
    echo "pack $REPO_ID $REV $PACK_BYTES bytes -> $PACK"
    exit 0 ;;
  --check) [[ $# -eq 1 ]] || { echo "usage: download.sh --check" >&2; exit 64; }; check_pack; exit $? ;;
  --check-wheel) [[ $# -eq 2 ]] || { echo "usage: download.sh --check-wheel FILE" >&2; exit 64; }; check_wheel "$2"; exit $? ;;
  "") ;;
  *) echo "usage: download.sh [--print | --check | --check-wheel FILE]" >&2; exit 64 ;;
esac

free_gb="$(df -Pk "$HOME" | awk 'NR==2 {print int($4 / 1048576)}')"
[[ "$free_gb" -ge "$MIN_FREE_GB" ]] || { echo "download: $free_gb GB free, need $MIN_FREE_GB GB" >&2; exit 1; }
install_omlx || { rc=$?; echo "DOWNLOAD: failed (runtime)"; exit "$rc"; }
if [[ ! -e "$PACK/config.json" ]] || ! check_pack >/dev/null 2>&1; then
  echo "=== $(date '+%F %T') $REPO_ID@$REV"
  mkdir -p "$HERE/results"
  "$DEST/bin/python" "$FETCH" --repo "$REPO_ID" --revision "$REV" --root "$ROOT" \
    --receipt "$HERE/results/etapa0-download.json" < /dev/null || { echo "DOWNLOAD: failed (pack)"; exit 1; }
fi
check_pack || { rc=$?; echo "DOWNLOAD: failed (check)"; exit "$rc"; }
echo "DOWNLOAD: done"
