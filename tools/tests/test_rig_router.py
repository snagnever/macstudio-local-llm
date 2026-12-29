"""Static checks of tools/scripts/rig-router and of the image support in the launchers. test_rig_router_live.py runs
the router itself."""
import hashlib
import importlib.util
import gzip
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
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
    for name, command in (("any", flash), ("qwen3.8-flash-next-concise", flash), ("uncensored", heretic_flash),
                          ("qwen4-35b-a3b-concise", slots["reduced"]), ("qwen4-35b-a3b-uncensored-concise", slots["heretic"])):
        port = re.search(r"--port (\d+)", command)[1]
        assert f"--model {MODELS[name]['model'].removeprefix('openai/')} " in command, name
        assert MODELS[name]["api_base"] == f"http://127.0.0.1:{port}/v1", name


@pytest.mark.parametrize("name,launcher,slot", [
    ("qwen4-35b-a3b-original", "serve-qwen4-35b.sh", "original"),
    ("nemochonk-nano-95b-a7b-concise", "serve-nemochonk.sh", "concise"),
    ("nemochonk-nano-95b-a7b-original", "serve-nemochonk.sh", "original"),
    ("nemochonk-nano-95b-a7b-uncensored", "serve-nemochonk.sh", "uncensored")])
def test_the_other_slots_have_the_api_name_and_the_port_of_their_launcher(name, launcher, slot):
    command = bash(DRIVERS / launcher, slot, "--print").stdout
    served = MODELS[name]["model"].removeprefix("openai/")
    assert re.search(rf'--served-model-name {served}\s|"model_alias": "{served}"', command)
    assert MODELS[name]["api_base"] == f"http://127.0.0.1:{re.search(r'--port (\d+)', command)[1]}/v1"


def test_embed_is_the_embedding_service_and_never_the_cloud():
    command = bash(DRIVERS / "serve-embed.sh", "--print").stdout
    assert MODELS["embed"]["model"] == "openai/" + re.search(r"--alias (\S+)", command)[1]
    assert MODELS["embed"]["api_base"] == f"http://127.0.0.1:{re.search(r'--port (\d+)', command)[1]}/v1"
    assert "embed" not in FALLBACKS     # another model writes vectors that do not fit the index of the app


def test_the_panel_names_routes_that_exist():
    panel = yaml.safe_load((SCRIPTS / "rig-panel" / "config.yaml").read_text())["models"]
    for slot, model in panel.items():
        names = model["description"].split("Router: ")[1].rstrip(".").split(", ")
        for name in names:
            routes = [MODELS[n] for n in [name, *FALLBACKS.get(name, [])]]
            assert model["proxy"] + "/v1" in {r.get("api_base") for r in routes}, (slot, name)


def test_each_route_has_an_id_that_names_its_model():
    """An app reads the id in the header x-litellm-model-id. LiteLLM needs a different id for each route."""
    ids = [m["model_info"]["id"] for m in CONFIG["model_list"]]
    assert len(ids) == len(set(ids))
    for m in CONFIG["model_list"]:
        name, params = m["model_info"]["id"].split("@")[0], m["litellm_params"]
        if name in MODELS:
            assert (MODELS[name]["model"], MODELS[name]["api_base"]) == (params["model"], params["api_base"]), name
        else:       # ChatGPT and the embedding model have a short route name
            assert params["model"].split("/", 1)[1] == name


def test_the_name_of_a_local_model_has_its_version_its_size_and_its_slot():
    panel = yaml.safe_load((SCRIPTS / "rig-panel" / "config.yaml").read_text())["models"]
    prefix = {"flashnext": "qwen3.8-flash-next", "qwen4": "qwen4-35b-a3b", "nemochonk": "nemochonk-nano-95b-a7b"}
    for key, model in panel.items():
        driver, slot = key.split("-", 1)
        assert f"{prefix[driver]}-{slot}" in MODELS
        assert f"{prefix[driver]}-{slot}" in model["description"]


