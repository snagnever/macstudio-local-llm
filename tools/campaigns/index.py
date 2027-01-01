"""Build the JSON index of campaigns and the backlog, and embed it in the page."""

from __future__ import annotations

import re
import json
from datetime import date
from urllib.parse import urlparse

from schema import STATUSES, TOPICS, TRACKS

SCHEMA_VERSION = 1
REPO_URL = "https://github.com/snagnever/macstudio-local-llm"
PLACEHOLDER = "<!-- CAMPAIGNS_JSON -->"


GITHUB_FILE = re.compile(r"^/[^/]+/[^/]+/blob/[^/]+/(.+)$")


def _reference(url: str) -> dict:
    """An external URL, or a file on GitHub. A file on GitHub is a doc, with its path as the label."""
    parsed = urlparse(url)
    if not parsed.scheme:
        path = url.lstrip("/")
        return {"kind": "doc", "label": path, "href": f"{REPO_URL}/blob/main/{path}"}
    file = GITHUB_FILE.match(parsed.path) if parsed.netloc == "github.com" else None
    if file:
        return {"kind": "doc", "label": file.group(1), "href": url}
    return {"kind": "reference", "label": parsed.netloc or url, "href": url}


def _campaign_links(cid: str, links: dict) -> list[dict]:
    blob = f"{REPO_URL}/blob/main/bench/{cid}/"
    tree = f"{REPO_URL}/tree/main/bench/{cid}/"
    out: list[dict] = []
    for rel in links.get("plans") or []:
        out.append({"kind": "plan", "label": rel, "href": blob + rel})
    if links.get("summary"):
        out.append({"kind": "summary", "label": links["summary"],
                    "href": blob + links["summary"]})
    for name in links.get("reports") or []:
        out.append({"kind": "report", "label": name, "href": name})
    for rel in links.get("demos") or []:
        out.append({"kind": "demo", "label": rel, "href": tree + rel})
    for pr in links.get("prs") or []:
        out.append({"kind": "pr", "label": f"#{pr}", "href": f"{REPO_URL}/pull/{pr}"})
    if links.get("branch"):
        out.append({"kind": "branch", "label": links["branch"],
                    "href": f"{REPO_URL}/tree/{links['branch']}"})
    for url in links.get("references") or []:
        out.append(_reference(url))
    return out


def _days(started, finished) -> int | None:
    """Calendar days from started to finished; both the first and the last day count."""
    if not started or not finished:
        return None
    return (date.fromisoformat(finished) - date.fromisoformat(started)).days + 1


def _campaign_entry(c: dict, start: dict) -> dict:
    cid = c.get("id")
    return {
        "id": cid,
        "short_title": c.get("short_title"),
        "title": c.get("title"),
        "status": c.get("status"),
        "track": c.get("track"),
        "topics": list(c.get("topics") or []),
        "created": c.get("created"),
        "started": c.get("started"),
        "finished": c.get("finished"),
        "days": _days(c.get("started"), c.get("finished")),
        "compute_hours": c.get("compute_hours"),
        "tokens_out": c.get("tokens_out"),
        "tokens_in": c.get("tokens_in"),
        "plain_question": c.get("plain_question"),
        "about": c.get("about"),
        "plain_result": c.get("plain_result"),
        "question": c.get("question"),
        "verdict": c.get("verdict"),
        "waiting_for": list(c.get("waiting_for") or []),
        "next_step": c.get("next_step"),
        "readiness": start.get("readiness"),
        "missing": list(start.get("missing") or []),
        "models": list(c.get("models") or []),
        "runtimes": list(c.get("runtimes") or []),
        "compares": list(c.get("compares") or []),
        "machine": c.get("machine"),
        "metrics": list(c.get("metrics") or []),
        "parts": list(c.get("parts") or []),
        "depends_on": list(c.get("depends_on") or []),
        "superseded_by": c.get("superseded_by"),
        "notes": c.get("notes") or "",
        "source": f"bench/{cid}/campaign.yaml",
        "links": _campaign_links(cid, c.get("links") or {}),
    }


def _backlog_entry(b: dict) -> dict:
    return {
        "id": b.get("id"),
        "title": b.get("title"),
        "status": "idea",
        "track": b.get("track"),
        "topics": list(b.get("topics") or []),
        "created": b.get("created"),
        "question": b.get("question"),
        "models": list(b.get("models") or []),
        "runtimes": list(b.get("runtimes") or []),
        "notes": b.get("notes") or "",
        "links": [_reference(u) for u in b.get("references") or []],
    }


def build_index(campaigns: list[dict], backlog: list[dict], next_ids: list[str] = (), starts: dict[str, dict] | None = None) -> dict:
    """`starts`: what readiness.read_all() found for each campaign that waits."""
    starts = starts or {}
    entries = sorted((_campaign_entry(c, starts.get(c.get("id"), {})) for c in campaigns), key=lambda e: e["id"] or "")
    # Stable sort: newest first, ties keep the id order from above.
    entries.sort(key=lambda e: e["finished"] or e["started"] or e["created"] or "",
                 reverse=True)
    return {
        "schema_version": SCHEMA_VERSION,
        "statuses": list(STATUSES),
        "tracks": list(TRACKS),
        "topics": list(TOPICS),
        "next": list(next_ids),  # the live page of the rig reads it
        "campaigns": entries,
        "backlog": [_backlog_entry(b) for b in backlog],
    }


def dump_json(index: dict) -> str:
    return json.dumps(index, indent=2, ensure_ascii=False) + "\n"


def render_html(index: dict, template: str) -> str:
    compact = json.dumps(index, separators=(",", ":"), ensure_ascii=False)
    return template.replace(PLACEHOLDER, compact.replace("<", "\\u003c"))
