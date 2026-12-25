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
├── CLAUDE.md                     Pointer to AGENTS.md for Claude Code sessions
│
├── docs/                         Reference & hardware docs (stable, not per-run)
│   ├── machine-configuration.md  Chip, RAM, OS
│   ├── local-llm-reference.md    Which model to reach for, per task
│   ├── testing-plan.md           Master plan: phases, status, per-model verdicts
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
├── tools/                        Benchmarking tools (git submodules)
│   ├── local-llm-bench-m4-32gb/  Knowledge + tool-calling (MMLU, HE, MATH, …)
│   ├── local-llm-bench/          Scenario / real-workflow (ops-agent, tok/s)
│   ├── campaigns/                Campaign dashboard generator
│   └── scripts/                  Shared helpers (toggle-thinking.py)
│
├── reports/                      Self-contained Chart.js dashboards (GitHub Pages)
├── research/                     Deep-dive notes (cross-model analysis)
└── vendor/                       Unrelated third-party infra kept locally
```

The **canonical per-model scoreboard lives inside the submodules'** own
`results/` trees (committed with the tool that produced them). `bench/` is this
rig's orchestration and scratch layer — see [AGENTS.md](AGENTS.md) for the
boundary and the tracked-vs-ignored split.

## First-time clone

```bash
git clone https://github.com/snagnever/macstudio-local-llm.git
cd macstudio-local-llm
git submodule update --init --recursive
```

## Secret scanning

This repository is public. A `pre-commit` hook runs `gitleaks` on the staged
changes and blocks a commit that contains a secret. Install the hook once
after cloning:

```bash
brew install gitleaks pre-commit
pre-commit install
```

The `secret-scan` GitHub Actions workflow repeats the scan on every pull
request and on `main`. Both read the allowlist in `.gitleaks.toml`.

## Running the tests

```bash
python3 tools/ci/run_tests.py                        # every suite
python3 tools/ci/run_tests.py bench/harness-matrix/tests   # one suite
```

The script needs `uv` and the submodules. It finds every tracked `tests/` directory with a `test_*.py` file, so a new
campaign needs no registration. It does not run the shell tests (`tests/test_*.sh`) of a few campaigns: run them by hand.

The `tests` workflow also checks that the generated pages are current. It runs on Linux and does not block a merge. It
leaves out the tests with the marker `mac`, which need a tool of macOS, such as `sandbox-exec`. The script runs them on
a Mac.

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

**Scenario / throughput (upstream-style runner):**

```bash
cd tools/local-llm-bench
python3 bench.py   # see its README for scenario flags
```

A campaign's driver scripts wrap these runners — e.g.
`bench/deepseek-v4-flash/scripts/run-deepseek-v4-flash-math.sh`. Each campaign's
`plan.md` is its runbook. After a run, refresh the dashboards from `reports/`
(see `reports/README.md`).

## Picking a model

[`docs/local-llm-reference.md`](docs/local-llm-reference.md) is the quick lookup
— which model to use for coding, tool-calling, reasoning, vision, etc. Per-model
detail lives in [`docs/models/`](docs/models/); the headline scores are
summarised in
`tools/local-llm-bench-m4-32gb/results/M4_MAX_128GB_NOTES.md`.

## Master plan

[`docs/testing-plan.md`](docs/testing-plan.md) is the orchestration document:
model phases, current status across all benches, per-model run order, and what's
next. Update it as facts change.

## Updating submodules

```bash
# Pull the latest commits of both submodules' tracked branches:
git submodule update --remote
git add tools/local-llm-bench tools/local-llm-bench-m4-32gb
git commit -m "Bump benchmarking submodules"
```

The `tools/local-llm-bench` submodule tracks the
`results/m4-max-128gb-40gpu` branch (where this rig's results live), not
`main`. The `tools/local-llm-bench-m4-32gb` submodule tracks `main` on the
`snagnever/` fork.
