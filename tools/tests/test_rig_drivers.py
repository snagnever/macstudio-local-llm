"""install.sh and link-cache.sh of tools/scripts/rig-drivers, on a fake Hugging Face cache."""
import json
import os
import plistlib
import shlex
import shutil
import signal
import subprocess
import time
from collections import Counter
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "scripts" / "rig-drivers"
pytestmark = pytest.mark.mac  # chflags and the stat of macOS


def rows(src=SRC):
    for line in (src / "manifest.tsv").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            yield line.split("\t")


def small_rows():
    """The manifest with three files for each large pack: its config, its first shard and its n-gram table."""
    table = list(rows())
    files = Counter(r[1] for r in table)
    return [r for r in table if files[r[1]] <= 5 or r[3].startswith(("config.json", "model-00001", "ngram_table.bin"))]


def snapshot(hub: Path, repo: str, rev: str, file: str) -> Path:
    if repo.startswith("local-llms/"):  # a pack outside the Hugging Face cache: <tmp>/hf/hub is the hub
        return hub.parents[1] / ".cache" / f"{repo}-{rev}" / file
    return hub / ("models--" + repo.replace("/", "--")) / "snapshots" / rev / file


@pytest.fixture
def rig(tmp_path, request):
    """A cache in the two shapes of the rig: blob + snapshot link, and plain files for the local pack.

    The scripts run from a copy of their folder with a small manifest, because an install of every file takes 14 s.
    A test with the parameter "full" uses the real manifest.
    """
    src = tmp_path / "rig-drivers"
    shutil.copytree(SRC, src)
    for older in ("serve-flashnext-splash.sh", "serve-flashnext-daily-driver.sh"):
        shutil.copy(SRC.parent / older, tmp_path)
    if getattr(request, "param", "small") == "small":
        (src / "manifest.tsv").write_text("".join("\t".join(r) + "\n" for r in small_rows()))
    hub = tmp_path / "hf" / "hub"
    for i, (dest, repo, rev, file) in enumerate(rows(src)):
        snap = snapshot(hub, repo, rev, file)
        snap.parent.mkdir(parents=True, exist_ok=True)
        if repo.startswith(("rig-local/", "local-llms/")):
            snap.write_text(dest)
        else:
            blob = snap.parents[len(Path(file).parts) + 1] / "blobs" / f"blob{i}"
            blob.parent.mkdir(exist_ok=True)
            blob.write_text(dest)
            snap.symlink_to(os.path.relpath(blob, snap.parent))
    # HOME too: the packs of NemoChonk have their links under ~/.cache/local-llms.
    env = {**os.environ, "HOME": str(tmp_path), "HF_HOME": str(tmp_path / "hf"), "RIG_DRIVERS_ROOT": str(tmp_path / "rd"),
           "TEST_SRC": str(src)}
    yield tmp_path, hub, env
    subprocess.run(["chflags", "-R", "nouchg", str(tmp_path)], check=False)


def run(script, env, *args):
    return subprocess.run(["bash", str(Path(env["TEST_SRC"]) / script), *args], env=env, capture_output=True, text=True)


def test_manifest_rows_have_four_fields_and_unique_destinations():
    table = list(rows())
    assert all(len(r) == 4 for r in table)
    assert len({r[0] for r in table}) == len(table)


def test_print_changes_nothing(rig):
    tmp, hub, env = rig
    out = run("install.sh", env, "--print")
    assert out.returncode == 0 and "+ mv " in out.stdout
    assert not (tmp / "rd").exists()


@pytest.mark.parametrize("rig", ["full"], indirect=True)
def test_install_moves_each_file_and_the_cache_still_resolves(rig):
    tmp, hub, env = rig
    out = run("install.sh", env)
    assert out.returncode == 0, out.stderr
    for dest, repo, rev, file in rows():
        target = tmp / "rd" / dest
        assert target.is_file() and not target.is_symlink()
        assert snapshot(hub, repo, rev, file).read_text() == dest
    for launcher in ("serve-qwen4-35b.sh", "serve-flashnext.sh", "serve-flashnext-heretic.sh", "serve-nemochonk.sh",
                     "serve-embed.sh", "embed-service.sh"):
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
    subprocess.run(["rm", "-rf", str(tmp / ".cache")], check=True)
    out = run("link-cache.sh", env)
    assert out.returncode == 0, out.stderr
    for dest, repo, rev, file in rows(tmp / "rig-drivers"):
        assert snapshot(hub, repo, rev, file).read_text() == dest
    assert run("link-cache.sh", env).stdout == ""


