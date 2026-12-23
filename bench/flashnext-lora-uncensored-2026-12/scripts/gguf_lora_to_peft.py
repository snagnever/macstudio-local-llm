#!/usr/bin/env python3
"""Convert a rank-1 llama.cpp LoRA GGUF of Qwen3.8-Flash-Next to a PEFT adapter, the format of `splash --lora`.

usage: gguf_lora_to_peft.py SRC.gguf OUT_DIR
Writes OUT_DIR/adapter_config.json and OUT_DIR/adapter_model.safetensors (F32, no rounding) and prints the number
of modules of each type. Python 3.9 stdlib (the rig's).

The GGUF of llama.cpp stores the GDN output (ssm_out) with its 48 value heads grouped by value head inside each key
head group: the lora_a of 6144 floats is a grid [3][16][128]. Hugging Face (and the Splash loader, which does the
permutation itself) expects [16][3][128]. regroup() undoes the llama.cpp order. The other two types are copied.

The converter refuses (SystemExit) a tensor outside the three types, a rank other than 1, a type other than F32,
and an alpha other than 0 or the rank. llama.cpp reads alpha 0 as "no alpha": scale 1, the same as alpha = rank.
"""
from __future__ import annotations

import json
import re
import struct
import sys
from pathlib import Path

# GGUF base tensor type -> PEFT module; True = the lora_a needs regroup().
MODULES = {
    "ssm_out": ("linear_attn.out_proj", True),
    "attn_output": ("self_attn.o_proj", False),
    "ffn_down_shexp": ("mlp.shared_expert.down_proj", False),
}
PREFIX = "base_model.model.model.language_model.layers"
CONFIG = {"peft_type": "LORA", "r": 1, "lora_alpha": 1, "bias": "none",
          "target_modules": ["out_proj", "o_proj", "down_proj"], "base_model_name_or_path": "Qwen/Qwen3.8-Flash-Next"}
