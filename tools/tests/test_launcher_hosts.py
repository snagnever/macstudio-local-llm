"""Every model server of the rig listens on 127.0.0.1. `tailscale serve` publishes the port to the tailnet."""
import os
import re
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
SPLASH = [("serve-flashnext-splash.sh", ()), ("rig-drivers/serve-flashnext.sh", ("--text-only",)),
          ("rig-drivers/serve-flashnext-heretic.sh", ()), ("rig-drivers/serve-qwen4-35b.sh", ("base", "--text-only"))]
OTHER = [("serve-flashnext-daily-driver.sh", ()), ("rig-drivers/serve-nemochonk.sh", ("concise",))]


def _command(script, args, tmp_path):
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path)}
    out = subprocess.run(["bash", str(SCRIPTS / script), *args, "--print"], capture_output=True, text=True, env=env)
    assert out.returncode == 0, out.stderr
    return out.stdout


@pytest.mark.parametrize("script,args", SPLASH + OTHER)
def test_server_listens_only_on_the_rig(script, args, tmp_path):
    assert re.findall(r"--host (\S+)", _command(script, args, tmp_path)) == ["127.0.0.1"]


@pytest.mark.parametrize("script,args", SPLASH)
def test_splash_accepts_the_tailnet_name(script, args, tmp_path):
    # Without it, Splash answers 403 to http://mac-studio:8585.
    assert "--allowed-host mac-studio " in _command(script, args, tmp_path)


def test_no_launcher_opens_every_interface():
    found = [p.name for p in SCRIPTS.rglob("serve-*.sh") if "0.0.0.0" in p.read_text()]
    assert found == []
