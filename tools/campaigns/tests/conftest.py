import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture
def make_campaign(tmp_path):
    """Create bench/c1/ (with plan.md and results/summary.md) and reports/x.html.

    Returns (campaign_dir, reports_dir).
    """

    campaign_dir = tmp_path / "bench" / "c1"
    (campaign_dir / "results").mkdir(parents=True)
    (campaign_dir / "plan.md").write_text("plan\n")
    (campaign_dir / "results" / "summary.md").write_text("summary\n")
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()
    (reports_dir / "x.html").write_text("<html></html>\n")
    return campaign_dir, reports_dir
