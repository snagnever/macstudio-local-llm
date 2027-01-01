"""The published list of the campaigns, campaigns.json of the site: the names and the plain words of the campaigns, the ones that run
next and the ones that finished.

The manifests of the rig are in many worktrees, and most of them are old. The site is built again at each merge, so it has the
manifests of `main`. This module reads it only while a page is open, at most each 10 minutes. It sends nothing.
"""
from __future__ import annotations

import json
import re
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


def option(words: list[str], *names: str) -> Optional[str]:
    """The first value of an option in the command of a server."""
    return next((after for word, after in zip(words, words[1:]) if word in names and not after.startswith("-")), None)


def pack_of(value: Optional[str]) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """The name, the repository and the revision of a pack. `value` is a repository or a path, and no part of a path stays except its last one."""
    if not value:
        return None, None, None
    hub = re.search(r"models--([^/]+?)--([^/]+)/snapshots/([0-9a-f]+)", value)
    if hub:
        return hub[2], f"{hub[1]}/{hub[2]}", hub[3]
    if value.startswith(("/", "~", ".")):
        return value.rstrip("/").rsplit("/", 1)[-1], None, None
    return value.rsplit("/", 1)[-1], value, None


def cited(repo: Optional[str], rev: Optional[str]) -> Optional[str]:
    return repo and (f"{repo} @ {rev[:7]}" if rev else repo)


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

    def engine_name(self, engine: Optional[str]) -> Optional[str]:
        """`splash-1.9.2` for a reader: "Splash 1.9.2"."""
        name, _, version = (engine or "").rpartition("-")
        known = (self.technical.get("engines") or {}).get(name)
        return engine and (f"{known['name']} {version}" if isinstance(known, dict) and text(known.get("name")) else engine)

    def compares(self, campaign: Optional[str], sides: Optional[list[str]] = None) -> list[dict]:
        """The sides of a campaign, also the ones that did not run. `sides`: the ones of the worktree, which is newer than the list."""
        found = texts(((self.campaigns or {}).get(campaign) or {}).get("compares")) if sides is None else sides
        split = [side.partition(" on ") for side in found]
        return [{"model": model, "engine": engine or None, "engine_name": self.engine_name(engine or None)} for model, _, engine in split]

    def running(self, campaign: Optional[str], model_id: Optional[str], server: object) -> Optional[dict]:
        """What a server runs: the words of its command, and for the rest the slot with the same weights. It gives no path.
        `server` is None for a step whose tools did not write the command. None when neither of the two is known."""
        words = server if isinstance(server, list) and server and all(isinstance(word, str) for word in server) else []
        models = {key: one for key, one in (self.technical.get("models") or {}).items() if isinstance(one, dict)}
        served = model_id or option(words, "--served-model-name", "--model-id", "--alias")
        slot = models.get(served)
        name, repo, rev = pack_of(option(words, "--model"))
        rev = option(words, "--revision") or rev or pack_of(option(words, "--model-dir"))[2]
        if slot and rev and text(slot.get("rev")) and not rev.startswith(slot["rev"]):
            slot = None  # a trial of other weights with the name of the slot
        if not slot and not name:
            return None
        program = re.findall(r"([A-Za-z][\w.-]*?)-v?(\d[\w.]*)(?=/)", words[0]) if words else []
        engine = "-".join(program[-1]) if program else None
        if not words:
            ran = texts(((self.campaigns or {}).get(campaign) or {}).get("runtimes"))
            engine = ran[0] if len(ran) == 1 else None
        if slot:
            found = {"known": True, **slot, "id": served}
        else:
            repo, _, quant = (repo or "").partition(":")
            found = {"known": False, "id": served, "name": name.partition(":")[0], "repo": repo or None, "rev": rev and rev[:7], "quant": quant or None,
                     "draft": None, "lora": None, "effort": None}
        lora, lora_repo, lora_rev = pack_of(option(words, "--lora"))
        if lora and not (found["lora"] and (not lora_repo or lora_repo in found["lora"])):
            found.update(name=f"{self.plain(models, found)} + {lora} LoRA", lora=cited(lora_repo, lora_rev) or lora)
        elif found["lora"] and not lora and program and program[-1][0] == "splash":  # the command of this engine names each LoRA
            found.update(name=self.plain(models, found), lora=None)
        draft, draft_repo, draft_rev = pack_of(option(words, "--draft-model", "--drafter-id", "--drafter"))
        if draft:
            draft_rev = option(words, "--draft-revision", "--drafter-revision") or draft_rev
            same = [one["draft"] for one in models.values() if draft_repo and draft_repo in (text(one.get("draft")) or "")
                    and (not draft_rev or f"@ {draft_rev[:7]}" in one["draft"])]
            found["draft"] = same[0] if same else cited(draft_repo, draft_rev) or draft
        return {**found, "engine": engine, "engine_name": self.engine_name(engine),
                "effort": option(words, "--default-reasoning-effort") or found.get("effort")}

    @staticmethod
    def plain(models: dict[str, dict], one: dict) -> str:
        """The name of a pack with no LoRA."""
        if not one["lora"]:
            return one["name"]
        same = [other["name"] for other in models.values() if not other.get("lora") and all(other.get(key) == one.get(key) for key in ("repo", "rev", "quant"))]
        return same[0] if same else re.sub(r" \+ .* LoRA$", "", one["name"])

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
                "next_step": text(campaign.get("next_step")), "readiness": text(campaign.get("readiness"))}
