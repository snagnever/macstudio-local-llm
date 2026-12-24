import copy
import importlib.util
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
spec = importlib.util.spec_from_file_location("report_drivers", HERE / "drivers.py")
drivers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drivers)

MODEL = {"name": "Big", "repo": "o/big", "maker": "O", "total": "35B", "active": "3B", "experts": 256,
         "experts_active": "8 + 1 shared", "layers": 40, "context": "1M", "license": "MIT"}
PACK = {"tune": "Base", "arch": "big", "repo": "o/r", "rev": "0142554", "quant": "GGUF `Q8`", "draft": "d", "disk": 62.3,
        "memory": {"Splash 1.0": 41.8}}
CATALOG = {"machine": "M", "models": {"big": MODEL},
           "weights": {"w": PACK, "x": {**PACK, "tune": "Base, uncensored", "repo": "o/x", "rev": "a31d288", "memory": {"Splash 0.9": 40.0}}},
           "draft": {"d": "DFlash2, `o/d` @ `cb9d9b2`"}, "lora": {"l": "`o/l` @ `f2e9a2d`, applied at runtime"}}
MEASURE = {"context": "256K", "prefill_tps": 772, "cold_ttft_s": 332.2, "decode_tps": 117.4, "engine": "Splash 1.0",
           "effort": "xhigh", "source": "bench/a.md"}
SLOT = {"name": "Big Swift 1.5", "weights": "w", "launch": "~/serve.sh <slot>", "port": 8585,
        "effort": {"value": "xhigh", "origin": "Splash default"}, "sampling": {"value": "temperature 1.0", "origin": "Splash default"}}
DRIVERS = {"updated": "2026-12-23",
           "kinds": {"base": {"n": 1, "label": "Base", "purpose": "The original weights."},
                     "reduced": {"n": 2, "label": "Reduced thinking", "purpose": "Fewer thinking tokens."},
                     "heretic": {"n": 3, "label": "Heretic + reduced thinking", "purpose": "Uncensored."}},
           "list": [{"id": "big", "name": "Big & Co", "arch": "big", "engine": "Splash 1.0", "context": 262144,
                     "slots": {"base": {"gap": "No file on the rig."},
                               "reduced": {**SLOT, "daily": True, "speed": [MEASURE]},
                               "heretic": {**SLOT, "name": "Big heretic", "weights": "x", "lora": "l", "no_safety": True,
                                           "effort": {"value": "xhigh", "origin": "launcher"}, "speed": []}},
                     "rollback": {**SLOT, "name": "Big MLX", "engine": "mlx-serve 1.0", "port": 11234, "speed": []},
                     "quality": [{"measure": "Right answers, 264 questions", "reduced": 252, "heretic": 253, "sources": ["bench/a.md"]},
                                 {"measure": "Refusals, 200 harmful prompts", "reduced": 191, "heretic": 0, "sources": ["bench/a.md"]}],
                     "links": [{"label": "Model card", "href": "docs/models/big.md"}]}]}
DATA = {"catalog": CATALOG, "drivers": DRIVERS}


@pytest.fixture
def root(tmp_path):
    (tmp_path / "bench").mkdir()
    (tmp_path / "bench/a.md").write_text("x")
    return tmp_path


def test_a_valid_block_has_no_problems(root):
    assert drivers.problems(DATA, root) == []


@pytest.mark.parametrize("path, value, message", [
    (("slots", "reduced", "weights"), "nope", "no weights 'nope' in the catalog"),
    (("slots", "heretic", "lora"), "nope", "no lora 'nope' in the catalog"),
    (("slots", "base"), {}, "needs weights or gap"),
    (("slots", "reduced", "effort"), "xhigh", "effort needs value and origin"),
    (("slots", "reduced", "speed"), [{**MEASURE, "source": "bench/gone.md"}], "bench/gone.md does not exist"),
    (("slots", "reduced", "speed"), [{k: v for k, v in MEASURE.items() if k != "engine"}], "speed measure has no engine"),
    (("quality",), [{"measure": "M", "reduced": 1, "sources": ["bench/a.md"]}], "has no value for heretic"),
    (("arch",), "nope", "no model 'nope' in the catalog")])
def test_problems(root, path, value, message):
    data = copy.deepcopy(DATA)
    node = data["drivers"]["list"][0]
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    assert any(message in p for p in drivers.problems(data, root))


