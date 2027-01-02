"""The packs, the builds and the runs of plan.md, for the other scripts. Python 3.9 (the rig's)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

CAMPAIGN = Path(__file__).resolve().parents[1]
TOOLS = CAMPAIGN.parents[1] / "tools/bench"
sys.path.insert(0, str(TOOLS))
ENGINES = Path(os.environ.get("ENGINE_ROOT", Path.home() / ".local/opt/qwen38"))
RESULTS, LOGS = CAMPAIGN / "results", CAMPAIGN / "logs"
DRAFT = "models--tlwu--NemoChonk-Nano-95B-A7B-DFlash2/snapshots/9ab9d4aa5aa89e631f4f2e8b640e96e03943abd6"
PACKS = {"gsq": "NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-IQ3_XXS.gguf", "oq": "NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp-a4c320e9"}
PACK_NAMES = {"gsq": "GSQ-RCO IQ3_XXS", "oq": "oQ4e"}
# Stage 2: the arms of each pack, and the comparisons (change, candidate, reference).
CYCLE_ARMS = {"gsq": ("paired", "p1706", "paired-st16"), "oq": ("base", "paired", "p1699")}
CYCLE_PAIRS = {"gsq": (("p1706", "p1706", "paired"), ("st16", "paired-st16", "paired")), "oq": (("paired", "paired", "base"), ("p1699", "p1699", "paired"))}
REFERENCE = {"gsq": "paired", "oq": "base"}
GROUPS = {"gsq": "GSQ-RCO, about 3 bits", "oq": "oQ4e, about 4 bits"}
NAMES = {"base": "Splash 1.9.3, no change", "paired": "experts beside the attention", "p1706": "PR 1706, faster IQ3_S kernel",
         "p1699": "PR 1699, zeros of the MXFP4 experts skipped", "turbo": "Splash-turbo, Neural Engine", "all": "Splash-turbo and the two PRs",
         "st16": "state in BF16"}


def split(arm: str) -> tuple[str, list[str]]:
    """The build and the extra options of an arm such as `paired-st16`."""
    build, _, state = arm.partition("-")
    return build, ["--state-format", "bf16"] if state else []


def home(build: str) -> Path:
    return ENGINES / f"splash-v1.9.3-{build}"


def candidate(pack: str, changes: set[str]) -> str | None:
    """The arm with every change that passed. Each build has the experts beside the attention."""
    if not changes:
        return None
    small = {"gsq": "p1706", "oq": "p1699"}[pack]
    build = {(False, False): "paired", (True, False): small, (False, True): "turbo", (True, True): "all"}[small in changes, "turbo" in changes]
    return build + ("-st16" if "st16" in changes else "")


def label(arm: str) -> str:
    build, state = split(arm)
    return NAMES[build] + (", state in BF16" if state else "")


def side(pack: str, arm: str) -> dict:
    """What the live page shows of a run of decode-profile: no rule reads it. The page does not permit an underscore."""
    return {"group": GROUPS[pack], "name": label(arm).replace("_", " "), **({"reference": True} if arm == REFERENCE[pack] else {})}
