# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6"]
# ///
"""Add, change and close campaigns, and rebuild the campaign tracker.

Every command that writes also runs the build. When the build reports an error, the command
restores each file that it changed. The text of `verdict`, `metrics` and `notes` stays manual.
"""

from __future__ import annotations

import argparse
import csv
import re
import shutil
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import build  # noqa: E402
from load import load_all  # noqa: E402
from old_tests import check_campaign, replaced_tests  # noqa: E402
from runtime import last_result, measured  # noqa: E402
from schema import (CAMPAIGN_KEYS, CLOSED, MACHINES, MAX_PLAIN, MAX_PLAIN_ANSWER, MAX_SHORT_TITLE, STATUSES, TOPICS, TRACKS,  # noqa: E402
                    WAITING_FOR, WAITS, _iso, conclusion_missing)

CAMPAIGN_ID = re.compile(r"[a-z0-9][a-z0-9.-]*")
OUTPUTS = ("reports/campaigns.json", "reports/campaigns.html")
STATUS_CHOICES = tuple(s for s in STATUSES if s != "idea")
PLAN = """\
> Current status: see [campaign.yaml](campaign.yaml).

# {title}

**Question:** {question}

**Origin:** TODO (who asked for it and when, or the campaign that led to it)

## Arms

| | TODO: clear name of the arm (`code`) | TODO: clear name of the baseline (`code`) |
|---|---|---|
| Engine and version | TODO | TODO |
| Pack and revision | TODO | TODO |
| Draft or MTP | TODO | TODO |
| Thinking effort | TODO | TODO |
| Runs in this campaign | TODO | TODO (no: link the record, and list each setting that differs) |

- **Only this differs between the arms:** TODO
- **Not in the test, and why:** TODO

## Recommended settings

The maker of the model and the engine recommend these values. Read each source again for this campaign.

| Setting | Value | Source |
|---|---|---|
| Sampling: temperature, top_p, top_k, min_p | TODO | TODO (model card of the maker) |
| Thinking effort | TODO | TODO |
| Engine flags | TODO | TODO (guide of the engine). Write each value that is not the default, and why |

## Measures

Link each test that has a standard ([Tests of the rig](../../docs/rig-tests.md), [Standard benchmarks](../../docs/standard-benchmarks.md)), and
write only what differs from it. Do not copy its rule: a copy stays old when the standard changes.

| Step | Test, with the link to its standard | What differs from the standard, and why | Queue | Rig time |
|---|---|---|---|---|
| Smoke | TODO | TODO | TODO | TODO |
| TODO | TODO | TODO | TODO | TODO |

**Rig time in total:** TODO (and the record that the estimate comes from)

## Reading and rule (fixed before the run)

- **Rule of each standard test:** the one of its link, TODO (and each limit that this campaign changes, with the reason)
- **Statistic:** TODO (McNemar, or the ratio with its 95% interval, from `tools/bench/stats.py`)
- **Noise:** TODO (how much two runs of the same arm differ, and its record). The limit is larger than this noise
- **A run is valid when:** TODO

| Result | Condition | Next step |
|---|---|---|
| TODO | TODO | TODO |
| TODO | any other valid result | TODO |
| `incomplete` | data is missing or not valid | TODO |

## Limits of the test

- TODO (what a win does not prove, and what the campaign does not measure)

## Approvals

| What the user approved | Date | Words of the user |
|---|---|---|
| The design: arms, settings, rule and rig time | TODO | TODO |
| The execution: downloads, installs and hours without the driver | TODO | TODO |

**Not approved:** TODO

## Execution

Compare this section with [AGENTS.md](../../AGENTS.md#share-the-rig) before the first run: the rules
can be newer than this plan. Delete the section when the campaign does not use the rig.

- **Tests compared with the standards again, just before the first run:** TODO (the date, and each difference with its reason)
- **Who runs it:** TODO (long work: a [linked session on the rig](../../AGENTS.md#long-work-on-the-rig-a-desktop-session-on-the-rig-not-a-headless-agent))
- **Before the first queue:** `rig hold {id}`. The embedding service: TODO (stop it when the campaign measures speed)
- **After `rig pause`:** TODO (what the interrupted line loses, and whether it [goes on](../../tools/bench/README.md#a-quality-test-that-can-be-interrupted))
- **[`--live-text`](../../tools/bench/README.md#the-live-text-of-the-answers):** TODO (yes or no, and the reason; no when the campaign measures speed)
- **Stop before the end when:** TODO (for example: the same line fails twice, swap grows by more than 2 GB, wired memory goes over 118 GB)
- **After the last queue, with any result:** `rig release {id}`, start the embedding service if it was stopped, and `rig load flashnext-concise`

## Tasks

- [ ] **1. Scripts and queues**, tested without the rig
- [ ] **2. Smoke**
- [ ] **3. Measures**, and the commit of the results
- [ ] **4. Close:** `results/summary.md`, the weights and `campaign.py close`
"""
DOWNLOAD = re.compile(r"(?:\bhf|huggingface-cli)\s+download\s+([\w.-]+/[\w.-]+)")


