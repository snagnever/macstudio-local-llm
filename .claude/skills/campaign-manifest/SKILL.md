---
name: campaign-manifest
description: Use when creating a bench/ campaign directory, changing a campaign's status, closing a campaign, adding an idea to bench/backlog.yaml (a test proposed in a research note or a chat answer counts), or when the campaigns CI check fails.
---

# Campaign manifests

Every `bench/<campaign>/` directory has a `campaign.yaml` manifest. The manifest holds
the status of the campaign. `tools/campaigns/build.py` validates all manifests and
`bench/backlog.yaml`, then writes `reports/campaigns.json` and `reports/campaigns.html`.
The validation rules live in `tools/campaigns/schema.py`.

All paths below are relative to the repository root.

## Schema

Required in every manifest: `id`, `title`, `status`, `track`, `created`.

- `id` equals the directory name.
- Dates use `YYYY-MM-DD`: `created`, `started`, `finished`.
- `status` is one of `proposed`, `approved`, `running`, `blocked`, `done`, `abandoned`,
  `superseded`, `unknown`, `standing`. `idea` is valid only in `bench/backlog.yaml`.
- `track` is one of `flash-next`, `dense-27b`, `harness`, `runtime`, `cross-model`, `model-eval`.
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

## Data the tracker reads

The page shows only what the manifest and the result files give it. A missing input leaves a blank.

| Input | Where | The page shows |
| --- | --- | --- |
| `status`, `track`, `models`, `runtimes` | manifest | Filters, the Kanban column, the timeline group |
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
| `running`, `blocked` | `started` |
| `done` | `started`, `finished`, `verdict`, and `links.summary` or `links.plans`. The build warns without `compute_hours` from 2026-12-15 |
| `abandoned` | `verdict` |
| `superseded` | `superseded_by` (the id of the later campaign) |

## Recipes

### Open a campaign

1. Create `bench/<campaign>/`. The directory name is the `id`.
2. Create `plan.md`. Put this line first: `> Current status: see [campaign.yaml](campaign.yaml).`
3. Create `campaign.yaml` with `status: proposed`, `track`, `created`, `title` and `question`.
4. Take shared scripts from `tools/`, never from another campaign (AGENTS.md, "Campaigns are self-contained").
5. Run the generator (see Commands).
6. Commit the manifest, `plan.md` and the two outputs together.

If the idea sits in `bench/backlog.yaml`, delete its item in the same commit.

### Change the status

1. Edit `status` in `campaign.yaml`. Add the fields the new status requires.
2. Set `started` when the status becomes `running`.
3. Run the generator.
4. Commit the manifest and the two outputs in the same PR as the work.

When a later campaign resolves this one, set `superseded_by: <later id>` on this manifest.
Set `status: superseded` only if this campaign never reached its own verdict. If it reached a
verdict (`done`), keep `done` and record the later campaign in `superseded_by` and `notes`.
Add the pointer line to its `plan.md` if it has none.

### Close a campaign

1. Set `status: done` and `finished`.
2. Write `verdict` in one or two sentences. State the decision and the numbers behind it.
3. Add `metrics`: one entry per headline number, with `unit` and `context`.
4. Fill `links`: `plans`, `summary` (usually `results/summary.md`), `reports` and `prs`.
5. Run `uv run tools/campaigns/runtime.py --write` to set `compute_hours`, `tokens_out` and `tokens_in` from the result files.
6. Run the generator and commit the outputs.

For a dropped campaign, use `abandoned` and write the reason in `verdict`.

### Add an idea

1. Append an item to `bench/backlog.yaml` under `ideas:`.
2. Fill `id`, `title`, `track`, `created` and `question`. Optional: `models`, `runtimes`, `references`, `notes`.
3. Leave out `status`. Backlog items are always `idea`.
4. Keep the id different from every campaign id.
5. Run the generator and commit.

## Commands

```bash
uv run tools/campaigns/build.py          # validate, then write reports/campaigns.{json,html}
uv run tools/campaigns/build.py --check  # validate and compare with disk; writes nothing
uv run tools/campaigns/runtime.py --write  # set compute_hours and the token counts from bench/*/results/
uv run --with pyyaml --with pytest pytest tools/campaigns/tests -q
```

The CI check (`.github/workflows/tests.yml`) runs `build.py --check` and the tests. When it fails,
read the printed `error:` lines. If the outputs are stale, run the first command and
commit `reports/campaigns.json` and `reports/campaigns.html`.

## Filled example

`bench/flashnext-memcap-2026-12/campaign.yaml`, a `done` campaign:

```yaml
id: flashnext-memcap-2026-12
title: Flash-Next with --max-memory 64G in one 256K session
status: done
track: flash-next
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
