"""Git does not track the two outputs of the build. The publish workflow writes them for the site."""

import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
OUTPUTS = ("reports/campaigns.json", "reports/campaigns.html")
WORKFLOW = yaml.safe_load((REPO / ".github" / "workflows" / "publish-pages.yml").read_text(encoding="utf-8"))
STEPS = WORKFLOW["jobs"]["build"]["steps"]


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)


def step(text: str) -> int:
    """The position of the only step that has this text in its command or its action."""
    found = [i for i, s in enumerate(STEPS) if text in s.get("run", "") + s.get("uses", "")]
    assert len(found) == 1, f"{text!r} is in {len(found)} steps"
    return found[0]


def test_git_does_not_track_the_outputs():
    tracked = git("ls-files", "--", *OUTPUTS).stdout.split()
    assert tracked == [], "run: git rm --cached " + " ".join(tracked)


@pytest.mark.parametrize("path", OUTPUTS)
def test_the_root_gitignore_ignores_the_outputs(path):
    # Not reports/.gitignore: the workflow copies reports/ to the site, and `git add` there would skip both files.
    assert git("check-ignore", "-v", "--no-index", path).stdout.startswith(".gitignore:")


def test_the_workflow_builds_the_tracker_before_it_copies_reports():
    assert step("astral-sh/setup-uv@") < step("uv run tools/campaigns/build.py") < step("cp -R reports/. site/")
    assert "--check" not in STEPS[step("uv run tools/campaigns/build.py")]["run"]


@pytest.mark.parametrize("path", ["bench/*/campaign.yaml", "bench/backlog.yaml", "tools/campaigns/**", "tools/reports/pages.yaml",
                                  "tools/reports/page*", "tools/reports/covers.py", "bench/*/*.md", "bench/*/scripts/**",
                                  "tools/scripts/rig-weights.tsv", "tools/scripts/rig-drivers/manifest.tsv"])
def test_a_change_of_an_input_publishes_the_site(path):
    assert path in WORKFLOW[True]["push"]["paths"]  # YAML 1.1 reads the key `on` as True


@pytest.mark.parametrize("path", ["assets/covers/campaigns.svg", "assets/cards/index.png", "assets/fonts/schibsted-grotesk.woff2",
                                  "assets/fonts/report-serif.woff2"])
def test_the_workflow_checks_that_the_site_has_the_files_of_the_frame(path):
    assert f"test -f site/{path}\n" in STEPS[step("test -f site/index.html")]["run"]


@pytest.mark.parametrize("path", OUTPUTS)
def test_the_workflow_checks_that_the_site_has_the_outputs(path):
    assert f"test -f site/{Path(path).name}\n" in STEPS[step("test -f site/index.html")]["run"]
