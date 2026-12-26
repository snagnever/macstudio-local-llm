import datetime as dt
from pathlib import Path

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


def test_build_writes_outputs_and_check_passes(tmp_path, capsys):
    make_repo(tmp_path)
    assert run(tmp_path) == 0
    assert "1 campaign" in capsys.readouterr().out
    assert b"campaigns-data" in outputs(tmp_path)[1]
    assert run(tmp_path, "--check") == 0


def test_check_detects_stale_output(tmp_path):
    make_repo(tmp_path)
    assert run(tmp_path) == 0
    manifest = tmp_path / "bench" / "c1" / "campaign.yaml"
    manifest.write_text(manifest.read_text().replace("title: T", "title: Changed"))
    assert run(tmp_path, "--check") == 2


def test_check_fails_when_output_missing(tmp_path):
    make_repo(tmp_path)
    assert run(tmp_path, "--check") == 2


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
    assert run(tmp_path, "--check") == 0