def test_the_old_names_still_work_and_no_list_shows_them():
    aliases = CONFIG["router_settings"]["model_group_alias"]
    assert set(aliases) == {"qwen-flash-next", "qwen-flash-next-heretic", "qwen4", "qwen4-heretic", "qwen4-original",
                            "nemochonk", "nemochonk-heretic", "nemochonk-original"}
    for old, alias in aliases.items():
        assert alias["hidden"] is True and alias["model"] in MODELS and old not in MODELS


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


def stand_in_source(tmp_path):
    """A copy of rig-router whose artifacts.tsv names small local files."""
    src, files = tmp_path / "src", tmp_path / "files"
    shutil.copytree(SRC, src)
    files.mkdir()
    for name, member in (("ui-layer", "var/lib/litellm/ui/index.html"), ("postgres", "pg-17/bin/postgres"),
                         ("client-layer", "app/.venv/lib/python3.13/site-packages/prisma/client.py")):
        with tarfile.open(files / name, "w:gz") as tar:
            tar.addfile(tarfile.TarInfo(member))
    (files / "query-engine").write_bytes(gzip.compress(b"engine"))
    (src / "artifacts.tsv").write_text("".join(
        f"{f.name}\t1\t{hashlib.sha256(f.read_bytes()).hexdigest()}\tfile://{f}\n" for f in sorted(files.iterdir())))
    return src


@pytest.mark.mac
def test_the_parts_of_the_panel_are_installed_only_with_the_expected_content(tmp_path):
    src, uv = stand_in_source(tmp_path), tmp_path / "uv"
    uv.write_text("#!/bin/bash\n")
    uv.chmod(0o755)
    env = {"ROUTER_ROOT": f"{tmp_path}/opt", "ROUTER_STATE": f"{tmp_path}/var", "ROUTER_PLIST": f"{tmp_path}/s.plist",
           "ROUTER_INSTALL_TEST": "1", "UV": str(uv), "ROUTER_TEST_UV_SHA256": hashlib.sha256(uv.read_bytes()).hexdigest()}
    (tmp_path / "files/query-engine").write_bytes(gzip.compress(b"another"))
    out = bash(src / "install.sh", **env)
    assert out.returncode == 67 and "query-engine is not the file" in out.stderr
    assert not (tmp_path / "opt/current").exists() and not (tmp_path / "var").exists()
    shutil.rmtree(src)
    shutil.rmtree(tmp_path / "files")
    assert bash(stand_in_source(tmp_path) / "install.sh", **env).returncode == 0
    current = tmp_path / "opt/current"
    for part in ("ui/index.html", "postgres/bin/postgres", "venv/lib/python3.13/site-packages/prisma/client.py"):
        assert (current / part).is_file(), part
    assert (current / "query-engine").read_bytes() == b"engine" and not (current / "download").exists()
    assert (tmp_path / "s.plist").exists() and "run-db.sh" in (tmp_path / "s-db.plist").read_text()


class Installed:
    """A full installation of stand-in files in a temporary directory. `calls` lists each start of uv and of the Python of
    a release, so it shows if an update installed or compiled a package."""

    def __init__(self, tmp):
        self.tmp, self.opt, self.src = tmp, tmp / "opt", stand_in_source(tmp)
        python, uv = f'#!/bin/bash\necho "python $*" >> {tmp}/calls\n', tmp / "uv"
        (tmp / "python").write_text(python)
        uv.write_text(f"""#!/bin/bash
echo "uv $*" >> {tmp}/calls
[[ "$1" != venv ]] || {{ mkdir -p "${{@: -1}}/bin" && install -m 0755 {tmp}/python "${{@: -1}}/bin/python"; }}
""")
        uv.chmod(0o755)
        self.env = {"ROUTER_ROOT": str(self.opt), "ROUTER_STATE": f"{tmp}/var", "ROUTER_PLIST": f"{tmp}/s.plist",
                    "ROUTER_INSTALL_TEST": "1", "UV": str(uv), "ROUTER_TEST_UV_SHA256": hashlib.sha256(uv.read_bytes()).hexdigest()}
        self.first = self.install()
        self.old = self.active()

    def install(self, *args, **env):
        out = bash(self.src / "install.sh", *args, **{**self.env, **env})
        assert out.returncode == 0, out.stderr
        return out.stdout

    def active(self):
        return os.readlink(self.opt / "current")

    def calls(self):
        return (self.tmp / "calls").read_text().splitlines()

    def change(self, name, old="", new="# changed\n"):
        """Replace `old` in a file of the source, or add a line at its end."""
        text = (self.src / name).read_text()
        assert old in text
        (self.src / name).write_text(text.replace(old, new, 1) if old else text + new)


