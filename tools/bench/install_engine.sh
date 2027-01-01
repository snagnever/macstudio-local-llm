#!/usr/bin/env bash
# Install one version of an engine beside the others, in ~/.local/opt/qwen38/. It does not touch the engine that a driver uses.
# usage: install_engine.sh <mlx-serve|omlx|llama|splash|sushi> <tag> [--print]
#   splash     release <tag> of incoai/splash, for example 1.9.2      -> splash-v<tag>/bin/splash
#   mlx-serve  release <tag> of ddalcu/mlx-serve, for example v26.10.3 -> mlx-serve-<tag>/mlx-serve
#   llama      release <tag> of ggml-org/llama.cpp, for example b11609 -> llama-<tag>/llama-server
#   sushi      release <tag> of beamivalice/sushi, for example v2.0.0 -> sushi-<tag>/sushi
#   omlx       tag <tag> of jundot/omlx, for example v0.8.9            -> omlx-<tag>/bin/omlx (a uv environment)
# --print shows the source and the folder, and installs nothing.
# A download is checked against the SHA-256 that GitHub publishes for it. That proves the download, not the release: a person
# who can change the release changes both. To fix one file, set INSTALL_EXPECTED_SHA256 to the hash of the plan. If GitHub has none, the script stops: compare the
# hash that it prints with the release page, and set INSTALL_EXPECTED_SHA256=<hex>.
# oMLX is source code, and a tag can move: set INSTALL_EXPECTED_COMMIT=<40 hex>, the commit of the tag that you reviewed.
# Without it the script stops and prints the commit. The versions of its Python dependencies are not checked.
# Exit 64 usage, 65 wrong or missing hash or commit, 66 file missing in the release, 73 the folder exists. A failed installation leaves no folder.
# Env: ENGINE_ROOT (the folder of the engines); for the tests, GH_BIN and OMLX_SOURCE. bash 3.2 (the rig's).
set -euo pipefail
export PATH="$PATH:/opt/homebrew/bin"
usage() { echo "usage: $0 <mlx-serve|omlx|llama|splash|sushi> <tag> [--print]" >&2; exit 64; }
[[ $# -eq 2 || ( $# -eq 3 && "$3" == --print ) ]] || usage
WHAT="$1"; TAG="$2"; PRINT="${3:-}"
[[ "$TAG" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || usage
ROOT="${ENGINE_ROOT:-$HOME/.local/opt/qwen38}"
GH="${GH_BIN:-gh}"
case "$WHAT" in
  splash) REPO=incoai/splash; ASSET="splash-$TAG-arm64-macos26.tar.gz"; DEST="$ROOT/splash-v$TAG" ;;
  mlx-serve) REPO=ddalcu/mlx-serve; ASSET=mlx-serve-bin-macos-arm64.tar.gz; DEST="$ROOT/mlx-serve-$TAG" ;;
  llama) REPO=ggml-org/llama.cpp; ASSET="llama-$TAG-bin-macos-arm64.tar.gz"; DEST="$ROOT/llama-$TAG" ;;
  sushi) REPO=beamivalice/sushi; ASSET=sushi-bin-macos-arm64.tar.gz; DEST="$ROOT/sushi-$TAG" ;;
  omlx) REPO=jundot/omlx; ASSET=""; DEST="$ROOT/omlx-$TAG"; SOURCE="${OMLX_SOURCE:-https://github.com/$REPO.git}" ;;
  *) usage ;;
esac
if [[ -n "$PRINT" ]]; then
  echo "https://github.com/$REPO ${ASSET:+release }$TAG ${ASSET:-(source, uv, Python 3.13)} -> $DEST"
  exit 0
