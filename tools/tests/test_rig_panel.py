"""Static checks of tools/scripts/rig-panel. test_rig_panel_live.py runs llama-swap itself."""
import hashlib
import os
import re
import shlex
import subprocess
from pathlib import Path

import pytest
import yaml

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
SRC, DRIVERS = SCRIPTS / "rig-panel", SCRIPTS / "rig-drivers"
CONFIG = yaml.safe_load((SRC / "config.yaml").read_text())
MODELS = CONFIG["models"]
SLOTS = {f"{driver}-{slot}" for driver, slots in {
    "flashnext": ("concise", "uncensored-concise"),
    "qwen4": ("original", "concise", "uncensored-concise"),
    "nemochonk": ("original", "concise", "uncensored")}.items() for slot in slots}
SHARED = {f"qwen4-{slot}-shared" for slot in ("original", "concise", "uncensored-concise")}
POOLS = CONFIG["routing"]["router"]["settings"]["capacity"]["pools"]


def launcher(name):
    """The words of cmd, with the launcher of this repository in place of the one on the rig."""
    shell, script, *args = shlex.split(MODELS[name]["cmd"])
    assert shell == "/bin/bash" and script.startswith("${env.HOME}/rig-drivers/")
    return DRIVERS / Path(script).name, args


def printed(name, tmp_path):
    script, args = launcher(name)
    out = subprocess.run(["bash", str(script), *args, "--print"], capture_output=True, text=True,
                         env={"PATH": os.environ["PATH"], "HOME": str(tmp_path)})
    assert out.returncode == 0, out.stderr
    return out.stdout


def test_the_panel_has_each_slot_with_a_file_and_no_other():
    assert set(MODELS) == SLOTS | SHARED


def together(*names):
    """What the capacity router of llama-swap calculates."""
    return all(sum(MODELS[n]["capacities"].get(pool, 0) for n in names) <= limit for pool, limit in POOLS.items())


def test_only_two_shared_slots_on_different_ports_run_together():
    assert CONFIG["routing"]["router"]["use"] == "capacity"
    pairs = {(a, b) for a in MODELS for b in MODELS if a < b and together(a, b)}
    assert pairs == {("qwen4-original-shared", "qwen4-uncensored-concise-shared"),
                     ("qwen4-concise-shared", "qwen4-uncensored-concise-shared")}
    assert not together(*SHARED)


@pytest.mark.parametrize("name", sorted(SLOTS | SHARED))
def test_a_model_that_leaves_room_has_that_limit_in_its_engine(name, tmp_path):
    limit = re.search(r"--max-memory (\d+)G\s", printed(name, tmp_path))
    assert MODELS[name]["capacities"]["ram"] == (int(limit[1]) if limit else POOLS["ram"])


@pytest.mark.parametrize("name", sorted(SLOTS | SHARED))
def test_the_name_and_the_port_are_the_ones_of_the_launcher(name, tmp_path):
    command = printed(name, tmp_path)
    port = re.search(r"--port (\d+)", command)[1]
    assert MODELS[name]["proxy"] == f"http://127.0.0.1:{port}"
    slot = name.removesuffix("-shared")
    assert re.search(rf'--served-model-name {slot}\s|"model_alias": "{slot}"', command)
    assert MODELS[name].get("useModelName", name) == slot


@pytest.mark.parametrize("name", sorted(SLOTS | SHARED))
def test_ready_means_that_this_model_answers_and_not_another_one_on_its_port(name):
    assert MODELS[name]["checkEndpoint"] == f"/v1/models/{name.removesuffix('-shared')}"


@pytest.mark.parametrize("name", sorted(n for n in SLOTS | SHARED if "uncensored" in n))
def test_an_uncensored_slot_says_that_it_has_no_safety(name):
    assert "no safety" in MODELS[name]["description"].lower()


def test_no_model_stops_because_the_panel_sees_no_request():
    assert CONFIG["globalTTL"] == 0 and not any("ttl" in m for m in MODELS.values())


def test_splash_has_time_to_stop():
    assert CONFIG["unloadTimeout"] > 30


def test_the_panel_keeps_no_text_and_asks_for_a_key():
    assert CONFIG["captureBuffer"] == 0
    assert [hook["use"] for hook in CONFIG["auth"]] == ["authFile"]
    assert "apiKeys" not in CONFIG


