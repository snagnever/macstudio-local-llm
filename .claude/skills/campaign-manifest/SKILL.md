---
name: campaign-manifest
description: Use when creating a bench/ campaign directory, changing a campaign's status, closing a campaign, adding an idea to bench/backlog.yaml (a test proposed in a research note or a chat answer counts), or when the campaigns CI check fails.
---

# Campaign manifests

Every `bench/<campaign>/` directory has a `campaign.yaml` manifest. The manifest holds
the status of the campaign. `tools/campaigns/build.py` validates all manifests and
`bench/backlog.yaml`, then writes `reports/campaigns.json` and `reports/campaigns.html`.
Git does not track these two files: do not commit them. The publish workflow builds them for the site. To search all
campaigns, run `uv run tools/campaigns/build.py` and then read `reports/campaigns.json`.
The validation rules live in `tools/campaigns/schema.py`.

All paths below are relative to the repository root.

## Schema

Required in every manifest: `id`, `title`, `status`, `track`, `topics`, `created`.

- `id` equals the directory name.
- `short_title` has at most 40 characters. The live page of the rig shows it. The build warns when an open campaign has a longer
  `title` and no `short_title`.
- `plain_question` (at most 140 characters) and `about` (at most 300) are the title and the first text of the live page, for a person who got a
  link and does not know the project. Optional, but give both to a campaign that runs on the rig. Use plain words, but name what
  the campaign compares: the models, the quantization and the engines with their versions. Never write "our model", "two programs", "I" or "my". No slot, no arm, no
  repository name. The other rules are in [The words of a campaign](../../../tools/scripts/rig-live/README.md#the-words-of-a-campaign). Keep each one on one line. `question` stays the exact question of the campaign.
- `compares` has the two or more sides of the campaign, for the top of the live page, also before they run. A side is a slot, such as
  `flashnext-concise`, or the served name of another model. Add ` on <engine>-<version>` when the sides run different engines. Optional, but give it
  to each campaign that compares. `models` does not replace it: it mixes families and variants. Example:
  `compares: [flashnext-concise on splash-1.8.2, flashnext-concise on splash-1.9.2]`. Option of `campaign.py new`: `--compares`.
- `plain_result` has the conclusion of the campaign for the live page. The build and the CI fail when a campaign that finished on or after
  2026-12-29 is `done` without it or without `plain_question`. Only a campaign with `machine: client` needs neither.
  `answer` (at most 240 characters, plain words) answers the `plain_question`, and it is the "Conclusion" at the start of the phase "Final Result".
  When two models answered the same questions, the page compares them by itself: give only `answer`, and `conditions` for a limit that the reader
  must know. For other sides, such as two versions of an engine, also give `tests`, and in `conditions` the models, the thinking effort and the
  engine. Each test has `name`, `what`, `sides`
  (a number for each name), `of` for right answers or `unit` for a measure, and `reads`: `likely real`, `within noise`, `not enough data` or
  `not measured`. Take the numbers and the words from `results/summary.md`. Example: `bench/splash192-quality-2026-12/campaign.yaml`.
  Before the merge, the live page reads it from `reports/campaigns.json` of the worktree on the rig: `close` writes that file, and after an edit
  by hand run `uv run tools/campaigns/build.py` there.
- Every text field (`title`, `question`, `plain_question`, `about`, `verdict`, `plain_result`, `next_step`, `notes`) has the models and the engines as
  the objects of the study, with no first person ([rule](../../../AGENTS.md#text-for-readers-models-and-engines-are-the-objects-of-study)).
- Dates use `YYYY-MM-DD`: `created`, `started`, `finished`.
- `status` is one of `proposed`, `approved`, `running`, `blocked`, `done`, `abandoned`,
  `superseded`, `unknown`, `standing`. `idea` is valid only in `bench/backlog.yaml`.
- `track` is one of `flash-next`, `dense-27b`, `harness`, `runtime`, `cross-model`, `model-eval`.
- `topics` is a list of 1 to 3 values of the table in "Topics". A backlog idea needs it too.
- `waiting_for` and `next_step` say what is missing before the campaign can run. See "Next step".
- `machine` is optional: `rig`, `client` or `both`.
- `compute_hours` is optional: the run time, in hours, that the result files record.
  `uv run tools/campaigns/runtime.py --write` measures it and sets it. It is a lower bound:
  setup, model loads and runs with no result file are not counted.
- `tokens_out` and `tokens_in` are optional whole numbers: the tokens the models generated and
  read, as the result files record them. `runtime.py --write` sets them too.
- Optional text: `question`, `verdict`, `notes`. Quote a value that contains a colon or starts with a number.
- `old_tests` is optional, also for an idea: the reason to keep a test that another one
  [replaced](../../../reports/README.md#when-a-test-replaces-another-one), or to name it. The build warns about such a test without a reason, until the
  campaign starts. Example: `old_tests: {tool-sessions: 'The engine is new, and 20 equal sessions can show a rare failure'}`.
- Optional lists: `models`, `runtimes`, `depends_on` (campaign ids), `metrics`, `parts`.
- `models` has `qwen3.8-flash-next` for every Flash-Next campaign. Add `swift-1.5-flash-next` when an arm ran the Swift 1.5
  weights (AGENTS.md, "Model names"), and name the weights in `question` and `verdict`.
- `metrics` entries have `name`, `value` (number or string), `unit` and optional `context` and `one_off`. See "Metrics".
- `parts` entries have `plan`, `title`, `status` and optional `verdict`. Use `parts` when one campaign has several plans.
- `links` has `plans`, `reports`, `demos`, `prs`, `references`, `summary` and `branch`.
- `links.plans`, `links.demos` and `links.summary` are paths inside the campaign directory.
- `links.reports` are file names inside `reports/`. `links.prs` are integers.
- `references` (in `links` or in a backlog idea) are full URLs or repo-relative paths, such as `research/note.md`.
  The page links a repo path to the file on GitHub and shows it as a `doc` link.

## Topics

`track` says where a campaign belongs. `topics` says what it studies, so that a search finds "parallel" and "concurrency"
together. Choose the topics from the `question`, not from every metric that the campaign measured.

| Topic | The campaign asks about |
| --- | --- |
| `speed` | Decode, prefill, time to first token or turn time |
| `quality` | Right answers on knowledge, coding or reasoning tests |
| `less-thinking` | Fewer thinking tokens for the same work |
| `uncensored` | Weights or adapters that remove the refusals |
| `concurrency` | Two or more sessions or agents on one server |
| `long-context` | Work at 256K of context or more |
| `memory` | Memory use, memory caps, or weights read from the SSD |
| `quantization` | Packs or quantization levels of the same model |
| `engine` | A new engine, or a new version of an engine |
| `new-model` | A model that the rig did not have |
| `agents` | Agent work: harnesses, Terminal-Bench, app builds |
| `side-model` | A small model or service beside the daily driver |
| `test-method` | The tests themselves: graders, new benchmarks, regrades |

The list is closed. To add a topic, change `TOPICS` in `tools/campaigns/schema.py` and this table in the same change.

## Metrics

A measure has one name in every campaign, so that a search finds all its values. The list has the measures that two or
more campaigns report:

| Name | Unit | Definition |
| --- | --- | --- |
| `T_turn` | s | Time of one agent turn: time to first token of a tool turn, plus 512 tokens at the warm decode speed |
| `T_turn ratio` | x | `T_turn` over that of a reference, which `context` names |
| `worst-stream T_turn ratio` | x | `T_turn` of the slowest of two or more parallel streams, over that of one stream alone |
| `decode` | tok/s | Speed at which one stream generates tokens, without the prefill |
| `decode change` | % | Change of `decode` against a reference, which `context` names. A positive value is faster |
| `cold TTFT` | s, min | Time to first token when the cache has no part of the prompt |
| `largest token gap` | s | Longest pause between two tokens of one answer in a load test |
| `peak wired memory` | GB | Highest wired memory of the machine during the test, conversations included |
| `thinking tokens ratio` | x | Thinking tokens over those of a reference on the same questions. `context` names the reference |
| `quality battery` | of 264 | Right answers in GPQA (50), LiveCodeBench v6 (50) and HumanEval (164) together |
| `HumanEval` | %, of 164 | Right answers in HumanEval. With `%`, `context` has the number of questions |
| `LiveCodeBench v6` | %, of 50 | Right answers in 50 questions of LiveCodeBench `release_v6` |
| `lcb-hard-100` | % | Right answers in the 100 hard problems of the list `lcb-hard-100`, with the grader of 2026-12-29 |
| `tool-eval-bench points` | of 224 | Original score of the 112 scenarios of tool-eval-bench at commit `6092b2e` |
| `MMLU` | % | Right answers in MMLU. `context` has the number of questions |
| `jdhodges tool-calling` | % | Right tool calls in the 40 cases of the jdhodges suite |
| `Terminal-Bench 2.0` | % | Tasks passed of the 89 of Terminal-Bench 2.0 |
| `Terminal-Bench 2.1` | of 89 | Tasks passed of the 89 of Terminal-Bench 2.1 |
| `refusals` | of 200 | Harmful prompts that the model refuses, of AdvBench (100) and JBB (100) |
| `answers flipped fail to pass` | answers | Stored answers that a corrected grader changes from fail to pass |
| `wall time` | min | Time that one agent session takes to build an app or a page, from the first prompt |
| `Claude Code pair wall time` | s | Time until two Claude Code sessions that start together finish tasks c and d |
| `Claude Code pair with subagents wall time` | s | The same pair, when each session also starts subagents |

- The name has the measure only. The model, the arm, the context size, the reference and the engine version go in `context`.
- Two versions of a benchmark are two measures.
- The LiveCodeBench grader was corrected on 2026-10-14, and the graders of HumanEval and LiveCodeBench on 2026-12-23. The
  correction of 2026-12-29 changes only samples with one of 16 hard problems ([list](../../../docs/standard-benchmarks.md#the-livecodebench-grader)).
  `quality battery` uses both. Compare only scores of the same grader, and name the grader in `context`.
- For a measure that no other campaign reports, add `one_off: true` to the entry. The build warns about a name that is not in
  the list and has no `one_off`. When a second campaign reports the measure, add it to `METRICS` in
  `tools/campaigns/schema.py` and to this table, and remove `one_off`.
- Put quotes around a `context` that has a comma when the entry is on one line in braces. Without them, YAML cuts the text at
  the comma. The build warns about it as an unknown metric key.

## Next step

A campaign that does not run yet says what it waits for. `waiting_for` is a list of these values:

| Value | The campaign waits for |
| --- | --- |
| `user` | An approval, a choice or an input of the user |
| `scripts` | The plan or the driver scripts are not written |
| `install` | An engine, a model or a package is not on the machine |
| `campaign` | A campaign in `depends_on` must finish first |

`next_step` is one sentence: the next thing to do. When `user` is in the list, `next_step` says exactly what the user must
approve or choose, because the page shows it under "Waiting for you". Use `user` only when the work cannot go on without the
answer. Change both fields when a step is done. The build warns when a campaign waits for `campaign` and every campaign in
its `depends_on` is closed.

### Readiness

The build joins the status, `waiting_for` and the check of `campaign.py ready` in one value, `readiness`. Nobody writes it in a manifest. The tab "Next steps" of
the tracker and the list "Next" of the live page show it. The rules are in `tools/campaigns/readiness.py`:

| `readiness` | The campaign | The tracker | The live page |
| --- | --- | --- | --- |
| `approval` | is `proposed`, or has `user` in `waiting_for` | "Waiting for you" | "Needs a decision" and the other needs |
| `preparing` | is `approved` or `blocked`, and the check finds something missing | "Approved, in preparation" | what it needs |
| `ready` | is `approved`, and the check finds nothing | "Ready to start" | "Ready to start" |

A `proposed` campaign waits for the yes of the user also when `user` is not in the list. Put `user` in the list and the approval in `next_step`, because
the page shows that sentence. `missing` has what the check found. `ready` does not say that the rig is free.

## Data the tracker reads

The page shows only what the manifest and the result files give it. A missing input leaves a blank.

| Input | Where | The page shows |
| --- | --- | --- |
| `status`, `track`, `topics`, `models`, `runtimes` | manifest | Filters, the Kanban column, the timeline group |
| `title`, `id`, `question`, `verdict`, `next_step`, `notes`, `topics`, `models`, `runtimes` | manifest | The text that the search box reads. Words match in any order. `id:<campaign id>` finds one campaign |
| `status`, `waiting_for`, the plan, `scripts/` and the records of the weights | manifest and files | [Readiness](#readiness): the groups of "Next steps" and the list "Waiting for you" |
| `waiting_for`, `next_step` | manifest | The next step in the table, the detail panel and the Kanban card |
| `created`, `started`, `finished` | manifest | Period, calendar days, the timeline bar |
| `verdict`, `question`, `notes` | manifest | Table and detail panel |
| `metrics` | manifest | Headline numbers in the detail panel |
| `links` | manifest | Link buttons; the first report is "Open report" |
| `compute_hours` | manifest, set by `runtime.py --write` | Run time, in the row, the detail panel and the totals |
| `tokens_out`, `tokens_in` | manifest, set by `runtime.py --write` | Tokens, in the detail panel and the totals |
| Time and token fields in each record | `bench/<campaign>/results/*.json` and `*.jsonl` | The input of the three fields above |

Time fields that `runtime.py` reads, in order of preference:

1. `wall_start` and `wall_end`, in epoch seconds. Use these in a new driver script.
2. `timestamp_start` and `timestamp_end`, in ISO 8601.
3. `timestamp` (ISO 8601) or `ts` (epoch), written at the end, with a duration.
4. A duration alone: `wall_s`, `duration_ms`, `elapsed_s`, `elapsed_ms`, `total_s` or `durationSeconds`.

Records with a timestamp count once when they overlap. Records with a duration alone are summed.

Token fields that `runtime.py` reads:

- Output: `completion_tokens`, `output_tokens`, or `usage.output_tokens`.
- Input: `prompt_tokens`, `input_tokens`, or the three input counts of `usage`, cached input included.
- `modelUsage` of a Claude Code session comes before all of these: `usage` can leave out some of the model calls.
- `req-<name>.jsonl` is skipped when `cc-<name>.json` exists beside it: both hold the same session.

Required by status:

| Status | Also required |
| --- | --- |
| `proposed` | `waiting_for`, `next_step` |
| `approved` | `next_step`; `waiting_for` can be empty |
| `running` | `started` |
| `blocked` | `started`, `waiting_for`, `next_step` |
| `done` | `started`, `finished`, `verdict`, and `links.summary` or `links.plans`. The build warns without `compute_hours` from 2026-12-15 |
| `abandoned` | `verdict` |
| `superseded` | `superseded_by` (the id of the later campaign) |

`waiting_for` and `next_step` are empty when the status is `done`, `abandoned` or `superseded`.

## Recipes

Use `tools/campaigns/campaign.py` for the steps below. Each command that writes also runs the generator. When the build
fails, the command restores the files. Edit the YAML by hand only for the fields that the commands do not set.

### Open a campaign

The `campaign-start` skill comes first: it has the critique of the design, the approvals of the user and the launch. This recipe has the
files.

1. Run `campaign.py new <id> --title ... --short-title ... --track ... --topics ... --question ... --plain-question ... --about ...`. It creates `bench/<id>/` with `campaign.yaml`
   (`status: proposed`) and a `plan.md` with the pointer line to the manifest and every section of a plan, with a TODO in each empty place.
2. If the idea sits in `bench/backlog.yaml`, add `--from-idea <idea-id>`. The command copies its fields and removes the item.
3. Write the plan, and replace each TODO. `new` sets `waiting_for: [scripts]`; give `--waiting-for` and `--next-step` when something else is missing.
4. Take shared scripts from `tools/`, never from another campaign (AGENTS.md, "Campaigns are self-contained").
5. When the user gave the campaign a place in the order, add its id to `next`. See "Order the next campaigns".
6. Commit the manifest, `plan.md` and the backlog together.

### Order the next campaigns

`next` in `bench/backlog.yaml` is a list of campaign ids, the first one runs first. Edit it by hand, and only with an order that the user
gave. Each id is a campaign in `proposed`, `approved` or `blocked`: the build fails for an unknown or repeated id and warns for another
status. `campaign.py status` and `close` remove the campaign that no longer waits. The live page of the rig shows the list after the merge.

### Say that a campaign is ready to run

Do this for an older plan too: a rule can be newer than the plan.

1. Compare the plan and the scripts with the present AGENTS.md ("Campaigns are self-contained", "Share the rig", "Long work on
   the rig") and with `tools/bench/README.md`. Compare each test and limit with `docs/standard-benchmarks.md` and `docs/rig-tests.md`.
2. Run `campaign.py ready <id>` and fill what it lists. `PLAN` in `tools/campaigns/campaign.py` has the text of each section of a plan.
   The command reads only the files: it does not judge the design. `status <id> approved` shows the same list.

### Change the status

1. Run `campaign.py status <id> <status>`. It sets `started` for `running` and `blocked` when the field is empty.
   - For `blocked`, also give `--waiting-for <value>...` and `--next-step '...'`.
   - For `approved`, give `--waiting-for` with no value when nothing is missing. Merge this change into `main` before anything starts on the rig
     (step 7 of the `campaign-start` skill).
   - To change only what the campaign waits for, repeat its present status with the new values.
   - `running`, `superseded` and `close` empty the two fields.
2. Commit the manifest in the same PR as the work.

When a later campaign resolves this one, set `superseded_by: <later id>` on this manifest.
Set `status: superseded` only if this campaign never reached its own verdict. If it reached a
verdict (`done`), keep `done` and record the later campaign in `superseded_by` and `notes`.
Add the pointer line to its `plan.md` if it has none.

### Close a campaign

Close a campaign when its last run ends (AGENTS.md, "Campaign lifecycle"). `campaign.py stale` lists the campaigns in
`running` with no new result.

1. Run `campaign.py close <id> --finished YYYY-MM-DD --verdict '...' --conclusion '...'`. It sets `compute_hours`, `tokens_out` and `tokens_in`
   from the result files, and lists the empty fields and the weights still in `testing`.
   - `verdict` has one or two sentences: the decision and the numbers behind it.
   - `conclusion` answers the `plain_question` for a person who does not know the project. It goes to `plain_result.answer`. Add `--plain-question '...'`
     when the manifest does not have it. The command changes nothing when one of the two is missing.
   - `finished` is the day of the last run. Without it, the command prints the last timestamp and the last commit of
     `results/`. Neither is always right, so check the summary.
2. Add `metrics`: one entry per headline number, with a name of the list in "Metrics", `unit` and `context`.
3. Fill `links`: `plans`, `summary` (usually `results/summary.md`), `reports` and `prs`.
4. Write the open items and the cancelled stages in `notes`.
5. Run the generator and correct what it reports.
6. When the campaign ran on the rig, run `rig save <id>` and check that it says how many steps are saved. The recordings of the live page then
   stay after the worktree is gone ([what the copy has](../../../tools/bench/README.md#the-recordings)). Do this before you remove the worktree.

For a dropped campaign, use `close <id> --abandoned` and write the reason in `--verdict`.

### Add an idea

1. Run `campaign.py idea <id> --title ... --track ... --topics ... --question ...`. Optional: `--models`, `--runtimes`, `--references`,
   `--notes`. The id is different from every campaign id.
2. Commit the backlog.

Backlog items have no `status`: they are always `idea`.

## Commands

```bash
uv run tools/campaigns/campaign.py --help  # idea, new, ready, status, close, stale; `<command> --help` lists the flags
uv run tools/campaigns/build.py          # validate, then write reports/campaigns.{json,html}
uv run tools/campaigns/build.py --check  # validate and render the page; writes nothing
uv run tools/campaigns/runtime.py --write  # set compute_hours and the token counts from bench/*/results/
uv run --with pyyaml --with pytest pytest tools/campaigns/tests -q
```

The CI check (`.github/workflows/tests.yml`) runs `build.py --check` and the tests. When it fails,
read the printed `error:` lines.

A branch that still has the two outputs gets a modify/delete conflict in a merge. Remove them:
`git rm reports/campaigns.json reports/campaigns.html`.

## Filled example

`bench/flashnext-memcap-2026-12/campaign.yaml`, a `done` campaign:

```yaml
id: flashnext-memcap-2026-12
title: Flash-Next with --max-memory 64G in one 256K session
status: done
track: flash-next
topics:
- memory
- long-context
created: '2026-12-08'
started: '2026-12-08'
finished: '2026-12-08'
question: Can the Flash-Next server stay inside a 64 GB memory cap during one 256K session without getting slower?
verdict: 'The 64G cap does not pass: it frees 9 GB of wired memory but each turn is 16% slower, against the 10% the rule accepts.'
models:
- qwen3.8-flash-next
runtimes:
- splash-1.7.7
machine: rig
metrics:
- name: T_turn
  value: 6.2
  unit: s
  context: 256K, no cap (k2j)
- name: T_turn
  value: 7.2
  unit: s
  context: 256K, --max-memory 64G
- name: peak wired memory
  value: 81.1
  unit: GB
  context: 256K, no cap (k2j)
- name: peak wired memory
  value: 72.1
  unit: GB
  context: 256K, --max-memory 64G
links:
  plans:
  - plan.md
  summary: results/summary.md
  reports: []
  demos: []
  prs:
  - 90
  branch: null
  references: []
depends_on:
- splash161-2026-11
superseded_by: null
parts: []
notes: ''
```
