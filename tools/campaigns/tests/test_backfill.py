import subprocess

import pytest
import yaml

import backfill


@pytest.mark.parametrize("line,expected", [
    ("> **Status:** closed. Source vendored", "done"),
    ("> **Status (2026-10-08): concluída.**", "done"),
    ("> **Status (2026-09-13): CAMPANHA FECHADA.**", "done"),
    ("> **Status (2026-11-12): executado.**", "done"),
    ("> **Status:** aberto. **Executor:** o usuário", "running"),
    ("> **Status (2026-10-29): aprovado e em execução autônoma.**", "running"),
    ("> **Status (2026-11-06): proposto, aguarda aprovação do usuário.**", "proposed"),
    ("> **Status (2026-11-14):** plano escrito; espera a revisão do usuário.", "proposed"),
    ("> **Status (2026-11-07): na fila, aprovada pelo usuário.**", "approved"),
    ("> **Status (2026-10-24): pronto para executar.**", "approved"),
    ("> **Status:** planejado.", "approved"),
    ("> **Status:** superseded by x", "superseded"),
    ("> **Status:** blocked on hardware", "blocked"),
    ("> **Status (2026-11-14): Tasks 0, 1 e 2 feitas.**", "unknown"),
    (None, "unknown"),
])
def test_map_status(line, expected):
    assert backfill.map_status(line) == expected


def test_guess_track():
    g = backfill.guess_track
    assert g("flashnext-memcap-2026-12") == "flash-next"
    assert g("splash16-2026-11") == "flash-next"
    assert g("qwen38-27b-next-steps-2026-10") == "dense-27b"
    assert g("hermes-eval") == "harness"
    assert g("strata-smoke-2026-11") == "runtime"
    assert g("terminal-bench") == "cross-model"
    assert g("minimax-m2.5") == "model-eval"


def _git_repo(tmp_path):
    for cmd in (["git", "init", "-q"],
                ["git", "config", "user.email", "t@example.com"],
                ["git", "config", "user.name", "t"]):
        subprocess.run(cmd, cwd=tmp_path, check=True)


def _commit(tmp_path):
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "x"], cwd=tmp_path, check=True)


def _campaign(tmp_path, cid, plan_text):
    d = tmp_path / "bench" / cid
    (d / "results").mkdir(parents=True)
    (d / "plan.md").write_text(plan_text)
    (d / "results" / "summary.md").write_text("s\n")
    (tmp_path / "reports").mkdir(exist_ok=True)
    return d


def test_draft_manifest_from_plan(tmp_path):
    _git_repo(tmp_path)
    d = _campaign(tmp_path, "foo-bench", "# 2026-12-08 — Foo bar\n\n"
                  "> **Status (2026-12-08): concluída.** Branch: `bench/x`, from main.\n")
    (tmp_path / "reports" / "foo.html").write_text('<a href="../bench/foo-bench/results">x</a>')
    (tmp_path / "reports" / "other.html").write_text("nothing")
    _commit(tmp_path)
    m = backfill.draft_manifest(d, tmp_path)
    assert m["id"] == "foo-bench"
    assert m["title"] == "Foo bar"
    assert m["created"] == "2026-12-08"
    assert m["status"] == "done"
    assert m["started"] == "2026-12-08"
    assert m["finished"]
    assert m["links"]["branch"] == "bench/x"
    assert m["links"]["plans"] == ["plan.md"]
    assert m["links"]["summary"] == "results/summary.md"
    assert m["links"]["reports"] == ["foo.html"]
    assert m["notes"].startswith("Draft from backfill.py; status line: ")


def test_draft_title_date_in_parentheses(tmp_path):
    _git_repo(tmp_path)
    d = _campaign(tmp_path, "c2", "# Foo — runbook (2026-11-06)\n")
    _commit(tmp_path)
    m = backfill.draft_manifest(d, tmp_path)
    assert m["title"] == "Foo — runbook"
    assert m["created"] == "2026-11-06"
    assert m["status"] == "unknown"
    assert m["started"] is None


def test_main_does_not_overwrite(tmp_path):
    _git_repo(tmp_path)
    d = _campaign(tmp_path, "c3", "# 2026-12-01 — Thing\n")
    (d / "campaign.yaml").write_text("id: c3\nkeep: me\n")
    d2 = _campaign(tmp_path, "c4", "# 2026-12-01 — Other\n")
    _commit(tmp_path)
    assert backfill.main(["--root", str(tmp_path)]) == 0
    assert (d / "campaign.yaml").read_text() == "id: c3\nkeep: me\n"
    assert yaml.safe_load((d2 / "campaign.yaml").read_text())["id"] == "c4"