def test_link_cache_fails_when_a_driver_file_is_missing(rig):
    tmp, hub, env = rig
    assert run("link-cache.sh", env).returncode == 66


def test_install_fails_when_a_file_is_in_neither_place(rig):
    tmp, hub, env = rig
    dest, repo, rev, file = next(rows(tmp / "rig-drivers"))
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
    assert "--default-reasoning-effort high" in out and " --reasoning-effort" not in out and "--offline" in out and "--max-context 262144" in out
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
    assert "--default-reasoning-effort xhigh" in out


def test_flashnext_heretic_launcher_adds_the_adapter_and_leaves_the_daily_port(rig):
    tmp, hub, env = rig
    out = run("serve-flashnext-heretic.sh", env, "--print").stdout
    assert "--model rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS " in out
    assert "--revision 0142554c963a8653912c0c8283f05f13f63653f3" in out
    assert "--default-reasoning-effort xhigh" in out and " --reasoning-effort" not in out and "--port 8586 " in out
    assert "--lora " + str(tmp / "rd" / "flashnext" / "lora" / "heretic-v2") in out


def test_flashnext_heretic_launcher_refuses_a_missing_adapter(rig):
    tmp, hub, env = rig
    out = run("serve-flashnext-heretic.sh", {**env, "FLASHNEXT_SPLASH_BIN": "/usr/bin/true"})
    assert out.returncode == 66 and "adapter_config.json" in out.stderr


# No client of a common slot can reach an uncensored slot by mistake, and no two uncensored slots share a port.
PORTS = {("serve-flashnext.sh",): 8585, ("serve-flashnext-heretic.sh",): 8586,
         ("serve-qwen4-35b.sh", "base"): 8585, ("serve-qwen4-35b.sh", "reduced"): 8585,
         ("serve-qwen4-35b.sh", "heretic"): 8587,
         ("serve-nemochonk.sh", "original"): 8000, ("serve-nemochonk.sh", "concise"): 8000,
         ("serve-nemochonk.sh", "uncensored"): 8588}


@pytest.mark.parametrize("command", PORTS)
def test_each_uncensored_slot_has_its_own_port(rig, command):
    tmp, hub, env = rig
    assert f"--port {PORTS[command]} " in run(command[0], env, *command[1:], "--print").stdout


NEMO = {
    "original": "mlx-community-NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp-a4c320e9bbdc8185075ba58cf82cf51c6d71ca73",
    "concise": "local-Mistral-5-Nano-Concise-oQ4e-mtp-e243730ec4307c1c5a2035fd74043c63f9a8d1e5",
    "uncensored": "local-NemoChonk-Nano-95B-A7B-Heretic-oQ4e-mtp-10de1c683c072e9aa50965cd629faad8e1e76a1c",
}


def nemo_rows(slot):
    return [r for r in rows() if r[0].startswith(f"nemochonk/weights/{slot}/{NEMO[slot]}/")]


@pytest.mark.parametrize("slot", NEMO)
def test_nemochonk_pack_is_complete_and_its_shards_refuse_rm(rig, slot):
    tmp, hub, env = rig
    names = {r[3] for r in nemo_rows(slot)}
    assert {f"model-{i:05d}-of-00012.safetensors" for i in range(1, 13)} <= names
    assert {"config.json", "model.safetensors.index.json", "chat_template.jinja", "tokenizer.json"} <= names
    run("install.sh", env)
    shard = tmp / "rd" / "nemochonk" / "weights" / slot / NEMO[slot] / "model-00001-of-00012.safetensors"
    assert subprocess.run(["rm", "-f", str(shard)], capture_output=True).returncode != 0
    old = tmp / ".cache" / "local-llms" / "qwen3.8-prefix-cache" / NEMO[slot] / shard.name
    assert old.is_symlink() and old.resolve() == shard.resolve()


