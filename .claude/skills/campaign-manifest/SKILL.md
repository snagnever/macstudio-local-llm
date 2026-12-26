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
- Optional lists: `models`, `runtimes`, `depends_on` (campaign ids), `metrics`, `parts`.
- `models` has `qwen3.8-flash-next` for every Flash-Next campaign. Add `swift-1.5-flash-next` when an arm ran the Swift 1.5
  weights (AGENTS.md, "Model names"), and name the weights in `question` and `verdict`.
- `metrics` entries have `name`, `value` (number or string), `unit` and optional `context`.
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

## Data the tracker reads

The page shows only what the manifest and the result files give it. A missing input leaves a blank.

| Input | Where | The page shows |
| --- | --- | --- |
| `status`, `track`, `topics`, `models`, `runtimes` | manifest | Filters, the Kanban column, the timeline group |
| `title`, `id`, `question`, `verdict`, `next_step`, `notes`, `topics`, `models`, `runtimes` | manifest | The text that the search box reads. Words match in any order. `id:<campaign id>` finds one campaign |
| `waiting_for`, `next_step` | manifest | The list "Waiting for you", and the next step in the table, the detail panel and the Kanban card |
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

1. Run `campaign.py new <id> --title ... --track ... --topics ... --question ...`. It creates `bench/<id>/` with `campaign.yaml`
   (`status: proposed`) and a `plan.md` that starts with the pointer line to the manifest.
2. If the idea sits in `bench/backlog.yaml`, add `--from-idea <idea-id>`. The command copies its fields and removes the item.
3. Write the plan. `new` sets `waiting_for: [scripts]`; give `--waiting-for` and `--next-step` when something else is missing.
4. Take shared scripts from `tools/`, never from another campaign (AGENTS.md, "Campaigns are self-contained").
5. Commit the manifest, `plan.md` and the backlog together.

### Change the status

1. Run `campaign.py status <id> <status>`. It sets `started` for `running` and `blocked` when the field is empty.
   - For `blocked`, also give `--waiting-for <value>...` and `--next-step '...'`.
   - For `approved`, give `--waiting-for` with no value when nothing is missing.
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

1. Run `campaign.py close <id> --finished YYYY-MM-DD --verdict '...'`. It sets `compute_hours`, `tokens_out` and `tokens_in`
   from the result files, and lists the empty fields and the weights still in `testing`.
   - `verdict` has one or two sentences: the decision and the numbers behind it.
   - `finished` is the day of the last run. Without it, the command prints the last timestamp and the last commit of
     `results/`. Neither is always right, so check the summary.
2. Add `metrics`: one entry per headline number, with `unit` and `context`.
3. Fill `links`: `plans`, `summary` (usually `results/summary.md`), `reports` and `prs`.
4. Write the open items and the cancelled stages in `notes`.
5. Run the generator and correct what it reports.

For a dropped campaign, use `close <id> --abandoned` and write the reason in `--verdict`.

### Add an idea

1. Run `campaign.py idea <id> --title ... --track ... --topics ... --question ...`. Optional: `--models`, `--runtimes`, `--references`,
   `--notes`. The id is different from every campaign id.
2. Commit the backlog.

Backlog items have no `status`: they are always `idea`.

## Commands

```bash
uv run tools/campaigns/campaign.py --help  # idea, new, status, close, stale; `<command> --help` lists the flags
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
- name: T_turno
  value: 6.2
  unit: s
  context: 256K, no cap (k2j)
- name: T_turno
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
