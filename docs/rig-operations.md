# Operate the rig

What runs on the Mac Studio (`mac-studio` on the tailnet), where to see it, and what to do after a restart or a merge.
The rules for agents, such as who may use the rig, are in [AGENTS.md](../AGENTS.md#share-the-rig).

## The web pages

| Page | Address | Use it to | Sign in with |
|---|---|---|---|
| [Model panel](../tools/scripts/rig-panel/README.md) (llama-swap) | <http://mac-studio:4002/ui/> | see, load, change or unload the model of the rig | the key in `~/.config/rig-panel/panel.key` on the rig |
| [Router panel](../tools/scripts/rig-router/README.md#web-panel) (LiteLLM) | `https://mac-studio.<tailnet>.ts.net:4001/ui/` | see the requests and the use of each key, make a key for an app | `admin` and the password in `/var/llm-router/ui.password` (needs `sudo`) |
| [Live page of the campaigns](../tools/scripts/rig-live/README.md) | <http://mac-studio:4003/> | see the campaign that runs: its steps, requests, speeds and memory; replay a finished step | nothing |

The two panels open only on a device of the tailnet. The live page opens on the local network too, and it only reads. Do not open it on
the Mac Studio during a measurement: a browser uses the GPU. An app uses none of them: its address is the router, `http://mac-studio:4000/v1`
([how to connect an app](local-llm-reference.md)).

A person outside of the tailnet can open the live page with a link of their own: [Share the page](../tools/scripts/rig-live/README.md#share-the-page).

## The rig command

`rig` does the work of the model panel from a terminal, in any folder and any worktree. The state is on the rig, and one copy of the
script answers: `tools/scripts/rig.py` of the main checkout on the rig, `~/LocalProjects/local-llms`. The MacBook calls it over
SSH, and the copies in the other worktrees of the rig pass the command to it. So an update of that checkout updates the command
for all.

| Command | Use |
|---|---|
| `rig status` | the model that runs and who started it, the hold, the campaigns, the memory, the embedding service and the router |
| `rig list` | the slots; `*` marks the one that runs |
| `rig load <slot>` | start a slot, for example `flashnext-concise`. The panel stops its running model first |
| `rig unload` | stop the model of the panel |
| `rig hold <campaign>` | reserve the rig for a campaign: stop the model of the panel and lock the panel |
| `rig release <campaign>` | end the reservation, unlock the panel and save [the recordings](#the-recordings-of-the-campaigns). It loads no model |
| `rig save [<campaign>]` | save the recordings of a campaign, or of all of them. It changes no model and no hold |
| `rig pause [--line \| --now]` | lend the rig of the running campaign to a person ([below](#use-the-rig-during-a-campaign)) |
| `rig resume` | give the rig back to that campaign |
| `rig note "<text>"` | show a note of the agent on the live page ([below](#the-notes-of-the-agent)) |
| `rig note --targets` | list what the live page shows now, and the target of each element for a note ([below](#point-at-a-place-of-the-page)) |
| `rig notes`, `rig notes --delete <id>` | list the notes of a campaign with their ids, and delete one or more ([below](#delete-a-note)) |

- `load`, `unload`, `hold` and `resume` ask before they stop a running model. `--yes` answers that question.
- `load` and `unload` refuse to act, also with `--yes`, while a campaign holds the rig or runs, or while a model server runs that
  the panel did not start.
- `hold` refuses while another campaign holds the rig or runs. `release` needs the name of the campaign that holds it, and refuses
  while a campaign runs.
- The queue of another campaign (`tools/bench/run_queue.py`) stops before its next line while a campaign holds the rig. Use the
  name of the folder `bench/<campaign>/` as the name of the hold.
- The hold is the file `~/.local/state/rig-hold.json` on the rig. It stays after a restart of the Mac or of the panel, but the
  lock of the panel does not: run `hold` again with the same name.
- The command is a link. To make it, run this once on each machine, in the main checkout and not in a worktree:
  `ln -s "$PWD/tools/scripts/rig.py" ~/.local/bin/rig`
- On the rig, a shell that is not a login shell does not have `~/.local/bin` in its `PATH`. Write `~/.local/bin/rig` there.
- A worktree from before 2026-12-27 can have a `rig.py` that does not know the hold. Use the link and not that copy.

## Use the rig during a campaign

1. `rig pause` asks the queue to wait after the answer in progress, and it returns when the queue waits. The table has the other ways.
2. Load a model with `rig load <slot>` or in the model panel, and use it. No other campaign can start in this time.
3. `rig resume` stops your model, locks the panel, and the queue goes on. The chip cools down first, as before a phase.

| Command | The queue waits after | The test loses | Time |
|---|---|---|---|
| `rig pause` | the answer in progress. A test that cannot go on ends first | nothing | some minutes for a quality test: 5 to 8 on average, at most 27 in the campaign of 2026-12-30. For a test that cannot go on, as long as the line |
| `rig pause --line` | the line | nothing | as long as the line, often hours for a quality test |
| `rig pause --now` | nothing | the answer in progress, or all of a test that cannot go on | up to 2 minutes, for the stop of the server |

`rig pause` prints what it waits for, and `rig status` and the live page show it too. To change a request that waits, run the command again with
`--line` or `--now`. To go back to the wait for the answer, run `rig resume`, which cancels the request, and then `rig pause`.

- **A test that can go on** is `bench2.py --resume` or `tool_eval.py`: its line runs again and asks only what has no answer
  ([how to write the arm](../tools/bench/README.md#a-quality-test-that-can-be-interrupted)). A speed test cannot go on, so it ends before the pause.
- **Each pause has a record** in the run index of the campaign and in its recordings: when the person asked, the start and the end. The live
  page lists them in "Pauses for a Person".
- **A queue that started with older tools** (before 2026-12-31) waits for the end of its line. `rig pause` says so.
- **To cancel,** run `rig resume` before the queue waits. Ctrl-C ends only the command, not the request.
- **After a restart of the Mac** the queue does not run any more. `rig resume` then shows the command that starts it again.
- **The embedding service** can be off during a campaign. If you start it, stop it before `rig resume`.
- **A queue from before 2026-12-28 cannot pause,** and the command says so. The file `logs/STOP` of the campaign stops it after its
  line. Remove the file and start the queue again to continue.

## The notes of the agent

The agent that runs a campaign tells the persons on the [live page](../tools/scripts/rig-live/README.md) what happens. It works from the rig and from the
MacBook, and the page shows the note in about 1 second:

```bash
rig note "The model does not fit in memory with a context of 128k. The test runs again with 64k."
```

- **When:** the page already shows the tests and their progress, so a note says what the page cannot know: why something happened and what comes next.
  The last column is the place to point at, with [`--at`](#point-at-a-place-of-the-page).

  | Moment | The note says | Point at |
  |---|---|---|
  | The campaign starts, after its first queue starts | what it compares and why | `part:track`, the phases |
  | A test shows something: a speed or the memory changes, an answer is empty or cut, several answers in a row are wrong | what a person sees there, and the cause if the files show it | `chart:writing@23`, `question:12` |
  | A failure or a decision | what happened, and what the agent does now | `phase:<id>` of the test that failed or changes |
  | A long pause between two tests starts | why the pause is long, and what the next test shows | `part:timer` or `part:next` |
  | A person pauses the campaign (`rig pause`) | the results so far, with the number of answers or tests behind them. They are partial, so the note names no winner | `part:test` for a quality test, or `phase:<id>` |
  | A queue ends | what it measured, and what comes next | `phase:<id>` of the phase that it measured |
  | The verdict, before `campaign.py close` | the conclusion with its main number. The face of the agent goes away when the campaign closes | `phase:<id>` of the phase that decided |

  For the results in a pause, read only the files that exist: the person uses the Mac, so run no model and no test.
- **The text** is in English, at most 280 characters, for a person who does not know the project. Name the model or the engine, and do not write "I". Write no
  path, no key and no name of a person: a visitor with a link reads it. The command refuses a text with a key, an internal address, an e-mail address, the name of a tailnet, a home folder
  or a hexadecimal value of 24 characters or more ([what it finds](../tools/scripts/rig-live/README.md#keys-and-private-data)). It does not find the name of a person or a
  place, another path, or a password that is a usual word.
- **The page adds the test and its result** above the note, so the text does not need the name of the phase.
- <a id="point-at-a-place-of-the-page"></a>**A place of the page:** with `--at <target>`, a cursor of the agent goes to that place, marks it, and the note opens beside it.

  ```bash
  rig note --at chart:writing@23 "At 23 minutes, the writing speed drops. From then on, the context has 100k tokens."
  ```

  | Target | It points at | Example |
  |---|---|---|
  | `question:<number>` | a question or a scenario of the test that runs, or of the last one | `question:12` |
  | `chart:<chart>` | the value now in `reading`, `writing` or `memory` | `chart:writing` |
  | `chart:<chart>@<minute>` | the value at that minute of the test, as on the axis. A decimal is possible | `chart:writing@23` |
  | `phase:<id>` | a phase of the campaign that has a test, with its id in the queue file | `phase:speed-b` |
  | `part:<name>` | another element of the page: the timer of a pause, the temperature, the answer that the model writes, a title. `rig note --targets` lists them | `part:timer` |

  - **What is on the page now:** `rig note --targets`. It lists the elements with their targets, the numbers of the questions with the wrong ones, the minutes of the charts and
    the phases. Run it before you point: you do not need a browser, and it sends nothing to the model. A person can close a part in their browser, so the list is what the page
    shows at first.
  - **How often:** point each time that a moment of the table has a place. During a test, look for something to show each time that you check the queue, and send
    1 to 3 notes for each test of more than 30 minutes, with at least 10 minutes between two. A failure does not wait. When nothing is worth a look, send nothing.
  - **Where the numbers are:** the number of a question is `question` in its record. The minute of a chart counts from `started` of the step in `logs/state.json`.
    Only read files: a note is not a reason to send a request to the model or to run a test.
  - Say a cause only when a file shows it. If not, write what the page shows and "The cause is not known."
  - Leave out the target when the note is about the campaign as a whole, or about something that is not on the page.
  - The text must make sense without the cursor: write "In question 12", not "here". The list of the notes and the recordings show only the text.
  - The limits of the text are the same. When the place is not on the page, the note opens with no cursor.
- **The agent** is found by itself for Claude Code, Codex, Qwen Code and OpenCode, from the variable that each one sets for its commands. In another program, or when one
  agent runs inside another, the command asks for the name: `rig note --agent <name> "<text>"`.
- **The campaign** is the one that holds the rig, or the only one that runs. For another one, or after `rig release`: `--campaign <campaign>`. It needs a run index, so send the first note
  after the first queue starts.
- The notes are in `logs/notes.jsonl` of the campaign, and [the recordings](#the-recordings-of-the-campaigns) have a copy.

### Delete a note

```bash
rig notes
```

It lists the notes of the campaign that holds the rig, each with an id of 8 characters. For another campaign, add `--campaign <campaign>`. Then give the id:

```bash
rig notes --delete <id>
```

- It deletes the note from the campaign and from its recording, and prints the text. It cannot be undone. An unknown id deletes nothing.
- An open page loses the note in about 1 second. A person can have read it before: **if the note had a key, replace the key.**
- An older worktree of the same campaign can have the note in its own `logs/notes.jsonl`. If a queue runs there again, the note comes back: delete it again.

## The recordings of the campaigns

The live page plays a finished step from the logs of its campaign. They stay on the rig in `~/.local/share/rig-recordings/<campaign>/`, so
they do not depend on a worktree. The queue copies them there after each step ([what the copy has](../tools/bench/README.md#the-recordings)).

- **Before you remove a worktree of a campaign,** run `rig save <campaign>` and read its answer. `git worktree remove` deletes `logs/` with no
  warning, and nothing makes a recording again. The command is necessary when the campaign ran with tools from before 2026-12-29, or when its files changed after
  the last step, for example after a new grading.
- **Do not write in this folder by hand.** To delete a recording, use the [`rig-disk-cleanup`](../.claude/skills/rig-disk-cleanup/SKILL.md)
  skill: it lists each one as a candidate, and the user chooses.
- **It is not a backup.** The results that a document cites are in git, in `bench/<campaign>/results/`.

## Services and ports

| Port | Service | Starts | Log | Start or stop |
|---|---|---|---|---|
| 4000, 4001 | router and its database | with the Mac | `/var/llm-router/logs/` (needs `sudo`) | `sudo bash install.sh`, `sudo bash install.sh stop` in `tools/scripts/rig-router/` |
| 4002 | model panel | at login | `~/Library/Logs/rig-panel.log` | `bash install.sh`, `bash install.sh stop` in `tools/scripts/rig-panel/` |
| 4003 | [live page](../tools/scripts/rig-live/README.md) | at login | `~/Library/Logs/rig-live.log` | `bash install.sh`, `bash install.sh stop` in `tools/scripts/rig-live/` |
| 4004, on `127.0.0.1` only | the door of the live page for visitors. Each request needs a key | with the live page | the same | [`share.py on`, `share.py off`](../tools/scripts/rig-live/README.md#share-the-page) open and close it to the internet |
| 8589 | [embedding service](../tools/scripts/rig-drivers/README.md#embedding-service) | at login | `~/Library/Logs/rig-embed.log` | `~/rig-drivers/embed-service.sh`, `~/rig-drivers/embed-service.sh stop` |
| 8585 to 8588, 8000 | the model that runs ([port of each slot](../tools/scripts/rig-drivers/README.md)) | **never by itself** | the model panel | the model panel, or a launcher of `~/rig-drivers/` |

## See what runs

`rig status` gives a summary. Four of its lines tell about a campaign, and each one can miss it alone:

| Line | It shows | It does not show |
|---|---|---|
| `hold` | the campaign that reserved the rig, also between two queues | a campaign that did not run `hold` |
| `campaign`, with a process | a script of a campaign that runs now | a campaign between two queues |
| `campaign`, with a manifest | a campaign in `running`, in the worktree on the rig that is on its own branch | a manifest that is out of date, or a branch without a worktree on the rig |
| `index` | the step and the stage of a campaign, from its [run index](../tools/bench/README.md#the-run-index), and a queue that ended without closing | a campaign with tools from before 2026-12-27, or a queue that stopped or finished |

This command lists the models and the services of the owner, and the scripts of a
campaign, also when the checkout on the rig is old. Both change nothing:

```bash
ssh vitor@mac-studio "lsof -nP -iTCP -sTCP:LISTEN | grep -E ':(1234|4002|8000|8080|8484|858[5-9]|8591|11234) '; pgrep -fl 'bench/|scripts/(run-|chain-|queue)|run_queue|with_server'"
```

- No line with a port from 8585 to 8588, 8591, 8000, 8080, 8484 or 11234: no model runs. Campaigns use 8591 for Splash, 8080 for
  llama.cpp and Strata, and 8484 for mlx-dspark.
- The router belongs to another account, so it is not in the list. `curl -s http://127.0.0.1:4000/health/liveliness`, on the
  rig, answers "I'm alive!".
- A campaign with another script name, or between two queues, does not show. Look at the sessions of the Claude app and at the
  [campaign tracker](https://snagnever.github.io/macstudio-local-llm/campaigns.html) too.

## The memory of Docker

**The memory limit of Docker Desktop on the rig is 8 GB (8192 MiB).** The user chose it on 2027-01-01. If a job needs more, such as a large
build, change the limit, and set it back to 8 GB when the job ends.

- **Why:** the virtual machine of Docker takes memory up to its limit, mostly as file cache, and does not give it back to macOS. With a limit
  of 26 GiB it held 24 GB, and its 14 containers used 2.2 GB together (2027-01-01). A model that needs most of the 128 GB then has less.
- **See the limit:** `docker info --format '{{.MemTotal}}'` on the rig gives it in bytes, a little below the setting: about 8.3e9 for 8 GB.
- **Change the limit:** in Docker Desktop, Settings > Resources, set the memory limit and apply it.
- **The change restarts Docker and stops its containers.** That includes the `sharp-search` server of each open Claude session. Ask the user
  first, and do not do it while a measurement runs.

## After a restart of the Mac

1. Log in on the Mac. The panel, the live page and the embedding service start then. The router does not need the login.
2. Load the model, normally `flashnext-concise`: in the model panel, or with `rig load flashnext-concise`.

Until step 2, `any` and `light` go to ChatGPT, and `local` gives an error.

## After a merge

A merge changes nothing on the rig. Update the checkout first: `git -C ~/LocalProjects/local-llms pull --ff-only`. Then run,
in that checkout, only the installer of what changed. `--print` shows the actions of each one and changes nothing.

The [`ship-to-rig`](../.claude/skills/ship-to-rig/SKILL.md) skill does the full path, from the commit to the install: `/ship-to-rig`, with `install`
or `no-install`. With no argument, the agent asks before the install.

| The merge changed | Run on the rig | It stops |
|---|---|---|
| `tools/scripts/rig-drivers/` | `bash tools/scripts/rig-drivers/install.sh`. When the difference that it shows is only the merged change, again with `--replace-scripts`. For the embedding service, then `~/rig-drivers/embed-service.sh` | nothing; the embedding service for some seconds |
| `tools/scripts/rig-panel/` | unload the model in the panel, then `bash tools/scripts/rig-panel/install.sh` | the model that the panel started. It also removes the lock of a hold and does not check it, so wait until no campaign holds the rig |
| `tools/scripts/rig-live/`, or `state.py`, `queue_file.py`, `stats.py`, `energy.py` or `secret_filter.py` of `tools/bench/` | `bash tools/scripts/rig-live/install.sh` | the live page, for some seconds |
| `tools/scripts/rig-router/` | `sudo bash tools/scripts/rig-router/install.sh`, by the owner | the router, for some seconds |

The merge that added `rig save` needs one more step, once: `rig save`, with no name, for the campaigns that ran before it.

## When something fails

| Problem | Cause and solution |
|---|---|
| The name `mac-studio` does not resolve | [tailnet-dns.md](tailnet-dns.md) |
| The IP address gives 404 | the pages answer only to the name `mac-studio` |
| Load fails with "stop the running server first" | a model that a shell started has the port. Stop it in its shell |
| Load fails with exit 69 | another model server runs, for example the one of a campaign. Do not stop it before you ask |
| An app gets ChatGPT and not the local model | no model runs, or a slot that `any` does not use ([order](../tools/scripts/rig-router/README.md)) |
| The router fails after an update | `sudo bash install.sh rollback` in `tools/scripts/rig-router/` |
