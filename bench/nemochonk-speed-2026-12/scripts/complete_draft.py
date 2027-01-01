#!/usr/bin/env python3
"""Make a folder where Splash can load a draft of andginja: the weights of the author and a config.json with the absent fields.

usage: complete_draft.py v13|v12 [...]
Splash 1.9.3 refuses the two drafts as published: "draft config attention_bias must be false". Their config.json has no
attention_bias. This script adds only the fields of FIELDS that are absent, with the values of the draft tlwu, which has the same
tensors. It changes no field of the author and no file of the Hugging Face cache. It fails if a field of FIELDS is already there.
The folder is ~/.cache/local-llms/nemochonk-speed-2026-12/<repository name>-<revision>/, with a link to the weights. run-arm.sh reads it.
Python 3.9 stdlib (the rig's).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

HUB = Path(os.environ.get("HF_HOME") or Path.home() / ".cache/huggingface") / "hub"
OUT = Path.home() / ".cache/local-llms/nemochonk-speed-2026-12"
SOURCE = ("tlwu/NemoChonk-Nano-95B-A7B-DFlash2", "9ab9d4aa5aa89e631f4f2e8b640e96e03943abd6")
DRAFTS = {"v13": ("andginja/NemoChonk-Nano-95B-A7B-DFlash2-v13", "8375e95cf68cea0799bb400d3aa26ba2b9715842"),
          "v12": ("andginja/NemoChonk-Nano-95B-A7B-DFlash2-v12", "4afc550a34ad3ccc8af2ae3c1f937b8ce724abbf")}
FIELDS = ("hidden_act", "rope_parameters", "max_position_embeddings", "attention_bias", "attention_dropout", "initializer_range",
          "tie_word_embeddings", "bos_token_id", "eos_token_id", "pad_token_id", "dtype")


def snapshot(hub: Path, repo: str, revision: str) -> Path:
    return hub / f"models--{repo.replace('/', '--')}" / "snapshots" / revision


def completed(author: dict, source: dict) -> dict:
    present = [f for f in FIELDS if f in author]
    if present:
        raise ValueError(f"the author wrote these fields: {', '.join(present)}")
    return {**author, **{f: source[f] for f in FIELDS}}


def make(name: str, hub: Path = HUB, out: Path = OUT) -> Path:
    repo, revision = DRAFTS[name]
    draft = snapshot(hub, repo, revision)
    config = completed(json.loads((draft / "config.json").read_text()), json.loads((snapshot(hub, *SOURCE) / "config.json").read_text()))
    weights = draft / "model.safetensors"
    if not weights.exists():
        raise FileNotFoundError(weights)
    folder = out / f"{repo.split('/')[1]}-{revision}"
    folder.mkdir(parents=True, exist_ok=True)
    link = folder / "model.safetensors"
    if not link.is_symlink():
        link.symlink_to(weights)
    elif Path(os.readlink(link)) != weights:
        raise ValueError(f"{link} is a link to another file")
    (folder / "config.json").write_text(json.dumps(config, indent=2) + "\n")
    return folder


if __name__ == "__main__":
    if not sys.argv[1:] or not set(sys.argv[1:]) <= set(DRAFTS):
        sys.exit(__doc__)
    for draft_name in sys.argv[1:]:
        print(make(draft_name))