class CommandError(Exception):
    """A problem that the user can correct. No file is changed."""


# --- YAML text ---

def dump(data) -> str:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=float("inf"))


def _block(text: str, key: str) -> tuple[int, int] | None:
    """Return the start and the end of a top-level field, with its continuation lines."""
    match = re.search(rf"^{key}:.*\n(?:\n*(?:[ ]|-(?=\s)).*\n)*", text, re.M)
    return match.span() if match else None


def set_field(text: str, key: str, value) -> str:
    """Set one top-level field in the text of a manifest. The other lines stay as they are."""
    if not text.endswith("\n"):
        text += "\n"
    span = _block(text, key)
    if span is None:
        at = 0
        for previous in CAMPAIGN_KEYS[:CAMPAIGN_KEYS.index(key)]:
            block = _block(text, previous)
            at = max(at, block[1]) if block else at
        span = (at, at)
    out = text[:span[0]] + dump({key: value}) + text[span[1]:]
    if yaml.safe_load(out) != {**yaml.safe_load(text), key: value}:
        raise CommandError(f"cannot set {key} without a change to other fields; edit the file by hand")
    return out


def clear_waiting(text: str) -> str:
    """Empty what the campaign waited for. A field that the manifest does not have is not added."""
    for key, empty in (("waiting_for", []), ("next_step", None)):
        if _block(text, key):
            text = set_field(text, key, empty)
    return text


# --- Files ---

def apply(root: Path, changes: dict[Path, str]) -> None:
    """Write the files and rebuild the tracker. Restore everything when the build fails."""
    paths = [*changes, *(root / name for name in OUTPUTS)]
    before = {p: p.read_bytes() if p.is_file() else None for p in paths}
    new_dirs = [p.parent for p in changes if not p.parent.exists()]
    done = False
    try:
        for path, text in changes.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        done = build.main(["--repo-root", str(root)]) == 0
    finally:
        if not done:
            for path, content in before.items():
                if content is not None:
                    path.write_bytes(content)
                else:
                    path.unlink(missing_ok=True)
            for folder in new_dirs:
                shutil.rmtree(folder, ignore_errors=True)
    if not done:
        raise CommandError("the build failed, so no file changed")


def read_manifest(root: Path, cid: str) -> tuple[Path, str, dict]:
    path = root / "bench" / cid / "campaign.yaml"
    if not CAMPAIGN_ID.fullmatch(cid) or not path.is_file():
        raise CommandError(f"bench/{cid}/campaign.yaml does not exist")
    text = path.read_text(encoding="utf-8")
    return path, text, _iso(yaml.safe_load(text))


def read_backlog(root: Path) -> tuple[Path, str, list[dict]]:
    path = root / "bench" / "backlog.yaml"
    text = path.read_text(encoding="utf-8") if path.is_file() else "ideas: []\n"
    return path, text, _iso(yaml.safe_load(text))["ideas"] or []


def without_idea(text: str, idea_id: str) -> str:
    """Remove one item from the text of the backlog."""
    before = yaml.safe_load(text)["ideas"]
    after = [i for i in before if i["id"] != idea_id]
    items = re.split(r"^(?=- )", text, flags=re.M)
    out = "".join(items[:1] + [i for i in items[1:] if yaml.safe_load(i)[0]["id"] != idea_id])
    if not after:
        out = re.sub(r"^ideas:.*$", "ideas: []", items[0], flags=re.M)
    if yaml.safe_load(out)["ideas"] != after:
        raise CommandError(f"cannot remove {idea_id} from bench/backlog.yaml; edit the file by hand")
    return out


