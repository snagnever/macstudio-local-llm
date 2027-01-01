#!/usr/bin/env bash
# Copy the engines built on the MacBook to the rig, each one in a copy of the released Splash 1.9.3. Run it on the MacBook.
# usage: deploy-engines.sh <folder of the builds> <ssh host> [base paired floor both]
#   <folder>/<engine>/build/ has splash, splash.metallib, host-step.metallib and engine-tests/{decode-profile,nemochonk-target}
# On the rig: ~/.local/opt/qwen38/splash-v1.9.3-<engine>/, with its own version in release.json, so --expect-version
# refuses the wrong engine. checks/ has the two test programs. It changes nothing of the released engine.
set -euo pipefail
[[ $# -ge 2 ]] || { sed -n '3,4p' "$0" >&2; exit 64; }
BUILDS="$1" HOST="$2"; shift 2
[[ $# -gt 0 ]] || set -- base paired floor both
ROOT=.local/opt/qwen38
for engine in "$@"; do
  case "$engine" in base|paired|floor|both) ;; *) echo "unknown engine: $engine" >&2; exit 64 ;; esac
  B="$BUILDS/$engine"; DEST="$ROOT/splash-v1.9.3-$engine"
  ssh -o BatchMode=yes "$HOST" "set -eu; cd \"\$HOME\"; test ! -e $DEST || { echo '$DEST exists' >&2; exit 73; }; cp -Rc $ROOT/splash-v1.9.3 $DEST; mkdir -p $DEST/checks
    python3 -I -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p)); d.update(version=\"1.9.3+$engine\", clean=False); json.dump(d, open(p, \"w\"))' $DEST/release.json"
  rsync -a "$B/build/splash" "$B/build/splash.metallib" "$B/build/host-step.metallib" "$HOST:$DEST/engine/"
  rsync -a "$B/build/engine-tests/decode-profile" "$B/build/engine-tests/nemochonk-target" "$HOST:$DEST/checks/"
  rsync -a "$B/dev/tests/fixtures/nemochonk-target/" "$HOST:$DEST/checks/fixture/"
  (cd "$B/build" && shasum -a 256 splash splash.metallib host-step.metallib) | ssh -o BatchMode=yes "$HOST" "cd $DEST/engine && shasum -a 256 -c -"
done
