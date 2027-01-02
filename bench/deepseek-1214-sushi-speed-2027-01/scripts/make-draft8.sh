#!/usr/bin/env bash
# Make the pack of the arm draft8 on the rig: the 1.75bpw pack with the 8-token DSpark draft of the 2.7bpw pack (4.8 GB).
# usage: make-draft8.sh      Run it only when no test runs. It can run again: a file with the right hash is not downloaded again.
# The other files are links to the 1.75bpw pack. Only text_config.dspark_block_size changes in config.json, from 5 to 8.
set -euo pipefail
CACHE="$HOME/.cache/local-llms"
BASE="$CACHE/deepseek-1214-sushi-2026-12/stq-1.75bpw"
DEST="$CACHE/deepseek-1214-sushi-speed-2027-01/stq-1.75bpw-draft8"
URL=https://huggingface.co/beamster/DeepSeek-V4.1-Flash-1214-Sushi-STQ-2.7bpw/resolve/18a9075f25620ea8775aa30b0053e2b02bd2b454
mkdir -p "$DEST"
for file in "$BASE"/*; do
  case "${file##*/}" in model-mtp-*|config.json) ;; *) ln -sfn "$file" "$DEST/${file##*/}" ;; esac
done
python3 - "$BASE/config.json" "$DEST/config.json" <<'PY'
import json, sys
config = json.load(open(sys.argv[1]))
if config["text_config"]["dspark_block_size"] != 5:
    sys.exit("make-draft8: the block size of the 1.75bpw pack is not 5")
config["text_config"]["dspark_block_size"] = 8
json.dump(config, open(sys.argv[2], "w"), indent=2)
PY
while read -r sum name; do
  if ! echo "$sum  $DEST/$name" | shasum -a 256 -c - >/dev/null 2>&1; then
    curl -fL --retry 3 -sS -o "$DEST/$name" "$URL/$name"
    echo "$sum  $DEST/$name" | shasum -a 256 -c -
  fi
done <<'SUMS'
bf69b4e3236d10ca21a69be033a20ec8cc4350d70bf3524b3c89ec0d4c363c63 model-mtp-0.safetensors
823775e18f3f981324867be4e46578a63dea26c0157e38b3e62eddbb8579ebda model-mtp-1.safetensors
403f981e25a8baaff32e282027e3858ef7d538b9b9d017f93e7aa8163bdb4782 model-mtp-2.safetensors
691cf27c0139486aef20a45218464b08de92ce6e588c6cdf0e657910bf6722c4 model-mtp-trunk-0.safetensors
2b9cf74349a9a4bbb514075ea50eea9df04e7f6657af4d28e1af63d8015c3201 model-mtp-trunk-1.safetensors
557caa03a0df974f289f2d84649a755863f94b7b0ed866176f589706ef9c95df model-mtp-trunk-2.safetensors
SUMS
echo "make-draft8: ready, $DEST"
