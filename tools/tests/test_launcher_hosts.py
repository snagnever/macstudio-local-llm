"""The Splash launchers accept the name of the rig. Without --allowed-host, Splash answers 403 to http://mac-studio:8585."""
import os
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
SPLASH = [("serve-flashnext-splash.sh", ()), ("rig-drivers/serve-flashnext.sh", ("--text-only",)),
          ("rig-drivers/serve-flashnext-heretic.sh", ()), ("rig-drivers/serve-qwen4-35b.sh", ("base", "--text-only"))]


@pytest.mark.parametrize("script,args", SPLASH)
def test_splash_accepts_the_tailnet_name(script, args, tmp_path):
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path)}
    out = subprocess.run(["bash", str(SCRIPTS / script), *args, "--print"], capture_output=True, text=True, env=env)
    assert out.returncode == 0, out.stderr
    assert "--host 0.0.0.0 --allowed-host mac-studio " in out.stdout
