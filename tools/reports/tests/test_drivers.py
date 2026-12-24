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
    assert rows[0] == {"slot": "2. Reduced thinking: Big Swift 1.5", "context": "256K", "prefill": "772 tok/s", "ttft": "332.2 s",
                       "decode": "117.4 tok/s", "engine": "Splash 1.0, effort `xhigh`", "source": "bench/a.md"}
    assert rows[1]["slot"] == "3. Heretic + reduced thinking: Big heretic" and rows[1]["prefill"] == rows[1]["decode"] == "not recorded"
    assert all(not r["slot"].startswith("1. Base") for r in rows)


def test_the_quality_table_has_one_column_per_slot_with_weights():
    head, rows = drivers.quality_table(DRIVERS["list"][0], DATA)
    assert head == ["Measure", "2. Reduced thinking: Big Swift 1.5", "3. Heretic + reduced thinking: Big heretic", "Source"]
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
    assert row["slot"] == "Rollback (no slot): Big Swift 1.5" and row["prefill"] == "not recorded"
    assert row["engine"] == "Splash 1.0, effort `xhigh`, one run"


def test_a_speed_measure_can_cite_the_report_and_the_records(root):
    (root / "bench/b.jsonl").write_text("{}")
    slot = {**SLOT, "speed": [{**MEASURE, "source": ["bench/a.md", "bench/b.jsonl"]}]}
    driver = {**DRIVERS["list"][0], "rollback": slot}
    assert drivers.speed_rows(driver, DATA)[-1]["source"] == "bench/a.md, bench/b.jsonl"
    data = {**DATA, "drivers": {**DRIVERS, "list": [driver]}}
    assert drivers.problems(data, root) == []
    (root / "bench/b.jsonl").unlink()
    assert any("bench/b.jsonl does not exist" in p for p in drivers.problems(data, root))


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


PAGES = {"pages": {"official-drivers.html": {"rows": "drivers", "sampling": "temperature 1.0"}}, "without_stack": {}}


@pytest.fixture
def repo(root, monkeypatch):
    """A repository with an empty document and no page yet."""
    (root / "reports").mkdir()
    (root / "doc.md").write_text("".join(f"<!-- drivers:{n}:start (tools/reports/drivers.py) -->\n<!-- drivers:{n}:end -->\n" for n in drivers.doc_blocks(DATA)))
    (root / "stacks.yaml").write_text(yaml.safe_dump({**DATA, **PAGES}, sort_keys=False))
    for name, value in (("ROOT", root), ("DOC", root / "doc.md"), ("DATA", root / "stacks.yaml")):
        monkeypatch.setattr(drivers, name, value)
    return root


def test_check_names_each_stale_file_and_writes_nothing(repo, capsys):
    before = (repo / "doc.md").read_text()
    assert drivers.main(["--check"]) == 1
    err = capsys.readouterr().err
    assert "error: docs/official-drivers.md is stale" in err and "error: reports/official-drivers.html is stale" in err
    assert (repo / "doc.md").read_text() == before and not (repo / "reports/official-drivers.html").exists()


def test_main_writes_both_files_and_a_second_run_changes_nothing(repo):
    files = [repo / "doc.md", repo / "reports/official-drivers.html"]
    assert drivers.main([]) == 0
    first = [f.read_text() for f in files]
    assert drivers.main(["--check"]) == 0 and drivers.main([]) == 0 and [f.read_text() for f in files] == first
    assert 'id="model-stack"' in first[1] and "Big &amp; Co, slot 2 (Reduced thinking)" in first[1]


def test_a_missing_marker_or_a_problem_stops_before_any_write(repo, capsys):
    (repo / "bench/a.md").unlink()
    assert drivers.main([]) == 1 and "error: big reduced: bench/a.md does not exist" in capsys.readouterr().err
    (repo / "bench/a.md").write_text("x")
    (repo / "doc.md").write_text("prose without markers\n")
    with pytest.raises(SystemExit, match="drivers:kinds:start"):
        drivers.main([])
    assert (repo / "doc.md").read_text() == "prose without markers\n" and not (repo / "reports/official-drivers.html").exists()


stack = drivers.stack


def test_the_page_has_the_sections_in_order_and_escapes_its_text():
    out = drivers.html_page(DATA)
    order = [out.index(x) for x in ("<header", "Official drivers of the rig", "</header>", 'id="slots"', 'id="big"', 'id="speed"', 'id="quality"', 'id="links"', "<footer")]
    assert order == sorted(order)
    assert "Big &amp; Co" in out and "<code>~/serve.sh &lt;slot&gt;</code>" in out
    assert ">daily driver<" in out and ">no safety<" in out and "No file on the rig." in out
    assert "not recorded" in out and "41.8 GB (Splash 1.0)" in out and "2026-12-23" in out


def test_the_page_of_the_repository_is_current():
    data = stack.load()
    page = (drivers.ROOT / "reports" / drivers.PAGE).read_text(encoding="utf-8")
    assert stack.strip(page) == drivers.html_page(data)


def test_a_link_leaves_the_site_only_for_a_file_outside_reports():
    data = copy.deepcopy(DATA)
    data["drivers"]["list"][0]["links"] = [{"label": "R", "href": "reports/r.html"}, {"label": "Card", "href": "docs/models/big.md"}]
    out = drivers.html_page(data)
    assert '<a href="r.html">R</a>' in out
    assert '<a href="https://github.com/snagnever/macstudio-local-llm/blob/main/docs/models/big.md">Card</a>' in out
