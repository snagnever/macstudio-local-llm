# macstudio-local-llm

Benchmarking workspace for the local LLMs running on this Mac Studio M4 Max
(128 GB unified memory). It centralises the benchmarking **tools**, the
per-campaign **runs** they produce, the **dashboards** that visualise them, the
**model reference** that maps each model to its best use case, and the
**fixes** applied to make specific models work on this stack.

> **New here? Read [AGENTS.md](AGENTS.md).** It's the map: what each directory is
> for and where a new file belongs. Following it keeps the layout coherent.

## Layout

```
.
├── AGENTS.md                     Organization contract — where everything goes
├── CLAUDE.md                     Symlink to AGENTS.md, so Claude Code loads it in every session
│
├── docs/                         Reference & hardware docs (stable, not per-run)
│   ├── machine-configuration.md  Chip, RAM, OS
│   ├── rig-operations.md         The panels, services and ports of the rig
│   ├── official-drivers.md       The models that the rig uses
│   ├── rig-tests.md              Which test to run on the rig, when and how
│   ├── standard-benchmarks.md    The benchmarks that a new model runs, and how to compare
│   ├── local-llm-reference.md    How to connect an app to them
│   ├── testing-plan.md           Historical plan of the LM Studio campaigns
│   ├── models/                   One card per model (flat file, or folder when
│   │                             it has writeups: README.md = card + writeups)
│   └── mlx-lm/                   Runtime writeups not tied to one model
│
├── bench/                        Benchmark campaigns (one dir per campaign)
│   ├── backlog.yaml              Ideas without a directory yet
│   └── <campaign>/
│       ├── plan.md               Runbook (plan-<topic>.md if several)
│       ├── campaign.yaml         Index data: status, verdict, links (tracked)
│       ├── scripts/              Driver .sh + probe .py            (tracked)
│       ├── results/              Distilled .jsonl / summaries      (tracked)
│       └── logs/                 Raw logs, run dirs, GPU traces     (gitignored)
│
├── fixes/                        Things we apply to make models work
│   ├── mlx-lm/                   Runtime patches + notes
│   └── <model>/                  Chat-template overrides, install scripts
│
├── tools/                        Benchmark runner and shared scripts (README.md: the list)
│   ├── local-llm-bench-m4-32gb/  Knowledge + tool-calling (MMLU, HE, MATH, …)
│   ├── campaigns/                Campaign manifests and tracker
│   ├── ci/                       Test runner and checks of the CI
│   ├── reports/                  Full stack and driver tables of the reports
│   ├── publish/                  Steps of the publish workflow
│   └── scripts/                  The rig: launchers, model panel, router
│
├── reports/                      Self-contained Chart.js dashboards (GitHub Pages)
├── research/                     Deep-dive notes (cross-model analysis)
└── vendor/                       Unrelated third-party infra kept locally
```

The results of each campaign are in `bench/<campaign>/results/`. See [AGENTS.md](AGENTS.md) for the rules on what is
tracked and what is ignored.

## First-time clone

```bash
git clone https://github.com/snagnever/macstudio-local-llm.git
cd macstudio-local-llm
```

## Use and operate the rig