@pytest.mark.parametrize("slot", NEMO)
def test_nemochonk_launcher_prints_the_measured_command_and_writes_nothing(rig, slot):
    tmp, hub, env = rig
    out = run("serve-nemochonk.sh", env, slot, "--print")
    assert out.returncode == 0, out.stderr
    settings, model_settings, command = out.stdout.splitlines()
    # The state files of the campaign (bench/qwen3.8-prefix-cache/scripts/omlx_config.py), with one pack per slot.
    assert json.loads(settings) == {
        "version": "1.0", "server": {"port": PORTS["serve-nemochonk.sh", slot]}, "cache": {"enabled": True},
        "model": {"model_dirs": [str(tmp / "rd" / "nemochonk" / "weights" / slot)]},
        "auth": {"api_key": None, "skip_api_key_verification": True}}
    assert json.loads(model_settings) == {"version": 4, "models": {NEMO[slot]: {
        "model_alias": f"nemochonk-{slot}", "mtp_enabled": True, "skip_vision_encoder": True, "temperature": 1.0,
        "top_p": 1.0, "top_k": 0, "min_p": 0.005, "max_context_window": 262144}}}
    assert "omlx-v0.8.8/bin/omlx serve --host 127.0.0.1 --port " in command
    assert f"--port {PORTS['serve-nemochonk.sh', slot]} --headless --no-hf-cache " in command
    assert "--max-concurrent-requests 1 --memory-guard balanced --paged-ssd-cache-max-size 100GB --base-path " in command
    assert not (tmp / ".cache" / "local-llms" / "nemochonk-omlx").exists()


def test_nemochonk_launcher_matches_the_settings_of_the_campaign_arms(rig):
    tmp, hub, env = rig
    arms = json.loads((SRC.parents[2] / "bench/qwen3.8-prefix-cache/config/omlx-arms.json").read_text())["arms"]
    for slot, arm in (("original", "NH"), ("concise", "CV1"), ("uncensored", "HRC")):
        printed = json.loads(run("serve-nemochonk.sh", env, slot, "--print").stdout.splitlines()[1])
        measured = dict(arms[arm]["model_settings"])
        assert measured.pop("force_sampling") is True  # the campaign ignored the sampling of a request; the launcher does not
        assert printed["models"][NEMO[slot]] == {**measured, "top_k": 0, "model_alias": f"nemochonk-{slot}",
                                                 "max_context_window": 262144}


@pytest.mark.parametrize("args", [(), ("q6",), ("original", "--text-only"), ("original", "concise")])
def test_nemochonk_launcher_refuses_an_unknown_argument(rig, args):
    tmp, hub, env = rig
    assert run("serve-nemochonk.sh", env, *args).returncode == 64


@pytest.fixture
def boot(rig):
    """An installed rig with a fake oMLX, lsof and pgrep. The fakes read the state from the environment."""
    tmp, hub, env = rig
    assert run("install.sh", env).returncode == 0
    fakes = tmp / "bin"
    fakes.mkdir()
    for name, body in {
        "lsof": '[ -n "$FAKE_PORT_USED" ]',
        "pgrep": '[ -n "$FAKE_SERVER" ] && echo "123 $FAKE_SERVER" | grep -E "$2"',
        "sleep": 'echo "$1" >> "$HOME/slept"; [ -z "$FAKE_SERVER_STOPS" ] || : > "$HOME/stopped"',
        "splash": 'if [ "$1" = --version ]; then echo "Splash ${FAKE_VERSION:-1.8.2}"; else echo "started $*"; fi',
        "mlx-serve": 'if [ "$1" = --version ]; then echo "mlx-serve ${FAKE_VERSION:-26.10.3}"; else echo "started $*"; fi',
        "llama-server": 'if [ "$1" = --version ]; then echo "version: 0.6.0 (build ${FAKE_VERSION:-11609}, commit x)"; '
                        'else echo "started $*"; fi',
        "omlx": 'if [ "$1" = --version ]; then echo "${FAKE_VERSION:-0.8.8}"; else echo "started $*"; env | grep ^OMLX_ | sort; fi',
    }.items():
        (fakes / name).write_text(f"#!/bin/sh\n{body}\n")
        (fakes / name).chmod(0o755)
    (tmp / "mlx-pack").mkdir()
    (tmp / "mlx-pack" / "config.json").write_text("{}")
    return tmp, {**env, "PATH": f"{fakes}:{env['PATH']}", "NEMOCHONK_OMLX_BIN": str(fakes / "omlx"),
                 "FLASHNEXT_SPLASH_BIN": str(fakes / "splash"), "QWEN4_SPLASH_BIN": str(fakes / "splash"),
                 "FLASHNEXT_ROLLBACK_BIN": str(fakes / "mlx-serve"), "FLASHNEXT_MODEL": str(tmp / "mlx-pack")}


def test_nemochonk_launcher_starts_the_pack_and_drops_the_omlx_settings_of_the_caller(boot):
    tmp, env = boot
    out = run("serve-nemochonk.sh", {**env, "OMLX_API_KEY": "x", "OMLX_HOST": "0.0.0.0"}, "concise")
    assert out.returncode == 0, out.stderr
    state = tmp / ".cache" / "local-llms" / "nemochonk-omlx"
    assert f"--base-path {state}" in out.stdout and "OMLX_API_KEY" not in out.stdout and "OMLX_HOST" not in out.stdout
    assert list(json.loads((state / "model_settings.json").read_text())["models"]) == [NEMO["concise"]]
    assert json.loads((state / "settings.json").read_text())["model"]["model_dirs"] == [
        str(tmp / "rd" / "nemochonk" / "weights" / "concise")]


