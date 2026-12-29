"""Tests of the rig-disk-cleanup scripts on a fake home. Run: python3 -m pytest .claude/skills/rig-disk-cleanup/tests"""
import json
import os
import sys
import time

import pytest

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, SCRIPTS)
import disk_delete  # noqa: E402
import disk_scan  # noqa: E402
import rdc  # noqa: E402

OLD = time.time() - 90 * 86400
SHA = "%064x"


def write(path, size=1 << 20, old=True):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(b"x" * size)
    if old:
        os.utime(path, (OLD, OLD))


def link(target, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    os.symlink(target, path)
    os.utime(path, (OLD, OLD), follow_symlinks=False)


def normal_model(home, org, name, n=1):
    m = os.path.join(home, ".cache/huggingface/hub/models--%s--%s" % (org, name))
    for i in range(n):
        sha = SHA % (hash((org, name, i)) & (2**63 - 1))
        write(os.path.join(m, "blobs", sha))
        link(os.path.join(m, "blobs", sha), os.path.join(m, "snapshots/rev1/f%d.gguf" % i))
    return m


def shared_model(home, org, name, shas):
    m = os.path.join(home, ".cache/huggingface/hub/models--%s--%s" % (org, name))
    for i, sha in enumerate(shas):
        blob = os.path.join(home, ".cache/huggingface/hub/blobs", sha[:2], sha)
        if not os.path.exists(blob):
            write(blob)
            write(blob + ".refs", 10)
        link(blob, os.path.join(m, "snapshots/rev1/f%d.gguf" % i))
    os.makedirs(os.path.join(m, "refs"), exist_ok=True)
    return m


@pytest.fixture
def rig(tmp_path):
    home, repo = str(tmp_path / "home"), str(tmp_path / "repo")
    normal_model(home, "used", "Launcher-GGUF")
    normal_model(home, "doc", "Rollback-GGUF")
    normal_model(home, "old", "Unused-GGUF", n=2)
    normal_model(home, "rig-local", "Built-GGUF")
    normal_model(home, "kept", "Decision-GGUF")
    a, b, c = SHA % 1, SHA % 2, SHA % 3
    shared_model(home, "sh", "OnlyMine", [a, b])
    shared_model(home, "sh", "Sharer", [b])
    write(os.path.join(home, ".cache/huggingface/hub/blobs", c[:2], c))  # orphan shared blob
    write(os.path.join(home, ".local/opt/qwen38/splash-v9.9.9/bin/splash"))
    write(os.path.join(home, ".local/opt/qwen38/splash-v9.9.1/bin/splash"))
    write(os.path.join(home, ".cache/local-llms/prefix/entry-one/x.safetensors"))
    write(os.path.join(home, ".cache/huggingface/hub/models--dl--Partial/blobs/%s.incomplete" % (SHA % 9)), old=False)
    os.makedirs(os.path.join(repo, "tools/scripts"))
    os.makedirs(os.path.join(repo, "docs/models"))
    open(os.path.join(repo, "tools/scripts/serve.sh"), "w").write(
        "BIN=$HOME/.local/opt/qwen38/splash-v9.9.9/bin/splash\nsplash serve --model used/Launcher-GGUF\n")
    open(os.path.join(repo, "docs/models/card.md"), "w").write("Rollback: doc/Rollback-GGUF\n")
    keep = str(tmp_path / "keep.txt")
    open(keep, "w").write("# test\n.cache/huggingface/hub/models--kept--Decision-GGUF\tuser said keep\n")
    out = str(tmp_path / "scan.json")
    disk_scan.main(["--home", home, "--repo", repo, "--keep", keep, "--json", out, "--no-proc",
                    "--recent-days", "14", "--min-gb", "0"])
    scan = json.load(open(out))
    by_path = {c["path"].replace(home + "/", ""): c for c in scan["candidates"]}
    return dict(home=home, keep=keep, out=out, scan=scan, by=by_path)


def hub(name):
    return ".cache/huggingface/hub/models--" + name


def test_categories(rig):
    by = rig["by"]
    assert by[hub("used--Launcher-GGUF")]["category"] == "N"
    assert "launcher" in by[hub("used--Launcher-GGUF")]["reason"]
    assert by[hub("kept--Decision-GGUF")]["category"] == "N"
    assert by[hub("dl--Partial")]["category"] == "N"  # .incomplete written just now
    assert by[".local/opt/qwen38/splash-v9.9.9"]["category"] == "N"
    assert by[hub("doc--Rollback-GGUF")]["category"] == "M"
    assert by[hub("rig-local--Built-GGUF")]["category"] == "M"
    assert by[".local/opt/qwen38/splash-v9.9.1"]["category"] == "M"
    assert by[hub("old--Unused-GGUF")]["category"] == "A"
    assert by[hub("sh--OnlyMine")]["category"] == "A"
    assert by[".cache/huggingface/hub/blobs"]["category"] == "A"  # orphan shared blob


def test_shared_layout_size_counts_blobs(rig):
    assert rig["by"][hub("sh--OnlyMine")]["size"] >= 2 << 20
    assert rig["by"][hub("old--Unused-GGUF")]["size"] >= 2 << 20


def test_codes_are_numbered_by_size(rig):
    a = sorted((c for c in rig["scan"]["candidates"] if c["category"] == "A"), key=lambda c: int(c["code"][1:]))
    assert [c["code"] for c in a] == ["A%d" % i for i in range(1, len(a) + 1)]
    assert all(x["size"] >= y["size"] for x, y in zip(a, a[1:]))


def run_delete(rig, *codes, do=False):
    args = ["--scan", rig["out"], "--keep", rig["keep"], "--home", rig["home"], "--no-proc"] + list(codes)
    return disk_delete.main(args + (["--do"] if do else []))


def test_dry_run_deletes_nothing(rig):
    code = rig["by"][hub("old--Unused-GGUF")]["code"]
    assert run_delete(rig, code) == 0
    assert os.path.isdir(os.path.join(rig["home"], hub("old--Unused-GGUF")))


def test_delete_shared_model_keeps_blobs_others_use(rig):
    home = rig["home"]
    code = rig["by"][hub("sh--OnlyMine")]["code"]
    assert run_delete(rig, code, do=True) == 0
    blobs = os.path.join(home, ".cache/huggingface/hub/blobs")
    a, b = SHA % 1, SHA % 2
    assert not os.path.exists(os.path.join(home, hub("sh--OnlyMine")))
    assert not os.path.exists(os.path.join(blobs, a[:2], a))
    assert not os.path.exists(os.path.join(blobs, a[:2], a + ".refs"))
    assert os.path.exists(os.path.join(blobs, b[:2], b))  # Sharer still uses it


def test_n_codes_are_refused(rig):
    code = rig["by"][hub("kept--Decision-GGUF")]["code"]
    assert run_delete(rig, code, do=True) == 1
    assert os.path.isdir(os.path.join(rig["home"], hub("kept--Decision-GGUF")))


def test_keep_file_wins_over_an_old_scan(rig):
    """An A item that the user decides to keep after the scan is refused at delete time."""
    code = rig["by"][hub("old--Unused-GGUF")]["code"]
    with open(rig["keep"], "a") as fh:
        fh.write(".cache/huggingface/hub/models--old--*\tdecided later\n")
    assert run_delete(rig, code, do=True) == 1
    assert os.path.isdir(os.path.join(rig["home"], hub("old--Unused-GGUF")))


def test_stale_scan_is_refused(rig):
    scan = rig["scan"]
    scan["time"] -= 7 * 3600
    json.dump(scan, open(rig["out"], "w"))
    assert run_delete(rig, rig["by"][hub("old--Unused-GGUF")]["code"], do=True) == 2


def test_path_outside_allowed_roots_is_refused(rig, tmp_path):
    scan = rig["scan"]
    victim = str(tmp_path / "Documents")
    os.makedirs(victim)
    c = rig["by"][hub("old--Unused-GGUF")]
    c["path"], c["paths"] = victim, [victim]
    json.dump(scan, open(rig["out"], "w"))
    assert run_delete(rig, c["code"], do=True) == 1
    assert os.path.isdir(victim)


def test_host_prefix_limits_a_keep_line(tmp_path):
    keep = tmp_path / "keep.txt"
    keep.write_text("macstudio:.cache/a\trig only\n.cache/b\tall hosts\n")
    assert [g for g, _ in rdc.load_keep(str(keep), "macstudio")] == [".cache/a", ".cache/b"]
    assert [g for g, _ in rdc.load_keep(str(keep), "vitormbpro2026")] == [".cache/b"]


def test_tool_cache_is_not_matched_by_repo_text(tmp_path):
    home, repo = str(tmp_path / "home"), str(tmp_path / "repo")
    write(os.path.join(home, "Library/Caches/pip/http/x"))
    os.makedirs(os.path.join(repo, "tools/scripts"))
    open(os.path.join(repo, "tools/scripts/serve.sh"), "w").write("pip install mlx\n")
    out = str(tmp_path / "scan.json")
    disk_scan.main(["--home", home, "--repo", repo, "--keep", "", "--json", out, "--no-proc", "--min-gb", "0"])
    (c,) = [c for c in json.load(open(out))["candidates"] if c["path"].endswith("Library/Caches/pip")]
    assert c["category"] == "A"


def test_scan_home_must_match_the_real_home(rig, tmp_path):
    """A scan file that names another home cannot widen the allowed roots."""
    scan = rig["scan"]
    scan["home"] = str(tmp_path)
    json.dump(scan, open(rig["out"], "w"))
    assert run_delete(rig, rig["by"][hub("old--Unused-GGUF")]["code"], do=True) == 2
    assert os.path.isdir(os.path.join(rig["home"], hub("old--Unused-GGUF")))


def test_dry_run_counts_only_exclusive_blobs(rig, capsys):
    code = rig["by"][hub("sh--OnlyMine")]["code"]
    run_delete(rig, code)
    out = capsys.readouterr().out
    assert "would delete" in out and "(1.0 GB" not in out
    assert "would free about 0.0 GB" in out  # one 1 MiB blob is exclusive; the shared one stays


# Engine KV caches: one folder per run in the checkouts, and the default folders in the home.

def run_dir(repo, run, engine="omlx", cache="cache", old=True):
    d = os.path.join(repo, "bench/camp/logs", engine, run)
    write(os.path.join(d, cache, "0", "block.safetensors"), old=old)
    write(os.path.join(d, "logs/server.log"), 10)
    write(os.path.join(d, "stats.json"), 10)
    return d


def engine_scan(tmp_path, monkeypatch, cmds=(), opened=(), camps=(), keep_text=""):
    import rdc
    home, repo = str(tmp_path / "home"), str(tmp_path / "home/LocalProjects/repo")
    os.makedirs(repo, exist_ok=True)
    keep, out = str(tmp_path / "keep.txt"), str(tmp_path / "scan.json")
    open(keep, "w").write(keep_text)
    monkeypatch.setattr(rdc, "running", lambda no_proc=False: (list(cmds), set(opened), list(camps)))
    disk_scan.main(["--home", home, "--repo", repo, "--keep", keep, "--json", out, "--min-gb", "0"])
    scan = json.load(open(out))
    return dict(home=home, keep=keep, out=out, scan=scan,
                caches=[c for c in scan["candidates"] if c["kind"] == "engine-cache"])


def test_finished_run_caches_are_one_a_candidate(tmp_path, monkeypatch):
    repo = str(tmp_path / "home/LocalProjects/repo")
    a, b = run_dir(repo, "r1"), run_dir(repo, "r2")
    (c,) = engine_scan(tmp_path, monkeypatch)["caches"]
    assert c["category"] == "A"
    assert c["path"] == os.path.join(repo, "bench/camp/logs/omlx")
    assert c["paths"] == [os.path.join(a, "cache"), os.path.join(b, "cache")]
    assert c["size"] >= 2 << 20


def test_mtplx_session_cache_is_listed(tmp_path, monkeypatch):
    d = run_dir(str(tmp_path / "home/LocalProjects/repo"), "r1", engine="mtplx", cache="ssd-session-cache")
    (c,) = engine_scan(tmp_path, monkeypatch)["caches"]
    assert c["paths"] == [os.path.join(d, "ssd-session-cache")]


@pytest.mark.parametrize("how", ["open file", "command line", "written now"])
def test_live_run_is_kept_apart_from_finished_runs(tmp_path, monkeypatch, how):
    repo = str(tmp_path / "home/LocalProjects/repo")
    done, live = run_dir(repo, "r1"), run_dir(repo, "r2", old=how != "written now")
    real = os.path.realpath(live)
    scan = engine_scan(tmp_path, monkeypatch,
                       opened=[real + "/logs/server.log"] if how == "open file" else [],
                       cmds=["42 omlx serve --base-path " + live] if how == "command line" else [])
    by = {c["category"]: c["paths"] for c in scan["caches"]}
    assert by == {"A": [os.path.join(done, "cache")], "N": [os.path.join(live, "cache")]}


def test_caches_in_a_checkout_with_a_running_campaign_are_m(tmp_path, monkeypatch):
    repo = str(tmp_path / "home/LocalProjects/repo")
    run_dir(repo, "r1")
    (c,) = engine_scan(tmp_path, monkeypatch, camps=[os.path.join(repo, "bench/other")])["caches"]
    assert c["category"] == "M" and "pause" in c["reason"]


def test_caches_of_every_worktree_are_listed(tmp_path, monkeypatch):
    import subprocess
    repo, tree = str(tmp_path / "home/LocalProjects/repo"), str(tmp_path / "home/LocalProjects/tree")
    os.makedirs(repo)
    git = ["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run(git + ["init", "-q"], check=True)
    subprocess.run(git + ["commit", "-q", "--allow-empty", "-m", "x"], check=True)
    subprocess.run(git + ["worktree", "add", "-q", "--detach", tree], check=True)
    run_dir(repo, "r1")
    run_dir(tree, "r2")
    paths = {os.path.realpath(c["path"]) for c in engine_scan(tmp_path, monkeypatch)["caches"]}
    assert paths == {os.path.realpath(os.path.join(x, "bench/camp/logs/omlx")) for x in (repo, tree)}


def test_keep_line_protects_one_run(tmp_path, monkeypatch):
    repo = str(tmp_path / "home/LocalProjects/repo")
    run_dir(repo, "r1")
    kept = run_dir(repo, "r2")
    scan = engine_scan(tmp_path, monkeypatch,
                       keep_text="LocalProjects/repo/bench/camp/logs/omlx/r2\tuser said keep\n")
    assert [c["paths"] for c in scan["caches"] if c["category"] == "N"] == [[os.path.join(kept, "cache")]]


def test_delete_removes_only_the_cache_folder(tmp_path, monkeypatch):
    d = run_dir(str(tmp_path / "home/LocalProjects/repo"), "r1")
    scan = engine_scan(tmp_path, monkeypatch)
    code = scan["caches"][0]["code"]
    assert run_delete(scan, code) == 0 and os.path.isdir(os.path.join(d, "cache"))
    assert run_delete(scan, code, do=True) == 0
    assert sorted(os.listdir(d)) == ["logs", "stats.json"]


def test_delete_refuses_a_run_that_became_live(tmp_path, monkeypatch):
    import rdc
    d = run_dir(str(tmp_path / "home/LocalProjects/repo"), "r1")
    scan = engine_scan(tmp_path, monkeypatch)
    monkeypatch.setattr(rdc, "running", lambda no_proc=False: (["42 omlx serve --base-path " + d], set(), []))
    assert run_delete(scan, scan["caches"][0]["code"], do=True) == 1
    assert os.path.isdir(os.path.join(d, "cache"))


@pytest.mark.parametrize("victim", ["bench/camp/logs/omlx/r1/logs", "bench/camp/results/cache", "bench/camp/logs/omlx/r1"])
def test_delete_refuses_other_paths_of_a_checkout(tmp_path, monkeypatch, victim):
    repo = str(tmp_path / "home/LocalProjects/repo")
    run_dir(repo, "r1")
    path = os.path.join(repo, victim)
    os.makedirs(path, exist_ok=True)
    scan = engine_scan(tmp_path, monkeypatch)
    scan["caches"][0]["paths"] = [path]
    json.dump(scan["scan"], open(scan["out"], "w"))
    assert run_delete(scan, scan["caches"][0]["code"], do=True) == 1
    assert os.path.isdir(path)


def test_symlinked_cache_is_not_listed_and_not_deleted(tmp_path, monkeypatch):
    repo = str(tmp_path / "home/LocalProjects/repo")
    d = run_dir(repo, "r1")
    target = str(tmp_path / "elsewhere")
    write(os.path.join(target, "x"))
    os.makedirs(os.path.join(repo, "bench/camp/logs/omlx/r2"))
    linked = os.path.join(repo, "bench/camp/logs/omlx/r2/cache")
    os.symlink(target, linked)
    scan = engine_scan(tmp_path, monkeypatch)
    assert scan["caches"][0]["paths"] == [os.path.join(d, "cache")]
    scan["caches"][0]["paths"] = [linked]
    json.dump(scan["scan"], open(scan["out"], "w"))
    assert run_delete(scan, scan["caches"][0]["code"], do=True) == 1
    assert os.path.exists(linked)


@pytest.mark.parametrize("rel", [".mlx-serve/kv-cache", ".omlx/cache", ".ds4/engine-updates-kv"])
def test_home_cache_is_emptied_and_the_folder_stays(tmp_path, monkeypatch, rel):
    path = str(tmp_path / "home" / rel)
    write(os.path.join(path, "a/block.safetensors"))
    scan = engine_scan(tmp_path, monkeypatch)
    (c,) = scan["caches"]
    assert (c["category"], c["path"]) == ("A", path)
    assert run_delete(scan, c["code"], do=True) == 0
    assert os.listdir(path) == []


def test_home_cache_is_kept_while_its_engine_runs(tmp_path, monkeypatch):
    write(str(tmp_path / "home/.mlx-serve/kv-cache/a"))
    scan = engine_scan(tmp_path, monkeypatch, cmds=["42 /opt/x/mlx-serve --port 11234"])
    (c,) = scan["caches"]
    assert c["category"] == "N"


def test_official_driver_repos_are_kept(tmp_path):
    """Repositories of the drivers manifest are N, and an old scan cannot delete them either."""
    home, repo = str(tmp_path / "home"), str(tmp_path / "repo")
    normal_model(home, "org", "Driver-GGUF")
    normal_model(home, "org", "Driver-GGUF-other")
    write(os.path.join(home, ".local/opt/qwen38/splash-v9/bin/splash"))
    os.makedirs(repo)
    drivers = os.path.join(home, "rig-drivers")
    os.makedirs(drivers)
    with open(os.path.join(drivers, "serve.sh"), "w") as fh:
        fh.write("exec ~/.local/opt/qwen38/splash-v9/bin/splash\n")
    out = str(tmp_path / "scan.json")
    base = ["--home", home, "--no-proc", "--keep", ""]
    scan_args = base + ["--repo", repo, "--json", out, "--min-gb", "0"]

    def category(name):
        found = {os.path.basename(c["path"]): c for c in json.load(open(out))["candidates"]}
        return found[name]

    disk_scan.main(scan_args + ["--drivers-manifest", ""])
    old = category("models--org--Driver-GGUF")
    assert old["category"] != "N"
    assert category("splash-v9")["category"] == "N"  # a launcher in ~/rig-drivers names it

    manifest = str(tmp_path / "manifest.tsv")
    with open(manifest, "w") as fh:
        fh.write("# comment\nw/a.gguf\torg/Driver-GGUF\trev\ta.gguf\n")
    # The scan above is older than the manifest line: delete refuses the code.
    assert disk_delete.main(["--scan", out, "--drivers-manifest", manifest, "--do"] + base + [old["code"]]) == 1
    assert os.path.isdir(os.path.join(home, ".cache/huggingface/hub/models--org--Driver-GGUF"))

    disk_scan.main(scan_args + ["--drivers-manifest", manifest])
    assert category("models--org--Driver-GGUF")["category"] == "N"
    assert category("models--org--Driver-GGUF-other")["category"] != "N"

    # The installed copy in ~/rig-drivers counts without the checkout's manifest.
    os.rename(manifest, os.path.join(drivers, "manifest.tsv"))
    disk_scan.main(scan_args + ["--drivers-manifest", ""])
    assert category("models--org--Driver-GGUF")["category"] == "N"
    assert rdc.keep_reason(os.path.join(drivers, "qwen4-35b"), home, rdc.driver_keep(home, ""))


# Recordings of the live page: ~/.local/share/rig-recordings/<campaign>.

def recording(tmp_path, name="camp-2026-12", worktree=False, old=True):
    home = str(tmp_path / "home")
    d = os.path.join(home, ".local/share/rig-recordings", name)
    write(os.path.join(d, "logs/state.json"), 10, old=old)
    write(os.path.join(d, "logs/a-status.jsonl"), old=old)
    index = str(tmp_path / "worktree/bench" / name / "logs/state.json")
    if worktree:
        write(index, 10)
    pointer = os.path.join(home, ".local/state/rig-campaigns", name + ".json")
    os.makedirs(os.path.dirname(pointer), exist_ok=True)
    json.dump({"campaign": name, "state": index}, open(pointer, "w"))
    return d


def recordings_of(scan):
    return [c for c in scan["scan"]["candidates"] if c["kind"] == "recording"]


def test_a_recording_is_m_and_says_that_nothing_makes_it_again(tmp_path, monkeypatch):
    d = recording(tmp_path)
    (c,) = recordings_of(engine_scan(tmp_path, monkeypatch))
    assert (c["category"], c["path"]) == ("M", d) and "only copy" in c["reason"]


def test_a_recording_with_its_worktree_says_that_it_frees_little(tmp_path, monkeypatch):
    recording(tmp_path, worktree=True)
    (c,) = recordings_of(engine_scan(tmp_path, monkeypatch))
    assert c["category"] == "M" and "frees little" in c["reason"]


@pytest.mark.parametrize("how", ["queue", "server", "hold", "open file", "written now", "keep"])
def test_the_recording_of_a_campaign_that_is_not_finished_is_kept(tmp_path, monkeypatch, how):
    d = recording(tmp_path, old=how != "written now")
    if how == "hold":
        json.dump({"campaign": "camp-2026-12", "since": "x"}, open(str(tmp_path / "home/.local/state/rig-hold.json"), "w"))
    scan = engine_scan(tmp_path, monkeypatch, opened=[os.path.realpath(d) + "/logs/state.json"] if how == "open file" else [],
                       cmds={"queue": ["42 python3 tools/bench/run_queue.py --campaign bench/camp-2026-12 q.txt"],
                             "server": ["42 python3 /x/with_server.py --campaign /x/bench/camp-2026-12 --name a"]}.get(how, []),
                       keep_text=".local/share/rig-recordings/camp-2026-12\tuser said keep\n" if how == "keep" else "")
    (c,) = recordings_of(scan)
    assert c["category"] == "N"


def test_another_campaign_with_a_longer_name_does_not_keep_a_recording(tmp_path, monkeypatch):
    recording(tmp_path)
    scan = engine_scan(tmp_path, monkeypatch, cmds=["42 python3 run_queue.py --campaign bench/camp-2026-12-b q.txt"])
    assert recordings_of(scan)[0]["category"] == "M"


def test_a_recording_is_deleted_by_its_code_and_checked_again(tmp_path, monkeypatch):
    d, other = recording(tmp_path), recording(tmp_path, "other-2026-12")
    scan = engine_scan(tmp_path, monkeypatch)
    code = next(c["code"] for c in recordings_of(scan) if c["path"] == d)
    argv = ["--scan", scan["out"], "--keep", scan["keep"], "--home", scan["home"], code, "--do"]
    hold = str(tmp_path / "home/.local/state/rig-hold.json")
    json.dump({"campaign": "camp-2026-12", "since": "x"}, open(hold, "w"))
    assert disk_delete.main(argv) == 1 and os.path.isdir(d)
    os.unlink(hold)
    assert disk_delete.main(argv) == 0 and not os.path.exists(d) and os.path.isdir(other)
