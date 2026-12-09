#!/usr/bin/env python3
"""Write a copy of a GGUF shard with its n-gram table taken from another GGUF file.

The source shard keeps every other tensor, every key and every byte of their data. Only the table tensor changes:
its type and data come from the table file, and the offsets of the tensors after it move by the change in size.
The header keeps its length, so the data section starts at the same position.
usage: gguf_swap_table.py <source shard> <table file> <output shard>
       gguf_swap_table.py --check <shard>     (print the type and size of the table)
Python 3.9 stdlib.
"""
from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

TABLE = "per_layer_token_embd.weight"
TYPE_NAMES = {0: "F32", 1: "F16", 6: "Q5_0", 7: "Q5_1", 8: "Q8_0", 20: "IQ4_NL", 30: "BF16"}
# Bytes per block of 32 values, for the types a 160-wide table row can use.
BLOCK_BYTES = {6: 22, 7: 24, 8: 34, 20: 18}
FLOAT_BYTES = {0: 4, 1: 2, 30: 2}
SCALAR = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f", 7: "<B", 10: "<Q", 11: "<q", 12: "<d"}
CHUNK = 64 << 20


def tensor_bytes(dims: list[int], ggml_type: int) -> int:
    count = 1
    for d in dims:
        count *= d
    if ggml_type in FLOAT_BYTES:
        return count * FLOAT_BYTES[ggml_type]
    if ggml_type in BLOCK_BYTES:
        return count // 32 * BLOCK_BYTES[ggml_type]
    raise ValueError(f"unsupported table type {ggml_type}")


def parse(b: bytes) -> dict:
    """Header of a GGUF whose whole header is in b: kv, tensors (name, dims, type, type_pos, offset), alignment and
    data_start. struct.error or IndexError means b ends inside the header."""
    pos = [4]

    def rd(fmt):
        v = struct.unpack_from(fmt, b, pos[0])[0]
        pos[0] += struct.calcsize(fmt)
        return v

    def text():
        n = rd("<Q")
        if pos[0] + n > len(b):
            raise IndexError("short header")
        pos[0] += n
        return b[pos[0] - n:pos[0]].decode("utf-8", "replace")

    def value(t):
        if t == 8:
            return text()
        if t == 9:
            et, n = rd("<I"), rd("<Q")
            if et in SCALAR:
                pos[0] += struct.calcsize(SCALAR[et]) * n
            else:
                for _ in range(n):
                    value(et)
            return None
        return rd(SCALAR[t])

    if b[:4] != b"GGUF":
        raise ValueError("not a GGUF file")
    rd("<I")
    n_tensors, n_kv = rd("<Q"), rd("<Q")
    kv = {}
    for _ in range(n_kv):
        key = text()
        kv[key] = value(rd("<I"))
    tensors = []
    for _ in range(n_tensors):
        name = text()
        dims = [rd("<Q") for _ in range(rd("<I"))]
        type_pos = pos[0]
        tensors.append({"name": name, "dims": dims, "type": rd("<I"), "type_pos": type_pos, "offset": rd("<Q")})
    if pos[0] > len(b):
        raise IndexError("short header")
    align = kv.get("general.alignment") or 32
    return {"kv": kv, "tensors": tensors, "align": align, "data_start": -(-pos[0] // align) * align}


def read_header(path: Path) -> tuple[dict, bytes]:
    size = 8 << 20
    while True:
        with open(path, "rb") as f:
            head = f.read(size)
        try:
            h = parse(head)
            return h, head[:h["data_start"]]
        except (struct.error, IndexError):
            if len(head) < size:
                raise
            size *= 2


def spans(h: dict, file_size: int) -> list[tuple[dict, int]]:
    """Tensors in data order, each with the bytes it takes up to the next tensor (its padding included)."""
    order = sorted(h["tensors"], key=lambda t: t["offset"])
    ends = [t["offset"] for t in order[1:]] + [file_size - h["data_start"]]
    return [(t, end - t["offset"]) for t, end in zip(order, ends)]


def find_table(h: dict, path: Path) -> dict:
    found = [t for t in h["tensors"] if t["name"] == TABLE]
    if len(found) != 1:
        raise ValueError(f"{path}: {len(found)} tensors named {TABLE}")
    return found[0]


def copy_range(src, dst, start: int, n: int) -> None:
    src.seek(start)
    while n > 0:
        block = src.read(min(CHUNK, n))
        if not block:
            raise ValueError("source file ends early")
        dst.write(block)
        n -= len(block)


def swap(source: Path, table_file: Path, output: Path) -> dict:
    """Write output = source with the table of table_file. Returns the old and new type and size of the table."""
    h, header = read_header(source)
    th, _ = read_header(table_file)
    old, new = find_table(h, source), find_table(th, table_file)
    if old["dims"] != new["dims"]:
        raise ValueError(f"table shapes differ: {old['dims']} and {new['dims']}")
    new_bytes = tensor_bytes(new["dims"], new["type"])
    if th["data_start"] + new["offset"] + new_bytes > table_file.stat().st_size:
        raise ValueError(f"{table_file}: the table data is shorter than {new_bytes} bytes")
    align = h["align"]
    patched = bytearray(header)
    plan, offset = [], 0
    for t, span in spans(h, source.stat().st_size):
        if t is old:
            span = -(-new_bytes // align) * align
            struct.pack_into("<I", patched, t["type_pos"], new["type"])
        struct.pack_into("<Q", patched, t["type_pos"] + 4, offset)
        plan.append((t, span))
        offset += span
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = output.with_name(output.name + ".part")
    with open(source, "rb") as fs, open(table_file, "rb") as ft, open(tmp, "wb") as fo:
        fo.write(patched)
        for t, span in plan:
            if t is old:
                copy_range(ft, fo, th["data_start"] + new["offset"], new_bytes)
                fo.write(b"\0" * (span - new_bytes))
            else:
                copy_range(fs, fo, h["data_start"] + t["offset"], span)
    os.replace(tmp, output)
    return {"old_type": old["type"], "new_type": new["type"], "new_bytes": new_bytes,
            "size": output.stat().st_size}


def check(path: Path) -> str:
    h, _ = read_header(path)
    t = find_table(h, path)
    nbytes = tensor_bytes(t["dims"], t["type"])
    return f"{path.name}: {TABLE} {TYPE_NAMES.get(t['type'], t['type'])} {t['dims']} {nbytes / 2**20:.0f} MiB"


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == "--check":
        print(check(Path(argv[1])))
        return 0
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 64
    source, table_file, output = map(Path, argv)
    r = swap(source, table_file, output)
    print(f"{output.name}: table {TYPE_NAMES.get(r['old_type'])} -> {TYPE_NAMES.get(r['new_type'])}, "
          f"{r['new_bytes'] / 2**20:.0f} MiB; file {r['size'] / 1e9:.2f} GB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