LAUNCHERS = [("serve-flashnext.sh",), ("serve-flashnext-heretic.sh",), ("serve-qwen4-35b.sh", "reduced"),
             ("serve-nemochonk.sh", "original"), ("../serve-flashnext-splash.sh",), ("../serve-flashnext-daily-driver.sh",)]


def start(env, script, *args):
    return run(script, env, *args)


@pytest.mark.parametrize("command", LAUNCHERS)
def test_each_launcher_starts_on_an_idle_rig(boot, command):
    tmp, env = boot
    out = start(env, *command)
    assert out.returncode == 0 and "started" in out.stdout, out.stderr


@pytest.mark.parametrize("command", LAUNCHERS)
def test_each_launcher_refuses_a_second_model(boot, command):
    tmp, env = boot
    out = start({**env, "FAKE_SERVER": "/opt/splash-v1.8.2/engine/splash serve-native /models 262144 auto"}, *command)
    assert out.returncode == 69 and "another model server" in out.stderr and "started" not in out.stdout
    used = start({**env, "FAKE_PORT_USED": "1"}, *command)
    assert used.returncode == 69 and "already in use" in used.stderr and "started" not in used.stdout


@pytest.mark.parametrize("server", [
    "/opt/splash-v1.8.2/python/bin/python3 -m server.server /models",
    "/opt/omlx-v0.8.8/bin/python /opt/omlx-v0.8.8/bin/omlx serve --port 8001",
    "omlx-server",
    "/opt/mlx-serve/bin/mlx-serve --model /m --serve",
    "/opt/llama/llama-server -m x.gguf",
    "/opt/llama/llama-server -m x.gguf --alias embeddinggemma-20b",
    "/opt/mtplx/bin/python /opt/mtplx/bin/mtplx serve",
])
def test_the_guard_knows_each_model_server(boot, server):
    tmp, env = boot
    out = start({**env, "FAKE_SERVER": server}, "serve-flashnext.sh")
    assert out.returncode == 69 and server in out.stderr


@pytest.mark.parametrize("process", [
    "/Applications/LM Studio.app/Contents/MacOS/LM Studio",
    "/Users/v/.lmstudio/extensions/backends/llama.cpp-mac-arm64/llama-server --port 1234",
    "/opt/llama-b11609/llama-server --embedding --port 8589 --alias embeddinggemma-2 --pooling mean",
    "/opt/llama-b11609/llama-server --alias embeddinggemma-2",
    "tail -F /Users/v/bench/logs/mlx-serve.log",
])
def test_the_guard_ignores_lm_studio_the_embedding_service_and_a_log_reader(boot, process):
    tmp, env = boot
    out = start({**env, "FAKE_SERVER": process}, "serve-flashnext.sh")
    assert out.returncode == 0 and "started" in out.stdout, out.stderr


def test_the_guard_waits_for_a_server_that_is_stopping(boot):
    """The campaign queues wait for the port to close, and the engine of Splash exits some seconds later."""
    tmp, env = boot
    (tmp / "bin" / "pgrep").write_text('#!/bin/sh\n[ ! -e "$HOME/stopped" ] && echo "123 $FAKE_SERVER"\n')
    out = start({**env, "FAKE_SERVER": "/opt/engine/splash serve-native", "FAKE_SERVER_STOPS": "1"}, "serve-flashnext.sh")
    assert out.returncode == 0 and "started" in out.stdout, out.stderr
    assert (tmp / "slept").read_text().split() == ["1"]