def test_every_revision_of_a_slot_is_in_the_manifest_and_the_reverse():
    data = yaml.safe_load(drivers.DATA.read_text(encoding="utf-8"))
    cited, manifest = drivers.cited_revisions(data), drivers.manifest_revisions(drivers.MANIFEST)
    assert len(manifest) == 9
    assert [c for c in cited if not any(m.startswith(c) for m in manifest)] == []
    assert [m for m in manifest if not any(m.startswith(c) for c in cited)] == []


def test_the_block_of_the_repository_is_valid():
    data = yaml.safe_load(drivers.DATA.read_text(encoding="utf-8"))
    assert drivers.problems(data, drivers.ROOT) == []


def test_the_links_of_the_block_exist():
    data = yaml.safe_load(drivers.DATA.read_text(encoding="utf-8"))
    hrefs = [link["href"] for driver in data["drivers"]["list"] for link in driver["links"]]
    assert hrefs and [h for h in hrefs if not (drivers.ROOT / h).is_file()] == []


def test_a_slot_row_takes_its_pack_from_the_catalog():
    rows = drivers.slot_rows(DRIVERS["list"][0], DATA)
    assert [r["slot"] for r in rows] == ["1. Base", "2. Reduced thinking", "3. Heretic + reduced thinking", "Rollback (no slot)"]
    gap, daily, heretic, rollback = rows
    assert gap["model"] == "No file on the rig." and gap["quant"] == gap["engine"] == gap["disk"] == gap["memory"] == "—"
    assert daily["model"] == "Big Swift 1.5 · `o/r` @ `0142554`" and daily["tags"] == ["daily driver"]
    assert daily["quant"] == "GGUF `Q8`" and daily["disk"] == "62.3 GB" and daily["memory"] == "41.8 GB (Splash 1.0)"
    assert heretic["model"] == "Big heretic · `o/x` @ `a31d288` + LoRA `o/l` @ `f2e9a2d`, applied at runtime"
    assert heretic["tags"] == ["no safety"]
    assert "launch `~/serve.sh <slot>`" in daily["detail"] and "effort `xhigh` (Splash default)" in daily["detail"]


def test_memory_of_another_engine_version_is_not_recorded():
    heretic, rollback = drivers.slot_rows(DRIVERS["list"][0], DATA)[2:]
    assert heretic["memory"] == "not recorded" and rollback["memory"] == "not recorded"


def test_a_slot_without_a_speed_measure_shows_not_recorded():
    rows = drivers.speed_rows(DRIVERS["list"][0], DATA)
    assert rows[0] == {"slot": "2. Reduced thinking", "context": "256K", "prefill": "772 tok/s", "ttft": "332.2 s",
                       "decode": "117.4 tok/s", "engine": "Splash 1.0, effort `xhigh`", "source": "bench/a.md"}
    assert rows[1]["slot"] == "3. Heretic + reduced thinking" and rows[1]["prefill"] == rows[1]["decode"] == "not recorded"
    assert all(r["slot"] != "1. Base" for r in rows)


def test_the_quality_table_has_one_column_per_slot_with_weights():
    head, rows = drivers.quality_table(DRIVERS["list"][0], DATA)
    assert head == ["Measure", "2. Reduced thinking", "3. Heretic + reduced thinking", "Source"]
    assert rows[0][:3] == ["Right answers, 264 questions", "252", "253"] and rows[1][2] == "0"


def test_num_keeps_the_digits_of_the_record():
    assert [drivers.num(v) for v in (772, 332.2, 117.0, "not recorded")] == ["772", "332.2", "117", "not recorded"]


def test_the_detail_of_a_slot_keeps_the_merged_lora_the_note_and_an_unrecorded_effort():
    slot = {**SLOT, "lora": "L merged into the weights", "note": "Extra.", "effort": {"value": "not recorded", "origin": "not set by the launcher"}}
    driver = {**DRIVERS["list"][0], "slots": {"base": {"gap": "None.", "note": "The original."}, "reduced": slot, "heretic": {"gap": "None."}}, "rollback": None}
    gap, row, _ = drivers.slot_rows(driver, DATA)
    assert gap["detail"] == "The original."
    assert "effort not recorded (not set by the launcher)" in row["detail"] and "L merged into the weights" in row["detail"]
    assert row["detail"].endswith("Extra.") and "+ LoRA" not in row["model"]


def test_a_pack_with_another_name_shows_that_name_and_its_note():
    driver = {**DRIVERS["list"][0], "slots": {**DRIVERS["list"][0]["slots"], "reduced": {**SLOT, "pack": "local/p", "pack_note": "built here"}}}
    assert drivers.slot_rows(driver, DATA)[1]["model"] == "Big Swift 1.5 · `local/p` @ `0142554` (built here)"