@pytest.fixture
def installed(tmp_path):
    return Installed(tmp_path)


def tree(path):
    return {str(f.relative_to(path)): (f.lstat().st_mode, f.lstat().st_mtime_ns, os.readlink(f) if f.is_symlink() else
                                       f.read_bytes() if f.is_file() else None) for f in path.rglob("*")}


@pytest.mark.mac
def test_a_new_configuration_reuses_the_installed_packages(installed):
    assert "full installation: there is no active release" in installed.first
    before, calls = tree(installed.opt / installed.old), installed.calls()
    shutil.rmtree(installed.tmp / "files")      # a download fails
    (installed.tmp / "uv").unlink()
    installed.change("config.yaml")
    installed.change("run-router.sh")
    assert f"fast update: copy the packages of {installed.old}" in installed.install()
    assert installed.calls() == calls
    assert installed.active() != installed.old and os.readlink(installed.opt / "previous") == installed.old
    after = tree(installed.opt / "current/")
    assert {k for k in before if before[k][2] != after[k][2]} == {"config.yaml", "run-router.sh"} and before.keys() == after.keys()
    # The compiled files name the time of their source: with another time, Python compiles them again at each start.
    packages = [k for k in before if k.startswith(("venv", "ui", "postgres", "query-engine"))]
    assert packages and all(before[k] == after[k] for k in packages)
    assert tree(installed.opt / installed.old) == before
    assert not list((installed.opt / "releases").glob("*.partial"))


@pytest.mark.mac
def test_a_second_fast_update_starts_from_the_first(installed):
    installed.change("config.yaml")
    installed.install()
    second = installed.active()
    installed.change("config.yaml")
    assert f"fast update: copy the packages of {second}" in installed.install()


@pytest.mark.mac
@pytest.mark.parametrize("name,old,new,reason", [
    ("requirements.lock", "", "# changed\n", "requirements.lock changed"),
    ("artifacts.tsv", "", "# changed\n", "artifacts.tsv changed"),
    ("install.sh", "PYTHON=3.13.15", "PYTHON=3.13.16", "the Python version changed"),
    ("install.sh", "\nBUILD=", "\nBUILD=9", "the build number changed")])
def test_other_packages_need_a_full_installation(installed, name, old, new, reason):
    calls = len(installed.calls())
    installed.change(name, old, new)
    assert f"full installation: {reason}" in installed.install()
    assert any(c.startswith("uv pip sync") for c in installed.calls()[calls:]) and installed.active() != installed.old


@pytest.mark.mac
@pytest.mark.parametrize("missing,reason", [("build", "has no build file"), ("ui", "has no ui"),
                                            ("venv/bin/python", "has no venv/bin/python")])
def test_an_incomplete_release_is_not_reused(installed, missing, reason):
    """The releases from before the fast update have no build file."""
    path = installed.opt / installed.old / missing
    shutil.rmtree(path) if path.is_dir() else path.unlink()
    installed.change("config.yaml")
    assert f"{installed.old} {reason}" in installed.install()
    assert (installed.opt / "current" / missing).exists()