fi
[[ ! -e "$DEST" ]] || { echo "install_engine: $DEST exists. Remove it to install again" >&2; exit 73; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
if [[ -n "$ASSET" ]]; then
  if ! "$GH" release download "$TAG" -R "$REPO" -p "$ASSET" -D "$TMP"; then
    echo "install_engine: $REPO $TAG has no file $ASSET, or the download failed" >&2; exit 66
  fi
  want="${INSTALL_EXPECTED_SHA256:-$("$GH" api "repos/$REPO/releases/tags/$TAG" --jq ".assets[] | select(.name==\"$ASSET\") | .digest" || true)}"
  want="${want#sha256:}"; [[ "$want" != null ]] || want=""
  got="$(shasum -a 256 "$TMP/$ASSET" | cut -d' ' -f1)"
  echo "$ASSET sha256: $got"
  [[ -n "$want" ]] || { echo "install_engine: GitHub has no hash for this file. Set INSTALL_EXPECTED_SHA256" >&2; exit 65; }
  [[ "$got" == "$want" ]] || { echo "install_engine: wrong hash, expected $want" >&2; exit 65; }
fi

if [[ "$WHAT" == omlx ]]; then
  # An annotated tag has two lines; the one with ^{} is the commit.
  refs="$(git ls-remote "$SOURCE" "refs/tags/$TAG" "refs/tags/$TAG^{}")"
  commit="$(tail -1 <<<"$refs" | cut -f1)"
  [[ -n "$commit" ]] || { echo "install_engine: $REPO has no tag $TAG" >&2; exit 66; }
  echo "$REPO $TAG is commit $commit"
  [[ -n "${INSTALL_EXPECTED_COMMIT:-}" ]] || { echo "install_engine: review that commit and set INSTALL_EXPECTED_COMMIT" >&2; exit 65; }
  [[ "$commit" == "$INSTALL_EXPECTED_COMMIT" ]] || { echo "install_engine: wrong commit, expected $INSTALL_EXPECTED_COMMIT" >&2; exit 65; }
fi

# From here on, a failure removes the folder: a half installation must not look like an engine.
trap 'rm -rf "$TMP" "$DEST"' EXIT
mkdir -p "$DEST"
case "$WHAT" in
  splash)
    tar -xzf "$TMP/$ASSET" -C "$DEST" --strip-components=1
    # The release has no command, only install/launcher.py and its own Python. Homebrew writes the same wrapper.
    mkdir -p "$DEST/bin"
    cat > "$DEST/bin/splash" <<'WRAP'
#!/bin/sh
D=$(cd "$(dirname "$0")/.." && pwd)
exec "$D/python/bin/python3" "$D/install/launcher.py" "$@"
WRAP
    chmod +x "$DEST/bin/splash"
    PROGRAM="$DEST/bin/splash" ;;
  mlx-serve)
    tar -xzf "$TMP/$ASSET" -C "$DEST" --strip-components=1
    PROGRAM="$DEST/mlx-serve" ;;
  sushi)  # the program needs lib/sushi.metallib beside it, so the folder keeps its layout
    mkdir "$TMP/x"
    tar -xzf "$TMP/$ASSET" -C "$TMP/x"
    found="$(find "$TMP/x" -type f -name sushi.metallib)"
    top="$(dirname "$(dirname "$found")")"
    [[ -n "$found" && -f "$top/sushi" ]] || { echo "install_engine: no sushi with its lib/sushi.metallib in $ASSET" >&2; exit 66; }
    cp -R "$top/." "$DEST/"
    PROGRAM="$DEST/sushi" ;;
  llama)
    mkdir "$TMP/x"
    tar -xzf "$TMP/$ASSET" -C "$TMP/x"
    found="$(find "$TMP/x" -type f -name llama-server)"
    [[ -n "$found" ]] || { echo "install_engine: no llama-server in $ASSET" >&2; exit 66; }
    cp -R "$(dirname "$found")/." "$DEST/"
    PROGRAM="$DEST/llama-server" ;;
  omlx)
    uv venv --python 3.13 "$DEST"
    uv pip install --python "$DEST/bin/python" "omlx @ git+$SOURCE@$commit"
    PROGRAM="$DEST/bin/omlx" ;;
esac
"$PROGRAM" --version
trap 'rm -rf "$TMP"' EXIT
echo "installed: $PROGRAM"
