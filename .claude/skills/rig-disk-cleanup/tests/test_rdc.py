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
    import rdc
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
