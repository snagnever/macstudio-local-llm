"""install.sh and link-cache.sh of tools/scripts/rig-drivers, on a fake Hugging Face cache."""
import os
import subprocess
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "scripts" / "rig-drivers"


def rows():
    for line in (SRC / "manifest.tsv").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            yield line.split("\t")


def snapshot(hub: Path, repo: str, rev: str, file: str) -> Path:
    return hub / ("models--" + repo.replace("/", "--")) / "snapshots" / rev / file


@pytest.fixture
def rig(tmp_path):
    """A cache in the two shapes of the rig: blob + snapshot link, and plain files for the local pack."""
    hub = tmp_path / "hf" / "hub"
    for i, (dest, repo, rev, file) in enumerate(rows()):
        snap = snapshot(hub, repo, rev, file)
        snap.parent.mkdir(parents=True, exist_ok=True)
        if repo.startswith("rig-local/"):
            snap.write_text(dest)
        else:
            blob = snap.parents[len(Path(file).parts) + 1] / "blobs" / f"blob{i}"
            blob.parent.mkdir(exist_ok=True)
            blob.write_text(dest)
            snap.symlink_to(os.path.relpath(blob, snap.parent))
    env = {**os.environ, "HF_HOME": str(tmp_path / "hf"), "RIG_DRIVERS_ROOT": str(tmp_path / "rd")}
    yield tmp_path, hub, env
    subprocess.run(["chflags", "-R", "nouchg", str(tmp_path)], check=False)


def run(script, env, *args):
    return subprocess.run(["bash", str(SRC / script), *args], env=env, capture_output=True, text=True)


def test_manifest_rows_have_four_fields_and_unique_destinations():
    table = list(rows())
    assert all(len(r) == 4 for r in table)
    assert len({r[0] for r in table}) == len(table)


def test_print_changes_nothing(rig):
    tmp, hub, env = rig
    out = run("install.sh", env, "--print")
    assert out.returncode == 0 and "+ mv " in out.stdout
    assert not (tmp / "rd").exists()


def test_install_moves_each_file_and_the_cache_still_resolves(rig):
    tmp, hub, env = rig
    out = run("install.sh", env)
    assert out.returncode == 0, out.stderr
    for dest, repo, rev, file in rows():
        target = tmp / "rd" / dest
        assert target.is_file() and not target.is_symlink()
        assert snapshot(hub, repo, rev, file).read_text() == dest
    for launcher in ("serve-qwen4-35b.sh", "serve-flashnext.sh", "serve-flashnext-heretic.sh"):
        assert (tmp / "rd" / launcher).stat().st_mode & 0o111


def test_second_install_moves_nothing(rig):
    tmp, hub, env = rig
    run("install.sh", env)
    out = run("install.sh", env)
    assert out.returncode == 0 and "moved:" not in out.stdout


def test_weight_files_refuse_rm(rig):
    tmp, hub, env = rig
    run("install.sh", env)
    weight = tmp / "rd" / "qwen4-35b" / "draft" / "dflash2" / "model.safetensors"
    assert subprocess.run(["rm", "-f", str(weight)], capture_output=True).returncode != 0
    assert weight.is_file()


def test_mlx_rollback_pack_is_complete_and_its_ngram_table_refuses_rm(rig):
    """The pack of serve-flashnext-daily-driver.sh: every shard, and a table that is a .bin file."""
    tmp, hub, env = rig
    pack = [r for r in rows() if r[1] == "Dankpaws/Swift1.5-Qwen3.8-Flash-Next-MLX-4.7bpw"]
    names = {r[3] for r in pack}
    assert {"config.json", "ngram_table.bin", "model.safetensors.index.json", "chat_template.jinja"} <= names
    assert len([n for n in names if n.startswith("model-0")]) == 100
    run("install.sh", env)
    table = next(tmp / "rd" / r[0] for r in pack if r[3] == "ngram_table.bin")
    assert subprocess.run(["rm", "-f", str(table)], capture_output=True).returncode != 0
    assert table.is_file()


def test_link_cache_rebuilds_a_deleted_cache(rig):
    tmp, hub, env = rig
    run("install.sh", env)
    subprocess.run(["rm", "-rf", str(hub)], check=True)
    out = run("link-cache.sh", env)
    assert out.returncode == 0, out.stderr
    for dest, repo, rev, file in rows():
        assert snapshot(hub, repo, rev, file).read_text() == dest
    assert run("link-cache.sh", env).stdout == ""


def test_link_cache_fails_when_a_driver_file_is_missing(rig):
    tmp, hub, env = rig
    assert run("link-cache.sh", env).returncode == 66


def test_install_fails_when_a_file_is_in_neither_place(rig):
    tmp, hub, env = rig
    dest, repo, rev, file = next(rows())
    snapshot(hub, repo, rev, file).unlink()
    assert run("install.sh", env).returncode == 66


@pytest.mark.parametrize("slot,model,lora", [
    ("base", "unsloth/Qwen4-35B-A3B-GGUF:UD-Q8_K_XL", False),
    ("reduced", "Egzakta/Kvark-Sparkle-2.1-35B-A3B-GGUF:Q8_0", False),
    ("heretic", "OS-Software/Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF:UD-Q8_K_XL", True),
])
def test_qwen4_launcher_prints_the_measured_command(rig, slot, model, lora):
    tmp, hub, env = rig
    out = run("serve-qwen4-35b.sh", env, slot, "--text-only", "--print").stdout
    assert f"--model {model} " in out
    assert "--reasoning-effort high" in out and "--offline" in out and "--max-context 262144" in out
    assert "--draft-revision cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7" in out
    assert ("--lora " + str(tmp / "rd" / "qwen4-35b" / "lora" / "kvark-sparkle-2.1") in out) == lora
    assert ("--lora" in out) == lora


def test_qwen4_launcher_refuses_an_unknown_slot(rig):
    tmp, hub, env = rig
    assert run("serve-qwen4-35b.sh", env, "q6").returncode == 64


def test_flashnext_launcher_prints_the_daily_driver_command(rig):
    tmp, hub, env = rig
    out = run("serve-flashnext.sh", env, "--text-only", "--print").stdout
    assert "--model rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS " in out
    assert "--revision 0142554c963a8653912c0c8283f05f13f63653f3" in out
    assert "--served-model-name ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS" in out


def test_flashnext_heretic_launcher_adds_the_adapter_and_leaves_the_daily_port(rig):
    tmp, hub, env = rig
    out = run("serve-flashnext-heretic.sh", env, "--print").stdout
    assert "--model rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS " in out
    assert "--revision 0142554c963a8653912c0c8283f05f13f63653f3" in out
    assert "--reasoning-effort xhigh" in out and "--port 8586 " in out
    assert "--lora " + str(tmp / "rd" / "flashnext" / "lora" / "heretic-v2") in out


def test_flashnext_heretic_launcher_refuses_a_missing_adapter(rig):
    tmp, hub, env = rig
    out = run("serve-flashnext-heretic.sh", {**env, "FLASHNEXT_SPLASH_BIN": "/usr/bin/true"})
    assert out.returncode == 66 and "adapter_config.json" in out.stderr
