import json

import pytest

import build
from readiness import READINESS, readiness
from test_campaign import READY_MANIFEST, make_ready, repo  # noqa: F401

APPROVED = READY_MANIFEST.replace("status: proposed", "status: approved")


@pytest.mark.parametrize("status, waits, missing, state", [
    ("proposed", ["user"], [], "approval"),
    ("proposed", ["scripts"], ["no file"], "approval"),  # nobody approved it, also when the manifest does not say `user`
    ("approved", ["user"], [], "approval"),
    ("blocked", ["user"], [], "approval"),
    ("running", ["user"], [], "approval"),
    ("approved", ["install"], ["no row"], "preparing"),
    ("approved", [], ["a TODO in the plan"], "preparing"),
    ("blocked", ["campaign"], [], "preparing"),
    ("approved", [], [], "ready"),
    ("running", [], [], None),
    ("standing", [], [], None),
    ("unknown", [], [], None),
    ("done", [], [], None),
])
def test_the_readiness_of_each_status(status, waits, missing, state):
    assert readiness({"status": status, "waiting_for": waits}, missing) == state
    assert state is None or state in READINESS


def published(root) -> dict:
    assert build.main(["--repo-root", str(root)]) == 0
    return json.loads((root / "reports" / "campaigns.json").read_text())["campaigns"][0]


@pytest.fixture
def site(repo, monkeypatch):  # noqa: F811
    monkeypatch.setattr(build, "technical", lambda root: {})
    return repo


def test_the_build_publishes_a_campaign_that_is_ready(site):
    make_ready(site, APPROVED.replace("waiting_for: [user]", "waiting_for: []"))
    assert [published(site)[k] for k in ("readiness", "missing")] == ["ready", []]


def test_the_build_reads_the_plan_and_not_only_the_manifest(site):
    make_ready(site, APPROVED.replace("waiting_for: [user]", "waiting_for: []"), plan="## Execution\n\nrig hold c1\nTODO\n")
    one = published(site)
    assert one["readiness"] == "preparing" and one["missing"] == ["plan.md:4: TODO"]


def test_a_campaign_that_runs_has_no_readiness(site):
    one = published(site)
    assert (one["status"], one["readiness"], one["missing"]) == ("running", None, [])