GGML_F32 = 0
NAME = re.compile(r"^blk\.(\d+)\.([a-z_]+)\.weight\.lora_([ab])$")
SCALAR = {0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i", 6: "f", 7: "?", 10: "Q", 11: "q", 12: "d"}


class Reader:
    def __init__(self, raw: bytes):
        self.raw, self.pos = raw, 0

    def take(self, fmt: str):
        fmt = "<" + fmt
        out = struct.unpack_from(fmt, self.raw, self.pos)
        self.pos += struct.calcsize(fmt)
        return out

    def string(self) -> str:
        (n,) = self.take("Q")
        s = self.raw[self.pos:self.pos + n].decode("utf-8")
        self.pos += n
        return s

    def value(self, t: int):
        if t == 8:
            return self.string()
        if t == 9:
            et, n = self.take("IQ")
            return [self.value(et) for _ in range(n)]
        return self.take(SCALAR[t])[0]


def read_gguf(path: Path) -> tuple[dict, list[dict], bytes]:
    """(key/value pairs, tensors with name, dims, type and data bytes, raw file)."""
    raw = Path(path).read_bytes()
    if raw[:4] != b"GGUF":
        raise SystemExit(f"{path}: not a GGUF file")
    r = Reader(raw)
    r.pos = 4
    _, n_tensors, n_kv = r.take("IQQ")
    kv = {}
    for _ in range(n_kv):
        key = r.string()
        (t,) = r.take("I")
        kv[key] = r.value(t)
    infos = []
    for _ in range(n_tensors):
        name = r.string()
        (nd,) = r.take("I")
        dims = list(r.take("Q" * nd))
        t, offset = r.take("IQ")
        infos.append({"name": name, "dims": dims, "type": t, "offset": offset})
    align = kv.get("general.alignment", 32)
    start = r.pos + (-r.pos % align)
    for t in infos:
        n = 1
        for d in t["dims"]:
            n *= d
        t["data"] = raw[start + t["offset"]:start + t["offset"] + 4 * n] if t["type"] == GGML_F32 else None
    return kv, infos, raw


def regroup(a: bytes, key_heads: int = 16, value_heads: int = 48) -> bytes:
    """lora_a of ssm_out from the llama.cpp order [v/k][k][d] to the Hugging Face order [k][v/k][d] (F32 bytes)."""
    per = value_heads // key_heads
    head = len(a) // value_heads  # bytes of one value head (128 floats)
    if head * value_heads != len(a):
        raise ValueError(f"lora_a has {len(a)} bytes, not a multiple of {value_heads} heads")
    return b"".join(a[(v * key_heads + k) * head:(v * key_heads + k + 1) * head]
                    for k in range(key_heads) for v in range(per))


def write_safetensors(path: Path, tensors: list[tuple[str, list[int], bytes]]) -> None:
    header, offset = {"__metadata__": {"format": "pt"}}, 0
    for name, shape, data in tensors:
        header[name] = {"dtype": "F32", "shape": shape, "data_offsets": [offset, offset + len(data)]}
        offset += len(data)
    raw = json.dumps(header, separators=(",", ":")).encode()
    raw += b" " * (-len(raw) % 8)
    tmp = path.with_suffix(".part")
    with open(tmp, "wb") as f:
        f.write(struct.pack("<Q", len(raw)) + raw)
        for _, _, data in tensors:
            f.write(data)
    tmp.replace(path)


def convert(src: Path, out_dir: Path) -> dict[str, int]:
    kv, infos, _ = read_gguf(src)
    pairs: dict[tuple[int, str], dict[str, dict]] = {}
    for t in infos:
        m = NAME.match(t["name"])
        if not m or m.group(2) not in MODULES:
            raise SystemExit(f"{src}: tensor {t['name']} is outside the types {sorted(MODULES)}")
        if t["type"] != GGML_F32:
            raise SystemExit(f"{src}: tensor {t['name']} has ggml type {t['type']}, not F32")
        pairs.setdefault((int(m.group(1)), m.group(2)), {})[m.group(3)] = t
    rank = None
    for (layer, kind), p in sorted(pairs.items()):
        if set(p) != {"a", "b"}:
            raise SystemExit(f"{src}: blk.{layer}.{kind} has no lora_a/lora_b pair")
        ra, rb = p["a"]["dims"][1], p["b"]["dims"][0]
        if ra != 1 or rb != 1 or len(p["a"]["dims"]) != 2 or len(p["b"]["dims"]) != 2:
            raise SystemExit(f"{src}: blk.{layer}.{kind} has rank {ra}/{rb}, not 1")
        rank = 1
    if rank is None:
        raise SystemExit(f"{src}: no LoRA tensors")
    alpha = kv.get("adapter.lora.alpha", 0.0)
    if alpha not in (0.0, float(rank)):
        raise SystemExit(f"{src}: adapter.lora.alpha is {alpha}; only 0 (no alpha) or the rank ({rank}) keep scale 1")
    counts = {mod: 0 for mod, _ in MODULES.values()}
    tensors = []
    for (layer, kind), p in sorted(pairs.items()):
        mod, permute = MODULES[kind]
        a, b = p["a"], p["b"]
        a_data = regroup(a["data"]) if permute else a["data"]
        name = f"{PREFIX}.{layer}.{mod}"
        tensors.append((f"{name}.lora_A.weight", [1, a["dims"][0]], a_data))
        tensors.append((f"{name}.lora_B.weight", [b["dims"][1], 1], b["data"]))
        counts[mod] += 1
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_safetensors(out_dir / "adapter_model.safetensors", tensors)
    (out_dir / "adapter_config.json").write_text(json.dumps(CONFIG, indent=1) + "\n", encoding="utf-8")
    return {k: v for k, v in counts.items() if v}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__.splitlines()[2], file=sys.stderr)
        return 64
    for mod, n in convert(Path(argv[0]), Path(argv[1])).items():
        print(f"{mod} {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