@pytest.mark.mac
@pytest.mark.parametrize("same", [True, False])
def test_the_full_option_installs_the_packages_again(installed, same):
    (installed.opt / installed.old / "ui/damaged").touch()
    calls = len(installed.calls())
    if not same:
        installed.change("config.yaml")
    assert "full installation: the option --full" in installed.install("--full")
    assert any(c.startswith("uv pip sync") for c in installed.calls()[calls:])
    assert (installed.active() == installed.old) is same and not (installed.opt / "current/ui/damaged").exists()
    assert (installed.opt / "previous").is_symlink() is not same
    assert {f.name for f in (installed.opt / "releases").iterdir()} == {Path(r).name for r in (installed.old, installed.active())}


def outside(opt, release):
    shutil.copytree(release, opt / "copy", symlinks=True)
    (opt / "current").unlink()
    (opt / "current").symlink_to("releases/../copy")


def link(opt, release):
    release.rename(opt / "copy")
    release.symlink_to(opt / "copy")


@pytest.mark.mac
@pytest.mark.parametrize("damage", [
    outside, link,
    lambda opt, release: (release / "query-engine").chmod(0o775),
    lambda opt, release: (release / "venv/bin").chmod(0o757),
    lambda opt, release: subprocess.run(["/bin/chmod", "+a", "everyone allow write", release / "query-engine"], check=True),
], ids=["outside", "link", "group", "others", "acl"])
def test_a_release_that_another_account_can_change_is_not_reused(installed, damage):
    damage(installed.opt, installed.opt / installed.old)
    calls = len(installed.calls())
    installed.change("config.yaml")
    assert "another account can change" in installed.install()
    assert any(c.startswith("uv pip sync") for c in installed.calls()[calls:])


@pytest.mark.mac
def test_only_a_release_of_root_is_reused(installed):
    """Without ROUTER_INSTALL_TEST the owner must be root, and here it is the account of the test."""
    installed.change("config.yaml")
    out = bash(installed.src / "install.sh", "--print", **{**installed.env, "ROUTER_INSTALL_TEST": ""})
    assert out.returncode == 67 and "another account can change" in out.stderr


@pytest.mark.mac
def test_an_update_does_not_give_an_old_release_to_root(installed):
    """A release that another account changed must not look like one of root after an update."""
    (installed.opt / installed.old / "query-engine").chmod(0o775)
    installed.change("config.yaml")
    out = installed.install()
    assert (installed.opt / installed.old / "query-engine").stat().st_mode & 0o777 == 0o775
    assert not re.search(rf"chown -R \S+ .*({installed.opt}|{installed.opt}/releases|{installed.old})( |$)", out, re.M)
    assert re.search(rf"chown -R root:wheel .*{installed.active()}( |$)", out, re.M)


@pytest.mark.mac
def test_print_shows_the_fast_update_and_changes_nothing(installed):
    installed.change("config.yaml")
    before = tree(installed.opt)
    out = installed.install("--print")
    assert "fast update: copy the packages of" in out and "+ cp -c -R -p" in out
    assert "+ download" not in out and "pip sync" not in out
    assert "full installation: the option --full" in installed.install("--print", "--full")
    assert tree(installed.opt) == before


@pytest.mark.mac
def test_the_same_version_is_kept(installed):
    calls = installed.calls()
    assert f"kept: {installed.opt}/{installed.old}" in installed.install()
    assert installed.calls() == calls and installed.active() == installed.old


@pytest.mark.mac
def test_rollback_after_a_fast_update(installed):
    old = (installed.src / "config.yaml").read_text()
    installed.change("config.yaml")
    installed.install()
    new = installed.active()
    installed.install("rollback")
    assert (installed.active(), os.readlink(installed.opt / "previous")) == (installed.old, new)
    assert (installed.opt / "current/config.yaml").read_text() == old