def out_of_next(root: Path, cid: str) -> dict[Path, str]:
    """The change of the backlog that takes a campaign out of `next`, or nothing when it is not there."""
    path, text, _ = read_backlog(root)
    before = (yaml.safe_load(text) or {}).get("next") or []
    if cid not in before:
        return {}
    after = [i for i in before if i != cid]
    out = re.sub(rf"^[ ]+-[ ]+['\"]?{re.escape(cid)}['\"]?[ ]*(?:#.*)?\n", "", text, count=1, flags=re.M)
    if not after:
        out = re.sub(r"^next:.*$", "next: []", out, flags=re.M)
    if yaml.safe_load(out) != {**yaml.safe_load(text), "next": after}:
        raise CommandError(f"cannot take {cid} out of `next` in bench/backlog.yaml; edit the file by hand")
    return {path: out}


def testing_weights(root: Path, cid: str) -> list[str]:
    path = root / "tools" / "scripts" / "rig-weights.tsv"
    if not path.is_file():
        return []
    lines = [line for line in path.read_text(encoding="utf-8").splitlines()
             if line.strip() and not line.startswith("#")]
    return [row["path"] for row in csv.DictReader(lines, delimiter="\t", quoting=csv.QUOTE_NONE)
            if row["state"] == "testing" and row["campaign"] == cid]


def recorded_repositories(root: Path) -> set[str]:
    """Every field of the two records of the weights. A repository is one of the fields."""
    scripts = root / "tools" / "scripts"
    return {field for path in (scripts / "rig-weights.tsv", scripts / "rig-drivers" / "manifest.tsv") if path.is_file()
            for line in path.read_text(encoding="utf-8").splitlines() if not line.startswith("#") for field in line.split("\t")}


def missing_for_start(root: Path, cid: str) -> list[str]:
    """What a campaign still needs before its first run. It reads the files only: it does not judge the design."""
    path, _, data = read_manifest(root, cid)
    folder, on_rig, found = path.parent, data.get("machine") != "client", []

    fields = ["models", "machine", *(MAX_PLAIN if on_rig else ())]
    empty = [key for key in fields if not data.get(key)]
    if empty:
        found.append(f"campaign.yaml: empty: {', '.join(empty)}")
    waits = data.get("waiting_for") or []
    found += [f"campaign.yaml: waiting_for has {value}: {WAITING_FOR.get(value, 'unknown value')}" for value in waits
              if value in ("scripts", "install")]
    for other in data.get("depends_on") or []:
        status = read_manifest(root, other)[2].get("status")
        if status not in CLOSED:
            found.append(f"campaign.yaml: depends_on: {other} is {status}, so this campaign cannot start")
        elif "campaign" in waits:
            found.append(f"campaign.yaml: waiting_for has campaign, but {other} is {status}")

    plans = [folder / name for name in (data.get("links") or {}).get("plans") or []]
    texts = {plan: plan.read_text(encoding="utf-8") for plan in plans if plan.is_file()}
    if not texts:
        found.append("campaign.yaml: links.plans has no plan")
    for plan, text in texts.items():
        found += [f"{plan.relative_to(folder)}:{number}: {line.strip()}" for number, line in enumerate(text.splitlines(), 1)
                  if re.search(r"\bTODO\b", line)]
    whole = "\n".join(texts.values())
    if on_rig and texts:
        if not re.search(r"^#+ .*\b(?:Execution|Execução)\b", whole, re.M):
            found.append("plan: no section Execution (`PLAN` in tools/campaigns/campaign.py has it)")
        if "rig hold" not in whole:
            found.append("plan: `rig hold` is not in it (AGENTS.md, \"Share the rig\")")

    scripts = [p for p in sorted((folder / "scripts").rglob("*")) if p.is_file() and "__pycache__" not in p.parts]
    if not scripts:
        found.append("scripts/: no file")
    sources = [whole, *(p.read_text(encoding="utf-8", errors="replace") for p in scripts)]
    downloads = {repository for source in sources for repository in DOWNLOAD.findall(source)}
    found += [f"tools/scripts/rig-weights.tsv: no row for {repository}, which the campaign downloads"
              for repository in sorted(downloads - recorded_repositories(root))]
    found += [f"{i.path.removeprefix(f'bench/{cid}/')}: {i.message}" for i in check_campaign(folder, data, replaced_tests(root))]
    return found


