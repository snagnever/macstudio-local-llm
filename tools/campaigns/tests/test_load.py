from pathlib import Path

import yaml

from load import campaign_dirs, load_all, next_ids


def write_manifest(root: Path, cid: str, **extra) -> None:
    data = {"id": cid, "title": "T", "status": "unknown", "track": "runtime", "topics": ["speed"],
            "created": "2026-12-01", **extra}
    d = root / "bench" / cid
    d.mkdir(parents=True, exist_ok=True)
    (d / "campaign.yaml").write_text(yaml.safe_dump(data))


def errors(issues):
    return [i for i in issues if i.level == "error"]


def test_campaign_dirs_skip_files_hidden_and_underscore(tmp_path):
    bench = tmp_path / "bench"
    for name in ("a", ".x", "_y", "__pycache__"):
        (bench / name).mkdir(parents=True)
    (bench / "backlog.yaml").write_text("ideas: []\n")
    assert campaign_dirs(tmp_path) == [bench / "a"]


def test_missing_manifest_is_an_error(tmp_path):
    (tmp_path / "bench" / "a").mkdir(parents=True)
    _, _, issues = load_all(tmp_path)
    assert len(errors(issues)) == 1
    assert "missing campaign.yaml" in issues[0].message
    assert issues[0].path.startswith("bench/a/campaign.yaml")


def test_invalid_yaml_is_an_error_not_a_crash(tmp_path):
    d = tmp_path / "bench" / "a"
    d.mkdir(parents=True)
    (d / "campaign.yaml").write_text("id: [unclosed\n")
    campaigns, _, issues = load_all(tmp_path)
    assert campaigns == []
    assert len(errors(issues)) == 1


def test_impossible_date_is_an_error_naming_the_file(tmp_path):
    d = tmp_path / "bench" / "a"
    d.mkdir(parents=True)
    (d / "campaign.yaml").write_text("id: a\ncreated: 2026-02-30\n")
    campaigns, _, issues = load_all(tmp_path)
    assert campaigns == []
    assert len(errors(issues)) == 1
    assert "bench/a/campaign.yaml" in errors(issues)[0].path
    assert "invalid YAML" in errors(issues)[0].message


def test_missing_backlog_means_empty(tmp_path):
    write_manifest(tmp_path, "a")
    campaigns, backlog, issues = load_all(tmp_path)
    assert len(campaigns) == 1
    assert backlog == []
    assert errors(issues) == []


def test_duplicate_id_between_campaign_and_backlog(tmp_path):
    write_manifest(tmp_path, "a")
    (tmp_path / "bench" / "backlog.yaml").write_text(yaml.safe_dump({"ideas": [
        {"id": "a", "title": "T", "track": "runtime", "topics": ["speed"], "created": "2026-12-01",
         "question": "Q?"}]}))
    _, backlog, issues = load_all(tmp_path)
    assert backlog[0]["status"] == "idea"
    errs = errors(issues)
    assert len(errs) == 1
    assert "duplicate" in errs[0].message


def test_dangling_superseded_by_and_depends_on(tmp_path):
    write_manifest(tmp_path, "a", status="superseded", superseded_by="ghost",
                   depends_on=["phantom"])
    _, _, issues = load_all(tmp_path)
    errs = errors(issues)
    assert len(errs) == 2
    assert any("ghost" in e.message for e in errs)
    assert any("phantom" in e.message for e in errs)


def test_near_duplicate_model_names_warn(tmp_path):
    write_manifest(tmp_path, "a", models=["Qwen3.8-Flash-Next"])
    write_manifest(tmp_path, "b", models=["qwen3.8 flash next"])
    _, _, issues = load_all(tmp_path)
    assert errors(issues) == []
    assert [i.level for i in issues] == ["warning"]


def test_waiting_for_a_campaign_that_is_closed_warns(tmp_path):
    waits = {"status": "proposed", "waiting_for": ["campaign"], "next_step": "N"}
    write_manifest(tmp_path, "open")
    write_manifest(tmp_path, "closed", status="abandoned", verdict="V")
    write_manifest(tmp_path, "a", depends_on=["closed"], **waits)
    write_manifest(tmp_path, "b", depends_on=["closed", "open"], **waits)
    _, _, issues = load_all(tmp_path)
    assert [(i.level, i.path) for i in issues] == [("warning", "bench/a/campaign.yaml: waiting_for")]


def with_next(root: Path, ids) -> list[str]:
    write_manifest(root, "waits", status="proposed", waiting_for=["user"], next_step="Approve it")
    write_manifest(root, "old", status="unknown")
    (root / "bench" / "backlog.yaml").write_text(yaml.safe_dump({"next": ids, "ideas": []}))
    return [f"{i.level} {i.message}" for i in load_all(root)[2] if "next" in i.path]


def test_the_order_of_the_next_campaigns(tmp_path):
    assert next_ids(tmp_path) == []
    assert with_next(tmp_path, ["waits"]) == [] and next_ids(tmp_path) == ["waits"]
    assert with_next(tmp_path, None) == [] and next_ids(tmp_path) == []


def test_a_wrong_order_of_the_next_campaigns(tmp_path):
    assert with_next(tmp_path, "waits") == ["error must be a list of campaign ids"]
    assert with_next(tmp_path, ["waits", "gone", "waits", "old"]) == [
        "error 'gone' is not a campaign id", "error 'waits' is there twice", "warning old is unknown; remove it from the list"]