| You want to | Open |
|---|---|
| See or change the model that runs | the model panel, <http://mac-studio:4002/ui/> ([README](tools/scripts/rig-panel/README.md)) |
| Use the rig while a campaign runs, and let the campaign go on later | [`rig pause` and `rig resume`](docs/rig-operations.md#use-the-rig-during-a-campaign) |
| See the requests and the keys of the apps | the router panel ([README](tools/scripts/rig-router/README.md#web-panel)) |
| Connect an app | [docs/local-llm-reference.md](docs/local-llm-reference.md) |
| Know the services and ports, or what to do after a restart or a merge | [docs/rig-operations.md](docs/rig-operations.md) |
| Choose a test for a new model, engine or template, and run it | [docs/rig-tests.md](docs/rig-tests.md) |
| Find a helper script | [tools/README.md](tools/README.md) |

The pages open only on a device of the tailnet.

## Secret scanning

This repository is public. A `pre-commit` hook runs `gitleaks` on the staged
changes and blocks a commit that contains a secret. Install the hook once
in each clone, on each machine. One installation covers all the worktrees of a clone:

```bash
brew install gitleaks pre-commit
pre-commit install
```

The `secret-scan` GitHub Actions workflow repeats the scan on every pull
request and on `main`, and a pull request cannot merge without it. Both read
the rules and the allowlist in `.gitleaks.toml`.

The scan does not find every secret. It cannot tell the password of the router
panel (24 hex characters) from a hash, and it accepts 64 hex characters without
the prefix `sk-`. Never write the content of a key file in a document, a log or a
commit: write its path. If a key reaches GitHub, replace the key first. To
remove the commit is not enough.

The live page of the rig has [its own check](tools/scripts/rig-live/README.md#keys-and-private-data), which hides the keys and the private data of the rig in all that it sends.

## Running the tests

```bash
python3 tools/ci/run_tests.py                        # every suite
python3 tools/ci/run_tests.py bench/harness-matrix/tests   # one suite
python3 tools/ci/run_tests.py --changed origin/main        # the suites that your commits can reach
```

The script needs `uv`. It finds every tracked `tests/` directory with a `test_*.py` file, so a new
campaign needs no registration. On a pull request and on a push to `main`, the CI runs it with `--changed`. The slow
suite `tools/bench/tests` then runs only when one of its inputs changed (`INPUTS` in the script). Every night, the CI runs
every suite. The script does not run the shell tests (`tests/test_*.sh`) of a few campaigns: run them by
hand.

The `tests` workflow also checks that the generated pages are current. It runs on Linux and does not block a merge. It
leaves out the tests with the marker `mac`, which need a tool of macOS, such as `sandbox-exec`. The script runs them on
a Mac, where it splits two slow suites into several processes (`SPLIT` in the script).

On a Mac, at most two of these large suites run at a time, also when several sessions or worktrees run the script. A suite
that waits prints `waits`, and its limit of 300 s starts after the wait. A Mac with an antivirus starts about 500
processes per second for all the tests together, so more tests at a time are not faster.

macOS also checks each new program at its first start, one at a time. A test of `tools/tests` that needs a fake program
writes it with `fake()` of `tools/tests/fakes.py`, which uses one file for each content.

A test that needs the weights or the engines of the rig has the marker `rig`. The script and the CI leave it out. On
the rig, run these tests with:

```bash
uv run --no-project --python 3.12 --with pytest pytest bench/engine-updates-2026-10/tests -m rig
```

## Running a benchmark

**Knowledge + tool-calling (the M4 Max fork):**

```bash
cd tools/local-llm-bench-m4-32gb
# read the README for full setup (uv venv, LM Studio URL)
LMSTUDIO_URL=http://<host>:1234/v1 python3 scripts/bench2.py mmlu --examples 100
```

**Scenario / throughput (old runner):** no campaign has used it since July 2026. To repeat an old test, clone the fork
at the commit that the campaigns used:

```bash
git clone https://github.com/snagnever/local-llm-bench.git tools/local-llm-bench
git -C tools/local-llm-bench checkout d3bfbf5eb2a1ded79cee7f30a05e11ee3bf19f6e
```

A campaign's driver scripts wrap the runner — e.g.
`bench/deepseek-v4-flash/scripts/run-deepseek-v4-flash-math.sh`. Each campaign's
`plan.md` is its runbook. After a run, refresh the dashboards from `reports/`
(see `reports/README.md`).

## Picking a model

[`docs/official-drivers.md`](docs/official-drivers.md) is the only source for the models that the rig uses.
[`docs/local-llm-reference.md`](docs/local-llm-reference.md) tells how to connect an app to them. Each model that was
measured has a card in [`docs/models/`](docs/models/). The results are in `bench/<campaign>/results/`, and the
[campaign tracker](https://snagnever.github.io/macstudio-local-llm/campaigns.html) lists every campaign.

## The grader

`tools/local-llm-bench-m4-32gb/` is a copy of the fork
[snagnever/local-llm-bench-m4-32gb](https://github.com/snagnever/local-llm-bench-m4-32gb) at the commit `0b9b6fc4`. The
original is by vicnaum, with the MIT license. Change it here, in a normal pull request. The fork stays on GitHub because
old commits of this repository point to it.

## License

The [MIT license](LICENSE) covers the work of the author of this repository. It does not cover third-party material,
which keeps its own license and copyright:

| Path | Origin and license |
|---|---|
| `tools/local-llm-bench-m4-32gb/` | Copy of a fork of the project by vicnaum, [MIT](tools/local-llm-bench-m4-32gb/LICENSE). The posts and pages of other people in its `notes/` belong to their authors |
| `vendor/web-search-mcp/` | [web-search-mcp](https://github.com/mrkrsl/web-search-mcp) by Mark Russell, MIT in its `package.json` |
| `fixes/` | The patches to `mlx-lm` and the chat templates of the models keep the license of the original project or model. `swift15-effort-tail.jinja` comes from the Swift 1.5 weights (Swift Open License v1.0 and Qwen Community License 1.0) |
| `bench/agent-build-off/demos/` | The 3D models and the sounds are CC0. See [the attribution](bench/agent-build-off/demos/codex-astra/public/assets/ATTRIBUTION.md) and [the README of `claude-opus5`](bench/agent-build-off/demos/claude-opus5/README.md) |
| `bench/layout-skill-bench/demos/*/.agents/skills/` | Third-party agent skills. The source is in the `skills-lock.json` of each demo |

The same rule holds for any other file that names another author or license, and for the benchmark questions that the
result files quote.
