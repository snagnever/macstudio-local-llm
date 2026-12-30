"""The published list of the campaigns, campaigns.json of the site: the names and the plain words of the campaigns, the ones that run
next and the ones that finished.

The manifests of the rig are in many worktrees, and most of them are old. The site is built again at each merge, so it has the
manifests of `main`. This module reads it only while a page is open, at most each 10 minutes. It sends nothing.
"""
from __future__ import annotations

import json
import threading
import time
import urllib.request
from typing import Callable, Optional

SITE = "https://snagnever.github.io/macstudio-local-llm/campaigns.json"
EACH_S = 600.0
TIMEOUT_S = 15
MOST_BYTES = 8_000_000
WAITS = ("proposed", "approved", "blocked")
CLOSED = ("done", "abandoned", "superseded")


def text(value: object) -> Optional[str]:
    return value if isinstance(value, str) and value.strip() else None


def texts(value: object) -> list[str]:
    return [one for one in value if text(one)] if isinstance(value, list) else []


def result_of(campaign: object) -> Optional[dict]:
    """The conclusion of a finished campaign in plain words, and its numbers, if it gives them. The build of the list checked its form."""
    found = campaign.get("plain_result") if isinstance(campaign, dict) else None
    return found if isinstance(found, dict) and text(found.get("answer")) and isinstance(found.get("tests", []), list) else None


class Catalog:
    def __init__(self, url: Optional[str] = None, say: Callable[[str], None] = lambda line: None):
        self.url, self.say = url, say
        self.campaigns: Optional[dict[str, dict]] = None  # None until the first good answer
        self.order: list[str] = []
        self.technical: dict = {}  # the computer, the engines and the packs of the slots, from tools/reports/stacks.yaml
        self.asked, self.error = float("-inf"), ""
        self.reading = threading.Lock()

    def refresh(self) -> None:
        """Ask for the list again when it is old. The answer comes later, in another thread."""
        if not self.url or time.monotonic() - self.asked < EACH_S or not self.reading.acquire(blocking=False):
            return
        self.asked = time.monotonic()
        threading.Thread(target=self.read, name="catalog", daemon=True).start()

    def read(self) -> None:
        try:
            with urllib.request.urlopen(self.url, timeout=TIMEOUT_S) as answer:
                self.use(json.loads(answer.read(MOST_BYTES)))
            self.error = ""
        except Exception as error:  # the last good list stays
            if repr(error) != self.error:
                self.error = repr(error)
                self.say(f"the list of the campaigns is not read: {self.error}")
        finally:
            self.reading.release()

    def use(self, data: dict) -> None:
        campaigns = {c["id"]: c for c in data["campaigns"] if isinstance(c, dict) and text(c.get("id"))}
        technical = data.get("technical")
        self.technical = technical if isinstance(technical, dict) else {}
        self.order, self.campaigns = texts(data.get("next")), campaigns

    def field(self, campaign: Optional[str], key: str) -> Optional[str]:
        return text(((self.campaigns or {}).get(campaign) or {}).get(key))

    def result(self, campaign: Optional[str]) -> Optional[dict]:
        return result_of((self.campaigns or {}).get(campaign))

    def energy_price(self) -> Optional[dict]:
        """The default price of the energy. It is the same for all the campaigns, also for one that has no technical details."""
        price = self.technical.get("energy")
        return price if isinstance(price, dict) else None

    def stack(self, campaign: Optional[str], models: list[str]) -> Optional[dict]:
        """The computer, the engines and the packs of a campaign. `models`: the names that its server reported. An engine is
        `splash-1.9.2` in the manifest. None when the list says neither an engine nor a model."""
        part = lambda key: value if isinstance(value := self.technical.get(key), dict) else {}
        engines: dict[str, dict] = {}
        for runtime in texts(((self.campaigns or {}).get(campaign) or {}).get("runtimes")):
            name, dash, version = runtime.rpartition("-")
            if not dash or not version[:1].isalnum() or not any(c.isdigit() for c in version):
                name, version = runtime, ""
            one = engines.setdefault(name, {"name": name, **(part("engines").get(name) or {}), "versions": []})
            one["versions"] += [version] if version else []
        packs = [{"id": name, **part("models")[name]} for name in models if isinstance(part("models").get(name), dict)]
        if not self.technical or not (engines or packs):
            return None
        return {"computer": part("computer"), "engines": list(engines.values()), "models": packs}

    def finished(self) -> list[dict]:
        """The campaigns that reached their verdict, the newest first."""
        done = [c for c in (self.campaigns or {}).values() if c.get("status") == "done" and text(c.get("finished"))]
        return [{"id": c["id"], "title": text(c.get("title")) or c["id"], "name": text(c.get("short_title")),
                 "question": text(c.get("plain_question")), "finished": c["finished"]}
                for c in sorted(done, key=lambda c: c["finished"], reverse=True)]

    def following(self, gone: set[str]) -> Optional[list[dict]]:
        """The campaigns that wait, in the order of `next`, then the others, the oldest first. `gone`: the ones that the rig already
        started, because the site knows it only after a merge. None when the list was never read."""
        if self.campaigns is None:
            return None
        waits = {name: c for name, c in self.campaigns.items() if c.get("status") in WAITS and name not in gone}
        ordered = [name for name in self.order if name in waits]
        others = sorted((name for name in waits if name not in ordered), key=lambda name: (text(waits[name].get("created")) or "", name))
        return [self.entry(waits[name], place) for place, name in
                [*enumerate(ordered, 1), *((None, name) for name in others)]]

    def entry(self, campaign: dict, place: Optional[int]) -> dict:
        def open_name(name: str) -> Optional[str]:
            other = (self.campaigns or {}).get(name) or {}
            return None if other.get("status") in CLOSED else text(other.get("short_title")) or text(other.get("title")) or name

        waits = texts(campaign.get("waiting_for"))
        after = [open_name(name) for name in texts(campaign.get("depends_on"))] if "campaign" in waits else []
        return {"id": campaign["id"], "title": text(campaign.get("title")) or campaign["id"], "name": text(campaign.get("short_title")),
                "place": place, "waiting_for": waits, "after": [name for name in after if name],
                "next_step": text(campaign.get("next_step"))}