@pytest.mark.mac
def test_rollback_refuses_a_release_that_another_account_can_change(installed):
    installed.change("config.yaml")
    installed.install()
    new = installed.active()
    (installed.opt / installed.old / "query-engine").chmod(0o775)
    out = bash(installed.src / "install.sh", "rollback", **installed.env)
    assert out.returncode == 67 and "another account can change" in out.stderr
    assert installed.active() == new and "launchctl" not in out.stdout      # the service continues


@pytest.mark.mac
@pytest.mark.parametrize("args", [[], ["rollback"]], ids=["update", "rollback"])  # the two calls of check_shared in install.sh
@pytest.mark.parametrize("shared", [".", "releases", "python/bin"])
def test_a_shared_directory_that_another_account_can_change_stops_the_script(installed, shared, args):
    """Another account could replace a release, or the Python that every release uses, after the check of its files."""
    installed.change("config.yaml")
    installed.install()
    installed.change("config.yaml")
    (installed.opt / "python/bin").mkdir()
    (installed.opt / shared).chmod(0o775)
    before, calls = tree(installed.opt), installed.calls()
    out = bash(installed.src / "install.sh", *args, **installed.env)
    assert out.returncode == 67 and "another account can change" in out.stderr and "launchctl" not in out.stdout
    assert tree(installed.opt) == before and installed.calls() == calls


BUILDS = {1: "886a597feb6a802b55f453c8b9b28d511808cf481b554873042577f07c528f1b"}      # build number: SHA-256 of build_packages() in install.sh


def test_a_change_of_the_build_steps_has_a_new_build_number():
    """Without a new number, an update keeps packages that the old steps made."""
    text = (SRC / "install.sh").read_text()
    number = int(re.search(r"^BUILD=(\d+)", text, re.M)[1])
    steps = hashlib.sha256(re.search(r"^build_packages\(\) \{.*?^\}$", text, re.M | re.S)[0].encode()).hexdigest()
    assert BUILDS.get(number) == steps, f"increase BUILD in install.sh, then write the new number with {steps} in BUILDS"


def test_the_pins_belong_to_the_version_of_the_lock():
    pins = audit.artifacts((SRC / "artifacts.tsv").read_text())
    version = audit.locked((SRC / "requirements.lock").read_text())["litellm"][0]
    assert {pins[n]["version"] for n in ("image", "ui-layer", "client-layer")} == {version}
    assert all(re.fullmatch("[0-9a-f]{64}", p["sha256"]) and p["url"].startswith("https://") for p in pins.values())


@pytest.mark.parametrize("known", [False, True])
def test_only_the_expected_uv_is_executed(tmp_path, known):
    uv = tmp_path / "uv"
    uv.write_text(f'#!/bin/bash\necho "$0" >> {tmp_path}/ran\n')
    uv.chmod(0o755)
    env = {"ROUTER_ROOT": f"{tmp_path}/opt", "ROUTER_STATE": f"{tmp_path}/var", "ROUTER_PLIST": f"{tmp_path}/s.plist",
           "ROUTER_INSTALL_TEST": "1", "UV": str(uv)}
    if known:
        env["ROUTER_TEST_UV_SHA256"] = hashlib.sha256(uv.read_bytes()).hexdigest()
    out = bash(stand_in_source(tmp_path) / "install.sh", **env)
    assert out.returncode == (0 if known else 67), out.stderr
    assert not (tmp_path / "opt/uv").exists()
    if known:      # root runs its own copy, never the file that the owner of the Mac can replace
        assert set((tmp_path / "ran").read_text().split()) == {f"{tmp_path}/opt/uv"}
    else:
        assert not (tmp_path / "ran").exists() and not (tmp_path / "var").exists()


