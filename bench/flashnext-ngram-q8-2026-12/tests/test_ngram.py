import importlib.util
import json
import os
import struct
import subprocess
from pathlib import Path

import pytest

CAMP = Path(__file__).resolve().parents[1]
OLD = CAMP.parent / "stack-updates-2026-12" / "results"


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, CAMP / "scripts" / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


swap = load("ngram_swap", "gguf_swap_table.py")
compare = load("ngram_compare", "compare.py")
ROWS = 64  # table rows of the fixtures (the real table has 320001536)


def s(text):
    raw = text.encode()
    return struct.pack("<Q", len(raw)) + raw


def write_gguf(path, tensors, align=32):
    """tensors: list of (name, dims, ggml type, data bytes). Keys: alignment, a string and a string array."""
    kv = (s("general.alignment") + struct.pack("<I", 4) + struct.pack("<I", align)
          + s("general.name") + struct.pack("<I", 8) + s("fixture")
          + s("tokenizer.ggml.tokens") + struct.pack("<I", 9) + struct.pack("<IQ", 8, 2) + s("a") + s("bc"))
    infos, offset, blobs = b"", 0, []
    for name, dims, t, data in tensors:
        infos += s(name) + struct.pack("<I", len(dims)) + b"".join(struct.pack("<Q", d) for d in dims)
        infos += struct.pack("<IQ", t, offset)
        pad = -len(data) % align
        blobs.append(data + b"\0" * pad)
        offset += len(data) + pad
    head = b"GGUF" + struct.pack("<IQQ", 3, len(tensors), 3) + kv + infos
    head += b"\0" * (-len(head) % align)
    path.write_bytes(head + b"".join(blobs))
    return path


def pattern(n, seed):
    return bytes((i * 7 + seed) % 251 for i in range(n))


