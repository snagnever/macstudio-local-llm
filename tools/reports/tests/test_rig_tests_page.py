"""docs/rig-tests.md lists the tests that are in use in the atlas data, and its links and commands stay valid."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
PAGE = ROOT / "docs/rig-tests.md"
SCRIPTS = (
    "tools/local-llm-bench-m4-32gb/scripts/bench2.py",
    "tools/bench/tool_eval.py",
    "tools/bench/probe/cache_probe.py",
    "tools/bench/probe/chat_client.py",
    "tools/bench/probe/decode_probe.py",
    "tools/bench/probe/longctx_probe.py",
    "tools/bench/probe/refusal_probe.py",
    "tools/bench/probe/tool_loop.py",
    "tools/bench/probe/vision_probe.py",
)


def test_the_page_has_every_test_in_use():
    tests = yaml.safe_load((ROOT / "tools/reports/atlas/rig.yaml").read_text())["tests"]
    in_use = {t["id"] for t in tests if t["state"] in ("standard", "regression")}
    listed = re.findall(r"benchmark-atlas\.html#rig-([a-z0-9-]+)", PAGE.read_text())
    assert sorted(listed) == sorted(in_use)


def test_the_files_of_the_page_exist():
    links = re.findall(r"\]\((?!https?://|#)([^)#]+)", PAGE.read_text())
    assert links
    assert [x for x in links if not (PAGE.parent / x).exists()] == []


def test_the_scripts_have_the_options_of_the_commands():
    block = re.search(r"```bash\n(.*?)```", PAGE.read_text(), re.S)[1]
    block = re.sub(r"(^|\s)# .*", "", block)
    sources = "".join((ROOT / path).read_text() for path in SCRIPTS)
    options = set(re.findall(r"(?<=[ '])--[a-z][a-z0-9-]+", block)) - {"--hardmode"}  # an option of tool-eval-bench itself
    assert len(options) > 20
    assert [o for o in sorted(options) if f'"{o}"' not in sources and f"'{o}'" not in sources] == []