@pytest.mark.mac
def test_rollback_swaps_the_two_versions(tmp_path):
    for v in ("releases/1", "releases/2"):
        (tmp_path / v).mkdir(parents=True)
    (tmp_path / "releases/2/run-db.sh").touch()      # version 1 is from before the panel, so it has no database
    (tmp_path / "current").symlink_to("releases/2")
    env = {"ROUTER_ROOT": str(tmp_path), "ROUTER_INSTALL_TEST": "1", "ROUTER_PLIST": f"{tmp_path}/s.plist"}
    (tmp_path / "s-db.plist").touch()
    assert bash(SRC / "install.sh", "rollback", **env).returncode == 66
    (tmp_path / "previous").symlink_to("releases/1")
    refused = bash(SRC / "install.sh", "rollback", **env)      # version 1 has no panel: its client key is the administrator
    assert refused.returncode == 66 and "tailscale serve --https=4001 off" in refused.stderr
    assert os.readlink(tmp_path / "current") == "releases/2" and "launchctl" not in refused.stdout
    assert bash(SRC / "install.sh", "rollback", "--port-4001-closed", **env).returncode == 0
    assert (os.readlink(tmp_path / "current"), os.readlink(tmp_path / "previous")) == ("releases/1", "releases/2")
    assert not (tmp_path / "s-db.plist").exists()
    assert bash(SRC / "install.sh", "rollback", **env).returncode == 0
    assert (tmp_path / "s-db.plist").exists()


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
                                         ("serve-qwen4-35b.sh", ["reduced"]), ("serve-qwen4-35b.sh", ["heretic"]),
                                         ("serve-flashnext-heretic.sh", [])])
def test_launchers_start_with_images(script, args):
    out = bash(DRIVERS / script, *args, "--print").stdout
    assert "--mmproj " in out and "--model-dir " in out
    assert "--language-only" not in out and "--revision" not in out and "--draft-revision" not in out
    text = bash(DRIVERS / script, *args, "--text-only", "--print").stdout
    assert "--language-only" in text and "--revision " in text and "--mmproj" not in text


def test_the_names_of_the_splash_slots_say_that_they_read_images():
    """An app reads supports_vision to know if it can send an image."""
    splash = {m["model_name"]: m["model_info"].get("supports_vision") for m in CONFIG["model_list"]
              if re.search(r":858[5-7]/", m["litellm_params"].get("api_base", ""))}
    assert {"uncensored", "qwen3.8-flash-next-uncensored-concise", "qwen4-35b-a3b-uncensored-concise"} <= set(splash)
    assert all(splash.values()), splash


INFO = {m["model_name"]: m["model_info"] for m in CONFIG["model_list"]}


@pytest.mark.parametrize("name,launcher,slot", [
    ("qwen3.8-flash-next-concise", "serve-flashnext.sh", "concise"),
    ("qwen3.8-flash-next-uncensored-concise", "serve-flashnext.sh", "uncensored-concise"),
    ("qwen4-35b-a3b-original", "serve-qwen4-35b.sh", "original"),
    ("qwen4-35b-a3b-concise", "serve-qwen4-35b.sh", "concise"),
    ("qwen4-35b-a3b-uncensored-concise", "serve-qwen4-35b.sh", "uncensored-concise"),
    ("nemochonk-nano-95b-a7b-original", "serve-nemochonk.sh", "original"),
    ("nemochonk-nano-95b-a7b-concise", "serve-nemochonk.sh", "concise"),
    ("nemochonk-nano-95b-a7b-uncensored", "serve-nemochonk.sh", "uncensored")])
def test_the_context_of_a_local_model_is_the_default_of_its_launcher(name, launcher, slot):
    command = bash(DRIVERS / launcher, slot, "--print").stdout
    context = re.search(r'--max-context (\d+)|"max_context_window": (\d+)', command)
    assert INFO[name]["max_input_tokens"] == int(context[1] or context[2])


def test_a_chatgpt_model_has_the_context_of_the_subscription():
    """LiteLLM knows only the limit of the paid API, which is higher than the subscription accepts."""
    assert {n: i["max_input_tokens"] for n, i in INFO.items() if is_cloud(n)} == {
        "vision": 500000, "terra": 500000, "sol": 500000, "astra": 272000, "luna": 272000}


