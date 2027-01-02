#!/usr/bin/env python3
"""See and change the model of the rig from a terminal. Python 3.9 (the rig's) and no dependency.

usage: rig.py status                  the model that runs, who started it, campaigns, memory and services
       rig.py list                    the slots of the model panel; * marks the one that runs
       rig.py load <slot> [--yes]     start a slot. The panel stops its running model first
       rig.py unload [--yes]          stop the model of the panel
       rig.py hold <campaign> [--yes] reserve the rig for a campaign: stop the model of the panel and lock the panel
       rig.py release <campaign>      end the reservation, unlock the panel and save the recordings. It loads no model
       rig.py save [<campaign>]       copy the recordings of the live page out of the worktree. Without a name, of every campaign
       rig.py pause [<campaign>] [--line | --now]   lend the rig of the campaign that runs to a person: its queue waits after the
                                      answer in progress, and the panel is unlocked. A test that cannot go on after an
                                      interruption ends first. --line always waits for the end of the test. --now waits for
                                      nothing: a test that cannot go on runs again from its start later
       rig.py resume [<campaign>] [--yes]  give the rig back: stop the model of the panel, lock it, and the queue goes on
       rig.py note [--agent <name>] [--campaign <campaign>] [--at <target>] "<text>"   show a note of the agent that runs the
                                      campaign on the live page. --at points at a place of the page
       rig.py note --targets [--campaign <campaign>]   list what the live page shows now, with the target of each element for --at
       rig.py notes [--campaign <campaign>]   list the notes of a campaign, each with its id
       rig.py notes --delete <id>... [--campaign <campaign>]   delete notes, from the campaign and from its recording

It is a client of the model panel (rig-panel/), so the page and this command always show the same model, and the slots come
from the config.yaml of the panel. On a machine without the key of the panel, the command runs on the rig over SSH.
On the rig, every copy of this file passes the command to the copy of the main checkout, so an old worktree gets the rules of
today. To try a changed copy there, set RIG_REPO to its checkout.

load and unload refuse to act while a campaign holds the rig or runs, or while a model server runs that the panel did not
start. --yes does not change that: it only answers the question before the running model stops.

Between two queues a campaign has no process, so only the hold shows that it uses the rig. Hold the rig before the first
queue and release it after the last one. A restart of the panel removes its lock: run hold again with the same name.

pause waits until the queue is paused. That takes some minutes when the test can go on after an interruption, and as long as one
line when it cannot; the command says which. After an interruption of the command the request stays: run pause again to wait, or
resume to cancel. The campaign keeps its hold, so no other campaign can start.

save copies the logs that the live page plays to ~/.local/share/rig-recordings/ (tools/bench/recordings.py). The queue does it after
each step, but not with tools from before 2026-12-29. Run it before you remove a worktree: git deletes its logs with no warning.

note adds one line to logs/notes.jsonl of the campaign that holds the rig, or of the only queue that runs. The live page shows it in
about a second, and every person with a link can read it: plain text in English, 280 characters at most. The command knows Claude Code,
Codex, Qwen Code and OpenCode by a variable that each one sets. Another agent gives its name with --agent. So does an agent that another
agent started, because it has the variables of both. A text with a key, an internal address, an e-mail address, the name of a
tailnet, a home folder or a hexadecimal value of 24 characters or more is refused (tools/bench/secret_filter.py).

notes --delete cannot be undone. An open page loses the note in about a second, but a person can have read it: a key that was in a note
must be replaced. Another, older worktree of the campaign can still have the note in its own logs.

note --at makes a cursor of the agent go to one place of the page and mark it. The text must make sense without the cursor. The targets:
  question:<number>                    a question of the test that runs, or of the last one
  chart:<reading|writing|memory>       the value of a chart now. With @<minute>, the value at that minute of the test: chart:writing@23
  phase:<id>                           a phase of the campaign, with its id in the queue file
  part:<name>                          another element of the page, such as part:timer, the time that is left of a pause
note --targets lists the names, and says which ones are on the page now. It writes no note. It asks the service of the page and reads nothing from the model.
The command refuses a target that the run index does not have. It does not know the questions: when the page has no such question, the
note opens with no cursor.

RIG_HOST  default vitor@mac-studio
RIG_REPO  the main checkout on the rig, absolute or from its home folder (default LocalProjects/local-llms)
Exit 64: unknown slot, argument, agent or target; 69: the panel does not answer, another server runs, the load failed, or a copy or a note failed;
     75: a campaign holds the rig or runs, no queue can pause, no campaign gets the note, or nobody said yes; 130: Ctrl-C; 255: no SSH connection.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
import recordings  # noqa: E402
import rig_state  # noqa: E402
import secret_filter  # noqa: E402
import state  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parent / "rig-live"))
import note_targets  # noqa: E402

PANEL = "http://127.0.0.1:4002"
LIVE = "http://127.0.0.1:4003"
KEY_FILE = Path.home() / ".config/rig-panel/panel.key"
HOLD_FILE = rig_state.hold_file()   # run_queue.py reads it too
EMBED, ROUTER = "http://127.0.0.1:8589/v1/models", "http://127.0.0.1:4000/health/liveliness"
# The command lines of a campaign, for pgrep -f: the same pattern as in docs/rig-operations.md, "See what runs".
CAMPAIGN = r"bench/|scripts/(run-|chain-|queue)|run_queue|with_server"
LOAD_TIMEOUT_S = 960            # above healthCheckTimeout of the panel
POLL_S = 2                      # how often pause looks at the run index
AGENTS = {"claude": "CLAUDECODE", "codex": "CODEX_THREAD_ID", "qwen": "QWEN_CODE", "opencode": "OPENCODE"}  # the variable that each one sets
NOTE_MAX, AGENT_MAX = 280, 24   # characters. The live page cuts a longer text
CHARTS = ("reading", "writing", "memory")                   # the charts of the live page that a note can point at.
TARGETS = f"question:<number>, chart:<{'|'.join(CHARTS)}>[@<minute>], phase:<id> or part:<name>"
EXIT_USAGE, EXIT_UNAVAILABLE, EXIT_NOT_NOW = 64, 69, 75


class Stop(Exception):
    def __init__(self, code: int, text: str):
        super().__init__(text)
        self.code = code


def panel(path: str, method: str = "GET", timeout: float = 10) -> tuple[int, str]:
    # Splash answers 403 to a host name that it does not know, and the panel sends it the name of this request.
    request = urllib.request.Request(PANEL + path, method=method, headers={
        "Authorization": f"Bearer {KEY_FILE.read_text().strip()}", "Host": "mac-studio:4002"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            status, body = answer.status, answer.read().decode(errors="replace")
    except urllib.error.HTTPError as error:
        status, body = error.code, error.read().decode(errors="replace")
    except OSError as error:
        raise Stop(EXIT_UNAVAILABLE, f"the model panel does not answer on {PANEL}: {error}") from None
    if status == 401:
        raise Stop(EXIT_UNAVAILABLE, f"the model panel refuses the key in {KEY_FILE} (401)")
    return status, body


def panel_json(path: str) -> dict:
    status, body = panel(path)
    if status != 200:
        raise Stop(EXIT_UNAVAILABLE, f"the model panel gives {status} for {path}")
    return json.loads(body)


def running() -> list[dict]:
    return panel_json("/running")["running"]


def index_lines() -> list[str]:
    """What each campaign does, from its run index (tools/bench/state.py). load and unload do not use it: they look at the
    processes, because a campaign with older tools has no index."""
    lines, now = [], time.time()
    try:
        documents = state.read_all()
    except Exception as error:
        return [f"not readable: {error}"]
    for document in documents:
        try:
            activity = document["activity"]
            if activity["kind"] in state.FINISHED:
                continue
            what, since = activity["kind"], activity["since"]
            if not state.alive(document):
                when = time.strftime("%Y-%m-%d %H:%M", time.localtime(document["updated"]))
                lines.append(f"{document['campaign']}: ended without closing, last change {when}")
                continue
            if what == "step":
                step = next(s for s in document["steps"] if s["id"] == document["current"])
                what, since = f"{step['id']}, {step['stage'] or 'running'}", step["stage_since"] or step["started"]
            lines.append(f"{document['campaign']}: {what}, {int((now - since) // 60)} min")
        except Exception:       # one index of another version must not hide the others
            continue
    return lines


def port_of(model: dict) -> int:
    return int(model["proxy"].rsplit(":", 1)[1])


def outside_ports(models: list[dict]) -> list[int]:
    """The model ports in use that do not belong to a model of the panel."""
    return sorted(set(rig_state.busy_ports()) - {port_of(m) for m in models})


def campaigns() -> list[str]:
    found = subprocess.run(["pgrep", "-fl", CAMPAIGN], capture_output=True, text=True)
    if found.returncode > 1:
        raise Stop(EXIT_UNAVAILABLE, f"pgrep failed: {found.stderr.strip()}")
    return found.stdout.splitlines()


def running_manifests(repo: Path = Path(__file__).resolve().parents[2]) -> list[tuple[str, str]]:
    """(campaign, worktree) of each campaign.yaml in `running`, in every worktree of the repository.

    A worktree has old copies of the manifests of other campaigns, so only the worktree on the branch of the campaign counts.
    """
    done = subprocess.run(["git", "-C", str(repo), "worktree", "list", "--porcelain"], capture_output=True, text=True)
    if done.returncode:
        raise Stop(EXIT_UNAVAILABLE, f"cannot read the manifests: {done.stderr.strip()}")
    found = []
    for block in done.stdout.split("\n\n"):
        folder = re.search(r"^worktree (.+)$", block, re.M)
        branch = re.search(r"^branch refs/heads/(.+)$", block, re.M)
        if not folder or not branch:
            continue
        for path in sorted(Path(folder[1]).glob("bench/*/campaign.yaml")):
            text = path.read_text(encoding="utf-8", errors="replace")
            own = re.search(r"^  branch: *['\"]?([^'\"\s]+)", text, re.M)
            if re.search(r"^status: *running\b", text, re.M) and own and own[1] == branch[1]:
                found.append((path.parent.name, folder[1]))
    return found


def held() -> dict | None:
    return rig_state.held(HOLD_FILE)


def mentions(line: str, campaign: str) -> bool:
    return bool(re.search(rf"(?<![\w.-]){re.escape(campaign)}(?![\w.-])", line))


def queues() -> dict[str, dict]:
    """{campaign: run index} of each queue that runs now, also when it is paused."""
    return {d["campaign"]: d for d in state.read_all() if (d.get("runner") or {}).get("kind") == "queue" and state.alive(d)}


def pause_file(campaign: str) -> Path | None:
    """The request that run_queue.py reads, or None for a campaign without a run index."""
    logs = state.logs_of(campaign)
    return logs / "PAUSE" if logs else None


def requested() -> list[str]:
    return [p.stem for p in sorted(state.registry().glob("*.json")) if (f := pause_file(p.stem)) and f.exists()]


def paused(campaign: str) -> bool:
    """The campaign lends the rig: its queue waits, or is gone and will wait at its next start."""
    file = pause_file(campaign)
    if not file or not file.exists():
        return False
    live = queues().get(campaign)
    if live:
        return live["activity"]["kind"] == "paused"
    return not any(mentions(line, campaign) for line in campaigns())    # a queue whose index is lost can still measure


def answers(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=3) as answer:
            return answer.status == 200
    except OSError:
        return False


def refuse_when_in_use(models: list[dict]) -> None:
    hold = held()
    if hold and paused(hold["campaign"]):
        # The processes do not count here: the queue that waits is one of them.
        others = [name for name, d in queues().items() if name != hold["campaign"] and d["activity"]["kind"] != "paused"]
        if others:
            raise Stop(EXIT_NOT_NOW, "another campaign runs, so the model stays as it is: " + ", ".join(others))
        return refuse_outside_server(models)
    if hold:
        raise Stop(EXIT_NOT_NOW, "a campaign holds the rig, so the model stays as it is: "
                   f"{hold['campaign']}, since {hold['since']}")
    work = campaigns()
    if work:
        raise Stop(EXIT_NOT_NOW, "a campaign runs, so the model stays as it is:\n  " + "\n  ".join(work))
    refuse_outside_server(models)


def refuse_outside_server(models: list[dict]) -> None:
    ports = outside_ports(models)
    if ports:
        raise Stop(EXIT_UNAVAILABLE, "a model server that the panel did not start uses port "
                   + ", ".join(map(str, ports)) + ". Ask who started it, and stop it in its shell")


def confirm(models: list[dict], yes: bool) -> None:
    names = ", ".join(m["model"] for m in models)
    if yes:
        return
    if not sys.stdin.isatty():
        raise Stop(EXIT_NOT_NOW, f"{names} runs, and this stops it. Use --yes to confirm")
    try:
        reply = input(f"{names} runs. This stops it and cuts the requests of the apps. Continue? [y/N] ")
    except EOFError:
        reply = ""
    if reply.strip().lower() not in ("y", "yes"):
        raise Stop(EXIT_NOT_NOW, "nothing was changed")


def status() -> None:
    models = []
    try:
        models = running()
        for m in models:
            print(f"model       {m['model']} ({m['state']}, port {port_of(m)}), started by the panel")
        if not models:
            print("model       the panel runs no model")
    except Stop as error:
        print(f"model       {error}")
    for port in outside_ports(models):
        print(f"model       port {port} is in use by a server that the panel did not report")
    hold = held()
    print(f"hold        {hold['campaign']}, since {hold['since']}" if hold else "hold        none")
    for name in requested():
        print(f"pause       {name}: " + ("paused, a person can use the rig until rig resume" if paused(name)
                                         else f"pause requested, waits for {waits_for(name)}"))
    for line in campaigns() or ["no campaign process now"]:
        print(f"campaign    {line}")
    try:
        for name, folder in running_manifests():
            print(f"campaign    {name} is `running` in its manifest, in {folder}")
    except Stop as error:
        print(f"campaign    {error}")
    memory = rig_state.memory()
    print(f"memory      wired {memory['wired_gb']:.1f} GB, free {memory['free_gb']:.1f} GB, swap {memory['swap_used_gb']:.1f} GB")
    for line in index_lines():
        print(f"index       {line}")
    for name, url in (("embeddings", EMBED), ("router", ROUTER)):
        print(f"{name:<11} {'answers' if answers(url) else 'does not answer'}")


def show_slots() -> None:
    models = panel_json("/v1/models")["data"]
    active = {m["model"] for m in running()}
    width = max((len(m["id"]) for m in models), default=0)
    for m in models:
        print(f"{'*' if m['id'] in active else ' '} {m['id']:<{width}}  {m.get('description', '')}")


def load(slot: str, yes: bool) -> None:
    names = [m["id"] for m in panel_json("/v1/models")["data"]]
    if slot not in names:
        raise Stop(EXIT_USAGE, f"unknown slot: {slot}. The slots are: {', '.join(names)}")
    models = running()
    if any(m["model"] == slot and m["state"] == "ready" for m in models):
        print(f"{slot} runs already")
        return
    refuse_when_in_use(models)
    others = [m for m in models if m["model"] != slot]
    if others:
        confirm(others, yes)
    print(f"loading {slot}...", flush=True)
    # The request of the Load button. Its status says little: Splash has no page there, so a good load gives 404.
    code, body = panel(f"/upstream/{slot}/", timeout=LOAD_TIMEOUT_S)
    now = running()
    if not any(m["model"] == slot and m["state"] == "ready" for m in now):
        state = ", ".join(f"{m['model']} ({m['state']})" for m in now) or "no model"
        raise Stop(EXIT_UNAVAILABLE, f"{slot} did not start ({code}): {body.strip()[:500]}\n"
                   f"The panel runs {state} now. The output of the server is in the panel")
    print(f"{slot} is ready on port {port_of(next(m for m in now if m['model'] == slot))}")


def unload(yes: bool) -> None:
    models = running()
    refuse_when_in_use(models)
    if not models:
        print("the panel runs no model")
        return
    confirm(models, yes)
    for m in models:
        code, body = panel(f"/api/models/unload/{m['model']}", method="POST", timeout=120)
        if code != 200:
            raise Stop(EXIT_UNAVAILABLE, f"{m['model']} did not stop ({code}): {body.strip()[:500]}")
        print(f"{m['model']} is stopped")


def set_lock(locked: bool) -> None:
    # pause also stops the model of the panel, and it answers after the model stopped.
    code, body = panel("/api/models/" + ("pause" if locked else "resume"), method="POST", timeout=120)
    if code != 200:
        raise Stop(EXIT_UNAVAILABLE, f"the panel did not {'lock' if locked else 'unlock'} ({code}): {body.strip()[:500]}")


def write_hold(campaign: str) -> None:
    HOLD_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        with HOLD_FILE.open("x") as f:      # "x": of two holds at the same time, one fails
            json.dump({"campaign": campaign, "since": time.strftime("%Y-%m-%d %H:%M")}, f)
    except FileExistsError:
        raise Stop(EXIT_NOT_NOW, "another campaign took the rig at this moment. Run status") from None


def take_hold(campaign: str, yes: bool) -> None:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", campaign):
        raise Stop(EXIT_USAGE, f"not the name of a campaign: {campaign!r}")
    hold = held()
    if hold and hold["campaign"] != campaign:
        raise Stop(EXIT_NOT_NOW, f"another campaign holds the rig: {hold['campaign']}, since {hold['since']}")
    if campaign in requested():
        raise Stop(EXIT_NOT_NOW, f"a person asked for a pause of {campaign}. rig resume {campaign} ends it")
    models, work = running(), campaigns()
    # A campaign that runs already can hold the rig too. Its server is then not a server of somebody else.
    if work:
        if not any(mentions(line, campaign) for line in work):
            raise Stop(EXIT_NOT_NOW, "another campaign runs:\n  " + "\n  ".join(work))
    else:
        refuse_outside_server(models)
    if models:
        confirm(models, yes)
    if not hold:
        write_hold(campaign)
    try:
        set_lock(True)
    except Stop:
        if not hold:
            HOLD_FILE.unlink()
        raise
    print(f"{campaign} holds the rig. The panel is locked and runs no model. At the end: rig release {campaign}")


def release(campaign: str) -> None:
    hold = held()
    if not hold:
        print("the rig is not held")
        return
    if hold["campaign"] != campaign:
        raise Stop(EXIT_NOT_NOW, f"another campaign holds the rig: {hold['campaign']}, since {hold['since']}")
    work = campaigns()
    if work:
        raise Stop(EXIT_NOT_NOW, "a campaign still runs:\n  " + "\n  ".join(work))
    set_lock(False)
    file = pause_file(campaign)
    if file:
        file.unlink(missing_ok=True)
    HOLD_FILE.unlink()
    print("the rig is free and the panel is unlocked. No model runs: load one with rig load <slot>")
    if state.logs_of(campaign):
        try:
            print(save_one(campaign))
        except Stop as error:       # the rig is free, also without the copy
            print(f"{error}\nTry again with rig save {campaign}, before you remove its worktree")


def save_one(campaign: str) -> str:
    """Copy the recordings of a campaign, and say what the copy has."""
    copy, logs = state.recordings() / campaign, state.logs_of(campaign)
    if not logs or not (logs / "state.json").exists():
        if (copy / "logs/state.json").exists():
            return f"{campaign}: the worktree is gone, and its recordings are in {copy}"
        raise Stop(EXIT_UNAVAILABLE, f"{campaign}: the worktree is gone, and there is no copy of its recordings")
    try:
        steps = recordings.save(logs.parent)
    except (OSError, ValueError) as error:
        raise Stop(EXIT_UNAVAILABLE, f"{campaign}: the recordings are not saved: {error}") from None
    return f"{campaign}: {steps} step{'s' * (steps != 1)} saved in {copy}" if steps else f"{campaign}: no step ended yet"


def save(campaign: str | None) -> None:
    names = [p.stem for p in sorted(state.registry().glob("*.json"))]
    if campaign and campaign not in names:
        raise Stop(EXIT_USAGE, f"no run index of {campaign}. The campaigns are: {', '.join(names) or 'none'}")
    failed = []
    for name in [campaign] if campaign else names:
        try:
            print(save_one(name))
        except Stop as error:
            failed.append(str(error))
    if failed:
        raise Stop(EXIT_UNAVAILABLE, "\n".join(failed))


def the_only(names: list[str], command: str) -> str:
    if len(names) > 1:
        raise Stop(EXIT_USAGE, f"give the name of the campaign: rig {command} <campaign>. There are {', '.join(names)}")
    return names[0]


def hold_for(campaign: str) -> None:
    """The campaign keeps the rig during a pause, also when it did not run hold."""
    hold = held()
    if hold and hold["campaign"] != campaign:
        raise Stop(EXIT_NOT_NOW, f"another campaign holds the rig: {hold['campaign']}, since {hold['since']}")
    if not hold:
        write_hold(campaign)
        print(f"{campaign} did not hold the rig. It does now, until rig release {campaign}")


WAITS = {"soon": "the queue, which has no line now",
         "answer": "the end of the answer in progress",
         "step": "the end of this line, because its test cannot go on after an interruption",
         "older": "the end of this line, because the tools of the queue are older",
         "unknown": "the end of the answer in progress if the test can go on after an interruption, or else the end of this line"}


def waits_for(campaign: str) -> str:
    """What the queue of the campaign does before it pauses, for the person who waits."""
    document, request = queues().get(campaign), state.pause_request(pause_file(campaign).parent)
    if not request:                 # rig resume in another terminal
        return "nothing: the request is gone"
    word = request[0]
    if not document:                # its index is lost, and its process runs
        return "the end of its queue"
    if word == "now":
        return "the interruption of this line"
    point = state.pause_point(document, word)
    text = "the end of this line" if point == "step" and word == "line" else WAITS[point]
    return text + (". rig pause --now interrupts it" if point != "soon" else "")


def pause(campaign: str | None, word: str | None) -> None:
    """`word` is what logs/PAUSE gets (run_queue.py). None: "part", or what an earlier request says."""
    live = queues()
    names = [campaign] if campaign else list(live) or requested()
    if not names:
        raise Stop(EXIT_NOT_NOW, "no queue with a run index runs, so there is nothing to pause. A campaign with older tools "
                   "stops after its line with the file logs/STOP. Run rig status")
    name = the_only(names, "pause")
    file = pause_file(name)
    if not file or not (name in live or file.exists()):
        raise Stop(EXIT_NOT_NOW, f"no queue of {name} runs, so there is nothing to pause")
    if name in live and not live[name]["runner"].get("can_pause"):
        raise Stop(EXIT_NOT_NOW, f"the tools of {name} are older and cannot pause. The file logs/STOP stops the queue after its line")
    hold_for(name)
    if word or not file.exists():
        file.write_text(f"{word or 'part'}\n")
    if not paused(name):
        doing = next((line for line in index_lines() if line.startswith(f"{name}: ")), name)
        print(f"{doing}. Waiting for {waits_for(name)}", flush=True)
        while not paused(name):
            time.sleep(POLL_S)
    set_lock(False)
    print(f"{name} is paused and the panel is unlocked. Load a model with rig load <slot>. At the end: rig resume")
    if not answers(EMBED):
        print("The embedding service does not run. If you start it, stop it again before rig resume")


def resume(campaign: str | None, yes: bool) -> None:
    names = [n for n in requested() if campaign in (None, n)]
    if not names:
        print(f"{campaign or 'no campaign'} is {'not ' if campaign else ''}paused")
        return
    name = the_only(names, "resume")
    file = pause_file(name)
    if not paused(name):
        file.unlink(missing_ok=True)
        print(f"the request is cancelled: {name} was not paused yet, and its queue goes on")
        return
    models = running()
    refuse_outside_server(models)
    if models:
        confirm(models, yes)
    hold_for(name)
    set_lock(True)
    file.unlink(missing_ok=True)
    if name in queues():
        print(f"{name} goes on. The panel is locked, and the GPU cools down before the next line")
        return
    folder = file.parents[1]
    index = next((d for d in state.read_all() if d["campaign"] == name), {})
    queue = (index.get("runner") or {}).get("file") or "<queue file>"
    if (folder / queue).exists() or "/" in queue:
        queue = f"bench/{name}/{queue}"
    print(f"The panel is locked, but the queue of {name} does not run any more. Start it again in {folder.parents[1]}, with the "
          f"options of its plan:\n  python3 tools/bench/run_queue.py --campaign bench/{name} {queue}")


def agent_of(name: str | None) -> str:
    """The agent that signs a note: the name it gives, or the one agent whose variable is set."""
    if name is None:
        found = [agent for agent, sign in AGENTS.items() if os.environ.get(sign)]
        if len(found) != 1:
            raise Stop(EXIT_USAGE, f"{' and '.join(found) + ' can both be' if found else 'no known agent is'} the writer of this note. "
                       "Give the name: rig note --agent <name> \"<text>\"")
        return found[0]
    if not re.fullmatch(rf"\w[\w .-]{{0,{AGENT_MAX - 1}}}", name):
        raise Stop(EXIT_USAGE, f"not the name of an agent, at most {AGENT_MAX} characters: {name!r}")
    known = name.lower() if name.lower() in AGENTS else re.sub(r"[ -]code$", "", name.lower())
    return known if known in AGENTS else name


def note_text(text: str) -> str:
    text = " ".join(text.split())
    if not text:
        raise Stop(EXIT_USAGE, "the note has no text")
    if len(text) > NOTE_MAX:
        raise Stop(EXIT_USAGE, f"the note has {len(text)} characters, and the page shows {NOTE_MAX} at most. Make it shorter")
    if key := secret_filter.find(text, strict=True):
        raise Stop(EXIT_USAGE, f"the note is not sent: it has {key}, and every person with a link reads the page. Write what it is, and not "
                               "its value")
    return text


def target_of(text: str) -> dict:
    """The place of the page that a note points at, as the command gives it: {kind, id}, and `minute` for a chart that has one."""
    kind, _, name = text.partition(":")
    if kind == "question" and re.fullmatch(r"[1-9][0-9]{0,4}", name):
        return {"kind": kind, "id": int(name)}
    if kind == "chart" and (found := re.fullmatch(rf"({'|'.join(CHARTS)})(?:@([0-9]{{1,6}}(?:\.[0-9]{{1,3}})?))?", name)):
        return {"kind": kind, "id": found[1], **({"minute": float(found[2])} if found[2] else {})}
    if kind == "phase" and name or kind == "part" and name in note_targets.ELEMENTS:
        return {"kind": kind, "id": name}
    raise Stop(EXIT_USAGE, f"not a place of the live page: {text!r}. Use {TARGETS}. `rig note --targets` lists them")


def placed(at: dict, document: dict, step: dict, now: float) -> dict:
    """The target as the live page needs it. A question and a point of a chart belong to one try of a test: a test that runs again keeps
    its id, so its start goes with them."""
    if at["kind"] == "part":
        return at
    if at["kind"] == "phase":
        used = {s.get("phase") for s in document["steps"]}
        known = [p["id"] for p in document["phases"] if p["id"] in used]     # the page shows only these
        if at["id"] not in known:
            raise Stop(EXIT_USAGE, f"no phase {at['id']!r}. The phases are: {', '.join(known) or 'none'}")
        return at
    if not step.get("started"):
        raise Stop(EXIT_USAGE, f"no test started, so the page has no {at['kind']}")
    place = {"kind": at["kind"], "id": at["id"], "step": step["id"], "started": step["started"]}
    if at["kind"] == "chart":
        end = step.get("ended") or now
        place["t"] = step["started"] + at["minute"] * 60 if "minute" in at else end
        if place["t"] > end:
            raise Stop(EXIT_USAGE, f"the test has {(end - step['started']) / 60:.1f} minutes, and the target is at {at['minute']:g}")
    return place


def noted_campaign(campaign: str | None) -> str:
    hold = held()
    names = [campaign] if campaign else [hold["campaign"]] if hold else list(queues())
    if not names:
        raise Stop(EXIT_NOT_NOW, "no campaign holds the rig or runs. To use one that ended, give --campaign <campaign>")
    if len(names) > 1:
        raise Stop(EXIT_USAGE, f"give the campaign with --campaign. There are {', '.join(names)}")
    return names[0]


def on_the_page(campaign: str) -> dict | None:
    """What the live page has now: the first message of its stream of events. None: it does not answer."""
    try:
        with urllib.request.urlopen(f"{LIVE}/api/events?{urllib.parse.urlencode({'campaign': campaign})}", timeout=10) as answer:
            for line in answer:
                if line.startswith(b"data: "):
                    return json.loads(line[6:])
    except (OSError, ValueError):
        pass
    return None


def show_targets(campaign: str | None) -> None:
    def table(rows):
        for target, text in rows:
            print(f"  {target:<20} {text}")

    name = noted_campaign(campaign)
    snapshot = on_the_page(name)
    if snapshot:
        now, later = note_targets.lists(snapshot)
        print(f"On the live page of {name} now. Point at one with rig note --at <target> \"<text>\"")
        table(now)
        print("\nNot on the page now. A note that points at one of these opens with no cursor")
        table(later)
        return
    print(f"The live page does not answer on {LIVE}, so this list does not say what it shows now. The forms are {TARGETS}")
    table((f"part:{name}", f"{what}. The page has it {when}") for name, (what, when) in note_targets.ELEMENTS.items())


def note(campaign: str | None, agent: str, text: str, at: dict | None = None) -> None:
    name = noted_campaign(campaign)
    logs = state.logs_of(name)
    if not logs:
        raise Stop(EXIT_NOT_NOW, f"{name} has no run index yet, so the live page does not show it. Send the note after its first queue starts")
    try:
        document = json.loads((logs / "state.json").read_text(encoding="utf-8"))
        step = max((s for s in document["steps"] if s["id"] == document.get("current") or s.get("ended")),
                   key=lambda s: (s["id"] == document.get("current"), s.get("ended") or 0), default={})
        now = time.time()
        line = json.dumps({"t": now, "agent": agent, "text": text, "phase": step.get("phase"),
                           **({"at": placed(at, document, step, now)} if at else {})}, ensure_ascii=False)
        with state.State(logs.parent).locked(), (logs / Path(state.NOTES).name).open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise Stop(EXIT_UNAVAILABLE, f"{name}: the note is not written: {error}") from None
    print(f"the note is on the live page of {name}")


def note_id(line: str) -> str | None:
    """It depends only on the note, so it is the same in the campaign and in its recording. None for a line that is no note."""
    try:
        row = json.loads(line)
        return hashlib.sha256(json.dumps([float(row["t"]), str(row["text"])]).encode()).hexdigest()[:8]
    except (ValueError, KeyError, TypeError):
        return None


def notes(campaign: str | None, delete: list[str]) -> None:
    name = noted_campaign(campaign)
    logs, copy = state.logs_of(name), state.recordings() / name
    places = [folder for folder in (logs and logs.parent, copy) if folder and (folder / "logs").is_dir()]
    found: dict[str, dict] = {}
    try:
        with contextlib.ExitStack() as locks:       # no note comes in, and the queue copies none, while the files change
            for folder in places if delete else ():
                locks.enter_context(state.State(folder).locked())
            files = [folder / state.NOTES for folder in places if (folder / state.NOTES).is_file()]
            texts = {path: path.read_text(encoding="utf-8").splitlines(keepends=True) for path in files}
            for line in (line for lines in texts.values() for line in lines):
                if key := note_id(line):
                    found[key] = json.loads(line)
            unknown = [key for key in delete if key not in found]
            if unknown:
                raise Stop(EXIT_USAGE, f"{name} has no note {', '.join(unknown)}. Nothing is deleted. See the notes with: rig notes --campaign {name}")
            for path, lines in texts.items() if delete else ():
                new = path.with_name(f"{path.name}.{os.getpid()}.part")
                new.write_text("".join(line for line in lines if note_id(line) not in delete), encoding="utf-8")
                os.replace(new, path)       # the live page sees another file and reads all of it again
    except (OSError, ValueError) as error:
        raise Stop(EXIT_UNAVAILABLE, f"{name}: the notes are not {'deleted' if delete else 'readable'}: {error}") from None
    if not found:
        print(f"{name} has no note")
    for key, row in sorted(found.items(), key=lambda one: float(one[1]["t"])):
        if not delete or key in delete:
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(float(row["t"])))
            print(f"{'deleted  ' if delete else ''}{key}  {when}  {row.get('agent') or '-'}  {secret_filter.hide(str(row['text']), strict=True)}")
    if delete:
        print("An open page loses it in about a second. A person can have read it: if it had a key, replace the key")


def main_copy() -> str:
    return os.environ.get("RIG_REPO", "LocalProjects/local-llms") + "/tools/scripts/rig.py"


def on_the_rig(arguments: list[str]) -> int:
    script = main_copy()
    terminal = ["-t"] if sys.stdin.isatty() else []     # for the question of load and unload
    return subprocess.call(["ssh", *terminal, os.environ.get("RIG_HOST", "vitor@mac-studio"),
                            shlex.join(["python3", script, *arguments])])


class Parser(argparse.ArgumentParser):
    def error(self, message: str):
        self.print_usage(sys.stderr)
        self.exit(EXIT_USAGE, f"rig: {message}\n")


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    parser = Parser(prog="rig", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True, parser_class=Parser)
    commands.add_parser("status")
    commands.add_parser("list")
    commands.add_parser("release").add_argument("campaign")
    commands.add_parser("save").add_argument("campaign", nargs="?")
    for name in ("load", "unload", "hold"):
        command = commands.add_parser(name)
        if name != "unload":
            command.add_argument("slot" if name == "load" else "campaign")
        command.add_argument("--yes", action="store_true", help="stop the running model without a question")
    command = commands.add_parser("pause")
    command.add_argument("campaign", nargs="?")
    when = command.add_mutually_exclusive_group()
    when.add_argument("--line", dest="word", action="store_const", const="line", help="wait for the end of the current line")
    when.add_argument("--now", dest="word", action="store_const", const="now", help="interrupt the current line")
    command = commands.add_parser("resume")
    command.add_argument("campaign", nargs="?")
    command.add_argument("--yes", action="store_true", help="stop the running model without a question")
    command = commands.add_parser("note")
    command.add_argument("--agent", help="the name of the agent, when the command does not know it")
    command.add_argument("--campaign", help="default: the campaign that holds the rig")
    command.add_argument("--at", metavar="TARGET", help=f"point at a place of the page: {TARGETS}")
    command.add_argument("--targets", action="store_true", help="write no note: list what the live page shows now, with the target of each element")
    command.add_argument("text", nargs="?")
    command = commands.add_parser("notes")
    command.add_argument("--campaign", help="default: the campaign that holds the rig")
    command.add_argument("--delete", nargs="+", default=[], metavar="ID", help="delete these notes. The list shows the ids")
    args = parser.parse_args(arguments)
    if args.command == "note" and (args.targets == (args.text is not None) or args.targets and args.at is not None):
        print("rig: give a note its text, or use --targets alone to list what it can point at", file=sys.stderr)
        return EXIT_USAGE
    if args.command == "note" and not args.targets:
        try:
            args.text, agent = note_text(args.text), agent_of(args.agent)
            args.at = None if args.at is None else target_of(args.at)
        except Stop as error:
            print(f"rig: {error}", file=sys.stderr)
            return error.code
        if args.agent is None:          # the variables of the agent do not go over SSH
            arguments = ["note", f"--agent={agent}", *arguments[1:]]
        args.agent = agent
    if not KEY_FILE.exists():
        return on_the_rig(arguments)
    main_file = Path.home() / main_copy()       # an absolute RIG_REPO replaces the home folder
    if main_file.exists() and main_file.resolve() != Path(__file__).resolve():
        return subprocess.call([sys.executable, str(main_file), *arguments])
    try:
        if args.command == "status":
            status()
        elif args.command == "list":
            show_slots()
        elif args.command == "load":
            load(args.slot, args.yes)
        elif args.command == "hold":
            take_hold(args.campaign, args.yes)
        elif args.command == "release":
            release(args.campaign)
        elif args.command == "save":
            save(args.campaign)
        elif args.command == "pause":
            pause(args.campaign, args.word)
        elif args.command == "resume":
            resume(args.campaign, args.yes)
        elif args.command == "note" and args.targets:
            show_targets(args.campaign)
        elif args.command == "note":
            note(args.campaign, args.agent, args.text, args.at)
        elif args.command == "notes":
            notes(args.campaign, args.delete)
        else:
            unload(args.yes)
    except Stop as error:
        print(f"rig: {error}", file=sys.stderr)
        return error.code
    except KeyboardInterrupt:
        print(f"rig: interrupted. {'The request to pause stays: rig resume cancels it' if args.command == 'pause' else ''}",
              file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
