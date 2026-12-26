"""Tests of rig_weights_check.py on a temporary home. No test reads the rig."""
import json
import os
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import rig_weights_check as rwc  # noqa: E402

HUB = ".cache/huggingface/hub"
KEEP = ".cache/hf-keep"
LOCAL = ".cache/local-llms"
SHA = "%064x"
DRIVER = "qwen/weights/base/model.gguf"


class Rig:
    def __init__(self, root: Path):
        self.home, self.weights, self.manifest, self.keep = (root / n for n in ("home", "w.tsv", "m.tsv", "keep.txt"))
        self.rows, self.drivers = [], [DRIVER]
        self.keep.write_text("")
        self.file("rig-drivers/" + DRIVER)

    def file(self, rel, size=4096):
        p = self.home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x" * size)
        return p

    def link(self, rel, target):
        p = self.home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.symlink_to(target)

    def model(self, name, file="model.gguf", n=1, store=HUB, kind="models"):
        """A repository in the normal cache layout: the snapshot links to a blob of the same folder."""
        folder = f"{store}/{kind}--{name}"
        self.link(f"{folder}/snapshots/rev/{file}", self.file(f"{folder}/blobs/{SHA % n}"))
        return folder

    def row(self, path, state="keep"):
        self.rows.append("\t".join([state, "2026-12-25", path, "o/r", "rev", "Q8", "1.0", "camp", "why"]))

    def args(self):
        self.weights.write_text("# comment\n" + "\n".join(["\t".join(rwc.COLUMNS), *self.rows]) + "\n")
        self.manifest.write_text("# comment\n" + "".join(f"{d}\to/driver\trev\tf.gguf\n" for d in self.drivers))
        return ["--home", str(self.home), "--weights", str(self.weights), "--manifest", str(self.manifest),
                "--keep", str(self.keep)]

    def check(self):
        self.args()
        return rwc.check(str(self.home), rwc.load_weights(str(self.weights)), rwc.load_manifest(str(self.manifest)),
                         rwc.rdc.driver_keep(str(self.home), str(self.manifest)) + rwc.rdc.load_keep(str(self.keep)))

    def no_record(self):
        return {p: n for p, n, _ in self.check()["no_record"]}

    def missing(self):
        return {p: why for p, _, why in self.check()["missing"]}


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path)


def test_the_real_records_are_valid():
    assert rwc.load_weights(str(SCRIPTS / "rig-weights.tsv"))
    assert rwc.load_manifest(str(SCRIPTS / "rig-drivers/manifest.tsv"))


def test_the_three_cases_and_no_change_on_disk(rig, capsys):
    new = rig.model("org--New")
    old = rig.model("org--Old", n=2)
    rig.row(old, "can-delete")
    rig.row(f"{LOCAL}/gone/x.gguf", "testing")
    before = sorted((str(p), p.lstat().st_mtime_ns) for p in rig.home.rglob("*"))
    assert rwc.main(rig.args()) == 1
    assert sorted((str(p), p.lstat().st_mtime_ns) for p in rig.home.rglob("*")) == before
    no_record, rest = capsys.readouterr().out.split("## Recorded, not on disk: 1")
    missing, can_delete = rest.split("## Marked can-delete")
    assert "no record: 1" in no_record and new in no_record
    assert f"{LOCAL}/gone/x.gguf | testing | the path does not exist" in missing
    assert old in can_delete.split("## Recorded and on disk: 0")[0]


def test_exit_0_when_records_and_disk_agree(rig):
    rig.row(rig.model("org--A"))
    rig.row(rig.model("org--Old", n=2), "can-delete")  # it waits for the user, so it is not a disagreement
    assert rwc.main(rig.args()) == 0


def test_links_and_hard_links_to_the_drivers_need_no_row(rig):
    driver = rig.home / "rig-drivers" / DRIVER
    blob = f"{HUB}/models--o--driver/blobs/{SHA % 5}"
    rig.link(blob, driver)
    rig.link(f"{HUB}/models--o--driver/snapshots/rev/model.gguf", rig.home / blob)
    (rig.home / LOCAL / "overlay").mkdir(parents=True)
    os.link(driver, rig.home / LOCAL / "overlay/model.gguf")
    assert rig.no_record() == {}


def test_another_quant_in_a_driver_repository_needs_a_row(rig):
    rig.link(f"{HUB}/models--o--driver/snapshots/rev/model.gguf", rig.home / "rig-drivers" / DRIVER)
    folder = rig.model("o--driver", "other.gguf")
    assert rig.no_record() == {folder: 1}


def test_a_row_with_only_driver_links_is_out_of_date(rig):
    rig.link(f"{LOCAL}/pack/model.gguf", rig.home / "rig-drivers" / DRIVER)
    rig.row(f"{LOCAL}/pack")
    assert "only links to ~/rig-drivers" in rig.missing()[f"{LOCAL}/pack"]


def test_a_folder_without_its_weights_is_not_on_disk(rig):
    rig.file(f"{HUB}/models--org--A/refs/main")
    rig.row(f"{HUB}/models--org--A")
    assert "holds no weight file" in rig.missing()[f"{HUB}/models--org--A"]


def test_driver_files_against_the_manifest(rig):
    rig.drivers.append("qwen/weights/lost/model.gguf")
    rig.file("rig-drivers/qwen/weights/extra/new.gguf")
    assert rig.no_record() == {"rig-drivers/qwen/weights/extra/new.gguf": 1}
    assert rig.missing() == {"rig-drivers/qwen/weights/lost": "1 of 1 files of manifest.tsv are missing"}


