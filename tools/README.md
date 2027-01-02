# Tools and helper scripts

Every shared script of the repository. The text at the start of each file has its options. Run the commands from the root of
the repository. The scripts of one campaign are in `bench/<campaign>/scripts/`.

## Short names: `task`

The [`Taskfile.yml`](../Taskfile.yml) gives a short name to the frequent commands. It needs [Task](https://taskfile.dev), works
from any folder of the checkout, and uses the scripts of that checkout or worktree. `task --list` shows every name.

| Command | Use |
|---|---|
| `task check` | run the seven checks before a pull request, and name the ones that failed. Commit first: the tests are selected from the commits since `origin/main` |
| `task test -- <options>` | `tools/ci/run_tests.py`; without options, every suite |
| `task campaign -- <command>` | `tools/campaigns/campaign.py`, for example `task campaign -- stale` |
| `task reports` | write the tracker, the "Full stack" sections, the driver tables, the atlas, and the frame of every public page again |

Add a task only for a command that is used often. The mechanism stays in the script.

## Checks before a pull request

| Command | Use |
|---|---|
| `python3 tools/ci/run_tests.py --changed origin/main` | run the test suites that your commits can reach; without `--changed`, every suite |
| `python3 tools/ci/self_contained.py` | fail when a campaign uses a script of another campaign |
| `uv run tools/campaigns/build.py --check` | validate the campaign manifests |
| `uv run tools/reports/stack.py --check` | fail when the "Full stack" section of a report is stale |
| `uv run tools/reports/drivers.py --check` | fail when the page or the tables of the official drivers are stale |
| `uv run tools/reports/atlas.py --check` | fail when the data of the benchmark atlas is wrong or its page is stale |
| `uv run tools/reports/page.py --check` | fail when a public page, the index, a cover or a social image is stale, or when a page has no entry in `pages.yaml` |

On a Mac, `run_tests.py` can wait for the large suites of other sessions ([why](../README.md#running-the-tests)).

`task check` runs all seven. The CI runs the same seven commands. The secret scan is in the [main README](../README.md#secret-scanning).

## Campaigns: `tools/campaigns/`

| Script | Use |
|---|---|
| `campaign.py` | add an idea, open, change and close a campaign, list what one needs before its first run (`ready`), list the stale ones. Start here |
| `build.py` | validate the manifests, and write the tracker page |
| `runtime.py` | measure the run time and the tokens that a campaign recorded |
| `backfill.py` | write a draft manifest for an old campaign directory that has none |
| `index.py`, `load.py`, `old_tests.py`, `readiness.py`, `schema.py`, `technical.py` | parts of `build.py`; do not run them. `old_tests.py` finds the [replaced tests](../reports/README.md#when-a-test-replaces-another-one) in the plans that wait |

## Reports: `tools/reports/` and `tools/publish/`

| Script | Use |
|---|---|
| `reports/covers.py` | draw the abstract cover of a public page from its category, composition and seed, the band at the top of the index and the icons of the category buttons; `reports/page.py` calls it |
| `reports/page.py` | write the common frame of every public page, the index and the social images, from `pages.yaml` |
| `reports/fonts.py` | write the two font files of the public pages from the Google Fonts originals. Run it only to change a font |
| `reports/stack.py` | write the "Full stack" section and the effort line of each report, from `stacks.yaml` |
| `reports/drivers.py` | write the page and the tables of the official drivers, from `stacks.yaml` |
| `reports/atlas.py` | write the page of the public benchmarks and of our tests, from the three files of `reports/atlas/` |
| `reports/atlas_drawings.py` | the small drawing of each test in the first table of that page; `atlas.py` imports it |
| `reports/charts.py` | the bar, interval and line charts of a report, as HTML and SVG with no script; `drivers.py` imports it |
| `reports/memory_after_load.py` | the memory that a model takes after the load, from the samples of the campaigns |
| `artifacts_data.py` | write the data of `reports/artifacts.html` from the results of three campaigns |
| `opencode_metrics.py`, `build_opencode_metrics.sh` | write `reports/opencode-metrics.html` from the OpenCode database of this Mac |
| `publish/add-default-favicon.py`, `publish/fix-layout-arms.sh` | steps of the publish workflow; do not run them by hand |

## The rig: `tools/scripts/`

[docs/rig-operations.md](../docs/rig-operations.md) tells how to operate the rig, and which installer to run after a merge.

| Path | Use |
|---|---|
| [`rig-drivers/`](scripts/rig-drivers/README.md) | the launchers of the official models and of the embedding service |
| [`rig-panel/`](scripts/rig-panel/README.md) | the web page that starts, stops and changes the model |
| [`rig-live/`](scripts/rig-live/README.md) | the web page that shows the campaign that runs, and replays a finished step |
| [`rig-router/`](scripts/rig-router/README.md) | the one address of the apps, with its own panel |
| `rig.py`, the command `rig` | show the state of the rig, list the slots, load or unload a model, reserve the rig for a campaign, pause a campaign, save its recordings, and show, list or delete a note of the agent on the live page, from a terminal ([use](../docs/rig-operations.md#the-rig-command)) |
| `rig_weights_check.py` | compare the weights on the rig with their records; it deletes nothing |
| `rig-weights.tsv` | the record of each weight outside the drivers |

## Campaigns on the rig: `bench/`

[`bench/`](bench/README.md) starts a model server, measures it, stops it, and runs a queue of such runs. Its README tells how to
write a campaign. Do not write a new wrapper, queue, memory sampler or speed probe. [Tests of the rig](../docs/rig-tests.md) says
which test to run, and when.

## Benchmark runner

[`local-llm-bench-m4-32gb/`](local-llm-bench-m4-32gb/README.md) runs and grades the knowledge, code and tool-calling tests.

## Older scripts

Do not use them for new work. Closed campaigns and rollbacks need them.

| Script | Why it stays |
|---|---|
| `scripts/serve-flashnext-splash.sh` | the older name of `rig-drivers/serve-flashnext.sh concise --text-only`; closed campaigns call it |
| `scripts/serve-flashnext-daily-driver.sh` | the rollback driver of Flash-Next (mlx-serve, port 11234) |
| `scripts/toggle-thinking.py` | changes the template of one Qwen3.6-27B pack in LM Studio, which the rig does not use now |

`tools/tests/test_tools_readme.py` fails when a script is not in this page.
