"""install_engine.sh with a fake gh and small archives. No test downloads anything."""
import hashlib
import io
import os
import subprocess
import tarfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "install_engine.sh"
PROGRAM = "#!/bin/sh\necho engine 1.0\n"


def archive(path: Path, files: dict) -> str:
    with tarfile.open(path, "w:gz") as tar:
        for name, text in files.items():
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(text), 0o755
            tar.addfile(info, io.BytesIO(text.encode()))
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def install(tmp_path):
    (tmp_path / "assets").mkdir()

    def run(engine, tag, *extra, digest="", **env):
        gh = tmp_path / "gh"
        gh.write_text(f'''#!/bin/sh
if [ "$1" = api ]; then echo "{digest}"; exit; fi
while [ $# -gt 0 ]; do case "$1" in -p) asset="$2";; -D) dir="$2";; esac; shift; done
cp "{tmp_path}/assets/$asset" "$dir/"
''')
        gh.chmod(0o755)
        return subprocess.run(["bash", str(SCRIPT), engine, tag, *extra], capture_output=True, text=True,
                              env={**os.environ, "ENGINE_ROOT": str(tmp_path / "opt"), "GH_BIN": str(gh), **env})

    run.root, run.assets = tmp_path / "opt", tmp_path / "assets"
    return run


def test_print(install):
    r = install("splash", "1.9.2", "--print")
    assert r.returncode == 0 and "incoai/splash" in r.stdout and r.stdout.strip().endswith("opt/splash-v1.9.2")
    assert not install.root.exists()


def test_mlx_serve_and_no_second_installation(install):
    sha = archive(install.assets / "mlx-serve-bin-macos-arm64.tar.gz", {"mlx/mlx-serve": PROGRAM})
    r = install("mlx-serve", "v1", digest=f"sha256:{sha}")
    assert r.returncode == 0 and "engine 1.0" in r.stdout, r.stderr
    assert (install.root / "mlx-serve-v1/mlx-serve").exists()
    assert install("mlx-serve", "v1", digest=f"sha256:{sha}").returncode == 73


def test_splash_gets_its_wrapper(install):
    sha = archive(install.assets / "splash-1.9.2-arm64-macos26.tar.gz",
                  {"s/python/bin/python3": '#!/bin/sh\necho "run $1 $2"\n', "s/install/launcher.py": ""})
    r = install("splash", "1.9.2", digest=f"sha256:{sha}")
    assert r.returncode == 0 and "install/launcher.py --version" in r.stdout, r.stderr


def test_llama_finds_the_server_in_any_folder(install):
    sha = archive(install.assets / "llama-b1-bin-macos-arm64.tar.gz", {"build/bin/llama-server": PROGRAM, "build/bin/x.dylib": ""})
    assert install("llama", "b1", digest=sha).returncode == 0
    assert (install.root / "llama-b1/x.dylib").exists()


def test_sushi_keeps_its_library_beside_the_program(install):
    sha = archive(install.assets / "sushi-bin-macos-arm64.tar.gz", {"any/sushi": PROGRAM, "any/lib/sushi.metallib": "x"})
    r = install("sushi", "v2.0.0", digest=f"sha256:{sha}")
    assert r.returncode == 0 and "engine 1.0" in r.stdout, r.stderr
    assert (install.root / "sushi-v2.0.0/lib/sushi.metallib").exists()


def test_sushi_without_its_library_installs_nothing(install):
    sha = archive(install.assets / "sushi-bin-macos-arm64.tar.gz", {"any/sushi": PROGRAM})
    assert install("sushi", "v2.0.0", digest=sha).returncode == 66
    assert not (install.root / "sushi-v2.0.0").exists()


@pytest.mark.parametrize("digest,code", [("sha256:" + "0" * 64, 65), ("null", 65)])
def test_a_wrong_or_missing_hash_installs_nothing(install, digest, code):
    archive(install.assets / "mlx-serve-bin-macos-arm64.tar.gz", {"mlx/mlx-serve": PROGRAM})
    assert install("mlx-serve", "v1", digest=digest).returncode == code
    assert not (install.root / "mlx-serve-v1").exists()


def test_an_engine_that_does_not_run_leaves_no_folder(install):
    sha = archive(install.assets / "mlx-serve-bin-macos-arm64.tar.gz", {"mlx/mlx-serve": "#!/bin/sh\nexit 1\n"})
    assert install("mlx-serve", "v1", digest=sha).returncode != 0
    assert not (install.root / "mlx-serve-v1").exists()


@pytest.mark.parametrize("args", [("splash",), ("other", "1"), ("splash", "../x"), ("splash", "1", "--force")])
def test_usage(args):
    assert subprocess.run(["bash", str(SCRIPT), *args], capture_output=True).returncode == 64


def test_a_file_that_is_not_in_the_release(install):
    assert install("splash", "9.9").returncode == 66


def test_omlx_needs_the_reviewed_commit(install, tmp_path):
    source, uv = tmp_path / "omlx.git", tmp_path / "bin/uv"
    git = ["git", "-C", str(source), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
           "-c", "tag.gpgsign=false"]
    subprocess.run(["git", "init", "-q", str(source)], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "--no-verify", "-m", "x"], check=True)
    subprocess.run([*git, "tag", "-a", "v1", "-m", "x"], check=True)  # the tag object has another hash than the commit
    commit = subprocess.run([*git, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    uv.parent.mkdir()
    uv.write_text(f'''#!/bin/sh
echo "$@" >> "{tmp_path}/uv.log"
if [ "$1" = venv ]; then mkdir -p "$4/bin"; printf '#!/bin/sh\\necho omlx 1\\n' > "$4/bin/omlx"; chmod +x "$4/bin/omlx"; fi
''')
    uv.chmod(0o755)
    env = {"OMLX_SOURCE": f"file://{source}", "PATH": f"{uv.parent}:{os.environ['PATH']}"}
    missing = install("omlx", "v1", **env)
    assert missing.returncode == 65 and commit in missing.stdout
    assert install("omlx", "v1", INSTALL_EXPECTED_COMMIT="0" * 40, **env).returncode == 65
    assert install("omlx", "v2", INSTALL_EXPECTED_COMMIT=commit, **env).returncode == 66
    assert not install.root.exists() and not (tmp_path / "uv.log").exists()
    r = install("omlx", "v1", INSTALL_EXPECTED_COMMIT=commit, **env)
    assert r.returncode == 0, r.stderr
    assert f"@{commit}" in (tmp_path / "uv.log").read_text()