@pytest.fixture
def servers(boot):
    """Launchers that start a real process with a child, as Splash does. pgrep lists the ones that run; ps is the real one."""
    tmp, env = boot
    (tmp / "bin" / "splash").write_text(
        '#!/bin/sh\n[ "$1" != --version ] || { echo "Splash 1.8.2"; exit; }\n'
        '/bin/sleep 60 & echo "$! /opt/engine/splash serve-native" >> "$HOME/pids"\n'
        'echo "$$ python3 -m server.server" >> "$HOME/pids"; wait\n')
    (tmp / "bin" / "pgrep").write_text(
        '#!/bin/sh\n[ ! -e "$HOME/pids" ] || while read -r pid cmd; do kill -0 $pid 2>/dev/null && echo "$pid $cmd"; done < "$HOME/pids"; :\n')
    (tmp / "pids").touch()
    started = []

    def background(*args):
        count = len((tmp / "pids").read_text().splitlines())
        started.append(subprocess.Popen(["bash", str(Path(env["TEST_SRC"]) / args[0]), *args[1:]], env=env,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        for _ in range(100):
            if len((tmp / "pids").read_text().splitlines()) == count + 2:
                return started[-1]
            time.sleep(0.1)
        raise AssertionError(f"{args} did not start")
    yield tmp, env, background
    for line in (tmp / "pids").read_text().splitlines():
        try:
            os.kill(int(line.split()[0]), signal.SIGKILL)
        except ProcessLookupError:
            pass
    for process in started:
        process.wait()


QWEN = "serve-qwen4-35b.sh"


def test_one_shared_slot_runs_beside_another_one_and_no_more(servers):
    tmp, env, background = servers
    background(QWEN, "concise", "--shared")
    background(QWEN, "uncensored-concise", "--shared")
    third = start({**env, "QWEN4_PORT": "9000"}, QWEN, "original", "--shared")
    assert third.returncode == 69 and "another model server" in third.stderr


@pytest.mark.parametrize("second", [(QWEN, "uncensored-concise"), ("serve-flashnext.sh",), ("serve-nemochonk.sh", "original")])
def test_a_full_slot_does_not_start_beside_a_shared_one(servers, second):
    tmp, env, background = servers
    background(QWEN, "concise", "--shared")
    assert start(env, *second).returncode == 69


def test_a_shared_slot_does_not_start_beside_a_full_one(servers):
    tmp, env, background = servers
    background(QWEN, "concise")
    assert start(env, QWEN, "uncensored-concise", "--shared").returncode == 69


def test_a_record_of_an_older_process_with_the_same_id_does_not_count(servers):
    tmp, env, background = servers
    server = background(QWEN, "concise")
    record = tmp / ".cache" / "rig-drivers" / "shared-8585"
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(f"{server.pid} Mon Jan  1 00:00:00 2024\n")
    assert start(env, QWEN, "uncensored-concise", "--shared").returncode == 69


def test_shared_adds_the_limit_and_only_qwen4_accepts_it(rig):
    tmp, hub, env = rig
    full, shared = (run(QWEN, env, "concise", *extra, "--print").stdout for extra in ((), ("--shared",)))
    assert "--max-memory" not in full and shared.strip() == full.strip() + " --max-memory 48G"
    for script, slot in (("serve-flashnext.sh", "concise"), ("serve-nemochonk.sh", "original")):
        assert run(script, env, slot, "--shared", "--print").returncode == 64


def test_nemochonk_launcher_refuses_a_port_in_use_another_version_and_a_missing_pack(boot):
    tmp, env = boot
    used = run("serve-nemochonk.sh", {**env, "FAKE_PORT_USED": "1"}, "original")
    assert used.returncode == 69 and "port 8000" in used.stderr
    assert run("serve-nemochonk.sh", {**env, "FAKE_VERSION": "0.8.9"}, "original").returncode == 65
    assert run("serve-nemochonk.sh", {**env, "RIG_DRIVERS_ROOT": str(tmp / "none")}, "original").returncode == 66


@pytest.mark.parametrize("port", ["1234", "4000", "8585", "8586", "8587", "8589", "11234", "80x"])
def test_nemochonk_launcher_refuses_the_ports_of_the_other_servers(rig, port):
    tmp, hub, env = rig
    assert run("serve-nemochonk.sh", {**env, "NEMOCHONK_PORT": port}, "original", "--print").returncode == 64


def test_install_stops_before_any_change_when_an_installed_script_differs(rig):
    """Another session edited two launchers in ~/rig-drivers on 2026-12-24, and only there."""
    tmp, hub, env = rig
    run("install.sh", env)
    script = tmp / "rd" / "serve-flashnext.sh"
    script.write_text(script.read_text() + "# edited on the rig\n")
    notes = tmp / "rd" / "lib.sh"
    notes.unlink()  # a missing script is not a difference: install.sh writes it
    out = run("install.sh", env)
    assert out.returncode == 73
    assert "serve-flashnext.sh" in out.stderr and "-# edited on the rig" in out.stderr and "--replace-scripts" in out.stderr
    assert script.read_text().endswith("# edited on the rig\n") and not notes.exists()
    printed = run("install.sh", env, "--print")
    assert printed.returncode == 0 and "-# edited on the rig" in printed.stderr
    assert run("install.sh", env, "--replace-scripts").returncode == 0
    assert script.read_bytes() == (SRC / script.name).read_bytes() and notes.exists()


def test_install_refuses_an_unknown_argument(rig):
    tmp, hub, env = rig
    assert run("install.sh", env, "--force").returncode == 64
    assert not (tmp / "rd").exists()


@pytest.mark.parametrize("script,args,projector", [
    ("serve-qwen4-35b.sh", ("base",), "mmproj-F16.gguf"),
    ("serve-qwen4-35b.sh", ("reduced",), "mmproj-F16.gguf"),
    ("serve-flashnext.sh", (), "mmproj-Swift-1.5-Qwen3.8-Flash-Next-BF16.gguf"),
])
def test_launchers_read_images_unless_text_only(rig, script, args, projector):
    tmp, hub, env = rig
    run("install.sh", env)
    images = run(script, env, *args, "--print").stdout.split()
    path = Path(images[images.index("--mmproj") + 1])
    assert path.name == projector and path.is_file()
    assert Path(images[images.index("--model-dir") + 1]).is_dir()
    assert "--language-only" not in images and "--revision" not in images
    text = run(script, env, *args, "--text-only", "--print").stdout.split()
    assert "--language-only" in text and "--mmproj" not in text


def test_the_heretic_slot_of_qwen4_is_always_text_only(rig):
    tmp, hub, env = rig
    out = run("serve-qwen4-35b.sh", env, "heretic", "--print").stdout
    assert "--language-only" in out and "--mmproj" not in out


# --- the standard of the launchers: slots, context, sampling, names, variables, version

SAMPLING = {"temperature=1.0", "top_p=0.95", "top_k=20", "min_p=0", "presence_penalty=0", "frequency_penalty=0",
            "repetition_penalty=1.0"}
SPLASH_SLOTS = [("serve-flashnext.sh", "concise"), ("serve-flashnext.sh", "uncensored-concise"),
                ("serve-qwen4-35b.sh", "original"), ("serve-qwen4-35b.sh", "concise"),
                ("serve-qwen4-35b.sh", "uncensored-concise")]
NAMES = {"serve-flashnext.sh": "flashnext", "serve-qwen4-35b.sh": "qwen4"}


def words(env, script, *args):
    out = run(script, env, *args, "--print")
    assert out.returncode == 0, out.stderr
    return shlex.split(out.stdout.splitlines()[-1])


def values(command, option):
    return [command[i + 1] for i, w in enumerate(command) if w == option]


@pytest.mark.parametrize("script,slot", SPLASH_SLOTS)
def test_each_splash_slot_declares_sampling_effort_and_a_stable_name(rig, script, slot):
    tmp, hub, env = rig
    command = words(env, script, slot)
    assert set(values(command, "--sampling-default")) == SAMPLING
    assert values(command, "--default-reasoning-effort") == ["xhigh" if "flashnext" in script else "high"]
    assert values(command, "--served-model-name")[0] == f"{NAMES[script]}-{slot}"


@pytest.mark.parametrize("script,old,new", [
    ("serve-qwen4-35b.sh", "base", "original"), ("serve-qwen4-35b.sh", "reduced", "concise"),
    ("serve-qwen4-35b.sh", "heretic", "uncensored-concise"), ("serve-flashnext.sh", "reduced", "concise"),
    ("serve-flashnext.sh", "heretic", "uncensored-concise"), ("serve-nemochonk.sh", "base", "original")])
def test_the_old_slot_names_still_work(rig, script, old, new):
    tmp, hub, env = rig
    assert words(env, script, old) == words(env, script, new)


def test_concise_is_the_default_slot_of_flashnext_and_its_old_launcher_calls_it(rig):
    tmp, hub, env = rig
    assert words(env, "serve-flashnext.sh") == words(env, "serve-flashnext.sh", "concise")
    assert words(env, "serve-flashnext-heretic.sh") == words(env, "serve-flashnext.sh", "uncensored-concise")
    assert run("serve-flashnext-heretic.sh", env, "concise", "--print").returncode == 64


@pytest.mark.parametrize("script,slot,label", [
    ("serve-flashnext.sh", "original", "0/o"), ("serve-flashnext.sh", "uncensored", "2/u"),
    ("serve-qwen4-35b.sh", "uncensored", "2/u"), ("serve-nemochonk.sh", "uncensored-concise", "3/uc")])
def test_an_empty_slot_says_that_it_is_empty(rig, script, slot, label):
    tmp, hub, env = rig
    out = run(script, env, slot, "--print")
    assert out.returncode == 64 and out.stdout == ""
    assert f"slot {label} ({slot})" in out.stderr and "is empty" in out.stderr


@pytest.mark.parametrize("script,slot", [*SPLASH_SLOTS, ("serve-nemochonk.sh", "concise")])
def test_the_context_is_256k_and_a_larger_one_is_an_option(rig, script, slot):
    tmp, hub, env = rig
    def context(*args, **extra):
        out = run(script, {**env, **extra}, slot, *args, "--print")
        assert out.returncode == 0, out.stderr
        if "nemochonk" in script:
            return next(iter(json.loads(out.stdout.splitlines()[1])["models"].values()))["max_context_window"], out.stderr
        return int(values(shlex.split(out.stdout), "--max-context")[0]), out.stderr
    assert context() == (262144, "")
    assert context("--context", "256k") == (262144, "")
    for name, tokens in (("512k", 524288), ("1m", 1000000)):
        got, warning = context("--context", name)
        assert got == tokens
        assert ("YaRN" in warning) == ("flashnext" in script)
        assert ("not measured" in warning) == ((script, slot) != ("serve-flashnext.sh", "concise"))
    driver = {"serve-flashnext.sh": "FLASHNEXT", "serve-qwen4-35b.sh": "QWEN4", "serve-nemochonk.sh": "NEMOCHONK"}[script]
    assert context(**{f"{driver}_CONTEXT": "512k"})[0] == 524288
    assert context("--context", "256k", **{f"{driver}_CONTEXT": "512k"})[0] == 262144
    for bad in (["--context", "2m"], ["--context"], ["--context", "0"], ["--context", "1048577"]):
        assert run(script, env, slot, *bad, "--print").returncode == 64


def test_the_older_context_forms_still_work(rig):
    tmp, hub, env = rig
    assert values(words(env, "serve-flashnext.sh", "512k"), "--max-context") == ["524288"]
    assert values(words({**env, "QWEN4_SPLASH_CTX": "131072"}, "serve-qwen4-35b.sh", "base"), "--max-context") == ["131072"]


@pytest.mark.parametrize("script,args,new,old", [
    ("serve-flashnext.sh", (), "FLASHNEXT", "FLASHNEXT_SPLASH"),
    ("serve-flashnext.sh", ("uncensored-concise",), "FLASHNEXT", "FLASHNEXT_HERETIC"),
    ("serve-qwen4-35b.sh", ("concise",), "QWEN4", "QWEN4_SPLASH")])
def test_the_variables_have_one_name_per_driver_and_the_older_names_work(rig, script, args, new, old):
    tmp, hub, env = rig
    old_env = {**env, f"{old}_HOST": "10.0.0.1", f"{old}_PORT": "9001"}
    command = words(old_env, script, *args)
    assert values(command, "--host") == ["10.0.0.1"] and values(command, "--port") == ["9001"]
    command = words({**old_env, f"{new}_HOST": "10.0.0.2", f"{new}_PORT": "9002", f"{new}_BIN": "/opt/s"}, script, *args)
    assert values(command, "--host") == ["10.0.0.2"] and values(command, "--port") == ["9002"] and command[0] == "/opt/s"


def test_nemochonk_answers_only_on_this_machine(rig):
    tmp, hub, env = rig
    assert values(words({**env, "NEMOCHONK_HOST": "localhost"}, "serve-nemochonk.sh", "original"), "--host") == ["localhost"]
    out = run("serve-nemochonk.sh", {**env, "NEMOCHONK_HOST": "0.0.0.0"}, "original", "--print")
    assert out.returncode == 64 and "API key" in out.stderr


@pytest.mark.parametrize("command", LAUNCHERS)
def test_each_launcher_refuses_another_engine_version(boot, command):
    tmp, env = boot
    out = start({**env, "FAKE_VERSION": "9.9.9"}, *command)
    if command[0] == "../serve-flashnext-splash.sh":  # a campaign that sets the binary there chooses the version
        assert out.returncode == 0, out.stderr
        return
    assert out.returncode == 65 and "9.9.9" in out.stderr and "started" not in out.stdout
    driver = {"serve-qwen4-35b.sh": "QWEN4", "serve-nemochonk.sh": "NEMOCHONK",
              "../serve-flashnext-daily-driver.sh": "FLASHNEXT_ROLLBACK"}.get(command[0], "FLASHNEXT")
    assert start({**env, "FAKE_VERSION": "9.9.9", f"{driver}_VERSION": "9.9.9"}, *command).returncode == 0


@pytest.mark.parametrize("command", LAUNCHERS)
def test_the_printed_command_can_be_copied(rig, command):
    tmp, hub, env = rig
    root = str(tmp / "my drivers")
    env = {**env, "RIG_DRIVERS_ROOT": root, "FLASHNEXT_BIN": "/opt/my engine/bin", "QWEN4_BIN": "/opt/my engine/bin",
           "NEMOCHONK_BIN": "/opt/my engine/bin"}
    out = start(env, *command, "--print")
    assert "/opt/my engine/bin" in shlex.split(out.stdout.splitlines()[-1]), out.stderr


def test_the_rollback_declares_its_sampling_and_takes_the_context_option(rig):
    tmp, hub, env = rig
    def command(*args):
        out = start(env, "../serve-flashnext-daily-driver.sh", *args, "--print")
        return out.returncode, shlex.split(out.stdout), out.stderr
    code, daily, warning = command()
    assert code == 0 and warning == ""
    assert (values(daily, "--temp"), values(daily, "--top-p"), values(daily, "--top-k")) == (["1.0"], ["0.95"], ["20"])
    assert command("--context", "256k")[1] == daily
    assert command("--context", "512k")[1] == command("512k")[1] and "YaRN" in command("--context", "512k")[2]
    code, _, error = command("--context", "1m")
    assert code == 64 and "1m" in error


# --- the embedding service: serve-embed.sh and embed-service.sh


def embed(boot, *args, **extra):
    tmp, env = boot
    return run("serve-embed.sh", {**env, "EMBED_BIN": str(tmp / "bin" / "llama-server"), **extra}, *args)


def test_the_embedding_server_starts_beside_a_model_and_only_on_this_machine(boot):
    out = embed(boot, FAKE_SERVER="/opt/splash-v1.8.2/bin/splash serve --port 8585")
    assert out.returncode == 0, out.stderr
    command = out.stdout.split()
    assert command[0] == "started" and values(command, "--host") == ["127.0.0.1"] and values(command, "--port") == ["8589"]
    assert values(command, "--model") == [str(boot[0] / "rd/embed/weights/embeddinggemma-2-Q8_0.gguf")]


def test_the_guard_ignores_the_command_that_the_embedding_launcher_starts(boot):
    """The real words of the command, so that a change of its name or its options cannot stop the drivers."""
    command = embed(boot, "--print").stdout.strip()
    out = start({**boot[1], "FAKE_SERVER": command}, "serve-flashnext.sh")
    assert out.returncode == 0 and "started" in out.stdout, out.stderr


@pytest.mark.parametrize("args,extra,code", [
    (("concise",), {}, 64), ((), {"FAKE_VERSION": "11569"}, 65), ((), {"EMBED_BIN": "/none"}, 66),
    ((), {"RIG_DRIVERS_ROOT": "/none"}, 66), ((), {"FAKE_PORT_USED": "1"}, 69)])
def test_the_embedding_launcher_says_why_it_does_not_start(boot, args, extra, code):
    out = embed(boot, *args, **extra)
    assert out.returncode == code and "started" not in out.stdout and out.stderr


def service(boot, *args, folder="rd"):
    tmp, env = boot
    return subprocess.run(["bash", str(tmp / folder / "embed-service.sh"), *args], capture_output=True, text=True,
                          env={**env, "EMBED_SERVICE_TEST": "1", "EMBED_PLIST": str(tmp / "agents" / "embed.plist")})


def test_the_embedding_service_starts_the_installed_launcher_at_login(boot):
    tmp, env = boot
    out = service(boot)
    assert out.returncode == 0 and "+ launchctl bootstrap" in out.stdout, out.stderr
    plist = plistlib.loads((tmp / "agents" / "embed.plist").read_bytes())
    root = os.path.realpath(tmp / "rd")
    assert plist["ProgramArguments"] == ["/bin/bash", f"{root}/serve-embed.sh"] and plist["RunAtLoad"] and plist["KeepAlive"]
    assert plist["EnvironmentVariables"] == {"RIG_DRIVERS_ROOT": root}
    assert service(boot, "stop").returncode == 0 and not (tmp / "agents" / "embed.plist").exists()


def test_the_embedding_service_print_changes_nothing(boot):
    out = service(boot, "--print")
    assert out.returncode == 0 and "+ write " in out.stdout and not (boot[0] / "agents").exists()
    assert service(boot, "restart").returncode == 64


def test_the_embedding_service_runs_only_from_the_installed_folder(boot):
    """Another copy can have a newer launcher than the lib.sh of the drivers, and then no driver starts beside it."""
    out = service(boot, folder="rig-drivers")
    assert out.returncode == 66 and "install.sh" in out.stderr and not (boot[0] / "agents").exists()
