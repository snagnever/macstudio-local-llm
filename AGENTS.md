# Repository organization

This is the contract for where things live. Follow it so the layout stays
coherent as work accrues. When a new file doesn't obviously fit, match the
closest rule below rather than inventing a new top-level directory.

## Language of the conversation

Reply in the language the user writes in. When the user writes in Portuguese, answer in Portuguese, including
summaries, questions and proposals. This rule is about the chat only: a file keeps the language its
destination asks for (for example, the published reports and the texts of `tools/reports/pages.yaml` stay in English).

## Top-level map

| Directory | Holds | Not |
|-----------|-------|-----|
| `docs/` | Stable reference: hardware, model cards, the master plan, runtime writeups | Per-run scratch, benchmark output |
| `bench/` | Benchmark **campaigns**: runbook + `campaign.yaml` manifest + driver scripts + distilled results + raw logs; `bench/backlog.yaml` lists ideas without a directory | The tools themselves (those are in `tools/`) |
| `fixes/` | Patches, chat-template overrides, install scripts we apply to make a model/runtime work | General-purpose code |
| `tools/` | The benchmark runner `local-llm-bench-m4-32gb/` + shared helper scripts | Rig-specific orchestration |
| `reports/` | Self-contained Chart.js dashboards (served via GitHub Pages) | Source data |
| `research/` | Cross-model deep-dive analysis notes | Single-campaign runbooks |
| `vendor/` | Unrelated third-party infra kept locally | Anything we author |

## Where does a new file go?

