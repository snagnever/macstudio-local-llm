#!/usr/bin/env bash
# Install oMLX 0.8.9 (the converter) from its pinned wheel and download the pinned weights of the arms. RUNS ON THE RIG.
# usage: download.sh <arm> [<arm> ...]          install (when a given arm needs a conversion), download, check
#        download.sh --print <arm> [...]        the pins, no network and no disk change
#        download.sh --check <arm> [...]        check the weights on disk, nothing else
#        download.sh --check-wheel FILE         check the SHA-256 of a wheel file, nothing else
# Ready packs go to the model root. Weights to convert go to nemochonk-sources, outside the model root, so that oMLX
# does not list them. Only the model files are fetched: the packs of CreeJee also carry their author's scripts.
# Exit 64: unknown arm. 65: wrong SHA-256 of the wheel. 67: the .safetensors files do not add up to the pinned bytes.
# 1: any other failure. oMLX 0.8.8, which serves every arm, is not touched. This script deletes nothing.
# The last line is "DOWNLOAD: done" on success. bash 3.2 (the rig's).
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TAG=v0.8.9; COMMIT=7053ba8ec993290e17856c317e184a20a4a016f7
WHEEL=omlx-0.8.9-cp313-cp313-macosx_15_0_universal2.whl
WHEEL_SHA=05ae5e871baccf68597f26ca07d45b98be6a8e2a45f284fd5b62aad8f7fc1a47
WHEEL_URL="https://github.com/jundot/omlx/releases/download/$TAG/$WHEEL"
OPT="$HOME/.local/opt/qwen38"; DEST="$OPT/omlx-$TAG"
MODEL_ROOT="${VARIANTS_MODEL_ROOT:-$HOME/.cache/local-llms/qwen3.8-prefix-cache}"
SOURCE_ROOT="${VARIANTS_SOURCE_ROOT:-$HOME/.cache/local-llms/nemochonk-sources}"
FETCH="$HERE/../flashnext-next-steps-2026-10/scripts/fetch_pack.py"
RESERVE_GB=150  # the queue guard stops below this
PACK_FILES="*.safetensors model.safetensors.index.json config.json chat_template.jinja preprocessor_config.json processor_config.json special_tokens_map.json tokenizer.json tokenizer_config.json oq_imatrix_report.json README.md LICENSE.md NOTICE.md"
SOURCE_FILES="*.safetensors consolidated.safetensors.index.json params.json tekken.json README.md LICENSE.md"

arm() { python3 "$HERE/scripts/arms.py" "$@"; }
root_of() { if [[ "$(arm "$1" convert)" == true ]]; then echo "$SOURCE_ROOT"; else echo "$MODEL_ROOT"; fi; }

check_wheel() {
  local got; got="$(shasum -a 256 "$1" | awk '{print $1}')"
  [[ "$got" == "$WHEEL_SHA" ]] || { echo "download: wheel SHA-256 is $got, want $WHEEL_SHA" >&2; return 65; }
}

check_weights() {  # check_weights <arm>
  python3 - "$HERE/scripts" "$1" "$(root_of "$1")" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import arms
arm, folder = sys.argv[2], Path(sys.argv[3]) / arms.source_name(sys.argv[2])
got, want = sum(f.stat().st_size for f in folder.glob("*.safetensors")), arms.ARMS[arm]["weight_bytes"]
print(f"{arm}: {got} bytes of weights, want {want} ({folder})")
sys.exit(0 if got == want else 67)
PY
}

install_omlx() {
  if [[ -e "$DEST/.installed-ok" ]]; then echo "oMLX $TAG already at $DEST"; return 0; fi
  [[ ! -e "$DEST" ]] || { echo "download: $DEST exists without .installed-ok (a failed install); remove it by hand and start again" >&2; return 1; }
  local dir="$HERE/logs/wheel" got
  mkdir -p "$dir" || return 1
  curl -fL --retry 3 -o "$dir/$WHEEL" "$WHEEL_URL" || { echo "download: cannot fetch the wheel" >&2; return 1; }
  check_wheel "$dir/$WHEEL" || return $?
  uv venv --seed --python 3.13 "$DEST" || return 1
  # pip 24.1 to 25.3 fails on the oMLX wheel with "Invalid version: 'music'".
  "$DEST/bin/python" -m pip install --quiet --upgrade 'pip>=26.0' || return 1
  "$DEST/bin/python" -m pip install --quiet "$dir/$WHEEL" || return 1
  got="$("$DEST/bin/omlx" --version 2>&1 | tail -1)"
  [[ "${got#v}" == "${TAG#v}" || "$got" == *" ${TAG#v}" ]] || { echo "download: $DEST/bin/omlx reports '$got', want ${TAG#v}" >&2; return 1; }
  echo "$TAG $COMMIT $WHEEL_SHA" > "$DEST/.installed-ok"
  echo "oMLX $TAG installed at $DEST"
}

MODE=run
case "${1:-}" in
  --check-wheel) [[ $# -eq 2 ]] || { echo "usage: download.sh --check-wheel FILE" >&2; exit 64; }; check_wheel "$2"; exit $? ;;
  --print|--check) MODE="${1#--}"; shift ;;
esac
[[ $# -gt 0 ]] || { echo "usage: download.sh [--print|--check] <arm> [<arm> ...]" >&2; exit 64; }
for a in "$@"; do arm "$a" slot > /dev/null || exit 64; done

if [[ "$MODE" == print ]]; then
  echo "converter omlx $TAG $COMMIT -> $DEST"; echo "wheel $WHEEL sha256 $WHEEL_SHA"
  for a in "$@"; do echo "$a $(arm "$a" repo) $(arm "$a" revision) -> $(root_of "$a")/$(arm "$a" source)"; done
  exit 0
fi
if [[ "$MODE" == check ]]; then
  rc=0; for a in "$@"; do check_weights "$a" || rc=$?; done; exit "$rc"
fi

for a in "$@"; do
  if [[ "$(arm "$a" convert)" == true ]]; then install_omlx || { rc=$?; echo "DOWNLOAD: failed (runtime)"; exit "$rc"; }; break; fi
done
PY="$OPT/omlx-v0.8.8/bin/python"  # it has huggingface_hub, and it is on the rig since nemochonk-omlx-2026-12
mkdir -p "$HERE/results" "$SOURCE_ROOT"
for a in "$@"; do
  # A converted pack needs its source no more (drop_source.sh removes it after the smoke).
  if [[ "$(arm "$a" convert)" == true && -e "$MODEL_ROOT/$(arm "$a" pack)/config.json" ]]; then echo "$a: already converted"; continue; fi
  check_weights "$a" && continue
  if [[ "$(arm "$a" convert)" == true ]]; then FILES="$SOURCE_FILES"; else FILES="$PACK_FILES"; fi
  INC=(); set -f; for f in $FILES; do INC+=(--include "$f"); done; set +f
  echo "=== $(date '+%F %T') $(arm "$a" repo)@$(arm "$a" revision)"
  "$PY" "$FETCH" --repo "$(arm "$a" repo)" --revision "$(arm "$a" revision)" --root "$(root_of "$a")" "${INC[@]}" \
    --reserve-gb "$RESERVE_GB" --receipt "$HERE/results/etapa0-download.json" < /dev/null || { echo "DOWNLOAD: failed ($a)"; exit 1; }
  check_weights "$a" || { rc=$?; echo "DOWNLOAD: failed (check $a)"; exit "$rc"; }
done
echo "DOWNLOAD: done"