@pytest.fixture
def shards(tmp_path):
    iq4 = pattern(ROWS * 160 // 32 * 18, 1)
    q8 = pattern(ROWS * 160 // 32 * 34, 2)
    before, after = pattern(40, 3), pattern(100, 4)  # 40 and 100 bytes: both need padding
    src = write_gguf(tmp_path / "src.gguf", [("token_embd.weight", [10], 0, before),
                                             (swap.TABLE, [160, ROWS], 20, iq4),
                                             ("output.weight", [25], 0, after)])
    table = write_gguf(tmp_path / "table.gguf", [("output_hc_up.weight", [3], 0, pattern(12, 5)),
                                                 (swap.TABLE, [160, ROWS], 8, q8)])
    return src, table, before, after, q8


def tensor_data(path):
    h, _ = swap.read_header(path)
    raw = path.read_bytes()
    out = {}
    for t, span in swap.spans(h, len(raw)):
        n = swap.tensor_bytes(t["dims"], t["type"])
        out[t["name"]] = (t["type"], t["offset"], raw[h["data_start"] + t["offset"]:h["data_start"] + t["offset"] + n])
    return h, out


def test_swap_replaces_only_the_table(shards, tmp_path):
    src, table, before, after, q8 = shards
    out = tmp_path / "out" / "shard.gguf"
    r = swap.swap(src, table, out)
    assert (r["old_type"], r["new_type"], r["new_bytes"]) == (20, 8, len(q8))
    h_src, _ = swap.read_header(src)
    h, data = tensor_data(out)
    assert h["data_start"] == h_src["data_start"] and h["kv"] == h_src["kv"]
    assert data["token_embd.weight"] == (0, 0, before)
    assert data[swap.TABLE][:2] == (8, 64) and data[swap.TABLE][2] == q8
    assert data["output.weight"][0] == 0 and data["output.weight"][2] == after
    assert all(t["offset"] % 32 == 0 for t in h["tensors"])
    assert not (tmp_path / "out" / "shard.gguf.part").exists()


def test_swap_refuses_a_table_of_another_shape(shards, tmp_path):
    src, _, _, _, _ = shards
    other = write_gguf(tmp_path / "other.gguf", [(swap.TABLE, [160, ROWS * 2], 8, pattern(ROWS * 2 * 170, 6))])
    with pytest.raises(ValueError, match="shapes differ"):
        swap.swap(src, other, tmp_path / "x.gguf")
    assert not (tmp_path / "x.gguf").exists()


def test_check_names_type_and_size(shards, capsys):
    src, table, _, _, _ = shards
    assert swap.main(["--check", str(table)]) == 0
    assert "Q8_0 [160, 64]" in capsys.readouterr().out
    assert "IQ4_NL" in swap.check(src)


def dry_run(mode, **extra):
    r = subprocess.run(["bash", str(CAMP / "scripts" / "chain-ngram.sh"), mode, "--dry-run"], capture_output=True,
                       text=True, env=dict(os.environ, **extra))
    assert r.returncode == 0, r.stderr
    return dict(part.split("\n", 1) for part in r.stdout.split("### ")[1:])


def test_speed_queue_order_and_packs():
    # Flags left in the shell must not reach either arm.
    boots = dry_run("speed", FLASHNEXT_SPLASH_XARGS="--max-memory 32G")
    assert list(boots) == ["c1", "t2", "t3", "c4", "c5", "t6"]
    for tag, out in boots.items():
        assert "splash-v1.7.7/bin/splash" in out and "--max-context 262144" in out and "32G" not in out
        assert ("rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS" in out) == tag.startswith("t")
        assert ("--model ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS" in out) == tag.startswith("c")
        assert "--revision 0142554c963a8653912c0c8283f05f13f63653f3" in out
        assert ("--scenarios cold,identical,append,tool_turn" in out) == (tag not in ("c1", "t2"))


def test_smoke_is_one_t8j_boot_at_32k():
    boots = dry_run("smoke")
    assert list(boots) == ["smoke"]
    assert "ngramQ8" in boots["smoke"] and "--max-context 32768" in boots["smoke"]


def test_build_pack_print_names_the_table_and_the_output():
    r = subprocess.run(["bash", str(CAMP / "scripts" / "build-pack.sh"), "--print"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "Q4_K_L/*-00002-of-00004.gguf" in r.stdout
    assert "models--rig-local--Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8/snapshots/0142554c" in r.stdout


def fake_results(tmp_path, decode=1.0, wired_extra=0.3, t_boots=3):
    """Six boots made from the real 256K boot of the stack-updates campaign."""
    rows = [json.loads(x) for x in (OLD / "k2j-262144-t1.0-j1.jsonl").read_text().splitlines()]
    for i in range(3):
        (tmp_path / f"k2j-262144-t1.0-c{i}.jsonl").write_text("\n".join(map(json.dumps, rows)))
    for i in range(t_boots):
        cand = [dict(r, arm="t8j", ram_peak_gb=r["ram_peak_gb"] + wired_extra,
                     decode_tps=r["decode_tps"] * decode if r.get("decode_tps") else r.get("decode_tps"))
                for r in rows]
        (tmp_path / f"t8j-262144-t1.0-t{i}.jsonl").write_text("\n".join(map(json.dumps, cand)))
    return ["--results-dir", str(tmp_path), "--logs-dir", str(tmp_path)]


def test_compare_passes_with_same_speed_and_memory(tmp_path):
    assert compare.main(fake_results(tmp_path)) == 0
    assert "VERDICT: pass" in (tmp_path / "compare.md").read_text()


def test_compare_fails_on_extra_memory_slow_decode_or_missing_boots(tmp_path):
    for i, kw in enumerate(({"wired_extra": 2.0}, {"decode": 0.9}, {"t_boots": 2})):
        d = tmp_path / str(i)
        d.mkdir()
        assert compare.main(fake_results(d, **kw)) == 1


def test_slow_turn_or_slow_cold_prompt_fails():
    base = {"t_turno_s": 6.0, "cold_ttft_s": 340.0, "decode_tps": 110.0, "wired_peak_gb": 81.0, "gates_failed": []}
    for slow in ({"t_turno_s": 6.4}, {"cold_ttft_s": 360.0}):
        cand = dict(base, **slow)
        reasons = compare.verdict({("k2j", 262144): base, ("t8j", 262144): cand}, {"k2j": 3, "t8j": 3})
        assert len(reasons) == 1 and "ratio" in reasons[0]
