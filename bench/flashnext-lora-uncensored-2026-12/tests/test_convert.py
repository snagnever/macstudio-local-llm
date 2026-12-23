"""Tests of the GGUF to PEFT LoRA converter (Task 1) and of the PEFT header check (Task 2b)."""
import importlib.util
import json
import struct
from pathlib import Path

import pytest

CAMP = Path(__file__).resolve().parents[1]


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, CAMP / "scripts" / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


conv = load("gguf_lora_to_peft", "gguf_lora_to_peft.py")
peft = load("check_peft", "check_peft.py")


def s(text):
    raw = text.encode()
    return struct.pack("<Q", len(raw)) + raw


def write_gguf(path, tensors, alpha=0.0, align=32):
    """A LoRA GGUF like the one of llama.cpp. tensors: list of (name, dims, ggml type, data bytes)."""
    kv = (s("general.alignment") + struct.pack("<I", 4) + struct.pack("<I", align)
          + s("general.type") + struct.pack("<I", 8) + s("adapter")
          + s("adapter.type") + struct.pack("<I", 8) + s("lora")
          + s("adapter.lora.alpha") + struct.pack("<I", 6) + struct.pack("<f", alpha))
    infos, offset, blobs = b"", 0, []
    for name, dims, t, data in tensors:
        infos += s(name) + struct.pack("<I", len(dims)) + b"".join(struct.pack("<Q", d) for d in dims)
        infos += struct.pack("<IQ", t, offset)
        pad = -len(data) % align
        blobs.append(data + b"\0" * pad)
        offset += len(data) + pad
    head = b"GGUF" + struct.pack("<IQQ", 3, len(tensors), 4) + kv + infos
    head += b"\0" * (-len(head) % align)
    path.write_bytes(head + b"".join(blobs))
    return path


def floats(n, seed):
    return struct.pack(f"<{n}f", *[((i * 7 + seed) % 97) / 97.0 - 0.5 for i in range(n)])


def pair(base, n_in, seed):
    return [(f"{base}.lora_a", [n_in, 1], 0, floats(n_in, seed)), (f"{base}.lora_b", [1, 2560], 0, floats(2560, seed + 1))]


def lora_gguf(tmp_path, extra=None, alpha=0.0):
    """1 ssm_out, 1 attn_output, 2 ffn_down_shexp; extra = one more tensor with that name."""
    tensors = (pair("blk.0.ssm_out.weight", 6144, 1) + pair("blk.3.attn_output.weight", 6144, 3)
               + pair("blk.0.ffn_down_shexp.weight", 640, 5) + pair("blk.1.ffn_down_shexp.weight", 640, 7))
    if extra:
        tensors.append((extra, [8], 0, floats(8, 9)))
    return write_gguf(tmp_path / "lora.gguf", tensors, alpha=alpha)


def read_safetensors(path):
    raw = path.read_bytes()
    (n,) = struct.unpack("<Q", raw[:8])
    header = json.loads(raw[8:8 + n])
    header.pop("__metadata__", None)
    out = {}
    for name, h in header.items():
        a, b = h["data_offsets"]
        out[name] = dict(h, data=raw[8 + n + a:8 + n + b])
    return out


@pytest.fixture
def adapter(tmp_path):
    counts = conv.convert(lora_gguf(tmp_path), tmp_path / "out")
    tensors = read_safetensors(tmp_path / "out" / "adapter_model.safetensors")
    config = json.loads((tmp_path / "out" / "adapter_config.json").read_text())
    return counts, tensors, config


@pytest.fixture
def adapter_bytes(adapter):
    """({gguf type: lora_a bytes of the fixture}, {module: lora_A bytes of the adapter})."""
    _, tensors, _ = adapter
    src = {"attn_output": floats(6144, 3), "ffn_down_shexp": floats(640, 5)}
    p = "base_model.model.model.language_model.layers"
    out = {"self_attn.o_proj": tensors[f"{p}.3.self_attn.o_proj.lora_A.weight"]["data"],
           "mlp.shared_expert.down_proj": tensors[f"{p}.0.mlp.shared_expert.down_proj.lora_A.weight"]["data"]}
    return src, out


def test_ssm_out_is_regrouped_by_key_head():
    src = [float(v * 16 + k) for v in range(3) for k in range(16) for _ in range(128)]
    want = [float(v * 16 + k) for k in range(16) for v in range(3) for _ in range(128)]
    got = conv.regroup(struct.pack("<6144f", *src))
    assert list(struct.unpack("<6144f", got)) == want


def test_names_shapes_and_counts(adapter):
    counts, tensors, config = adapter
    assert counts == {"linear_attn.out_proj": 1, "self_attn.o_proj": 1, "mlp.shared_expert.down_proj": 2}
    p = "base_model.model.model.language_model.layers.0.linear_attn.out_proj"
    assert tensors[p + ".lora_A.weight"]["shape"] == [1, 6144]
    assert tensors[p + ".lora_B.weight"]["shape"] == [2560, 1]
    assert all(t["dtype"] == "F32" for t in tensors.values()) and len(tensors) == 8
    assert (config["r"], config["lora_alpha"], config["bias"]) == (1, 1, "none")
    assert config["peft_type"] == "LORA" and config["base_model_name_or_path"] == "Qwen/Qwen3.8-Flash-Next"
    assert config["target_modules"] == ["out_proj", "o_proj", "down_proj"]