- **A new benchmark run / campaign** → `bench/<campaign>/`. Put the runbook at
  `plan.md` (or `plan-<topic>.md` if the campaign has several), driver `.sh` and
  probe `.py` under `scripts/`, distilled `.jsonl`/summaries under `results/`,
  and raw logs under `logs/`. A campaign is a coherent line of work (a model's
  phase, or a cross-model study like `terminal-bench/` or `degeneration/`), not
  one script. Add `campaign.yaml` in the first commit of the directory. An idea
  without a directory goes in `bench/backlog.yaml`. Start it with the
  [`campaign-start` skill](#start-a-campaign).
- **A test of a model, a quant, an engine or a template** starts at [Tests of the rig](docs/rig-tests.md): which test to run for each
  change, its time and its command. A quality test uses the [standard benchmarks](docs/standard-benchmarks.md): the settings to keep,
  the baseline and the limits.
- **A script that more than one campaign uses** → `tools/`. See
  [Campaigns are self-contained](#campaigns-are-self-contained). Look in [tools/README.md](tools/README.md) first: the script
  can exist. Add a new one to that page.
- **Every result record carries its time and its tokens.** Each record a driver
  script writes to `bench/<campaign>/results/` (one JSON file, or one JSONL
  line) has `wall_start` and `wall_end` in epoch seconds. A record that cannot
  have both has `timestamp` (ISO 8601, written at the end) and `elapsed_s`. A
  record of a model call also has `prompt_tokens` and `completion_tokens`. The
  campaign tracker reads these fields to measure the run time and the tokens
  of the campaign. A record with a duration but no timestamp is counted, but
  two such records that ran in parallel count twice. Do not write one model
  call in two files: its tokens count twice.
- **An artifact a harness run produced** (anything a model wrote while running
  in a coding harness — generated code, SVGs, ad-hoc files) →
  `bench/harness-matrix/`: file under `logs/<harness>/<model>/` plus a verdict
  in `results/<harness>/<model>.md`. Pair naming lives in
  `bench/harness-matrix/plan.md`. Never leave these in the repo root.
- **Commit small benchmark artifacts.** Model-generated **SVGs are tracked in
  every campaign, at any depth under `logs/`** — they are small, verifiable
  outputs that the verdicts cite, and re-running the harness does not reproduce
  them. Everything else under `logs/` (transcripts, traces, run dirs) stays
  gitignored. For a small artifact that is *not* an SVG, put it under
  `bench/<campaign>/results/`, which is tracked, instead of adding a new
  gitignore exception. Never `git add -f` a file into `logs/`.
- **A new model card** → `docs/models/<model>.md` (flat file). When that model
  accumulates investigation writeups, **promote it to a folder**:
  `docs/models/<model>/` where `README.md` is the card and each writeup sits
  beside it with the redundant model prefix stripped
  (`deepseek-v4-flash-metal-oom-investigation.md` → `metal-oom-investigation.md`).
- **An investigation / incident writeup** → next to its model
  (`docs/models/<model>/`), or `docs/mlx-lm/` if it's about the runtime rather
  than one model.
- **A fix** (patch, chat-template override, install script) → `fixes/mlx-lm/`
  for runtime patches, `fixes/<model>/` for model-specific overrides.
- **A dashboard** → `reports/` (keep it self-contained; it may be published).
  **Every page of `reports/` has the common frame and an entry in `tools/reports/pages.yaml`**, in the same change.
  `tools/reports/page.py` writes the site bar, the cover, the title, the contents, the metadata for social links and
  the index of the published site, `https://snagnever.github.io/macstudio-local-llm/`, from that file. For a new page:
  1. Write only the content, as [Create a page](reports/README.md#create-a-page) tells. Do not write a title, a bar, a theme button
     or a list of contents. Do not copy the style sheet of another page.
  2. Add the entry, with `frame: full`, the category, the title, the summary and the date. The page and the index show the same title. The text is in English.
  3. Run `uv run tools/reports/page.py --cards`. It writes the frame, the cover and the index, and draws the social image.

  The charts use the inks of the covers: `s1` to `s3` are three models, `c1` to `c8` are all other series ([Colours](reports/README.md#colours)). Do not
  write a colour in a page.

  Do not edit `reports/index.html`, a file of `reports/assets/covers/` or `reports/assets/cards/`, or the text between the
  `page-*` markers of a page by hand. When the content of a page changes, change its `date`
  and read its `summary` again: correct it in the same change if a fact in it changed ([steps](reports/README.md#change-a-published-page)).
  When a report replaces an older one, update the page and the entry of the older one instead of adding a second page.
- **Write and review every page of `reports/` with the `report-writing` skill** (`.claude/skills/report-writing/`): the order of a
  story, the words for a reader from outside, the charts and what to do with a score that was graded again.
  For a full review, with an impartial opinion and a rewrite that the user edits in a private artifact, follow its
  [full-review.md](.claude/skills/report-writing/full-review.md). The page changes only after the user says that the text is ready.
  Before a new lead or conclusion, ask the user for their own words. After a draft, check its numbers and its changes with `check_draft.py`
  ([draft-checks.md](.claude/skills/report-writing/draft-checks.md)).
- **Every report ends with its full stack.** See [Reports: thinking effort and full stack](#reports-thinking-effort-and-full-stack).
- **A cross-model analysis note** → `research/`.

**Real-world performance data source.** Beyond the controlled benchmarks, the
local opencode usage database (`~/.local/share/opencode/opencode.db`) is a
possible source of **observed** per-model and per-provider performance — TPS,
TTFT, prefill, context size, cache hit, cost — from day-to-day use.
`reports/opencode-metrics.html` visualizes it (built by
`tools/opencode_metrics.py` + `tools/build_opencode_metrics.sh`). It is
uncontrolled field usage, so treat it as a trend, not a clean benchmark; see
`reports/README.md` for the metric definitions and caveats.

## Campaigns are self-contained

- **A campaign runs only its own scripts and the shared tools in `tools/`.** It never runs, sources or imports a script
  of another campaign. It may read the `results/` of another campaign.
- **A new campaign on the rig uses [tools/bench/](tools/bench/README.md)** for the server, the queue, the memory samples and
  the speed probe. Its README tells how to write the arms.
- **Give each phase of the queue a title** (`#: <phase> | <title>`), and keep the output paths of `with_server.py`. The run index,
  `logs/state.json`, then shows what the campaign does and where its data is, with no code of the campaign.
- **The queue records the sensors of the Mac** (`macmon`, every 5 s) also during the tests, for the live page. Their cost in a test of speed is not
  measured: `run_queue.py --no-sensors` turns them off ([limits](tools/bench/README.md#a-pause-between-two-tests)). They also give the
  energy of each answer, `energy_wh` ([how](tools/bench/README.md#the-energy-of-each-answer)), so a quality test needs them.
- **Give a quality test `bench2.py --resume` and a folder with a fixed name.** A person can then take the rig with
  `rig pause` after the answer in progress, and the test loses nothing ([example](tools/bench/README.md#a-quality-test-that-can-be-interrupted)).
- **A quality test can show its text live, with `with_server.py --live-text`.** The live page then has the question, the thinking and the
  answer while the model writes them, and then the check of the answer with the reason of a wrong one. Its recording plays them again. Do not use it when the
  campaign measures speed ([use and limits](tools/bench/README.md#the-live-text-of-the-answers)).
- **Promote on the second use.** When a second campaign needs a script, move the mechanism to `tools/` with its tests,
  in the same PR. The arms and the settings stay in each campaign. Do not copy the script.
- **Record the version.** A campaign records the commit of the shared tools that it ran; `tools/bench/with_server.py` does it. To reproduce a closed campaign,
  check out that commit.
- **Closed campaigns are frozen.** Do not migrate them. The scripts that they already share, such as `run-candidate.sh`,
  stay where they are and get no new arms.
- **When only closed campaigns use a script,** the promotion makes a new version in `tools/` and leaves the old file as it is.
  This is the one permitted copy. Fix a bug in `tools/` only, and compare new results with old ones with care: the two
  versions can differ.

`tools/ci/self_contained.py` checks the first rule in the CI. The uses that are older than the rule are in
`tools/ci/campaign_exceptions.txt`. That list only shrinks: do not add a line for a new campaign.

On a pull request and on a push to `main`, the CI runs the suites of `tools/` and the suites of the campaigns that the
change can reach. A change in `tools/` reaches every campaign that is not closed. The slow suite `tools/bench/tests` runs
only when a path of `INPUTS` in `tools/ci/run_tests.py` changes: when a test there reads a new path outside `tools/bench/`,
add the path. Every night, the CI runs every suite.
To run every suite by hand, start the `tests` workflow on GitHub (`gh workflow run tests`).

- **Run a whole suite only with `tools/ci/run_tests.py`.** It limits the large suites that run at the same time on the Mac.
  Use `pytest` directly only for the test file that you are changing. This rule goes in the brief of each subagent too.

## Campaign lifecycle

The status of a campaign lives in its `bench/<campaign>/campaign.yaml`.
The [campaign tracker](https://snagnever.github.io/macstudio-local-llm/campaigns.html) shows every campaign and idea.
Keep it current in the same change as the work, at each of these steps:

| Step | Update |
| --- | --- |
| Propose a campaign or a test (in a chat answer you commit, a research note, a "suggested tests" list, or a `plan.md` of another campaign) | Add an item to `bench/backlog.yaml` |
| Create `bench/<campaign>/` | Add `campaign.yaml` with `status: proposed`; delete its backlog item, if any |
| Approve a campaign | Set `status: approved` and merge it into `main` before anything starts on the rig ([why](#start-a-campaign)) |
| Start or block a campaign | Change `status` in `campaign.yaml` |
| Finish or drop a campaign | Set `done` or `abandoned`, with `verdict`, `metrics`, `links`, `compute_hours` and the token counts. Set the state of its [weights on the rig](#weights-on-the-rig-folders-and-record) |

- Update the manifest in the same PR that changes the status.
- **Close a campaign when its last run ends.** Set `done` or `abandoned` in the PR that commits the last results.
  `running` means that a run is in progress or that an approved run is still to start.
- A pending decision or vote of the user does not keep a campaign in `running`. Close it and list the open item in `notes`.
- A stage that will not run does not keep it in `running` either. Write the cancelled stage and the reason in `notes`. If the
  stage is still worth a test, add it to `bench/backlog.yaml`.
- `finished` is the date of the last run, not the date of the PR that closes the campaign.
- Give each campaign and idea 1 to 3 `topics` (what it studies). The closed list is in the `campaign-manifest` skill.
- Name each entry of `metrics` with the closed list in the `campaign-manifest` skill. A measure of one campaign only has
  `one_off: true`. The build warns about any other name.
- A campaign in `proposed`, `approved` or `blocked` says what it waits for in `waiting_for` and `next_step`. Use the value `user`
  when it needs an approval or a choice of the user: the tracker lists it under "Waiting for you".
- **What is ready to start** is calculated, not written: `readiness` joins the status, `waiting_for` and the check of `campaign.py ready`. The tracker and
  the live page show the same answer ([rules](.claude/skills/campaign-manifest/SKILL.md#readiness)). A `proposed` campaign always waits for the user.
- Give each campaign a `short_title` of at most 40 characters. The live page of the rig shows it in place of the long title.
- Give a campaign that runs on the rig a `plain_question` and an `about`: the live page starts with them, and a person with a link does not know the
  project. The rules are in [The words of a campaign](tools/scripts/rig-live/README.md#the-words-of-a-campaign). To close it, give its
  conclusion too, with `close --conclusion`: the page shows it first in the final result. From 2026-12-29, the build fails when a `done` campaign of the rig
  has no `plain_question` or no conclusion.
- Give a campaign that compares models or engines the list `compares`, with its sides: slots such as `flashnext-concise`, or
  `flashnext-concise on splash-1.9.2`. The live page shows who competes at its top, also before a side runs.
- The list `next` in `bench/backlog.yaml` has the order of the campaigns that run next, and the list of all campaigns on the live page shows it. Only the user decides
  the order. `status` and `close` remove a campaign from the list when it no longer waits.
- Use `uv run tools/campaigns/campaign.py` for these steps: `idea`, `new`, `ready`, `status`, `close` and `stale`. Each command that
  writes also validates the manifests and rebuilds the tracker.
- When you close a campaign, `close` sets the status, the dates, `compute_hours`, `tokens_out` and `tokens_in`. Fill
  `metrics`, `links` and `notes` by hand. The build warns when a campaign that finished on or after 2026-12-15 has no
  `compute_hours`.
- `stale` lists the campaigns in `running` with no new result for more than 3 days. Close them, or say in `notes` why they wait.
- After an edit by hand, run `uv run tools/campaigns/build.py`. It validates the manifests and writes
  `reports/campaigns.json` and `reports/campaigns.html`.
- **Do not commit these two files.** Git ignores them, and the publish workflow builds them for the site. When a merge
  shows a modify/delete conflict in them, run `git rm reports/campaigns.json reports/campaigns.html`.
- The CI check `.github/workflows/tests.yml` fails when a manifest is invalid.

The `campaign-manifest` skill has the fields and the step-by-step recipes.

### Start a campaign

The `campaign-start` skill (`.claude/skills/campaign-start/`) has the steps from the request to the first run, the design card and the brief
for the session on the rig. Other documents have only the details of one step.

- **The rig starts after the user says yes to the design card.** An order to run a campaign is not a yes to arms, a rule and a time that the
  user did not see.
- **The approval goes to `main` at once,** in a small pull request with the manifest, the plan and the rows of the weights, before a download or a session
  starts on the rig. Until the first queue, the tracker and the live page read the status only on `main`: an approval in a branch shows as
  "Waiting for you".
- **Use the settings that the maker of the model and the engine recommend:** the sampling, the thinking effort and the engine flags. Write the
  source of each value in the plan, and read it again for each campaign. Write each value that is not the recommended one, and why.
- **Open [Standard benchmarks](docs/standard-benchmarks.md) and [Tests of the rig](docs/rig-tests.md) two times: before you write or change a
  plan, and again before the first run.** Compare each test and each limit of the plan with them. A standard can change between the two moments.
  When one differs with no reason in the plan, correct the plan and show the change to the user before the run.
- **Before the first run,** `campaign.py ready <id>` lists each TODO of the plan, the empty fields, a dependency that is open or closed, and a
  download with no row in `rig-weights.tsv`. `campaign.py status <id> approved` shows the same list. It does not judge the design.

## The results boundary (important)

The results of a campaign live in `bench/<campaign>/results/`, and nowhere else. The driver scripts of the campaign
are in the same directory. A `bench/<campaign>/scripts/` driver typically invokes the runner in
`tools/local-llm-bench-m4-32gb/`.

The `results/` and `benchmarks/runs/` directories of that runner are the record of the campaigns until July 2026. The
model cards cite them, so do not move or change them, and do not add new results there.

## Benchmark outputs policy

Benchmark *results* are irreplaceable measurements, not regenerable artifacts —
runs take hours on the rig and quant/runtime versions drift, so a rerun won't
reproduce them. Therefore:

- **Track** distilled outputs — scores, verdict/telemetry JSONLs, small
  summaries; anything a doc cites (guideline **≤ ~1 MB per file**) — under
  `bench/<campaign>/results/`.
- **Track the per-question answers of every graded run**, not only its summary.
  For `bench2.py` this is the `benchmarks/runs/<bench>_<model>_<stamp>.jsonl`
  file (one row per question, with `raw_response`), typically 0.1–1 MB. Commit
  it under `bench/<campaign>/results/` next to the `_summary.json`: git ignores
  new files in the `benchmarks/runs/` of the runner. A grader bug can only be fixed after the fact
  if the answers exist: four published LiveCodeBench scores could not be
  regraded in [`bench/lcb-regrade-2026-10/`](bench/lcb-regrade-2026-10/plan.md)
  because only their summaries were committed. To grade LiveCodeBench answers again, use
  `tools/local-llm-bench-m4-32gb/scripts/lcb_regrade.py`. A file over ~1 MB still goes in;
  note its size in the commit message.
- **Ignore** raw outputs — transcripts, `*.log`, run dirs, `*.gputrace` — under
  `bench/<campaign>/logs/`. The `bench/**/logs/` gitignore rule covers this. The logs that the live page plays
  have a [copy on the rig](#recordings-save-them-before-a-worktree-goes).

The failure mode this guards against is committing the bulky raw layer: git
never forgets, and a few full-transcript JSONLs would permanently bloat every
clone.

A third class sits alongside raw and small: a runnable demo app the model
wrote, published on the site. It must be tracked, and it is a directory, not
one file.

| Class | Example | Location | Tracked |
| --- | --- | --- | --- |
| Raw run output | transcripts, traces, `*.log`, run dirs | `bench/<campaign>/logs/` | no |
| Small artifact | a model-generated SVG | `logs/` (SVG only) or `results/` | yes |
| Runnable artifact | a demo app the model wrote, published on the site | `bench/<campaign>/demos/<arm>/` | yes, source only |

Rules for `demos/`:

- It holds **source**, never `node_modules`, `dist` or `.git`. The site builds
  it.
- It is the artifact as the model produced it. Hosting fixes happen at publish
  time and are listed in the campaign's `plan.md`.
- A campaign gets a `demos/` directory only when its artifacts are published.

`reports/` plus the built demos are assembled and pushed to the `gh-pages`
branch by `.github/workflows/publish-pages.yml`, which serves
`https://snagnever.github.io/macstudio-local-llm/`. The
workflow rebuilds the demos only when `demos/`, `tools/publish/` or the workflow
itself changes; otherwise it copies them from `gh-pages`. To force a rebuild, run
it by hand with `rebuild_demos`.

## Two machines: rig and client

Work in this repo spans two machines. The **Mac Studio** (rig, `mac-studio` on
Tailscale / `100.110.87.118`, 128 GB) serves the models and runs the benchmark
campaigns. The **MacBook** (client) runs the coding harnesses and drives the rig.

An agent on the MacBook reaches the rig shell over **SSH on the tailnet**:

```bash
ssh vitor@mac-studio '<command>'
```

Passwordless SSH is set up: an ed25519 key on the MacBook (`~/.ssh/id_ed25519`),
its public half in the rig's `~/.ssh/authorized_keys`. Remote Login is on on the
rig. Reproduce it, if lost, with `ssh-keygen -t ed25519` on the MacBook then
`ssh-copy-id vitor@mac-studio`. Confirm with `ssh -o BatchMode=yes vitor@mac-studio hostname`
(prints `macstudio`).

Use this to start, stop and query the runtimes on the rig from the MacBook.
[docs/rig-operations.md](docs/rig-operations.md) lists the services, the ports and the panels. The
rig serves one model at a time — 128 GB does not hold two 27B-class models at
once — so switching model means stopping one runtime and starting another. The
runtimes bind `0.0.0.0`, so their OpenAI (`/v1/chat/completions`) and Anthropic
(`/v1/messages`) endpoints are reachable at `http://mac-studio:<port>` over the
tailnet. Always confirm the live `model-id` with `curl http://mac-studio:<port>/v1/models`
before pointing a harness at it; the port and quant change as arms come and go.

### Share the rig

The rig has one GPU and one large model at a time, and several sessions use it. These rules hold for a campaign, a test
and a change of model.

- **Use the command `rig`, not the copy of a worktree.** It is `~/.local/bin/rig` on both machines, and it works in any
  folder. An old worktree has an old `tools/scripts/rig.py`, or none.
- **Look before you use it.** Run `rig status`; the longer check is in
  [See what runs](docs/rig-operations.md#see-what-runs). Look at the other sessions of the Claude app too. **"No campaign
  process now" does not mean that the rig is free:** between two queues a campaign has no process. Read the `hold` line and the
  manifests in `running` of the same output, and say "no campaign" only when all of them and the sessions agree.
- **Change the model with [`rig`](docs/rig-operations.md#the-rig-command)** (`list`, `load <slot>`, `unload`) or with the model panel,
  not with a launcher in a shell: the panel does not show a model that a shell started. An agent uses `--yes` only after the
  user approved the stop of the model that runs.
- **To follow a campaign, open the [live page](tools/scripts/rig-live/README.md),** `http://mac-studio:4003/`, on another device and never on the
  Mac Studio itself: a browser uses the GPU that the campaign measures.
- **The agent that runs a campaign writes notes for the live page** with `rig note "<text>"`: at the start, after each failure or decision, in a
  pause for a person (the results so far), at the end of each queue, and with the verdict before the campaign closes.
  Give a note a place with `--at` each time that there is one: a question, a minute of a chart, a phase or another element, such as the timer of a pause. `rig note --targets` lists what the page shows now. In a test of more than 30 minutes, also send 1 to 3 notes about something that a person can see ([when and where](docs/rig-operations.md#the-notes-of-the-agent)). The text is in English, for a reader from outside ([rules](docs/rig-operations.md#the-notes-of-the-agent)).
- **To show the live page to a person outside of the tailnet,** use [`share.py`](tools/scripts/rig-live/README.md#share-the-page). Only the user
  decides who gets a link and when the page is open to the internet. A link has a key and the tailnet name: never write one in the repository.
- **While a measurement runs, do not change what runs on the rig:** load or stop no model, run no build, and send no
  request to its model. This holds for a quality run too, because its records have times. To read a file is fine. So are the update of the main checkout on
  the rig and the install of the live page, which stops only that page for some seconds.
- **Do not stop a model or a process that you did not start.** Ask the user. The model that runs can be the daily driver or a
  part of a measurement.
- **When the user wants the rig during a campaign, run `rig pause`.** The queue waits after the answer in progress, keeps the hold and
  unlocks the panel. A test that cannot go on, such as a speed test, ends first, and the command says so: tell the user how long that can take.
  `--line` always waits for the end of the line. `--now` interrupts it, and it runs again later: ask first.
  Run `rig resume` only when the user says that they finished ([how it works](docs/rig-operations.md#use-the-rig-during-a-campaign)).
  Do not pause a campaign for your own work: ask its session or the user.
- **A paused queue of your campaign is not a failure.** `rig status` shows the pause. Leave the queue, the hold and the model of the
  person as they are, start nothing, and wait: the queue goes on after `rig resume`.
- **Give the rig back as you found it:** the same slot on the same port and no other model. Say the new process number, because a
  campaign that compares runs must record the change.
- **Docker on the rig has a memory limit of 8 GB.** If your work changed the limit, set it back to 8 GB at the end. The change restarts Docker,
  so ask the user first ([how](docs/rig-operations.md#the-memory-of-docker)).
- **Before a campaign:** `rig hold <campaign>`. It stops the model of the panel, locks the panel and reserves
  the rig, also between two queues. If the campaign measures speed, stop the embedding service with
  `~/rig-drivers/embed-service.sh stop`. **After its last queue, with any result:** start the service, run
  `rig release <campaign>`, and load `flashnext-concise`. Do not release the hold of another campaign: ask the
  user.

### Recordings: save them before a worktree goes

The logs that the live page plays stay on the rig in `~/.local/share/rig-recordings/<campaign>/`. The queue copies them there after each step, and
`rig release` does it again ([how it works](tools/bench/README.md#the-recordings)).

- **Before you remove a worktree of a campaign on the rig,** run `rig save <campaign>` and read its answer. `git worktree remove` deletes
  `logs/` with no warning, and a recording cannot be made again.
- **Do not delete a recording by hand.** In a disk cleanup each one is a candidate of the `rig-disk-cleanup` skill, category M: only the
  user chooses it, by its code.

### Long work on the rig: a desktop session on the rig, not a headless agent

When a session on the MacBook must run long work on the rig (a campaign, a queue, any task of more than a few
commands), it starts a **linked session of the Claude desktop app on the SSH connection `macstudio`**. The user
opens that session in the sidebar of the app on the MacBook, reads it and sends messages to it. This is the
standard; the campaigns qwen4-kvark-uncensored-2026-12 and flashnext-ngram-q8-2026-12 ran this way.

Start it with `mcp__ccd_session__start_session`:

| parameter | value |
|---|---|
| `initiation` | `user_asked`, after the user asked for the work on the rig |
| `target`, `host` | `ssh`, `macstudio` (confirm the name with `list_start_targets`) |
| `cwd` | the worktree of the campaign on the rig, `~/LocalProjects/macstudio-local-llm-<slug>` |
| `use_worktree` | `false`: the session works in that folder as it is |
| `context` | `fresh` |
| `model` | `claude-opus-5-6` (Opus 5.6) by default; another model only if the user names it |
| `wake_when_done` | `true` |

- **Prepare the folder first.** Create the worktree on the rig on the branch of the campaign. To bring new commits
  from the MacBook, push to a temporary ref on the rig and run `git merge --ff-only` there. Do not push to a branch
  that is checked out.
- **Write a complete brief.** It names the plan (`bench/<campaign>/plan.md`), the order of the work, the limits
  (branch, no push without the user's approval, what stays in `logs/`, the protected files of `~/rig-drivers/`),
  the stop conditions, the rule for a paused queue and what done looks like. The session has none of the context of the
  session that starts it.
- **One writer per worktree.** While the rig session runs, the MacBook session does not edit that worktree.
- **Check before you report.** The note of the rig session is a report. Read the results or the diff before you
  tell the user that the work is done.
- **Do not start a headless agent** (`claude -p` over SSH, `screen`, `nohup` or a `launchd` job). An SSH shell cannot
  read the Claude login from the macOS keychain (`User interaction is not allowed`), so the agent fails with
  `OAuth session expired`. An agent started through `launchd` works, but the user cannot open or steer it.

Plain `ssh vitor@mac-studio '<command>'` stays the tool for short commands and for checks of state.

## Official drivers: four slots, protected files

Each main driver of the rig has four slots. Write a slot as number and nickname, for example "slot 1/c":

| Slot | Name | Content |
|---|---|---|
| 0/o | original | The original weights |
| 1/c | concise | Reduced thinking. The default for daily work |
| 2/u | uncensored | Uncensored weights, thinking not reduced |
| 3/uc | uncensored concise | Uncensored weights with reduced thinking |

The numbers are from 2026-12-25. Before that day there were three slots: 1 was the original, 2 was reduced thinking and 3 was
uncensored with reduced thinking. Older campaigns, plans and specs keep the old numbers. Do not rewrite them.

[docs/official-drivers.md](docs/official-drivers.md) lists the weights, revision and launch command of each slot,
and is the place to record a change of slot. A new main driver needs the four slots, or a recorded reason for
each gap.

The data of the slots is in the `drivers` block of `tools/reports/stacks.yaml`: change a slot there.
`uv run tools/reports/drivers.py` writes `reports/official-drivers.html` and the tables of `docs/official-drivers.md`
from it. The "Technical Details" of the live page come from the same file, with the blocks `computer` and `engines`: update them when the rig
or the main engine changes. Do not edit the text between the `drivers:` markers of that document by hand. The CI check
`.github/workflows/tests.yml` fails when the page or a table is stale.

The API price of a model is in `api` of `catalog.models` in the same file, in US$ for each million tokens. The live page shows it as a
reference. The provider is the maker of the model; without it, write "median of N providers". A new price is a new row with its date: do not
change a published row. Use `similar: true` and `name` when the provider sells another model, not these weights.

The default price of the electricity on that page is `catalog.energy` in the same file, in US$ for each kWh. The repository is public: do not write
the name of the energy company or the city.

The weights of the slots are in `~/rig-drivers/` on the rig, with launchers beside them. The source of the
launchers is `tools/scripts/rig-drivers/`; `install.sh` there moves the files of `manifest.tsv` out of the
Hugging Face cache, or out of `~/.cache/local-llms` for the NemoChonk packs, and leaves a symbolic link at the old
path of each.

**These files are not part of any cleanup.** When you free disk space on the rig, clean a cache or finish a campaign:

- Do not delete, move or rewrite anything in `~/rig-drivers/`.
- Do not delete the cache entries of the repositories in `tools/scripts/rig-drivers/manifest.tsv`
  (`~/.cache/huggingface/hub/models--<owner>--<repo>`). They hold the links that Splash loads.
- Do not clear the immutable flag of a weight file (`chflags nouchg`), and do not use `sudo` or `rm -f` to get
  past it. A failed `rm` there is the protection, not an error to fix.
- Remove one of these files only when the user asks for that file by name.

If a cache entry is lost, run `~/rig-drivers/link-cache.sh` on the rig. It writes the missing links again.

The model panel, `http://mac-studio:4002/ui/`, starts and stops the slots with these launchers
([tools/scripts/rig-panel/README.md](tools/scripts/rig-panel/README.md)). A new slot or port needs a change in its
`config.yaml` too. Before a campaign, follow [Share the rig](#share-the-rig).

## Weights on the rig: folders and record

Every weight file on the rig has one record. A weight is a model pack, a draft, a LoRA or an imatrix.

| The weight is | Folder | Record |
|---|---|---|
| A file of an official driver | `~/rig-drivers/` | [`manifest.tsv`](tools/scripts/rig-drivers/manifest.tsv) |
| A download from Hugging Face | `~/.cache/huggingface/hub/` | [`rig-weights.tsv`](tools/scripts/rig-weights.tsv) |
| A safety copy of a download (an APFS clone) | `~/.cache/hf-keep/` | `rig-weights.tsv` |
| A pack that was converted on the rig, or a file outside the hub layout | `~/.cache/local-llms/<campaign or model>/` | `rig-weights.tsv` |

Do not put weights in a checkout, in `~/Downloads` or in the folder of LM Studio. Links to `~/rig-drivers/`, hard links
included, need no row. The models that an application installs for itself (LM Studio, Chrome) need no row either.

A row of `rig-weights.tsv` has one of three states:

| State | Meaning | Next step |
|---|---|---|
| `testing` | A campaign that is not closed uses it | Change the state when the campaign closes |
| `keep` | No campaign uses it, and `reason` says why it stays | Read the reason again in a disk cleanup |
| `can-delete` | Nothing uses it | Ask the user, then delete it with the `rig-disk-cleanup` skill |

- **Before a download:** add the row with `testing` and the campaign, in the pull request that starts the campaign.
- **When the campaign closes:** move each of its packs to `manifest.tsv` (a new slot), `keep` or `can-delete`.
- **After a deletion:** remove the row. The git history has the date.
- `can-delete` is not permission. Only the user approves a deletion.
- **To compare the disk with the records,** run `python3 tools/scripts/rig_weights_check.py` on the rig. It lists the
  weights with no record, the recorded weights that are not on disk and the `can-delete` weights. It deletes nothing.
- **A tested pack with no row and no line in `manifest.tsv` is not on the rig.** Its repository, revision and size stay in
  `catalog.weights` of `tools/reports/stacks.yaml` or in its model card, so it can be downloaded again.

## Model names: Flash-Next base and Swift 1.5

"Flash-Next" names a model family, and the rig has used two sets of its weights. Swift 1.5 is a fine-tune of the base
that thinks with fewer tokens, so a comparison that says only "Flash-Next" hides a difference the reader needs.

| Write | It means | On the rig |
|---|---|---|
| **Flash-Next base** | `Qwen/Qwen3.8-Flash-Next` with no fine-tune, in any quant (mixed-4/8, iQ-MLX, oQ4e, `UD-IQ4_XS`) | Daily driver until 2026-10-11. No file in `~/rig-drivers/` today |
| **Flash-Next Swift 1.5** | The UkisAI fine-tune of the base that thinks less (`ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF` and its MLX ports) | Daily driver since 2026-10-11 |
| **Flash-Next** alone | The family or the architecture only (125B total, 6B active) | - |

- Name the weights at the first mention in every report, card, summary, table header and chart legend. After that,
  "Flash-Next" alone is fine if the page says which weights it means.
- "The Flash-Next driver" is not enough. Write "the Flash-Next driver (Swift 1.5)".
- When a comparison mixes base models and reduced-thinking fine-tunes, say which is which. The slots are in
  [docs/official-drivers.md](docs/official-drivers.md).
- "Swift" alone is ambiguous too: UkisAI also publishes Swift versions of Qwen3.8-27B, Qwen4-35B and Inkling.
- **The same rule holds for every other model.** Write the model, then the variant, with these labels. They are the
  `tune` values of `tools/reports/stacks.yaml`:

  | Label | Weights |
  |---|---|
  | Base | The maker's weights with no fine-tune, in any quant |
  | `<name>` fine-tune | A fine-tune by its own name: Swift 1.5, Kvark, ThinkingCap, LeanQwen |
  | ..., uncensored | Added when the refusals were removed: "Base, uncensored", "Swift 1.5 fine-tune, uncensored" |
  | Base, pruned | Experts removed. It has another parameter count, so it is a model of its own in the catalog |
- In `campaign.yaml`, `models` has `qwen3.8-flash-next` for the family. Add `swift-1.5-flash-next` when an arm ran the
  Swift 1.5 weights.
- **Older documents** (`research/`, `docs/superpowers/` and the records in `bench/`) are not rewritten. Read "the
  Flash-Next driver" there by date: base before 2026-10-11, Swift 1.5 from that day on. An arm that names its pack
  overrides the date.

## Text for readers: models and engines are the objects of study

This rule covers every text that a reader outside of the project can see: the fields of `campaign.yaml` and `bench/backlog.yaml`, the live page,
`tools/reports/pages.yaml`, the pages of `reports/`, a `results/summary.md` and a model card.

- **Make the model or the engine the subject of the sentence,** with its name, its version and what it is for: "The same model, NemoChonk-Nano,
  runs with the same 4-bit quantization, oQ4e, on two engines: oMLX 0.8.9 and Splash 1.9.3, both focused on speed and performance."
- **Do not write "our model", "my default" or "I want to see".** A field of a manifest, the live page, a summary and a model card have no first person.
- **A page that the owner signs can have a little first person,** only for a decision, a doubt or a mistake of the owner. A test and its results
  do not need it.
- Do not rewrite the texts of closed campaigns for this rule.

## Comparisons: noise and arm names

These two rules cover every comparison: a chat answer, a `results/summary.md`, a report and a model card.

**Say what is noise and what can be a real difference.** Give a statistic beside the numbers, and mark each difference
as "within noise", "likely real" or "not enough data".

- **Right answers on the same questions:** count the questions that only one side gets right, and give the p-value of
  the exact McNemar test. "47 against 41" says less than "loses 6, wins 0, p = 0.03".
- **Tokens, time and speed:** give the ratio with its 95% confidence interval, or the spread of the repetitions.
- **Use `tools/bench/stats.py`** for these numbers. Do not write another McNemar test or bootstrap.
- **Reference for noise:** when two runs of the same weights exist, show how much they differ from each other.
- Below p = 0.05, write "likely real", not "proven". With many suites or arms, one low p-value can be chance, so say how
  many comparisons you made.
- A high p-value does not prove that two sides are equal. With few questions, write "not enough data".
- With one run and no pairs, say that the noise is not measured. Do not invent a margin.
- A decision rule that was fixed before the run does not change. Give its verdict and the statistic side by side.
- When the user changes a limit after the first result, `results/summary.md` and `campaign.yaml` always give both verdicts, with the old limit and with the
  new one, and the date of the change. A page of `reports/`, a model card or another text for readers tells the change only when a verdict or a decision
  in it would be different with the first limit. If not, it gives the first limit and its verdict, and does not name the new limit.

**Give each arm a clear name.** An arm code such as `nch` or `cv2` means nothing to a reader outside the campaign.

- Write the model, the variant and the setting that separates the arm from the others, with the labels of
  [Model names](#model-names-flash-next-base-and-swift-15).
- Put the code in parentheses at the first mention only, so the reader can find the files. A story page of `reports/` has the codes only in "Full stack". Use the clear name in table
  headers and chart legends.

  | Code | Write |
  |---|---|
  | `nch` | NemoChonk base, effort high |
  | `ncx` | NemoChonk base, effort max |
  | `cv2` | NemoChonk Concise v2 |
  | `t8k` | Flash-Next Swift 1.5 (the driver) |

## Reports: thinking effort and full stack

A reader cannot judge a comparison without the exact stack of each side. This rule covers every report: the pages of
`reports/`, a claude.ai artifact, and a `results/summary.md` that compares models.

- **State the thinking effort of each model where the comparison is**, not only in the method: in the chart label, the table
  header or the legend. A page that does not name it there has the line below the header. A story page names it in the labels
  and has no line (`effort_line: false` in `stacks.yaml`). If two sides ran at different efforts, say so.
  If one model ran two tests at different efforts, name the effort of each number.
- **State the quantization of each number when a model ran in more than one pack**, for example "Qwen4 Q8" and
  "Qwen4 Q4", in the table header, the cell or the chart label. For the main number, use the pack of the official slot
  ([docs/official-drivers.md](docs/official-drivers.md)). Use another pack only for a test that the official pack does not
  have, and say so. Search `bench/*/results/` before you write that a pack has no measure.
- **The last section of the document lists the full stack of every model that it compares or cites.** Keep it short: one
  heading per model, one row per pack below it, and one line per test in the row. Write each repeated value once. It has:

  | Item | Content |
  |---|---|
  | Model | Name and maker, total and active parameters, n-gram embedding and MTP parameters, experts, layers, native context and license, as the maker's model card states them |
  | Weights | Base or the name of the fine-tune, repository and revision |
  | Quantization | The format and level, and the n-gram table when it differs |
  | Size | GB on disk, and GB in memory after loading with the engine version ([how to measure](#weight-size-on-disk-and-in-memory)) |
  | LoRA or adapter | Repository, revision, and merged or applied at runtime; leave it out when there is none |
  | Draft or MTP | The draft model and revision, or the MTP head |
  | Engine | Name and exact version of the engine or runtime; a commit for a build of main |
  | Thinking effort | The level that ran, or "does not apply" with the reason |
  | Test | The name that the page uses, with the arm or the use, before its engine and effort |

  Below the table: the sampling, the versions of the agents and test tools, and the machine.
- Write "not recorded" for a value that no record states. Never infer a version from the date.
- For the pages of `reports/`, put the data in `tools/reports/stacks.yaml` and run `uv run tools/reports/stack.py`. It
  writes the section and, without `effort_line: false`, the effort line, also after a renderer rebuilt the page. Then run `uv run tools/reports/page.py`,
  which writes the frame. The order of the two does not matter. The CI check
  `.github/workflows/tests.yml` fails when a page is stale or has no entry.
- A new model needs an entry in `catalog.models` with the numbers of its model card. A new pack needs an entry in
  `catalog.weights` with `tune`, `arch`, `repo`, `rev`, `quant`, `disk` and `memory`. The CI check fails without `tune`,
  `arch`, `disk` or `memory`. If you calculate a
  parameter count, write the calculation in a comment.
- `without_stack` in that file is for pages with no model comparison and for dashboards older than this rule
  (2026-12-23). A new report does not go there. When you update one of the older dashboards, move it to `pages`.

## Weight size on disk and in memory

Every benchmark and every model card states the size of the weights on disk and in memory. A benchmark is a page of
`reports/`, a claude.ai artifact, or a `results/summary.md` that gives results of a model. A report that compares memory
also has both sizes in its comparison table, not only in the full stack.

- **On disk:** the sum of the weight files of the pack, in GB (1e9 bytes). Leave out the vision projector and a draft model
  in another repository. If the pack has an n-gram table, state how much of the total it is.
- **In memory:** the growth of wired memory from before the server start to the end of the load, before the first prompt.
  It includes the draft and the engine buffers. It does not include the conversation, or an n-gram table that the engine
  reads from the SSD. Get it with `python3 tools/reports/memory_after_load.py <repo folder>`, which reads the samples of
  the campaigns.
- Name the engine version beside the memory. The same Swift 1.5 pack takes 100.9 GB on Splash 1.4.0, which keeps the
  n-gram table in memory, and 71.7 GB on Splash 1.7.8, which reads it from the SSD.
- Do not calculate the memory from the disk size. Do not use the peak of a test in its place: the peak includes the
  conversations, so give it a separate line.
- An older record can hold another measure, such as "resident". Keep it and name the measure.
- Write "not recorded" when no record has the value.
- In a model card, put both in the table of the variant. Add them to `docs/models/README.md` too.

## Conventions

- Reference other files by repo-relative path so links stay clickable on GitHub.
- Each `bench/<campaign>/plan.md` preserves the original dated title so the
  chronology isn't lost.
- When a later campaign resolves an item that an earlier campaign marked
  deferred or blocked, update the earlier `campaign.yaml`: set its
  `superseded_by`. Set `status: superseded` only if the earlier campaign never
  reached its own verdict; if it is `done`, keep `done` and record the later
  campaign in `superseded_by` and `notes`. Add the pointer line to its `plan.md` if it has none. Stale
  "deferred" labels make agents propose tests that already ran.
- Before proposing a test of a runtime or quant version, run
  `uv run tools/campaigns/build.py` and search the file that it writes,
  `reports/campaigns.json`. Run it each time: git does not track the file, so a
  copy from an earlier run can be out of date. Then search `bench/*/results/`
  and `docs/models/` for that version string.
- Before proposing a quality test, read the [benchmark atlas](tools/reports/atlas/rig.yaml): it has the state of each test that this
  repository uses, considers or rejected, and [`market.yaml`](tools/reports/atlas/market.yaml) has the public benchmarks with their
  known problems and published scores. When a campaign adopts, drops or rejects a test, update `rig.yaml` in the same change
  ([how](reports/README.md#benchmark-atlas)), and [Tests of the rig](docs/rig-tests.md) when a test starts or stops to be in use.
- **When a test replaces another one,** add the `replaced` block of the old test in `rig.yaml`, and correct each plan and idea that
  `tools/campaigns/build.py` then warns about, in the same change ([steps](reports/README.md#when-a-test-replaces-another-one)). A plan links the
  standard of a test and does not copy its rule.
- Don't add a new top-level directory without a reason that none of the above
  cover.
- **At the end of each change to the repository, look for the documents and instructions that it makes old or incomplete.** Update
  them in the same change, and create the ones that are missing:
  - The README of the folder and the pages of `docs/` that describe what changed: the use, the recommendation, the numbers and the limits.
  - The sections of this file. A new option, tool, rule or path that a future session needs must be here, or a link to it must be here.
  - The skills in `.claude/skills/` that have a step or a list that changed.

  To find them, search the repository for the name of each thing that changed. Say in the final answer what you updated, or that nothing
  needed an update.
- **Before a pull request,** run the checks of [tools/README.md](tools/README.md#checks-before-a-pull-request). A failed `tests` check
  does not block a merge on GitHub, so read it before you merge.
- **The repository is public.** Write no key, no password, no e-mail address and no tailnet name. Write `<tailnet>` and the path of
  the key file.
- **A merge does not change the rig.** If it changes `tools/scripts/rig-*/`, say in the pull request which installer to run
  ([After a merge](docs/rig-operations.md#after-a-merge)).
- **When the user asks to send work to the rig,** use the `ship-to-rig` skill (`.claude/skills/ship-to-rig/`). The request approves the commit, the push,
  the pull request, Auto-fix, the merge and the update of the checkout on the rig. The install needs `install` in the request, or an answer at the end.
- Write code and git messages in English, even when the conversation or the
  document being changed is in another language:
  - Code: identifiers, comments, docstrings, test names, and log and error
    messages. When you edit a file that still has comments in another
    language, translate the comments in the lines you change.
  - Git: commit subjects and bodies, branch names, pull request titles and
    descriptions, and merge commit messages. Keep the existing subject form,
    `<type>(<scope>): <summary>`.
