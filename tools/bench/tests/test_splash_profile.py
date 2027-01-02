"""The run of decode-profile and the copy of a build to the rig. No Splash and no rig."""
import json
import os
import subprocess
from pathlib import Path

import pytest

import splash_profile

OUTPUT = """B1 output digest 0123456789abcdef
B1 decode cycle: fused gpu ms in order: 20.50 21.50
B1: mean fused gpu 21.000 ms
B1: median fused gpu 22.00 ms, wall 23.00 ms, 1 command(s) per cycle, 2.50 tokens per cycle, 8.80 wall ms per token
"""
NUMBERS = {"gpu_ms": 21.0, "wall_ms": 22.0, "tokens_per_cycle": 2.5, "digest": "0123456789abcdef", "steps_ms": [20.5, 21.5]}


@pytest.mark.parametrize("body,error", [(f"cat <<'X'\n{OUTPUT}X", None), ("echo cannot open the model; exit 1", "exit 1: cannot open"),
                                        ("echo nothing", "has no result")])
def test_a_run(tmp_path, body, error):
    home = tmp_path / "engine-home"
    (home / "checks").mkdir(parents=True)
    tool = home / "checks/decode-profile"
    tool.write_text(f"#!/bin/sh\n{body}\n")
    tool.chmod(0o755)
    words = splash_profile.command(home, Path("ROOT"), 2, 32768, 64, Path("chat.txt"), ["--state-format", "bf16"])
    assert words[words.index("--step-rows") + 1] == "2" and words[-2:] == ["--state-format", "bf16"]
    record = splash_profile.run(words, tmp_path / "logs/a.log")
    assert record["wall_end"] >= record["wall_start"] and (tmp_path / "logs/a.log").exists()
    if error:
        assert error in record["error"]
    else:
        assert record["error"] is None and {k: record[k] for k in NUMBERS} == NUMBERS


def test_the_model_folder_needs_the_pack_and_the_draft(tmp_path, monkeypatch):
    for name, pack, draft in (("a", "/hub/pack/w.gguf", "/hub/other/d"), ("b", "/hub/else/w.gguf", "/hub/draft/d"), ("c", "/hub/pack/w.gguf", "/hub/draft/d")):
        (tmp_path / name / "target").mkdir(parents=True), (tmp_path / name / "draft").mkdir()
        (tmp_path / name / "target/w").symlink_to(pack)
        (tmp_path / name / "draft/model.safetensors").symlink_to(draft)
    monkeypatch.setattr(splash_profile, "MODELS", tmp_path)
    assert splash_profile.model_root("/pack/", "/draft/").name == "c"
    with pytest.raises(SystemExit):
        splash_profile.model_root("/none/", "/draft/")


DEPLOY = Path(splash_profile.__file__).with_name("deploy_splash.sh")


@pytest.mark.mac
def test_deploy(tmp_path):
    build, home, tools = tmp_path / "src/build", tmp_path / "home", tmp_path / "bin"
    (build / "engine-tests").mkdir(parents=True), tools.mkdir(), (tmp_path / "fixture").mkdir()
    for name in ("splash", "splash.metallib", "host-step.metallib", "splash-overlay-x.metal", "mean.f32", "engine-tests/decode-profile"):
        (build / name).write_text("new " + name)
    (build / "engine-tests/decode-profile").chmod(0o755)
    (build / "engine-tests/decode-profile.config").write_text("no")
    (tmp_path / "fixture/a.bin").write_text("a")
    release = home / ".local/opt/qwen38/splash-v1.9.3"
    (release / "engine").mkdir(parents=True)
    (release / "engine/splash").write_text("old")
    (release / "release.json").write_text('{"version": "1.9.3"}')
    (tools / "ssh").write_text(f'#!/bin/bash\nshift 3; export HOME="{home}"; cd "$HOME"; exec bash -c "$*"\n')
    # /usr/bin/rsync starts a second rsync from the PATH, so the stub takes itself out of it.
    (tools / "rsync").write_text(f'#!/bin/bash\nexport PATH=/usr/bin:/bin; n=$(($#-1)); last="${{@: -1}}"; exec rsync "${{@:1:$n}}" "{home}/${{last#rig:}}"\n')
    for tool in tools.iterdir():
        tool.chmod(0o755)

    def deploy(*args):
        return subprocess.run(["/bin/bash", str(DEPLOY), *map(str, args)], capture_output=True, text=True, env={**os.environ, "PATH": f"{tools}:{os.environ['PATH']}"})

    done = deploy(tmp_path / "src", "rig", "1.9.3", "turbo", tmp_path / "fixture")
    assert done.returncode == 0, done.stderr
    new = release.with_name("splash-v1.9.3-turbo")
    assert json.loads((new / "release.json").read_text())["version"] == "1.9.3+turbo"
    assert (new / "engine/splash").read_text() == "new splash" and (new / "engine/mean.f32").exists() and (new / "engine/splash-overlay-x.metal").exists()
    assert sorted(p.name for p in (new / "checks").iterdir()) == ["decode-profile", "fixture"] and (new / "checks/fixture/a.bin").exists()
    assert (release / "engine/splash").read_text() == "old"
    assert deploy(tmp_path / "src", "rig", "1.9.3", "turbo").returncode == 73
    (build / "splash").unlink()
    assert deploy(tmp_path / "src", "rig", "1.9.3", "other").returncode == 66
    assert deploy(tmp_path / "src", "rig").returncode == 64