def test_attention_and_shared_expert_are_copied(adapter_bytes):
    src, out = adapter_bytes
    assert out["self_attn.o_proj"] == src["attn_output"]
    assert out["mlp.shared_expert.down_proj"] == src["ffn_down_shexp"]


def test_b_is_copied_and_ssm_out_a_is_regrouped(adapter):
    _, tensors, _ = adapter
    p = "base_model.model.model.language_model.layers.0.linear_attn.out_proj"
    assert tensors[p + ".lora_B.weight"]["data"] == floats(2560, 2)
    assert tensors[p + ".lora_A.weight"]["data"] == conv.regroup(floats(6144, 1))
    assert tensors[p + ".lora_A.weight"]["data"] != floats(6144, 1)


@pytest.mark.parametrize("bad", ["blk.0.ffn_down_exps.weight", "token_embd.weight"])
def test_unknown_tensor_is_refused(tmp_path, bad):
    with pytest.raises(SystemExit, match=bad):
        conv.convert(lora_gguf(tmp_path, extra=bad), tmp_path / "out")


def test_unknown_tensor_with_lora_suffix_is_refused(tmp_path):
    with pytest.raises(SystemExit, match="ffn_down_exps"):
        conv.convert(lora_gguf(tmp_path, extra="blk.0.ffn_down_exps.weight.lora_a"), tmp_path / "out")


def test_alpha_other_than_rank_one_is_refused(tmp_path):
    with pytest.raises(SystemExit, match="alpha"):
        conv.convert(lora_gguf(tmp_path, alpha=2.0), tmp_path / "out")


def test_alpha_equal_to_rank_is_accepted(tmp_path):
    assert sum(conv.convert(lora_gguf(tmp_path, alpha=1.0), tmp_path / "out").values()) == 4


def test_rank_other_than_one_is_refused(tmp_path):
    src = write_gguf(tmp_path / "r2.gguf", [("blk.0.ssm_out.weight.lora_a", [6144, 2], 0, floats(12288, 1)),
                                            ("blk.0.ssm_out.weight.lora_b", [2, 2560], 0, floats(5120, 2))])
    with pytest.raises(SystemExit, match="rank"):
        conv.convert(src, tmp_path / "out")


def test_non_f32_tensor_is_refused(tmp_path):
    src = write_gguf(tmp_path / "f16.gguf", [("blk.0.ssm_out.weight.lora_a", [6144, 1], 1, b"\0" * 12288),
                                             ("blk.0.ssm_out.weight.lora_b", [1, 2560], 0, floats(2560, 2))])
    with pytest.raises(SystemExit, match="F32"):
        conv.convert(src, tmp_path / "out")


def test_cli_writes_the_adapter(tmp_path, capsys):
    assert conv.main([str(lora_gguf(tmp_path)), str(tmp_path / "cli")]) == 0
    assert (tmp_path / "cli" / "adapter_model.safetensors").exists()
    assert "mlp.shared_expert.down_proj 2" in capsys.readouterr().out


# Task 2b: check_peft.py on the header of the Heretic v2 adapter

def write_peft(path, layers=range(30, 38), dtype="F16", a_shape=(1, 6144), drop=None):
    header, offset = {}, 0
    for n in layers:
        mod = "self_attn.o_proj" if n in (31, 35) else "linear_attn.out_proj"
        for part, shape in (("lora_A", list(a_shape)), ("lora_B", [2560, 1])):
            name = f"base_model.model.model.language_model.layers.{n}.{mod}.{part}.weight"
            if name == drop:
                continue
            size = shape[0] * shape[1] * 2
            header[name] = {"dtype": dtype, "shape": shape, "data_offsets": [offset, offset + size]}
            offset += size
    raw = json.dumps(header).encode()
    path.write_bytes(struct.pack("<Q", len(raw)) + raw + b"\0" * offset)
    return path


def test_check_peft_passes_the_heretic_layout(tmp_path, capsys):
    assert peft.main([str(write_peft(tmp_path / "a.safetensors"))]) == 0
    assert "PEFT: pass" in capsys.readouterr().out


@pytest.mark.parametrize("kw", [{"dtype": "F32"}, {"layers": range(29, 37)}, {"a_shape": (1, 640)},
                                {"layers": range(30, 37)}])
def test_check_peft_fails_another_layout(tmp_path, kw, capsys):
    assert peft.main([str(write_peft(tmp_path / "a.safetensors", **kw))]) == 1
    assert "PEFT: fail" in capsys.readouterr().out


def test_check_peft_fails_without_a_pair(tmp_path):
    name = "base_model.model.model.language_model.layers.30.linear_attn.out_proj.lora_B.weight"
    assert peft.main([str(write_peft(tmp_path / "a.safetensors", drop=name))]) == 1
