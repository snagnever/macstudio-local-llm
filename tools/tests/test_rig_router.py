"""Static checks of tools/scripts/rig-router and of the image support in the launchers. test_rig_router_live.py runs
the router itself."""
import hashlib
import importlib.util
import io
import os
import re
import subprocess
import zipfile
from pathlib import Path

import pytest
import yaml

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
SRC, DRIVERS = SCRIPTS / "rig-router", SCRIPTS / "rig-drivers"
CONFIG = yaml.safe_load((SRC / "config.yaml").read_text())
MODELS = {m["model_name"]: m["litellm_params"] for m in CONFIG["model_list"]}
FALLBACKS = {k: v for entry in CONFIG["router_settings"]["fallbacks"] for k, v in entry.items()}
spec = importlib.util.spec_from_file_location("audit", SRC / "audit.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def bash(script, *args, **env):
    return subprocess.run(["/bin/bash", str(script), *args], capture_output=True, text=True, env={**os.environ, **env})


def is_cloud(name):
    return "127.0.0.1" not in MODELS[name].get("api_base", "")


# --- config.yaml


def test_each_name_is_defined_once_and_each_fallback_exists():
    assert len(MODELS) == len(CONFIG["model_list"])
    assert set(FALLBACKS) | {t for ts in FALLBACKS.values() for t in ts} <= set(MODELS)


def test_only_these_names_can_reach_the_cloud():
    reach = {n for n in MODELS if is_cloud(n) or any(is_cloud(t) for t in FALLBACKS.get(n, []))}
    assert reach == {"any", "any-fast", "light", "vision", "terra", "sol", "astra", "luna"}


def test_local_ids_are_the_ids_the_launchers_serve():
    flash = bash(DRIVERS / "serve-flashnext.sh", "--print").stdout
    heretic_flash = bash(DRIVERS / "serve-flashnext-heretic.sh", "--print").stdout
    slots = {s: bash(DRIVERS / "serve-qwen4-35b.sh", s, "--print").stdout for s in ("reduced", "heretic")}
    for name, command in (("any", flash), ("qwen-flash-next", flash), ("uncensored", heretic_flash),
                          ("qwen4", slots["reduced"]), ("qwen4-heretic", slots["heretic"])):
        port = re.search(r"--port (\d+)", command)[1]
        assert f"--model {MODELS[name]['model'].removeprefix('openai/')} " in command, name
        assert MODELS[name]["api_base"] == f"http://127.0.0.1:{port}/v1", name


def test_no_secret_in_the_configuration():
    assert {p.get("api_key", "none") for p in MODELS.values()} == {"none"}
    assert "master_key" not in (SRC / "config.yaml").read_text()


# --- requirements.lock


def test_every_package_of_the_lock_has_a_hash_and_the_version_is_the_requested_one():
    text = (SRC / "requirements.lock").read_text()
    lock = audit.locked(text)
    assert len(lock) > 100 and all(hashes for _, hashes in lock.values())
    assert f"litellm[proxy]=={lock['litellm'][0]}" in (SRC / "requirements.in").read_text()
    assert "litellm-proxy" not in lock      # the optional compiled server
    assert not re.search(r"^(-e |--|git\+|https?:)", text, re.M)


# --- audit.py


@pytest.mark.parametrize("version,spec,expected", [
    ("1.114.0", ">= 1.114.0, < 1.114.1", True), ("1.114.2", ">= 1.114.0, < 1.114.1", False),
    ("1.114.0rc1", ">= 1.114.0.dev1, < 1.114.0", True), ("1.114.0", ">= 1.114.0.dev1, < 1.114.0", False),
    ("1.82.0", "< 1.83.0-stable", True), ("0.4.126.post2", "<= 0.4.126", False), ("1.2", "= 1.2.0", True),
    ("1.114.2", "", None), ("1.114.2", "all versions", None), ("1.114.2", ">= 1.0, < banana", None)])
def test_version_ranges(version, spec, expected):
    assert audit.in_range(version, spec) is expected


def test_the_file_comparison_finds_a_change_an_addition_and_a_moved_file():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name, text in (("litellm/a.py", "same"), ("litellm/b.py", "changed"), ("evil.pth", "import os"),
                           ("litellm_cli/__init__.py", ""), ("litellm_cli/main.py", "cli"),
                           ("litellm-1.dist-info/METADATA", "x")):
            z.writestr(name, text)
    sha = lambda t: hashlib.sha256(t.encode()).hexdigest()
    source = {"litellm/a.py": sha("same"), "litellm/b.py": sha("original"), "litellm/cli/main.py": sha("cli")}
    same, problems = audit.compare(zipfile.ZipFile(buffer), "", source, "litellm-1.dist-info")
    assert same == 2
    assert problems == ["litellm/b.py differs from the source", "evil.pth is not in the source"]


@pytest.mark.filterwarnings("ignore:Duplicate name")
@pytest.mark.parametrize("names", [["litellm/a.py", "litellm/a.py"], ["litellm/a.py", "litellm/A.py"], ["./litellm/a.py"],
                                   ["x/../litellm/a.py"], ["/litellm/a.py"], ["litellm\\a.py"], ["evil-1.dist-info/a.py"],
                                   ["litellm-1.dist-info/a.pth"]])
def test_the_file_comparison_reports_a_name_that_could_hide_a_file(names):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name in names:
            z.writestr(name, "same")
    source = {n: hashlib.sha256(b"same").hexdigest() for n in ("litellm/a.py", "litellm/A.py")}
    assert audit.compare(zipfile.ZipFile(buffer), "", source, "litellm-1.dist-info")[1]


def test_an_entry_point_outside_litellm_is_reported():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("litellm-1.dist-info/entry_points.txt",
                   "[console_scripts]\nlite=litellm_cli.main:cli\n\nx = os:abort\ny: os:abort\n z=litellm.a:b\n")
    problems = audit.compare(zipfile.ZipFile(buffer), "", {}, "litellm-1.dist-info")[1]
    assert [p.split("the line ")[1] for p in problems] == ["'x = os:abort'", "'y: os:abort'", "' z=litellm.a:b'"]


@pytest.mark.parametrize("name,count", [("LiteLLM[proxy]", 1), ("litellm_enterprise", 1), ("", 1), ("other", 1),
                                        ("litellm-proxy", 0)])
def test_an_advisory_is_not_skipped_because_of_its_package_name(monkeypatch, name, count):
    entry = {"ghsa_id": "G", "severity": "high", "summary": "s", "html_url": "u",
             "vulnerabilities": [{"package": {"name": name}, "vulnerable_version_range": "< 2"}]}
    rest = {**entry, "vulnerabilities": []}
    monkeypatch.setattr(audit, "get", lambda url: (__import__("json").dumps([entry] + [rest] * 60).encode(), {}))
    lock = {"litellm": ("1.0", set()), "litellm-enterprise": ("1.0", set())}
    assert len(audit.check_advisories(lock)[1]) == count


def test_a_check_that_cannot_run_is_not_a_pass(monkeypatch, capsys):
    def down(*a, **k):
        raise OSError("no network")
    monkeypatch.setattr(audit, "get", down)
    assert audit.main(["--advisories"]) == 2
    assert "NOT CHECKED" in capsys.readouterr().out


# --- install.sh, run-router.sh


def test_print_changes_nothing(tmp_path):
    out = bash(SRC / "install.sh", "--print", ROUTER_ROOT=f"{tmp_path}/opt", ROUTER_STATE=f"{tmp_path}/var",
               ROUTER_PLIST=f"{tmp_path}/s.plist", UV="/usr/bin/true")
    assert out.returncode == 0, out.stderr
    assert "--require-hashes --only-binary :all:" in out.stdout
    assert list(tmp_path.iterdir()) == []


def test_install_needs_root_and_known_arguments():
    assert bash(SRC / "install.sh").returncode == 77
    assert bash(SRC / "install.sh", "--force").returncode == 64


@pytest.mark.parametrize("known", [False, True])
def test_only_the_expected_uv_is_executed(tmp_path, known):
    uv = tmp_path / "uv"
    uv.write_text(f'#!/bin/bash\necho "$0" >> {tmp_path}/ran\n')
    uv.chmod(0o755)
    env = {"ROUTER_ROOT": f"{tmp_path}/opt", "ROUTER_STATE": f"{tmp_path}/var", "ROUTER_PLIST": f"{tmp_path}/s.plist",
           "ROUTER_INSTALL_TEST": "1", "UV": str(uv)}
    if known:
        env["ROUTER_TEST_UV_SHA256"] = hashlib.sha256(uv.read_bytes()).hexdigest()
    out = bash(SRC / "install.sh", **env)
    assert out.returncode == (0 if known else 67), out.stderr
    assert not (tmp_path / "opt/uv").exists()
    if known:      # root runs its own copy, never the file that the owner of the Mac can replace
        assert set((tmp_path / "ran").read_text().split()) == {f"{tmp_path}/opt/uv"}
    else:
        assert not (tmp_path / "ran").exists() and not (tmp_path / "var").exists()


def test_rollback_swaps_the_two_versions(tmp_path):
    for v in ("releases/1", "releases/2"):
        (tmp_path / v).mkdir(parents=True)
    (tmp_path / "current").symlink_to("releases/2")
    env = {"ROUTER_ROOT": str(tmp_path), "ROUTER_INSTALL_TEST": "1"}
    assert bash(SRC / "install.sh", "rollback", **env).returncode == 66
    (tmp_path / "previous").symlink_to("releases/1")
    assert bash(SRC / "install.sh", "rollback", **env).returncode == 0
    assert (os.readlink(tmp_path / "current"), os.readlink(tmp_path / "previous")) == ("releases/1", "releases/2")


def test_an_update_does_not_touch_the_state_directory(tmp_path):
    """The service account controls it, so root must not change owners or modes in it after the first installation."""
    first = bash(SRC / "install.sh", "--print", ROUTER_ROOT=f"{tmp_path}/opt", ROUTER_STATE=f"{tmp_path}/var", UV="/usr/bin/true")
    assert f"+ chown -R _llmrouter:_llmrouter {tmp_path}/var" in first.stdout
    (tmp_path / "var").mkdir()
    update = bash(SRC / "install.sh", "--print", ROUTER_ROOT=f"{tmp_path}/opt", ROUTER_STATE=f"{tmp_path}/var", UV="/usr/bin/true")
    assert update.returncode == 0 and f"{tmp_path}/var" not in update.stdout


def test_the_router_listens_on_this_machine_only():
    assert "--host 127.0.0.1" in (SRC / "run-router.sh").read_text()


# --- image support of the launchers


@pytest.mark.parametrize("script,args", [("serve-flashnext.sh", []), ("serve-qwen4-35b.sh", ["base"]),
                                         ("serve-qwen4-35b.sh", ["reduced"])])
def test_launchers_start_with_images(script, args):
    out = bash(DRIVERS / script, *args, "--print").stdout
    assert "--mmproj " in out and "--model-dir " in out
    assert "--language-only" not in out and "--revision" not in out and "--draft-revision" not in out
    text = bash(DRIVERS / script, *args, "--text-only", "--print").stdout
    assert "--language-only" in text and "--revision " in text and "--mmproj" not in text


def test_the_uncensored_variants_stay_text_only():
    for script, args in (("serve-flashnext-heretic.sh", []), ("serve-qwen4-35b.sh", ["heretic"])):
        assert "--language-only" in bash(DRIVERS / script, *args, "--print").stdout


def test_launchers_refuse_an_unknown_argument():
    assert bash(DRIVERS / "serve-qwen4-35b.sh", "base", "--prnt").returncode == 64
    assert bash(DRIVERS / "serve-flashnext.sh", "--prnt").returncode == 64
