#!/usr/bin/env bash
# Copy one build of Splash from the MacBook to the rig, in a copy of the released version. Run it on the MacBook.
# usage: deploy_splash.sh <source folder> <ssh host> <version> <code> [<fixture folder>]
#   <source folder>/build/ has splash, splash.metallib, host-step.metallib and engine-tests/ with the test programs. The files
#   splash-overlay*.metal and *.f32 go too, when they are there: some kernels load from them.
# On the rig: ~/.local/opt/qwen38/splash-v<version>-<code>/, with the version <version>+<code> in release.json, so
# --expect-version refuses the wrong engine. checks/ has the test programs, and checks/fixture/ the fixture.
# It changes nothing of the released engine, and it refuses a folder that exists (exit 73).
set -euo pipefail
[[ $# -ge 4 && "$3" =~ ^[0-9.]+$ && "$4" =~ ^[a-z0-9]+$ ]] || { sed -n '3,5p' "$0" >&2; exit 64; }
BUILD="$1/build" HOST="$2" VERSION="$3" CODE="$4" FIXTURE="${5:-}"
ROOT=.local/opt/qwen38 DEST=".local/opt/qwen38/splash-v$3-$4"
shopt -s nullglob
engine=("$BUILD/splash" "$BUILD/splash.metallib" "$BUILD/host-step.metallib" "$BUILD"/splash-overlay*.metal "$BUILD"/*.f32)
checks=()
for file in "$BUILD"/engine-tests/*; do [[ -f "$file" && -x "$file" ]] && checks+=("$file"); done
for file in "${engine[@]}"; do [[ -s "$file" ]] || { echo "missing: $file" >&2; exit 66; }; done
ssh -o BatchMode=yes "$HOST" "set -eu; cd \"\$HOME\"; test ! -e $DEST || { echo '$DEST exists' >&2; exit 73; }; cp -Rc $ROOT/splash-v$VERSION $DEST; mkdir -p $DEST/checks/fixture
  python3 -I -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p)); d.update(version=\"$VERSION+$CODE\", clean=False); json.dump(d, open(p, \"w\"))' $DEST/release.json"
rsync -a "${engine[@]}" "$HOST:$DEST/engine/"
[[ ${#checks[@]} -eq 0 ]] || rsync -a "${checks[@]}" "$HOST:$DEST/checks/"
[[ -z "$FIXTURE" ]] || rsync -a "$FIXTURE/" "$HOST:$DEST/checks/fixture/"
(cd "$BUILD" && shasum -a 256 "${engine[@]##*/}") | ssh -o BatchMode=yes "$HOST" "cd $DEST/engine && shasum -a 256 -c -"
