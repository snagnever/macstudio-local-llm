"""tools/README.md names every shared script, so a new helper is not lost."""
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
# These directories have a README of their own.
OWN_README = ("tools/bench/", "tools/local-llm-bench-m4-32gb/", "tools/scripts/rig-drivers/", "tools/scripts/rig-live/",
              "tools/scripts/rig-panel/", "tools/scripts/rig-router/")


def tool_scripts():
    files = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "tools"], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout.splitlines()
    return [f for f in files if f.endswith((".py", ".sh")) and "/tests/" not in f]


def test_every_script_is_in_the_readme():
    scripts = [f for f in tool_scripts() if not f.startswith(OWN_README)]
    assert len(scripts) > 15
    text = (ROOT / "tools/README.md").read_text()
    missing = [f for f in scripts if Path(f).name not in text]
    assert not missing, f"add these scripts to tools/README.md: {missing}"
    assert all(d.removeprefix("tools/") in text for d in OWN_README)


@pytest.mark.parametrize("directory", OWN_README)
def test_a_directory_with_its_own_readme_names_its_scripts(directory):
    scripts = [f for f in tool_scripts() if f.startswith(directory)]
    assert scripts
    text = (ROOT / directory / "README.md").read_text()
    missing = [f for f in scripts if Path(f).name not in text]
    assert not missing, f"add these scripts to {directory}README.md: {missing}"
