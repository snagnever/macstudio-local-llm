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
           "kinds": {"original": {"n": 0, "nick": "o", "label": "Original", "purpose": "The original weights.", "old": 1},
                     "concise": {"n": 1, "nick": "c", "label": "Concise", "purpose": "Fewer thinking tokens.", "old": 2},
                     "uncensored": {"n": 2, "nick": "u", "label": "Uncensored", "purpose": "No refusals.", "old": "none"},
                     "uncensored_concise": {"n": 3, "nick": "uc", "label": "Uncensored concise", "purpose": "Both.", "old": 3}},
           "list": [{"id": "big", "name": "Big & Co", "arch": "big", "engine": "Splash 1.0", "context": 262144,
                     "slots": {"original": {"gap": "No file on the rig."},
                               "concise": {**SLOT, "daily": True, "speed": [MEASURE]},
                               "uncensored": {"gap": "No candidate."},
                               "uncensored_concise": {**SLOT, "name": "Big heretic", "weights": "x", "lora": "l", "no_safety": True,
                                           "effort": {"value": "xhigh", "origin": "launcher"}, "speed": []}},
                     "rollback": {**SLOT, "name": "Big MLX", "engine": "mlx-serve 1.0", "port": 11234, "speed": []},
                     "quality": [{"measure": "Right answers, 264 questions", "concise": 252, "uncensored_concise": 253, "sources": ["bench/a.md"]},
                                 {"measure": "Refusals, 200 harmful prompts", "concise": 191, "uncensored_concise": 0, "sources": ["bench/a.md"]}],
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
    (("slots", "concise", "weights"), "nope", "no weights 'nope' in the catalog"),
    (("slots", "uncensored_concise", "lora"), "nope", "no lora 'nope' in the catalog"),
    (("slots", "original"), {}, "needs weights or gap"),
    (("slots", "concise", "effort"), "xhigh", "effort needs value and origin"),
    (("slots", "concise", "speed"), [{**MEASURE, "source": "bench/gone.md"}], "bench/gone.md does not exist"),
    (("slots", "concise", "speed"), [{k: v for k, v in MEASURE.items() if k != "engine"}], "speed measure has no engine"),
    (("quality",), [{"measure": "M", "concise": 1, "sources": ["bench/a.md"]}], "has no value for uncensored_concise"),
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
    assert len(manifest) == 12
    assert [c for c in cited if not any(m.startswith(c) for m in manifest)] == []
    assert [m for m in manifest if not any(m.startswith(c) for c in cited)] == []


def test_the_kinds_table_maps_the_old_numbers():
    table = drivers.doc_blocks(DATA)["kinds"].splitlines()
    assert table[0] == "| Slot | Content | Number before 2026-12-25 |"
    assert table[2] == "| 0/o. Original | The original weights. | 1 |" and table[4] == "| 2/u. Uncensored | No refusals. | none |"
    page = drivers.html_page(DATA)
    assert "Since 2026-12-25: o is 0, c is 1, u is 2, uc is 3. Before that day: o was 1, c was 2, uc was 3, and there was no slot u.</p>" in page


def not_installed(**change):
    slot = {k: v for k, v in SLOT.items() if k not in ("launch", "port")}
    driver = {**DRIVERS["list"][0], "rollback": None, "quality": []}
    slots = {**driver["slots"], "uncensored": {**slot, "weights": "x", "not_installed": "The pack is in the model folder of a campaign.", **change}}
    return {**DATA, "drivers": {**DRIVERS, "list": [{**driver, "slots": slots}]}}


def test_a_slot_that_is_not_installed_says_so_in_place_of_the_launch_command(root):
    data = not_installed()
    assert drivers.problems(data, root) == []
    row = drivers.slot_rows(data["drivers"]["list"][0], data)[2]
    assert row["detail"].startswith("no launch command: The pack is in the model folder of a campaign; effort") and "port" not in row["detail"]
    assert row["tags"] == ["not installed"]


def test_a_slot_that_is_not_installed_has_no_launch_command_and_no_file_in_the_manifest(root):
    assert any("not_installed and launch" in p for p in drivers.problems(not_installed(launch="serve.sh"), root))
    data = not_installed()
    data["drivers"]["list"][0]["slots"] = {**data["drivers"]["list"][0]["slots"], "uncensored_concise": {"gap": "None."}}
    assert "a31d288" not in drivers.cited_revisions(data) and "0142554" in drivers.cited_revisions(data)


def test_every_driver_has_the_four_slots_in_order():
    data = yaml.safe_load(drivers.DATA.read_text(encoding="utf-8"))
    kinds = data["drivers"]["kinds"]
    assert [(k["n"], k["nick"]) for k in kinds.values()] == [(0, "o"), (1, "c"), (2, "u"), (3, "uc")]
    assert all(list(d["slots"]) == list(kinds) for d in data["drivers"]["list"])


def test_the_block_of_the_repository_is_valid():
    data = yaml.safe_load(drivers.DATA.read_text(encoding="utf-8"))
    assert drivers.problems(data, drivers.ROOT) == []


def test_the_links_of_the_block_exist():
    data = yaml.safe_load(drivers.DATA.read_text(encoding="utf-8"))
    hrefs = [link["href"] for driver in data["drivers"]["list"] for link in driver["links"]]
    assert hrefs and [h for h in hrefs if not (drivers.ROOT / h).is_file()] == []


def test_a_slot_row_takes_its_pack_from_the_catalog():
    rows = drivers.slot_rows(DRIVERS["list"][0], DATA)
    assert [r["slot"] for r in rows] == ["0/o. Original", "1/c. Concise", "2/u. Uncensored", "3/uc. Uncensored concise", "Rollback (no slot)"]
    gap, daily, _, heretic, rollback = rows
    assert gap["model"] == "No file on the rig." and gap["quant"] == gap["engine"] == gap["disk"] == gap["memory"] == "—"
    assert daily["model"] == "Big Swift 1.5 · `o/r` @ `0142554`" and daily["tags"] == ["daily driver"]
    assert daily["quant"] == "GGUF `Q8`" and daily["disk"] == "62.3 GB" and daily["memory"] == "41.8 GB (Splash 1.0)"
    assert heretic["model"] == "Big heretic · `o/x` @ `a31d288` + LoRA `o/l` @ `f2e9a2d`, applied at runtime"
    assert heretic["tags"] == ["no safety"]
    assert "launch `~/serve.sh <slot>`" in daily["detail"] and "effort `xhigh` (Splash default)" in daily["detail"]


def test_memory_of_another_engine_version_is_not_recorded():
    heretic, rollback = drivers.slot_rows(DRIVERS["list"][0], DATA)[3:]
    assert heretic["memory"] == "not recorded" and rollback["memory"] == "not recorded"


def test_a_slot_without_a_speed_measure_shows_not_recorded():
    rows = drivers.speed_rows(DRIVERS["list"][0], DATA)
    assert rows[0] == {"slot": "1/c. Concise: Big Swift 1.5", "context": "256K", "prefill": "772 tok/s", "ttft": "332.2 s",
                       "decode": "117.4 tok/s", "engine": "Splash 1.0, effort `xhigh`", "source": "bench/a.md"}
    assert rows[1]["slot"] == "3/uc. Uncensored concise: Big heretic" and rows[1]["prefill"] == rows[1]["decode"] == "not recorded"
    assert all(not r["slot"].startswith(("0/o", "2/u")) for r in rows)


def test_the_quality_table_has_one_column_per_slot_with_weights():
    head, rows = drivers.quality_table(DRIVERS["list"][0], DATA)
    assert head == ["Measure", "1/c. Concise: Big Swift 1.5", "3/uc. Uncensored concise: Big heretic", "Source"]
    assert rows[0][:3] == ["Right answers, 264 questions", "252", "253"] and rows[1][2] == "0"


def test_num_keeps_the_digits_of_the_record():
    assert [drivers.num(v) for v in (772, 332.2, 117.0, "not recorded")] == ["772", "332.2", "117", "not recorded"]


def test_the_detail_of_a_slot_keeps_the_merged_lora_the_note_and_an_unrecorded_effort():
    slot = {**SLOT, "lora": "L merged into the weights", "note": "Extra.", "effort": {"value": "not recorded", "origin": "not set by the launcher"}}
    driver = {**DRIVERS["list"][0], "slots": {"original": {"gap": "None.", "note": "The original."}, "concise": slot, "uncensored": {"gap": "None."}, "uncensored_concise": {"gap": "None."}}, "rollback": None}
    gap, row, *_ = drivers.slot_rows(driver, DATA)
    assert gap["detail"] == "The original."
    assert "effort not recorded (not set by the launcher)" in row["detail"] and "L merged into the weights" in row["detail"]
    assert row["detail"].endswith("Extra.") and "+ LoRA" not in row["model"]


def test_a_pack_with_another_name_shows_that_name_and_its_note():
    driver = {**DRIVERS["list"][0], "slots": {**DRIVERS["list"][0]["slots"], "concise": {**SLOT, "pack": "local/p", "pack_note": "built here"}}}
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
    assert "| 1/c. Concise | Big Swift 1.5 · `o/r` @ `0142554` (daily driver) |" in blocks["slots-big"]
    assert "- Slot 1/c: launch `~/serve.sh <slot>`" in blocks["slots-big"]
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
    assert 'id="model-stack"' in first[1] and "Big &amp; Co, slot c (Concise)" in first[1]


def test_a_missing_marker_or_a_problem_stops_before_any_write(repo, capsys):
    (repo / "bench/a.md").unlink()
    assert drivers.main([]) == 1 and "error: big concise: bench/a.md does not exist" in capsys.readouterr().err
    (repo / "bench/a.md").write_text("x")
    (repo / "doc.md").write_text("prose without markers\n")
    with pytest.raises(SystemExit, match="drivers:kinds:start"):
        drivers.main([])
    assert (repo / "doc.md").read_text() == "prose without markers\n" and not (repo / "reports/official-drivers.html").exists()


stack = drivers.stack


def test_the_page_has_the_sections_in_order_and_escapes_its_text():
    out = drivers.html_page(DATA)
    order = [out.index(x) for x in ('<p class="lead">', 'id="slots"', 'id="big"', 'id="big-slots"',
                                     'id="big-size"', 'id="big-speed"', 'id="big-quality"', 'id="big-links"', "<footer")]
    assert order == sorted(order)
    assert "Big &amp; Co" in out and "<code>~/serve.sh &lt;slot&gt;</code>" in out
    assert ">daily driver<" in out and ">no safety<" in out and "No file on the rig." in out
    assert "not recorded" in out and "41.8 GB (Splash 1.0)" in out and "2026-12-23" in out


def test_the_page_writes_its_content_and_leaves_the_frame_to_page_py():
    out = drivers.html_page(DATA)
    assert drivers.page_frame.frame_problems(out, drivers.PAGE, drivers.page_frame.load()) == []
    assert drivers.page_frame.toc(out, True) == [("slots", "Overview"), ("big", "Big & Co"), ("model-stack", "Full stack")]
    assert "themeBtn" not in out and "data-theme" not in out and 'class="toc"' not in out and out.index("<footer") < out.index("</main>")


def test_the_page_of_the_repository_is_current():
    data = stack.load()
    page = (drivers.ROOT / "reports" / drivers.PAGE).read_text(encoding="utf-8")
    assert drivers.page_frame.strip(stack.strip(page)) == drivers.html_page(data)


def test_a_link_leaves_the_site_only_for_a_file_outside_reports():
    data = copy.deepcopy(DATA)
    data["drivers"]["list"][0]["links"] = [{"label": "R", "href": "reports/r.html"}, {"label": "Card", "href": "docs/models/big.md"}]
    out = drivers.html_page(data)
    assert '<a href="r.html">R</a>' in out
    assert '<a href="https://github.com/snagnever/macstudio-local-llm/blob/main/docs/models/big.md">Card</a>' in out


def test_the_overview_has_one_cell_per_slot_and_says_why_a_slot_is_empty():
    out = drivers.html_matrix(DATA)
    assert out.count('class="cell ') == 5 and out.count('class="cell empty ') == 2
    assert '<div class="cell empty k0">' in out and "<b>Empty</b>" in out and 'href="#big-slot-o">No file on the rig.</a>' in out
    assert '<a class="cell-name" href="#big-slot-c">Big Swift 1.5</a><span class="chip daily">daily driver</span>' in out
    assert "62.3 GB on disk · 41.8 GB in memory" in out and "Splash 1.0 · port 8585 · effort <code>xhigh</code>" in out
    assert 'class="cell kr m-rollback"' in out and "memory not recorded" in out


def test_each_slot_has_its_color_class_and_the_rollback_driver_has_the_neutral_one():
    assert [drivers.kind_class(k, DATA) for k in (*DRIVERS["kinds"], "rollback")] == ["k0", "k1", "k2", "k3", "kr"]
    assert drivers.chip("concise", DATA) == '<span class="slot k1"><i></i><b>c</b> Concise</span>'
    assert drivers.chip("concise", DATA, short=True) == '<span class="slot k1"><i></i><b>c</b></span>'


def test_a_fact_that_every_slot_shares_is_written_once():
    driver = DRIVERS["list"][0]
    shared = drivers.shared_facts(driver, DATA)
    assert shared == {"Engine": "Splash 1.0", "Sampling": "temperature 1.0 (Splash default)", "Context": "262144", "Draft": "DFlash2, `o/d` @ `cb9d9b2`"}
    card = drivers.html_card("concise", driver["slots"]["concise"], driver, DATA, shared)
    assert "<dt>Thinking effort</dt>" in card and "<dt>Engine</dt>" not in card and "<dt>Launch</dt><dd><code>~/serve.sh &lt;slot&gt;</code></dd>" in card
    rollback = drivers.html_card("rollback", driver["rollback"], driver, DATA, shared)
    assert "<dt>Engine</dt><dd>mlx-serve 1.0</dd>" in rollback and '<span class="na">not recorded</span>' in rollback
    one = {**driver, "slots": {**driver["slots"], "uncensored_concise": {"gap": "None."}}}
    assert drivers.shared_facts(one, DATA) == {}


def test_the_sources_of_a_driver_have_one_number_each():
    slot = {**SLOT, "speed": [{**MEASURE, "source": ["bench/a.md", "bench/b.jsonl"]}]}
    driver = {**DRIVERS["list"][0], "rollback": slot}
    assert drivers.driver_sources(driver) == ["bench/a.md", "bench/b.jsonl"]
    out = drivers.html_driver(driver, DATA)
    assert 'aria-label="Source 2: bench/b.jsonl">2</a>' in out and out.count('<ol class="sources">') == 1
    assert out.count("<code>bench/a.md</code>") == 1


def test_the_speed_table_has_one_group_per_pack_and_marks_another_engine_version():
    slot = {**SLOT, "speed": [MEASURE, {**MEASURE, "engine": "Splash 0.9", "context": "32K"}]}
    driver = {**DRIVERS["list"][0], "slots": {**DRIVERS["list"][0]["slots"], "concise": slot}}
    out = drivers.html_speed_table(driver, DATA, {"bench/a.md": 1})
    assert out.count('<tr class="grp">') == 3 and out.count('<tr class="old">') == 1
    assert '<td class="num">772 tok/s</td>' in out and out.count('<span class="na">not recorded</span>') == 2
    series = drivers.speed_series(driver, DATA)
    assert [(s["cls"], s["old"], s["run"]) for s in series] == [("k1", False, "Splash 1.0, effort xhigh"), ("k1", True, "Splash 0.9, effort xhigh")]
    assert "an earlier version" in series[1]["name"] and series[0]["shape"] == "square"


@pytest.mark.parametrize("row, mark", [
    ({"measure": "Tokens against the base (95% interval)", "concise": 1, "uncensored_concise": "0.30 (0.19–0.49)"}, 'class="whisk" style="left:15.2%;width:24%"'),
    ({"measure": "Right answers", "of": 264, "concise": 252, "uncensored_concise": 253}, 'class="seg " style="width:95.45%"'),
    ({"measure": "Time", "concise": "123 min", "uncensored_concise": "not run"}, 'class="seg " style="width:100%"'),
    ({"measure": "Turn time", "concise": 1, "uncensored_concise": "1.00"}, None)])
def test_the_form_of_the_values_chooses_the_chart_of_a_measure(row, mark):
    out = drivers.quality_chart({**row, "sources": ["bench/a.md"]}, DRIVERS["list"][0], DATA)
    assert (mark in out and f"<figcaption>{row['measure']}" in out) if mark else out == ""


def test_the_words_that_a_record_adds_to_a_count_go_below_the_title():
    row = {"measure": "Refusals", "of": 200, "concise": "not run", "uncensored_concise": "9, and 3 empty answers", "sources": ["bench/a.md"]}
    out = drivers.quality_chart(row, DRIVERS["list"][0], DATA)
    assert "<small>* uc: 9, and 3 empty answers</small>" in out and '<span class="bvalue">9*</span>' in out
    assert '<span class="bvalue na">not run</span>' in out and out.count('class="seg ') == 1


def test_a_total_that_is_less_than_a_count_is_a_problem(root):
    data = copy.deepcopy(DATA)
    data["drivers"]["list"][0]["quality"][0]["of"] = 250
    assert any("of must be a number that is not less than a count" in p for p in drivers.problems(data, root))
    data["drivers"]["list"][0]["quality"][0]["of"] = 264
    assert drivers.problems(data, root) == []


def test_number_reads_a_value_or_the_middle_of_a_range():
    assert [drivers.number(v) for v in (772, "74.0", "770 to 772", "not recorded", "9, and 3")] == [772.0, 74.0, 771.0, None, None]
    assert drivers.context_k("128K") == 128.0 and drivers.context_k("—") is None


def test_the_size_chart_has_the_memory_and_the_disk_of_each_pack_against_the_memory_of_the_machine():
    data = {**DATA, "catalog": {**CATALOG, "machine": "Mac, 128 GB", "weights": {**CATALOG["weights"], "w": {**PACK, "ngram": 21.8}}}}
    out = drivers.size_chart(DRIVERS["list"][0], data)
    assert out.count('class="brow ') == 6 and "128 GB of RAM" in out
    assert 'class="seg " style="width:32.66%"' in out  # 41.8 of 128 GB
    assert 'class="seg soft" style="width:31.64%"></i><i class="seg soft hatch" style="width:17.03%"' in out  # 40.5 + 21.8 GB
    assert out.count('<span class="bvalue na">not recorded</span>') == 2
    assert "128 GB of RAM" not in drivers.size_chart(DRIVERS["list"][0], DATA)


def test_the_colors_of_the_slots_are_in_both_themes():
    css = drivers.CSS
    assert "--k0:light-dark(#76746d,#c3c2b7)" in css and ".k0{--k:var(--k0)} .k1{--k:var(--s1)} .k2{--k:var(--s2)} .k3{--k:var(--s3)}" in css


def test_the_page_names_a_slot_by_its_letter_only():
    assert drivers.letters("Slots 0/o and 1/c refuse. See slot 3/uc.", DATA) == "Slots o and c refuse. See slot uc."
    assert drivers.letters("bench/x-2026-12/c.md, v1/c, 1/cv2, 4/o", DATA) == "bench/x-2026-12/c.md, v1/c, 1/cv2, 4/o"
    data = copy.deepcopy(DATA)
    data["drivers"]["list"][0]["slots"]["concise"]["note"] = "The files of slot 3/uc."
    data["drivers"]["list"][0]["quality"][0]["measure"] = "Tokens against slot 1/c"
    page = drivers.html_page(data)
    assert "The files of slot uc." in page and "Tokens against slot c" in page
    assert not [name for name in ("0/o", "1/c", "2/u", "3/uc") if name in page]
    assert drivers.page_label("concise", SLOT, DATA) == "Slot c (Concise): Big Swift 1.5" and drivers.page_label("rollback", SLOT, DATA) == "Rollback (no slot): Big Swift 1.5"
    assert "| 1/c. Concise |" in drivers.doc_blocks(data)["slots-big"]  # the document keeps the number and the letter


PARTS = {"measure": "Right answers on A and B, 264 questions", "of": 264, "concise": 252, "uncensored_concise": "253, and 1 empty answer",
         "parts": [{"name": "A", "of": 100, "concise": 90, "uncensored_concise": "91, and 1 empty answer"},
                   {"name": "B", "of": 164, "concise": 162, "uncensored_concise": 162}], "sources": ["bench/a.md"]}


def test_a_measure_with_parts_names_each_benchmark_in_its_chart_and_in_its_table():
    out = drivers.quality_chart(PARTS, DRIVERS["list"][0], DATA)
    assert [g in out for g in ('<div class="bgroup">Total<small>of 264</small></div>', '<div class="bgroup">A<small>of 100</small></div>',
                               '<div class="bgroup">B<small>of 164</small></div>')] == [True] * 3
    # each bar is a part of the total of its own group: 252 of 264, 90 of 100, 162 of 164
    assert [w in out for w in ('width:95.45%', 'width:90%', 'width:98.78%')] == [True] * 3
    assert '<span class="bvalue">91*</span>' in out and "The track of each group is the total of that group." in out
    data = copy.deepcopy(DATA)
    data["drivers"]["list"][0]["quality"] = [PARTS]
    page = drivers.html_quality(data["drivers"]["list"][0], data, {"bench/a.md": 1})
    assert '<tr class="part"><td class="txt">A, of 100</td><td class="num">90</td><td class="num">91, and 1 empty answer</td>' in page


def test_a_slot_with_no_count_has_the_words_of_the_measure_in_each_part():
    row = {**PARTS, "concise": "not run", "parts": [{k: v for k, v in p.items() if k != "concise"} for p in PARTS["parts"]]}
    out = drivers.quality_chart(row, DRIVERS["list"][0], DATA)
    assert out.count('<span class="bvalue na">not run</span>') == 3 and out.count('class="seg ') == 3


@pytest.mark.parametrize("change, message", [
    (lambda q: q["parts"][0].update(of=90), "the totals of the parts do not add up to of"),
    (lambda q: q["parts"][1].update(concise=160), "the parts of concise do not add up to 252"),
    (lambda q: q["parts"][1].pop("uncensored_concise"), "the parts of uncensored_concise do not add up to 253, and 1 empty answer"),
    (lambda q: q["parts"][0].pop("name"), "a part has no name"),
    (lambda q: q.update(concise="not run"), "the parts have a count for concise, and the measure has none"),
    (lambda q: q.pop("of"), "parts need of")])
def test_parts_that_do_not_add_up_to_their_measure_are_a_problem(root, change, message):
    data = copy.deepcopy(DATA)
    data["drivers"]["list"][0]["quality"] = [copy.deepcopy(PARTS)]
    assert drivers.problems(data, root) == []
    change(data["drivers"]["list"][0]["quality"][0])
    assert any(message in p for p in drivers.problems(data, root))


def with_run():
    """The block with a base that is not installed, and one earlier run that compares it with the concise slot."""
    data = copy.deepcopy(DATA)
    driver = data["drivers"]["list"][0]
    driver["slots"]["original"] = {"name": "Big base", "weights": "w", "engine": "Splash 0.9", "not_installed": "the pack is not on the rig.",
                                   "effort": SLOT["effort"], "sampling": SLOT["sampling"], "speed": []}
    driver["runs"] = {"old": {"title": "May: the base against Swift", "note": "One pass on Splash 0.9.", "names": {"concise": "Big Swift, old pack"}}}
    driver["quality"].append({"measure": "Right answers, old graders", "run": "old", "of": 264, "original": 233, "concise": 232, "sources": ["bench/a.md"]})
    return data, driver


def test_an_earlier_run_has_its_own_title_note_and_columns(root):
    data, driver = with_run()
    assert drivers.problems(data, root) == []
    assert drivers.run_ids(driver) == [None, "old"] and drivers.run_kinds(driver, data) == ["concise", "uncensored_concise"]
    assert drivers.run_kinds(driver, data, "old") == ["original", "concise"]
    page = drivers.html_quality(driver, data, {"bench/a.md": 1})
    main, old = page.split('<h4 class="run">May: the base against Swift</h4>')
    assert "Slot o did not take these tests." in main and "Right answers, old graders" not in main
    assert '<p class="s-note">One pass on Splash 0.9.</p>' in old and "<small>Big Swift, old pack</small>" in old
    assert old.count('<th scope="col" class="num">') == 2 and '<td class="num">233</td><td class="num">232</td>' in old
    head, rows = drivers.quality_table(driver, data, "old")
    assert head == ["Measure", "0/o. Original: Big base", "1/c. Concise: Big Swift, old pack", "Source"] and rows[0][1:3] == ["233", "232"]
    text = drivers.doc_blocks(data)["quality-big"]
    assert "**May: the base against Swift.** One pass on Splash 0.9.\n\n| Measure | 0/o. Original: Big base |" in text


@pytest.mark.parametrize("change, message", [
    (lambda d: d["quality"][-1].update(run="gone"), "no run 'gone' with a title in the runs of the driver"),
    (lambda d: d["runs"]["old"].update(packs={"concise": "nope"}, engine="E", effort="high"), "run 'old': no weights 'nope' in the catalog"),
    (lambda d: d["runs"]["old"].update(packs={"concise": "x"}), "run 'old': packs need engine"),
    (lambda d: d["quality"][-1].pop("concise"), None),
    (lambda d: d["quality"].append({"measure": "Time", "run": "old", "original": "3 min", "sources": ["bench/a.md"]}), "'Time': has no value for concise"),
    (lambda d: d["quality"][-1].update(uncensored="1"), "has a value for uncensored, a slot with no weights"),
    (lambda d: d["quality"][0].pop("uncensored_concise"), "has no value for uncensored_concise")])
def test_the_rows_of_a_run_have_the_same_slots(root, change, message):
    data, driver = with_run()
    change(driver)
    found = drivers.problems(data, root)
    assert any(message in p for p in found) if message else found == []


def with_compare():
    """The block with one area that puts the concise slot and the uncensored concise slot of the driver side by side."""
    data = copy.deepcopy(DATA)
    data["drivers"]["compare"] = {
        "title": "Side by side", "note": "Two slots, one run each.", "context": "256K",
        "picks": {"a": {"driver": "big", "slot": "concise", "name": "Big", "tested": "Splash 0.9"},
                  "b": {"driver": "big", "slot": "uncensored_concise", "name": "Heretic"}},
        "quality": [{"measure": "Right answers, 264 questions", "of": 264, "a": 252, "b": 240, "sources": ["bench/a.md"], "note": "Loses 14, wins 2.",
                     "parts": [{"name": "GPQA", "of": 100, "a": 90, "b": 80}, {"name": "HumanEval", "of": 164, "a": 162, "b": 160}]},
                    {"measure": "Thinking tokens, thousands", "a": "963 k", "b": "513 k", "sources": ["bench/a.md"]}]}
    return data


def test_the_area_side_by_side_compares_slots_with_quality_speed_and_size(root):
    data = with_compare()
    assert drivers.problems(data, root) == []
    out = drivers.html_compare(data)
    assert '<section id="compare" data-toc="Side by side">' in out and '<span class="slot k1"><i></i>Big <b>c</b></span>' in out
    assert "quality tests on Splash 0.9" in out and "Two slots, one run each." in out
    # quality: the count against its total, each benchmark in its group, and a bar per value with a unit
    assert [w in out for w in ('<div class="bgroup">GPQA<small>of 100</small></div>', 'width:95.45%', 'width:53.27%')] == [True] * 3
    # speed: the measure of the slot at the context of the area, with its engine version and effort
    assert "Decode at 256K, tok/s (higher is faster)" in out and "Big c: Splash 1.0, effort xhigh" in out
    assert '<td class="num">117.4 tok/s<small>Splash 1.0, effort xhigh</small></td><td class="num"><span class="na">not recorded</span></td>' in out
    assert '<td class="txt">Memory after load</td>' in out and "Memory after load and size on disk, GB" in out
    assert '<p class="foot-note">Right answers, 264 questions: Loses 14, wins 2.</p>' in out
    page = drivers.html_page(data)
    assert ("compare", "Side by side") in drivers.page_frame.toc(page, True) and page.index('id="compare"') < page.index('id="big"')
    assert 'id="compare"' not in drivers.html_page(DATA)


@pytest.mark.parametrize("change, message", [
    (lambda c: c["picks"]["b"].update(slot="original"), "compare pick 'b': no slot with weights for driver 'big', slot 'original'"),
    (lambda c: c["picks"]["a"].pop("name"), "compare pick 'a': has no name"),
    (lambda c: c["quality"][1].pop("b"), "compare quality 'Thinking tokens, thousands': has no value for b"),
    (lambda c: c["quality"][0]["parts"][0].update(a=91), "the parts of a do not add up to 252"),
    (lambda c: c["quality"][0].update(sources=["bench/gone.md"]), "bench/gone.md does not exist"),
    (lambda c: c.pop("context"), "compare: has no context")])
def test_the_area_side_by_side_needs_slots_with_weights_and_a_value_for_each_side(root, change, message):
    data = with_compare()
    change(data["drivers"]["compare"])
    assert any(message in p for p in drivers.problems(data, root))
