"""Say if an open campaign can start: one answer for the campaign tracker and the live page of the rig.

The status and `waiting_for` are written by hand. This module joins them with the check of `campaign.py ready`, which reads
the plan, the scripts and the records of the weights.
"""

from __future__ import annotations

from pathlib import Path

from schema import CLOSED, WAITS

READINESS = {
    "approval": "The user did not approve the campaign yet, or must decide something",
    "preparing": "The user approved it, but a script, an install, a campaign or a part of the plan is missing",
    "ready": "The user approved it, and nothing is missing in the files",
}


def readiness(campaign: dict, missing: list[str]) -> str | None:
    """One of READINESS, or None when the campaign runs, is closed or has no start. `missing`: what `campaign.py ready` lists."""
    status = campaign.get("status")
    if status in CLOSED:
        return None
    if status == "proposed" or "user" in (campaign.get("waiting_for") or []):
        return "approval"
    if status not in WAITS:
        return None
    return "ready" if status == "approved" and not missing else "preparing"


def read_all(root: Path, campaigns: list[dict]) -> dict[str, dict]:
    """{id: {"readiness", "missing"}} of each campaign that waits for its start or for the user."""
    from campaign import missing_for_start  # campaign.py imports build.py, which imports this module

    found = {}
    for one in campaigns:
        missing = missing_for_start(root, one["id"]) if one.get("status") in WAITS else []
        state = readiness(one, missing)
        if state:
            found[one["id"]] = {"readiness": state, "missing": missing}
    return found