def test_a_safety_copy_needs_its_own_row(rig):
    rig.row(rig.model("org--A"))
    copy = rig.model("org--A", store=KEEP)
    assert rig.no_record() == {copy: 1}


def test_shared_cache_layout(rig, monkeypatch):
    monkeypatch.setattr(rwc, "UNNAMED_MIN", 4096)
    blobs = [rig.file(f"{HUB}/blobs/00/{SHA % n}") for n in range(4)]
    rig.link(f"{HUB}/models--org--A/snapshots/rev/a.gguf", blobs[0])
    rig.link(f"{HUB}/models--org--B/snapshots/rev/b.gguf", blobs[1])
    rig.link(f"{HUB}/datasets--org--D/snapshots/rev/d.parquet", blobs[2])
    rig.row(f"{HUB}/models--org--A")
    assert rig.no_record() == {f"{HUB}/models--org--B": 1, f"{HUB}/blobs/00/{SHA % 3}": 1}  # the last has no name
    assert rig.missing() == {}


def test_a_partial_download_needs_a_row(rig, monkeypatch):
    monkeypatch.setattr(rwc, "UNNAMED_MIN", 4096)
    rig.file(f"{HUB}/models--org--A/blobs/{SHA % 1}.incomplete")
    assert rig.no_record() == {f"{HUB}/models--org--A": 1}


def test_grouping_outside_the_hub(rig):
    for i in (1, 2):
        rig.file(f"{LOCAL}/c/big-0000{i}-of-00002.gguf")
        rig.file(f"{LOCAL}/c/mlx/model-0000{i}.safetensors")
    rig.file(f"{LOCAL}/c/one.gguf")
    rig.file(f"{LOCAL}/c/mlx/config.json")
    rig.file(f"{LOCAL}/c/recorded.gguf")
    rig.row(f"{LOCAL}/c/recorded.gguf")
    assert rig.no_record() == {f"{LOCAL}/c/big-*-of-00002.gguf": 2, f"{LOCAL}/c/mlx": 2, f"{LOCAL}/c/one.gguf": 1}


def test_folders_where_a_weight_must_not_be(rig):
    rig.file("Downloads/a.gguf")
    rig.file("LocalProjects/repo/b.gguf")
    rig.file("LocalProjects/repo/.venv/lib/c.npz")
    rig.file("LocalProjects/repo/bench/x/logs/omlx/run1/cache/kv.safetensors")  # an engine KV cache
    rig.file(".lmstudio/models/org/m/d.gguf")
    rig.link(f"{LOCAL}/lm/d.gguf", rig.home / ".lmstudio/models/org/m/d.gguf")
    assert rig.no_record() == {"Downloads/a.gguf": 1, "LocalProjects/repo/b.gguf": 1}


def test_files_that_a_tool_downloads_for_itself(rig):
    rig.file("LocalProjects/agent/state/.cache/uv/archive-v0/x/numpy/tests/data/a.npz")
    rig.file("LocalProjects/agent/state/home/.cache/whisper/tiny.pt")
    assert rig.no_record() == {}


def test_an_omlx_kv_cache_is_not_a_weight(rig):
    def safetensors(rel, metadata):
        header = json.dumps({"__metadata__": metadata}).encode()
        rig.file(rel).write_bytes(len(header).to_bytes(8, "little") + header)

    safetensors(f"{LOCAL}/omlx/cache/1/entry.safetensors", {"omlx_cache_format_version": "5"})
    safetensors(f"{LOCAL}/omlx/pack/model.safetensors", {"format": "mlx"})
    assert rig.no_record() == {f"{LOCAL}/omlx/pack": 1}


def test_what_the_scan_cannot_follow_is_reported(rig, tmp_path, capsys):
    (tmp_path / "volume").mkdir()
    (rig.home / LOCAL).mkdir(parents=True)
    rig.link(f"{LOCAL}/external", tmp_path / "volume")
    assert rwc.main(rig.args()) == 3
    assert f"- {LOCAL}/external: a link to" in capsys.readouterr().out


def test_can_delete_shows_the_protection_of_the_cleanup_skill(rig):
    rig.row(rig.model("o--driver"), "can-delete")
    rig.row(rig.model("org--Free", n=2), "can-delete")
    driver, free = rig.check()["can_delete"]
    assert "official driver" in driver["hold"] and free["hold"] is None


@pytest.mark.parametrize("row, message", [
    ("deleted\t2026-12-25\ta\tr\tv\tq\t1\tc\twhy", "unknown state"),
    ("keep\t2026-12-25\ta", "3 columns"),
    ("keep\t2026-12-25\t/abs\tr\tv\tq\t1\tc\twhy", "relative to the home"),
    ("keep\t2026-12-25\ta/\tr\tv\tq\t1\tc\twhy\nkeep\t2026-12-25\ta\tr\tv\tq\t1\tc\twhy", "second row"),
])
def test_a_bad_record_stops_the_check(rig, capsys, row, message):
    rig.rows.append(row)
    assert rwc.main(rig.args()) == 2
    assert message in capsys.readouterr().err


def test_it_refuses_a_machine_that_is_not_the_rig(rig, tmp_path, capsys):
    args = rig.args()
    args[1] = str(tmp_path / "macbook")
    assert rwc.main(args) == 2
    assert "run this program on the rig" in capsys.readouterr().err


def test_a_core_ml_package_is_a_weight(rig):
    rig.file(f"{LOCAL}/coreml/Text.mlpackage/Data/com.apple.CoreML/weights/weight.bin")
    assert len(rig.no_record()) == 1
    rig.row(f"{LOCAL}/coreml")
    assert rig.no_record() == {} and rig.missing() == {}
