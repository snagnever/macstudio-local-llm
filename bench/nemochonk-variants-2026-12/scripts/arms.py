#!/usr/bin/env python3
"""The arms of nemochonk-variants-2026-12: weights, pinned revisions and folder names. The other scripts read them here.

usage: arms.py <arm> pack|source|repo|revision|convert|slot
  pack = folder of the pack oMLX serves, inside the model root; source = folder of the downloaded weights.
bench/qwen3.8-prefix-cache/config/omlx-arms.json and run-candidate.sh name the same packs; the tests compare them.
Python 3.9 stdlib (the rig's).
"""
from __future__ import annotations

import sys

CONTROL = "nch"
_CONCISE = "detectivevoke/Mistral-5-Nano-Concise"
_CREEJEE = "CreeJee/Concise-NemoChonk-Nano-95B-A7B-{}-MLX-oQ4e-mtp"


def _arm(repo: str, revision: str, weight_bytes: int, slot, local: str = "") -> dict:
    """weight_bytes: the .safetensors files of `repo` at `revision` (Hugging Face, read 2026-12-23).
    local: name of the pack this campaign converts; empty when the repository is already an oMLX pack."""
    return {"repo": repo, "revision": revision, "weight_bytes": weight_bytes, "slot": slot, "local": local,
            "convert": bool(local)}


ARMS = {
    "nch": _arm("mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp", "a4c320e9bbdc8185075ba58cf82cf51c6d71ca73",
                58436220163, 1),
    "cv2": _arm(_CONCISE, "aa7707ba93ccb277053cc4f3e35b54b7eca3039a", 63127384798, 2, "Mistral-5-Nano-Concise-oQ4e-mtp"),
    "cv1": _arm(_CONCISE, "e243730ec4307c1c5a2035fd74043c63f9a8d1e5", 63127384798, 2, "Mistral-5-Nano-Concise-oQ4e-mtp"),
    "chh": _arm(_CREEJEE.format("Heretic-Uncensored"), "ed163185ee2e9d6cdab29807bcfe4cc40ad22fb3", 58436220163, 3),
    "cdk": _arm(_CREEJEE.format("Derisked"), "a865ed3ef61d400b6837f3bde211d1d5c842be7d", 58436220163, 3),
    # Diagnostic: it does not fill a slot. It takes the limits of slot 3.
    "hrc": _arm("synthetic0x/NemoChonk-Nano-95B-A7B-Heretic", "10de1c683c072e9aa50965cd629faad8e1e76a1c", 63290582598, 3,
                "NemoChonk-Nano-95B-A7B-Heretic-oQ4e-mtp"),
}
# The packs of cv2 and chh with Lightning MTP off, for a failure of the decode rule only.
ARMS["cv2n"], ARMS["chhn"] = dict(ARMS["cv2"]), dict(ARMS["chh"])


def source_name(arm: str) -> str:
    a = ARMS[arm]
    return f"{a['repo'].replace('/', '-')}-{a['revision']}"


def pack_name(arm: str) -> str:
    a = ARMS[arm]
    return f"local-{a['local']}-{a['revision']}" if a["convert"] else source_name(arm)


def main(argv: list) -> int:
    if len(argv) != 2 or argv[0] not in ARMS or argv[1] not in ("pack", "source", "repo", "revision", "convert", "slot"):
        print(f"usage: arms.py {{{'|'.join(ARMS)}}} pack|source|repo|revision|convert|slot", file=sys.stderr)
        return 64
    arm, field = argv
    value = {"pack": pack_name, "source": source_name}[field](arm) if field in ("pack", "source") else ARMS[arm][field]
    print(str(value).lower() if isinstance(value, bool) else value)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