# --- Dates ---

def _result_date(campaign_dir: Path) -> date | None:
    end = last_result(campaign_dir)
    return datetime.fromtimestamp(end).date() if end is not None else None


def _commit_date(campaign_dir: Path) -> date | None:
    """The day of the last commit that added a file to results/."""
    try:
        out = subprocess.run(["git", "log", "-1", "--diff-filter=A", "--format=%cI", "--", "results"],
                             cwd=campaign_dir, capture_output=True, text=True).stdout.strip()
    except OSError:
        return None
    return datetime.fromisoformat(out).astimezone().date() if out else None


def last_activity(campaign_dir: Path, started: date) -> tuple[date, str]:
    """Return the day of the last sign of work and its source."""
    known = [(day, source) for day, source in ((_result_date(campaign_dir), "last timestamp in results/"),
                                               (_commit_date(campaign_dir), "last commit of a new result file"))
             if day is not None and day >= started]
    return max(known, default=(started, "started, no result"))


# --- Commands ---

def cmd_idea(args, root: Path, today: date) -> None:
    path, text, ideas = read_backlog(root)
    item = {"id": args.id, "title": args.title, "track": args.track, "topics": args.topics, "created": today.isoformat(),
            "question": args.question}
    for key in ("models", "runtimes", "references", "notes"):
        if getattr(args, key):
            item[key] = getattr(args, key)
    text = text if text.endswith("\n") else text + "\n"
    apply(root, {path: (text if ideas else re.sub(r"^ideas:.*$", "ideas:", text, flags=re.M)) + dump([item])})


def cmd_new(args, root: Path, today: date) -> None:
    if not CAMPAIGN_ID.fullmatch(args.id):
        raise CommandError(f"{args.id!r} is not valid: use a-z, 0-9, '-' and '.'")
    folder = root / "bench" / args.id
    if folder.exists():
        raise CommandError(f"bench/{args.id}/ exists")

    backlog_path, backlog_text, ideas = read_backlog(root)
    idea = next((i for i in ideas if i["id"] == (args.from_idea or args.id)), None)
    if args.from_idea and idea is None:
        raise CommandError(f"{args.from_idea!r} is not in bench/backlog.yaml")

    def field(key: str, empty=None):
        return getattr(args, key) or (idea or {}).get(key) or empty

    missing = [f"--{key}" for key in ("title", "track", "topics", "question") if not field(key)]
    if missing:
        raise CommandError(f"missing {', '.join(missing)}")
    data = {
        "id": args.id, **({"short_title": args.short_title} if args.short_title else {}),
        "title": field("title"), "status": "proposed", "track": field("track"),
        "topics": field("topics"), "created": today.isoformat(), "started": None, "finished": None,
        **{key: getattr(args, key) for key in MAX_PLAIN if getattr(args, key)}, "question": field("question"), "verdict": "",
        "waiting_for": args.waiting_for or ["scripts"],
        "next_step": args.next_step or "Write the plan and the scripts",
        "models": field("models", []),
        "runtimes": field("runtimes", []),
        **({"compares": args.compares} if args.compares else {}),
        **({"machine": args.machine} if args.machine else {}),
        "metrics": [],
        "links": {"plans": ["plan.md"], "summary": None, "reports": [], "demos": [], "prs": [],
                  "branch": None, "references": field("references", [])},
        "depends_on": [], "superseded_by": None, "parts": [], "notes": field("notes", ""),
    }
    changes = {folder / "plan.md": PLAN.format(id=args.id, title=data["title"], question=data["question"]),
               folder / "campaign.yaml": dump(data)}
    if idea:
        changes[backlog_path] = without_idea(backlog_text, idea["id"])
    apply(root, changes)


