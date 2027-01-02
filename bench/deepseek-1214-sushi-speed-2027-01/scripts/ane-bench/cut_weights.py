#!/usr/bin/env python3
"""The fixed projections of some layers of the pack, on stdout, as a safetensors file that `bento dequant --dtype f32` of Sushi decodes.
usage: cut_weights.py <folder of the pack> <layers, for example 5,20,35> > stq.safetensors      Python 3.9, no dependency. It only reads the pack."""
import json
import re
import struct
import sys
from pathlib import Path

NAMES = r"layers\.(\d+)\.(?:attn\.(?:wq_a|wq_b|wo_a|wo_b)|ffn\.shared_experts\.w[123])"
TILE = 16


def describe(shape: list, table: str) -> dict:
    """What bento needs to decode a matrix: its trellis is [groups,] inputs/16, outputs/16, words of a tile."""
    *groups, rows, columns, words = shape
    inputs, outputs = rows * TILE, columns * TILE
    return {"orig_shape": [*groups, outputs, inputs], "padded_in": inputs, "padded_out": outputs, "n": words, "codebook": "spec1", "table": table,
            "window": int(table.rsplit("w", 1)[1]), "tile_order": "pack", "transposed": True}


def main(pack: str, layers: str) -> None:
    wanted, found, matrices, table = set(layers.split(",")), [], {}, None
    for path in sorted(Path(pack).glob("model-trunk-*.safetensors")):
        with path.open("rb") as file:
            size = struct.unpack("<Q", file.read(8))[0]
            header = json.loads(file.read(size))
        table = table or header.get("__metadata__", {}).get("codebook_table")
        for name, entry in header.items():
            match = re.match(NAMES, name)
            if match and match.group(1) in wanted:
                found.append((name, entry, path, 8 + size))
                if name.endswith(".trellis"):
                    matrices[match.group(0)] = entry["shape"]
    if len(matrices) != 7 * len(wanted) or not table:
        sys.exit(f"cut_weights: {len(matrices)} matrices of {7 * len(wanted)}, codebook table {table}")
    meta = {"format": "stq", "codebook": "spec1", "codebook_table": table, "stq_tensors": json.dumps({k: describe(s, table) for k, s in matrices.items()})}
    out, at = {"__metadata__": meta}, 0
    for name, entry, _, _ in found:
        length = entry["data_offsets"][1] - entry["data_offsets"][0]
        out[name] = {**entry, "data_offsets": [at, at + length]}
        at += length
    text = json.dumps(out).encode()
    text += b" " * (-len(text) % 8)
    sys.stdout.buffer.write(struct.pack("<Q", len(text)) + text)
    for _, entry, path, base in found:
        with path.open("rb") as file:
            file.seek(base + entry["data_offsets"][0])
            sys.stdout.buffer.write(file.read(entry["data_offsets"][1] - entry["data_offsets"][0]))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