def test_a_speed_measure_without_a_value_has_no_unit_and_keeps_its_note():
    slot = {**SLOT, "speed": [{**MEASURE, "prefill_tps": "not recorded", "note": "one run"}]}
    row = drivers.speed_rows({**DRIVERS["list"][0], "rollback": slot}, DATA)[-1]
    assert row["slot"] == "Rollback (no slot)" and row["prefill"] == "not recorded"
    assert row["engine"] == "Splash 1.0, effort `xhigh`, one run"


def test_doc_blocks_are_markdown_tables():
    blocks = drivers.doc_blocks(DATA)
    assert set(blocks) == {"kinds", "slots-big", "speed-big", "quality-big"}
    assert blocks["slots-big"].startswith("| Slot | Model and version | Quantization | Engine | Disk | Memory |\n|---|")
    assert "| 2. Reduced thinking | Big Swift 1.5 · `o/r` @ `0142554` (daily driver) |" in blocks["slots-big"]
    assert "- Slot 2: launch `~/serve.sh <slot>`" in blocks["slots-big"]
    assert "[`bench/a.md`](../bench/a.md)" in blocks["speed-big"]


def test_write_doc_changes_only_the_text_between_the_markers():
    doc = "intro\n<!-- drivers:kinds:start (tools/reports/drivers.py) -->\nold\n<!-- drivers:kinds:end -->\nprose\n"
    out = drivers.write_doc(doc, {"kinds": "new"})
    assert out == doc.replace("old", "new") and drivers.write_doc(out, {"kinds": "new"}) == out


def test_write_doc_fails_when_a_marker_is_missing():
    with pytest.raises(SystemExit, match="drivers:kinds:start"):
        drivers.write_doc("no markers", {"kinds": "new"})


def test_the_document_of_the_repository_is_current():
    data = yaml.safe_load(drivers.DATA.read_text(encoding="utf-8"))
    doc = drivers.DOC.read_text(encoding="utf-8")
    assert drivers.write_doc(doc, drivers.doc_blocks(data)) == doc


def test_write_doc_fails_when_the_end_marker_is_missing():
    with pytest.raises(SystemExit, match="drivers:kinds:end"):
        drivers.write_doc("<!-- drivers:kinds:start (tools/reports/drivers.py) -->\nold\n", {"kinds": "new"})


@pytest.mark.parametrize("doc, code, word", [("prose without markers\n", None, "drivers:"), ("OLD", 1, "stale"), ("CURRENT", 0, "")])
def test_check_reports_a_stale_document_and_writes_nothing(root, monkeypatch, capsys, doc, code, word):
    blocks = drivers.doc_blocks(DATA)
    empty = "".join(f"<!-- drivers:{n}:start (tools/reports/drivers.py) -->\n<!-- drivers:{n}:end -->\n" for n in blocks)
    text = {"OLD": empty, "CURRENT": drivers.write_doc(empty, blocks)}.get(doc, doc)
    (root / "doc.md").write_text(text)
    (root / "stacks.yaml").write_text(yaml.safe_dump(DATA, sort_keys=False))
    for name, value in (("ROOT", root), ("DOC", root / "doc.md"), ("DATA", root / "stacks.yaml")):
        monkeypatch.setattr(drivers, name, value)
    if code is None:
        with pytest.raises(SystemExit, match=word):
            drivers.main([])
    else:
        assert drivers.main(["--check"]) == code and word in capsys.readouterr().err
    assert (root / "doc.md").read_text() == text


def test_main_writes_the_document_once_and_refuses_a_block_with_problems(root, monkeypatch, capsys):
    empty = "".join(f"<!-- drivers:{n}:start (tools/reports/drivers.py) -->\n<!-- drivers:{n}:end -->\n" for n in drivers.doc_blocks(DATA))
    (root / "doc.md").write_text(empty)
    (root / "stacks.yaml").write_text(yaml.safe_dump(DATA, sort_keys=False))
    for name, value in (("ROOT", root), ("DOC", root / "doc.md"), ("DATA", root / "stacks.yaml")):
        monkeypatch.setattr(drivers, name, value)
    assert drivers.main([]) == 0 and drivers.main(["--check"]) == 0
    written = (root / "doc.md").read_text()
    (root / "bench/a.md").unlink()
    assert drivers.main([]) == 1 and "error: big reduced: bench/a.md does not exist" in capsys.readouterr().err
    assert (root / "doc.md").read_text() == written
