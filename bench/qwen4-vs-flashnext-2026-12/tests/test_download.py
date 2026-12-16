import stat

from qf_helpers import run_script

PINS = {
    "q8": ("unsloth/Qwen4-35B-A3B-GGUF", "3260a77d6f04ad2a5b227b1915b6a1d148140fad", "UD-Q8_K_XL/*.gguf"),
    "q6": ("unsloth/Qwen4-35B-A3B-GGUF", "3260a77d6f04ad2a5b227b1915b6a1d148140fad", "UD-Q6_K_XL/*.gguf"),
    "mmproj": ("unsloth/Qwen4-35B-A3B-GGUF", "3260a77d6f04ad2a5b227b1915b6a1d148140fad", "mmproj-F16.gguf"),
    "sp": ("Egzakta/Kvark-Sparkle-2.1-35B-A3B-GGUF", "306a27333500b073e61e6a057afaf05f07017118",
           "Kvark-Sparkle-2.1-35B-A3B-Q8_0-*.gguf"),
    "lq": ("headroomlabs/LeanQwen-35B-A3B-GGUF", "ac887ef4e3ca7b025d3c6b527aa85628023d6ad1",
           "LeanQwen-35B-A3B-Q8_0/*.gguf"),
    "k2-mmproj": ("ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF", "0142554c963a8653912c0c8283f05f13f63653f3",
                  "mmproj-Swift-1.5-Qwen3.8-Flash-Next-BF16.gguf"),
    "lora": ("LPFchan/Qwen4-35B-A3B-Multilingual-Fix-LoRA", "b34eb577a3a488f593a992c8f7a2f82cbf940a67",
             "qwen4-35b-a3b-multilingual-fix.gguf"),
}


def test_download_print_pins_revisions():
    r = run_script("download.sh", "--print", extra_env={"DOWNLOAD_PY": "/nonexistent"})
    assert r.returncode == 0, r.stderr
    lines = {x.split()[0]: x for x in r.stdout.splitlines()}
    assert set(lines) == set(PINS)
    for pack, (repo, rev, pattern) in PINS.items():
        parts = lines[pack].split()
        assert parts[1] == repo and parts[2] == rev and pattern in lines[pack]


def test_download_refuses_when_disk_is_short():
    r = run_script("download.sh", extra_env={"DOWNLOAD_MIN_FREE_GB": "99999999", "DOWNLOAD_PY": "/nonexistent"})
    assert r.returncode == 1 and "free" in r.stderr and "DOWNLOAD: done" not in r.stdout


def test_download_size_mismatch_fails(tmp_path):
    snap = tmp_path / "snap"
    snap.mkdir()
    (snap / "tiny.gguf").write_text("x")
    fake = tmp_path / "py"
    fake.write_text(f"#!/bin/sh\necho '{snap}'\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    r = run_script("download.sh", extra_env={"DOWNLOAD_MIN_FREE_GB": "0", "DOWNLOAD_PY": str(fake)})
    assert r.returncode == 1 and r.stdout.splitlines()[-1] == "DOWNLOAD: failed"
