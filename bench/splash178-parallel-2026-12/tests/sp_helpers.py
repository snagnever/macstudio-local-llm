"""Shared helpers of the splash178-parallel-2026-12 tests."""
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
SCRIPTS = HERE / "scripts"


def clean_env(extra=None):
    drop = ("QWEN38_", "FLASHNEXT_", "MLX_SERVE_", "SPLASH_", "PARALLEL_", "CLAUDE", "ANTHROPIC_")
    env = {k: v for k, v in os.environ.items() if not k.startswith(drop) and k != "CELL"}
    env.update(extra or {})
    return env


def run_arm(cell, arm, ctx="131072", *args):
    env = clean_env({"CELL": cell} if cell is not None else None)
    return subprocess.run(["bash", str(SCRIPTS / "run-arm.sh"), arm, ctx, *args, "--print"], capture_output=True,
                          text=True, env=env)


def show_arm(cell, arm, ctx="131072", *args):
    r = run_arm(cell, arm, ctx, *args)
    assert r.returncode == 0, r.stderr
    return r.stdout


class Queue:
    """queue.sh with every part that touches the rig replaced by a recorder."""

    def __init__(self, tmp_path, lines, arm_body="exit 0"):
        self.tmp, self.logs, self.calls = tmp_path, tmp_path / "logs", tmp_path / "calls.txt"
        (tmp_path / "queue.txt").write_text("\n".join(lines) + "\n")
        self.arm_body(arm_body)
        for name in ("gate", "stop", "start", "guard"):
            (tmp_path / f"{name}.sh").write_text(f'echo "{name}" >> "{self.calls}"\n')

    def arm_body(self, body):
        (self.tmp / "arm.sh").write_text(
            f'echo "arm $CELL $* task=${{FLASHNEXT_CC_TASK:-}}" >> "{self.calls}"\n{body}\n')

    def env(self):
        sh = {k: f"bash {self.tmp}/{v}.sh" for k, v in
              (("RUN_ARM", "arm"), ("GATE", "gate"), ("STOP_USER", "stop"), ("START_USER", "start"), ("GUARD", "guard"))}
        # PORTS is empty: the tests run on the rig too, where the user's server listens on 8585.
        return clean_env(dict(sh, QUEUE_FILE=str(self.tmp / "queue.txt"), LOGS_DIR=str(self.logs), GAP_S="0", PORTS=""))

    def cmd(self, *args):
        return ["bash", str(SCRIPTS / "queue.sh"), *args]

    def run(self, *args):
        return subprocess.run(self.cmd(*args), capture_output=True, text=True, env=self.env(), timeout=60)

    def called(self, what):
        lines = self.calls.read_text().splitlines() if self.calls.exists() else []
        return [x for x in lines if x.split()[0] == what]
