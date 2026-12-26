import re
from pathlib import Path

import yaml

from schema import METRICS, TOPICS, WAITING_FOR, normalize, validate_campaign

REPO = Path(__file__).resolve().parents[3]
SKILL = REPO / ".claude" / "skills" / "campaign-manifest" / "SKILL.md"


def test_filled_example_validates_cleanly():
    text = SKILL.read_text(encoding="utf-8")
    after = text.split("## Filled example", 1)[1]
    block = re.search(r"```yaml\n(.*?)```", after, re.S).group(1)
    raw = yaml.safe_load(block)
    cdir = REPO / "bench" / raw["id"]
    assert cdir.is_dir()
    issues = validate_campaign(normalize(raw), cdir, REPO / "reports",
                               f"bench/{raw['id']}/campaign.yaml")
    assert issues == []


def test_skill_lists_every_topic_with_its_definition():
    rows = dict(re.findall(r"^\| `([a-z-]+)` \| (.+?) \|$", SKILL.read_text(encoding="utf-8"), re.M))
    assert {topic: rows.get(topic) for topic in TOPICS} == TOPICS


def test_skill_lists_every_waiting_value_with_its_definition():
    rows = dict(re.findall(r"^\| `([a-z-]+)` \| (.+?) \|$", SKILL.read_text(encoding="utf-8"), re.M))
    assert {value: rows.get(value) for value in WAITING_FOR} == WAITING_FOR


def test_skill_lists_every_metric_with_its_units_and_definition():
    section = SKILL.read_text(encoding="utf-8").split("\n## Metrics\n", 1)[1].split("\n## ", 1)[0]
    rows = re.findall(r"^\| `([^`]+)` \| ([^|]+) \| (.+?) \|$", section, re.M)
    assert {name: (tuple(units.split(", ")), text) for name, units, text in rows} == METRICS