def cmd_status(args, root: Path, today: date) -> None:
    path, text, data = read_manifest(root, args.id)
    if args.status in ("done", "abandoned"):
        flag = " --abandoned" if args.status == "abandoned" else ""
        raise CommandError(f"use: campaign.py close {args.id}{flag} --verdict '...'")
    if args.superseded_by and args.status != "superseded":
        raise CommandError("--superseded-by is only for the status superseded")
    text = set_field(text, "status", args.status)
    if args.status in ("running", "blocked"):
        if not data.get("started"):
            text = set_field(text, "started", today.isoformat())
        if data.get("finished"):
            text = set_field(text, "finished", None)
    if args.superseded_by:
        text = set_field(text, "superseded_by", args.superseded_by)
    if args.status in ("running", "superseded"):
        text = clear_waiting(text)
    for key in ("waiting_for", "next_step"):
        if getattr(args, key) is not None:
            text = set_field(text, key, getattr(args, key))
    apply(root, {path: text, **(out_of_next(root, args.id) if args.status not in WAITS else {})})
    if args.status == "approved" and "user" in (yaml.safe_load(text).get("waiting_for") or []):
        print("the campaign still waits for the user; if that is not true, change --waiting-for and --next-step")
    if args.status == "approved":
        for line in missing_for_start(root, args.id):
            print(f"missing before the first run: {line}")


def cmd_ready(args, root: Path, today: date) -> None:
    found = missing_for_start(root, args.id)
    for line in found:
        print(line)
    if found:
        raise CommandError(f"{args.id} is not ready: {len(found)} item(s)")
    print(f"{args.id}: nothing is missing in the files. This command does not judge the design: use the campaign-start skill for that")


def cmd_close(args, root: Path, today: date) -> None:
    path, text, data = read_manifest(root, args.id)
    verdict = args.verdict or data.get("verdict")
    if not verdict:
        raise CommandError("the manifest has no verdict; give it with --verdict")
    finished = args.finished or data.get("finished")
    if not finished and not args.abandoned:
        # Neither date is the end of the last run for certain, so the user of the command decides.
        raise CommandError("give the date of the last run with --finished. "
                           f"Last timestamp in results/: {_result_date(path.parent) or 'none'}. "
                           f"Last commit of a new result file: {_commit_date(path.parent) or 'none'}")

    text = set_field(text, "status", "abandoned" if args.abandoned else "done")
    if finished:
        text = set_field(text, "finished", finished)
    if args.plain_question:
        text = set_field(text, "plain_question", args.plain_question)
    if args.conclusion:
        text = set_field(text, "plain_result", {**(data.get("plain_result") or {}), "answer": args.conclusion})
    missing = [] if args.abandoned else conclusion_missing(yaml.safe_load(text), date.fromisoformat(str(finished)))
    if missing:
        flags = {"plain_question": "--plain-question '...'", "plain_result.answer": "--conclusion '...'"}
        raise CommandError(f"the live page needs {' and '.join(missing)}; give {' and '.join(flags[name] for name in missing)}, "
                           "in words for a person who does not know the project")
    text = measured(clear_waiting(set_field(text, "verdict", verdict)), path.parent)
    apply(root, {path: text, **out_of_next(root, args.id)})

    links = data.get("links") or {}
    empty = [name for name, value in (("metrics", data.get("metrics")),
                                      ("links.summary", links.get("summary")),
                                      ("links.reports", links.get("reports")),
                                      ("links.prs", links.get("prs"))) if not value]
    if empty:
        print(f"empty in the manifest: {', '.join(empty)}")
    for weight in testing_weights(root, args.id):
        print(f"weight still in `testing`: {weight} "
              "(set keep or can-delete in tools/scripts/rig-weights.tsv)")


def cmd_stale(args, root: Path, today: date) -> None:
    campaigns, _, _ = load_all(root)
    found = 0
    for data in campaigns:
        if data.get("status") != "running" or not data.get("started"):
            continue
        day, source = last_activity(root / "bench" / data["id"], date.fromisoformat(data["started"]))
        age = (today - day).days
        if age > args.days:
            found += 1
            print(f"{data['id']}: {age} days ({source}: {day})")
    if found:
        print("Results that are not in this checkout do not count. Look at the rig and at the branch "
              "of the campaign before you close it.")
    else:
        print(f"no campaign in `running` is without a new result for more than {args.days} days")


