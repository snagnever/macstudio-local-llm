import datetime as dt
import json
from pathlib import Path

import pytest
import yaml

import build


def make_repo(root: Path) -> None:
    d = root / "bench" / "c1"
    d.mkdir(parents=True)
    (d / "campaign.yaml").write_text(yaml.safe_dump({
        "id": "c1", "title": "T", "status": "unknown", "track": "runtime", "topics": ["speed"],
        "created": "2026-12-01"}))
    (root / "reports").mkdir()


def run(root, *flags):
    return build.main(["--repo-root", str(root), *flags])


def outputs(root):
    return [(root / "reports" / n).read_bytes() for n in ("campaigns.json", "campaigns.html")]


def test_build_writes_outputs(tmp_path, capsys):
    make_repo(tmp_path)
    assert run(tmp_path) == 0
    out = capsys.readouterr().out
    assert "1 campaign" in out
    assert "reports/campaigns.json" in out  # an agent reads this file next
    assert b"campaigns-data" in outputs(tmp_path)[1]


def test_check_passes_without_outputs_and_writes_nothing(tmp_path):
    make_repo(tmp_path)
    assert run(tmp_path, "--check") == 0
    assert list((tmp_path / "reports").iterdir()) == []


def test_check_renders_the_page(tmp_path, monkeypatch):
    make_repo(tmp_path)

    def broken(index, template):
        raise ValueError("cannot render")

    monkeypatch.setattr(build, "render_html", broken)
    with pytest.raises(ValueError, match="cannot render"):
        run(tmp_path, "--check")


def test_check_fails_on_errors(tmp_path, capsys):
    make_repo(tmp_path)
    assert run(tmp_path) == 0
    (tmp_path / "bench" / "c1" / "campaign.yaml").unlink()
    assert run(tmp_path, "--check") == 1
    assert "missing campaign.yaml" in capsys.readouterr().err


def test_output_is_identical_on_different_days(tmp_path, monkeypatch):
    make_repo(tmp_path)
    assert run(tmp_path) == 0
    first = outputs(tmp_path)

    class Later(dt.date):
        @classmethod
        def today(cls):
            return dt.date(2027, 1, 8)

    monkeypatch.setattr(dt, "date", Later)
    assert run(tmp_path) == 0
    assert outputs(tmp_path) == first


STACKS = """
catalog:
  computer: {Machine: Mac}
  engines: {splash: {name: Splash}}
  draft: {d: "DFlash2, `a/b`"}
  lora: {k: "`c/d`, applied at runtime"}
  models: {m: {name: Model, repo: x/m, maker: X, total: 35B, active: 3B, layers: 40, license: MIT}}
  weights: {w: {tune: Base, arch: m, repo: y/w, rev: "1", quant: "GGUF `Q8_0`", draft: d, disk: 6.5, memory: not recorded}}
drivers:
  list:
    - {id: fn, slots: {original: {gap: none}, uncensored_concise: {name: Fast, weights: w, lora: k, effort: {value: high}, sampling: {value: greedy}}}}
"""


def test_the_technical_details_are_only_in_the_json(tmp_path):
    make_repo(tmp_path)
    assert run(tmp_path) == 0 and json.loads(outputs(tmp_path)[0])["technical"] is None
    (tmp_path / "tools/reports").mkdir(parents=True)
    (tmp_path / "tools/reports/stacks.yaml").write_text(STACKS)
    assert run(tmp_path) == 0
    data, page = outputs(tmp_path)
    found = json.loads(data)["technical"]
    assert found["computer"] == {"Machine": "Mac"} and list(found["models"]) == ["fn-uncensored-concise"]  # a slot with no pack is left out
    pack = found["models"]["fn-uncensored-concise"]
    assert (pack["quant"], pack["draft"], pack["lora"], pack["memory"], pack["effort"]) == (
        "GGUF Q8_0", "DFlash2, a/b", "c/d, applied at runtime", {}, "high")
    assert b"DFlash2" not in page


def test_a_slot_with_an_unknown_pack_fails_the_check(tmp_path):
    make_repo(tmp_path)
    (tmp_path / "tools/reports").mkdir(parents=True)
    (tmp_path / "tools/reports/stacks.yaml").write_text(STACKS.replace("weights: w,", "weights: gone,"))
    with pytest.raises(KeyError, match="gone"):
        run(tmp_path, "--check")