def test_a_name_per_use_has_the_smallest_context_of_its_local_models():
    """An app fills the context before it knows which model answers."""
    for name, info in INFO.items():
        if name == "embed" or is_cloud(name):
            continue
        local = [n for n in [name, *FALLBACKS.get(name, [])] if not is_cloud(n)]
        assert info["max_input_tokens"] == min(INFO[n]["max_input_tokens"] for n in local), name


# --- hermes_models.py


def hermes(*args, text=None):
    return subprocess.run([sys.executable, str(SRC / "hermes_models.py"), *args], input=text, capture_output=True, text=True)


def test_the_hermes_block_has_the_names_of_the_router_in_two_providers():
    providers = yaml.safe_load(hermes().stdout)["providers"]
    use, exact = providers["rig-router"]["models"], providers["rig-router-exact"]["models"]
    assert set(use) == {"any", "any-fast", "light", "local", "vision-local", "vision", "uncensored"}
    assert set(exact) == {n for n in MODELS if n.startswith(("qwen3.8-", "qwen4-35b", "nemochonk-"))}
    assert use["any"] == {"context_length": 262144, "supports_vision": True}
    assert use["vision"]["supports_vision"] and use["uncensored"]["supports_vision"]
    assert exact["nemochonk-nano-95b-a7b-concise"] == {"context_length": 262144, "supports_vision": False}


def test_the_check_accepts_the_printed_block_and_the_other_settings_of_hermes(tmp_path):
    config = yaml.safe_load(hermes().stdout)
    config["providers"]["rig-router"].update(base_url="http://127.0.0.1:4000/v1", key_cmd="cat key")
    config["providers"]["rig-router"]["models"]["any"]["reasoning_efforts"] = ["low", "medium"]
    config["providers"]["other"] = {"models": ["x"]}
    (tmp_path / "config.yaml").write_text(yaml.safe_dump(config))
    out = hermes("--check", str(tmp_path / "config.yaml"))
    assert (out.returncode, out.stderr) == (0, ""), out.stdout
    assert hermes("--check", "-", text=yaml.safe_dump(config)).returncode == 0


def test_the_check_names_each_difference_and_prints_no_other_setting():
    config = yaml.safe_load(hermes().stdout)
    use, exact = (config["providers"][p]["models"] for p in ("rig-router", "rig-router-exact"))
    use["uncensored"]["supports_vision"] = False
    del use["local"], exact["qwen4-35b-a3b-concise"]["context_length"]
    exact["qwen4"] = {}
    config["providers"]["rig-router"]["api_key"] = "sk-private"
    out = hermes("--check", "-", text=yaml.safe_dump(config))
    assert out.returncode == 1
    assert out.stdout.splitlines() == [
        "rig-router: local is missing",
        "rig-router: uncensored has supports_vision False, and the router has True",
        "rig-router-exact: qwen4-35b-a3b-concise has no context_length, and the router has 262144",
        "rig-router-exact: qwen4 is not a name of the router"]


def test_the_check_reports_a_missing_provider_and_a_list_of_names():
    config = yaml.safe_load(hermes().stdout)
    del config["providers"]["rig-router-exact"]
    config["providers"]["rig-router"]["models"] = ["any"]
    out = hermes("--check", "-", text=yaml.safe_dump(config))
    assert out.returncode == 1
    assert "rig-router: any has no context_length, and the router has 262144" in out.stdout
    assert "rig-router-exact: nemochonk-nano-95b-a7b-concise is missing" in out.stdout


def test_the_check_of_a_file_that_does_not_exist_is_an_error(tmp_path):
    assert hermes("--check", str(tmp_path / "none.yaml")).returncode == 66
    assert hermes("--chek").returncode == 64


def test_launchers_refuse_an_unknown_argument():
    assert bash(DRIVERS / "serve-qwen4-35b.sh", "base", "--prnt").returncode == 64
    assert bash(DRIVERS / "serve-flashnext.sh", "--prnt").returncode == 64