def _iso_date(value: str) -> str:
    return date.fromisoformat(value).isoformat()


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    top.add_argument("--repo-root", type=Path, default=HERE.parents[1])
    commands = top.add_subparsers(dest="command", required=True)

    def command(name: str, run, text: str) -> argparse.ArgumentParser:
        sub = commands.add_parser(name, help=text, description=text)
        sub.set_defaults(run=run)
        return sub

    def describe(sub: argparse.ArgumentParser, required: bool) -> None:
        sub.add_argument("--title", required=required)
        sub.add_argument("--track", required=required, choices=TRACKS)
        sub.add_argument("--topics", required=required, nargs="+", choices=tuple(TOPICS), metavar="TOPIC",
                         help="1 to 3 of: " + "; ".join(f"{k} ({v})" for k, v in TOPICS.items()))
        sub.add_argument("--question", required=required)
        sub.add_argument("--models", nargs="+")
        sub.add_argument("--runtimes", nargs="+")
        sub.add_argument("--references", nargs="+")
        sub.add_argument("--notes")

    def waiting(sub: argparse.ArgumentParser, default: str) -> None:
        sub.add_argument("--waiting-for", nargs="*", choices=tuple(WAITING_FOR), metavar="VALUE",
                         help="what must happen before the campaign can run: "
                              + "; ".join(f"{k} ({v})" for k, v in WAITING_FOR.items()) + f". {default}")
        sub.add_argument("--next-step", help="the next step, in one sentence")

    idea = command("idea", cmd_idea, "Add an idea to bench/backlog.yaml.")
    idea.add_argument("id")
    describe(idea, required=True)

    new = command("new", cmd_new, "Create bench/<id>/ with plan.md and campaign.yaml.")
    new.add_argument("id")
    new.add_argument("--from-idea", metavar="IDEA",
                     help="copy the fields of this idea and remove it from the backlog; "
                          "an idea with the same id as the campaign is used without this flag")
    describe(new, required=False)
    new.add_argument("--short-title", help=f"the name on the live page, at most {MAX_SHORT_TITLE} characters")
    new.add_argument("--plain-question", help="the question in plain words, the title of the live page, at most "
                                              f"{MAX_PLAIN['plain_question']} characters")
    new.add_argument("--about", help="what the campaign compares, with the names of the models and the engines and no first person, at most "
                                     f"{MAX_PLAIN['about']} characters")
    new.add_argument("--compares", nargs="+", metavar="SIDE",
                     help="the sides that the campaign compares, for the top of the live page: a slot, such as flashnext-concise, "
                          "or 'flashnext-concise on splash-1.9.2' when the engine is different")
    new.add_argument("--machine", choices=MACHINES)
    waiting(new, "Default: scripts")

    status = command("status", cmd_status, "Change the status of a campaign that is not closed.")
    status.add_argument("id")
    status.add_argument("status", choices=STATUS_CHOICES)
    status.add_argument("--superseded-by", metavar="ID")
    waiting(status, "The status blocked needs it. Give no value when nothing is missing")

    ready = command("ready", cmd_ready, "List what the plan, the manifest and the weights still need before the first run. Writes nothing.")
    ready.add_argument("id")

    close = command("close", cmd_close, "Close a campaign and measure its run time and tokens.")
    close.add_argument("id")
    close.add_argument("--verdict", help="default: the verdict in the manifest")
    close.add_argument("--conclusion", help="what the campaign found, in plain words and with no first person: the Conclusion of the live page, at most "
                                            f"{MAX_PLAIN_ANSWER} characters; default: plain_result.answer in the manifest")
    close.add_argument("--plain-question", help="the question in plain words, when the manifest does not have it")
    close.add_argument("--finished", type=_iso_date, metavar="YYYY-MM-DD",
                       help="the date of the last run; default: the date in the manifest")
    close.add_argument("--abandoned", action="store_true", help="set abandoned instead of done")

    stale = command("stale", cmd_stale, "List the campaigns in `running` with no new result.")
    stale.add_argument("--days", type=int, default=3)
    return top


def main(argv: list[str] | None = None, today: date | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        args.run(args, args.repo_root, today or date.today())
    except CommandError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
