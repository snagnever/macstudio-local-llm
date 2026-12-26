import datetime as dt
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