def test_the_panel_listens_on_this_machine_only():
    text = (SRC / "run-panel.sh").read_text()
    assert '-listen "127.0.0.1:$PORT"' in text and "0.0.0.0" not in text


# --- install.sh


@pytest.fixture
def install(tmp_path):
    root, state = tmp_path / "root", tmp_path / "state"
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "PANEL_INSTALL_TEST": "1", "PANEL_ROOT": str(root),
           "PANEL_STATE": str(state), "PANEL_PLIST": str(tmp_path / "panel.plist")}

    def run(*args, **extra):
        return subprocess.run(["/bin/bash", str(SRC / "install.sh"), *args], capture_output=True, text=True,
                              env={**env, **extra})
    run.root, run.state, run.plist = root, state, tmp_path / "panel.plist"
    return run


@pytest.fixture
def fake_binary(tmp_path):
    """A program in place of llama-swap, in an archive with its real SHA-256."""
    folder = tmp_path / "archive"
    folder.mkdir()
    (folder / "llama-swap").write_text("#!/bin/sh\nexit ${FAKE_EXIT:-0}\n")
    (folder / "llama-swap").chmod(0o755)
    archive = tmp_path / "llama-swap.tar.gz"
    subprocess.run(["tar", "-czf", archive, "-C", folder, "llama-swap"], check=True)
    return {"PANEL_TEST_URL": archive.as_uri(), "PANEL_TEST_SHA256": hashlib.sha256(archive.read_bytes()).hexdigest()}


def test_print_changes_nothing(install):
    out = install("--print")
    assert out.returncode == 0, out.stderr
    assert "github.com/mostlygeek/llama-swap/releases/download/" in out.stdout
    assert not install.root.exists() and not install.state.exists() and not install.plist.exists()


def test_an_unknown_argument_is_refused(install):
    assert install("--force").returncode == 64


def test_another_file_is_not_installed(install, fake_binary):
    out = install(**{**fake_binary, "PANEL_TEST_SHA256": "0" * 64})
    assert out.returncode == 67
    assert not list(install.root.glob("llama-swap-*")) and not install.plist.exists()


@pytest.mark.mac
def test_install_makes_one_private_key_and_keeps_it(install, fake_binary):
    out = install(**fake_binary)
    assert out.returncode == 0, out.stderr
    key = install.state / "panel.key"
    value = key.read_text()
    assert len(value) == 67 and key.stat().st_mode & 0o777 == 0o600
    auth = yaml.safe_load((install.state / "auth.yaml").read_text())
    assert auth["keys"][0]["key"] == "sha256:" + hashlib.sha256(value.encode()).hexdigest()
    assert value not in (install.state / "auth.yaml").read_text() and value not in out.stdout
    assert (install.state / "auth.yaml").stat().st_mode & 0o777 == 0o600
    assert install(**fake_binary).returncode == 0
    assert key.read_text() == value


@pytest.mark.mac
def test_new_key_replaces_the_key_and_its_hash(install, fake_binary):
    assert install(**fake_binary).returncode == 0
    old = (install.state / "panel.key").read_text()
    assert install("new-key", "--print").returncode == 0 and (install.state / "panel.key").read_text() == old
    out = install("new-key")
    new = (install.state / "panel.key").read_text()
    assert out.returncode == 0 and new != old and new not in out.stdout
    digest = yaml.safe_load((install.state / "auth.yaml").read_text())["keys"][0]["key"]
    assert digest == "sha256:" + hashlib.sha256(new.encode()).hexdigest()


def test_the_commands_open_and_close_the_same_address():
    texts = (SRC / "README.md").read_text() + (SRC / "install.sh").read_text()
    assert set(re.findall(r"--(https?)=4002", texts)) == {"http"} and texts.count("--http=4002 off") == 2


@pytest.mark.mac
def test_the_service_file_is_valid(install, fake_binary):
    assert install(**fake_binary).returncode == 0
    assert subprocess.run(["plutil", "-lint", install.plist], capture_output=True).returncode == 0
    text = install.plist.read_text()
    assert "<key>ExitTimeOut</key><integer>60</integer>" in text and str(install.root / "run-panel.sh") in text


@pytest.mark.mac
def test_a_configuration_that_llama_swap_refuses_does_not_replace_the_old_one(install, fake_binary):
    assert install(**fake_binary).returncode == 0
    (install.root / "config.yaml").write_text("old")
    assert install(**fake_binary, FAKE_EXIT="1").returncode == 65
    assert (install.root / "config.yaml").read_text() == "old"
