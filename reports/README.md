# reports/ — maintenance guide

Self-contained dashboards and pages for local-LLM benchmarks on the Mac Studio (M4 Max / 128GB):

| File | What it shows | Primary scope |
|---|---|---|
| `index.html` | **Index of the published site** — one card per published page and demo: the Flash-Next and 27B campaign dashboards, the local benchmarks, the harness/agent pages, and the playable demos (`demos/build-off/*`, `demos/layout/*`). Static HTML with a text filter. When you publish a new page in `reports/`, add its card here | Site entry point: the list of all work |
| `campaigns.html` | **Campaign tracker** — status of every benchmark campaign in three tabs: table, kanban and timeline, with filters. Also lists the ideas in the backlog. Built by `uv run tools/campaigns/build.py` from `bench/*/campaign.yaml` and `bench/backlog.yaml`; also writes `campaigns.json` | Status, verdict and links of all campaigns in `bench/` |
| `benchmarks.html` | **Benchmark dashboard (the landing page `index.html` until 2026-09-14)** — headline findings in one scroll: decode speed, long-context wall time, quality benchmarks (LiveCodeBench, τ²-bench), the hallucination and RAG experiments, reasoning probes, cross-harness consistency, and SVG draw quality. Its own inline data + Chart.js; links out to `harness-matrix-svgbench.html` | Entry point: the short story across all 9 benchmark datasets |
| `benchmark-charts.html` | On-rig measurements (accuracy n=100, LCB n=50, tool calling, throughput, speed probe, prefill, elapsed) | The local runs themselves — what was actually measured on this rig |
| `quality-benchmarks-charts.html` | Local-vs-frontier comparison using **published** scores (MMLU-Pro, GPQA, SWE-V, AIME, LCB v6, T-Bench, MMMU) | How the local models rank against frontier / open-weight references |
| `terminal-bench-scoreboard.html` | **Dedicated Terminal-Bench 2.0 page** — 9-model ranking + interactive 89-task × 9-model pass/fail matrix (per-question descriptions, category/difficulty/budget, solve-rate column, MiniMax budget-recovery markers) | Task-by-task T-Bench detail: who solved what, where the local frontier sits |
| `harness-matrix-svgbench.html` | **Dedicated SVGBench page** — 84 artifacts across 6 harness × model pairs: leaderboard, take series, head-to-head, by-question breakdown, what one judge changed vs the old board, the unscored list, and a filterable gallery of all 201 SVGs with their scores. 112 drawings from four pairs (gpt-5.6-sol, gpt-6-astra, deepseek-v4.1-flash, deepseek-v4-flash-0731) have no verdict yet. Built from `bench/harness-matrix/results/svgbench/scores.json` | Agentic SVG drawing quality: what each pair drew and how it scored under a single judge |
| `opencode-metrics.html` | **Real-world opencode usage** per model and provider: TPS, TTFT, prefill, TPS/context, context size, cache hit, cost. Two sections — overview (compares all) and one selected model/provider (KPIs + per-day series). Built from the local `opencode.db`, not from a controlled benchmark | Observed field performance from day-to-day opencode use on this machine |
| `qwen38-flashnext-driver.html` | Flash-Next base: T_turn, warm/cold TTFT, cache hit, wired memory, and the 512K ceiling per quant × runtime. Built by `render_dashboard.py` from `summary.json`/`summary-b.json` | Campaign `bench/qwen38-flashnext-daily-driver-2026-09` |
| `qwen38-flashnext-overview.html` | Flash-Next base, October 2026 stack: campaign dashboard in the layout of the 27B `overview.html` — tiles, Performance / Runtimes & quants / Tests / Gates & queue / Quality / Uncensored (Sept) / Glossary tabs, bars with a metric selector, per-context matrix, filterable group table, gates per band, cheap quality table. Built by `consolidate_reports.py --profile 2026-10` + `render_overview.py --data bench/engine-updates-2026-10/results/reports-2026-10.json` | Campaigns `bench/engine-updates-2026-10` and `bench/qwen38-flashnext-daily-driver-2026-09` |
| `qwen38-flashnext-perf-lines.html` | Flash-Next, October 2026 stack: four runtimes (mlx-serve 26.10.1, oMLX 0.7.0, MTPLX 2.12.2, ds4), lines per context (32K→512K) in the layout of the 27B `perf-lines.html` — rig, notices, runtime cards, T_turn / warm TTFT / cold TTFT / decode / prefill / wired, cache-hit heatmap, all values. Built by `consolidate_reports.py --profile 2026-10` + `render_perf_lines.py --data bench/engine-updates-2026-10/results/reports-2026-10.json` | Campaigns `bench/engine-updates-2026-10` and `bench/qwen38-flashnext-daily-driver-2026-09` |
| `qwen38-flashnext-swift15.html` | Flash-Next, Swift 1.5 vs the iQ-MLX pack on mlx-serve 26.10.1, written for readers outside the repo (model names, no gates): headline tiles, time per question as dot plots with a "finished first" bar, total suite time, tokens per answer and generation speed, accuracy, then seconds per correct answer, LiveCodeBench by difficulty, thinking/answer tokens, short tasks, agent-turn speed at 32K/128K and the full table; recommended (t1) and greedy (t0) sampling on a switch. Built by `render_page.py` from `results/ab/` + `tturno-summary.json` + `reports-2026-10.json` | Campaign `bench/swift15-flashnext-2026-10` |
| `qwen38-flashnext-concurrency.html` | Can one Mac Studio serve Claude Code, and two sessions at once? Written for readers outside the repo, by use scenario and in seconds a person waits: one session, two sessions in daily use, the worst case (both read a big prompt), three and four sessions, 256K, a recommendation and a coverage matrix, on Splash 1.5.0 and mlx-serve 26.10.3, with real Claude Code sessions (one, two, two with subagents, `--decode-share 1.0`) from the 2026-10-30 campaign; the mlx-serve 26.10.1 campaign sections sit in the appendix. Built by `render_report.py` from `results/*.jsonl`, `cc-*.json`, `req-*.jsonl`, `claude-summary*.json` and the verdict `.env` files of the three campaigns | Campaigns `bench/claude-code-concurrency-2026-11`, `bench/splash-concurrency-2026-10` and `bench/flashnext-concurrency-2026-10` |
| `qwen38-flashnext-uncensored-speed.html` | Speed of three uncensored Flash-Next packs against the standard pack, written for readers outside the repo: agent turn ratio with the 1.05 limit, tokens per second with one dot per server boot, cold first token, peak memory, and what stays the same (warm start, cache reuse). Static page with inline SVG charts, no JavaScript; shares the CSS and chart module of the harness-delivery page. Built by `render_speed_report.py` from the 24 `results/<arm>-<context>-t1.0-s<N>.jsonl` files | Campaign `bench/swift-uncensored-2026-11` |
| `qwen38-flashnext-harness-delivery.html` | Four coding harnesses (Claude Code, OpenCode, pi, dsh) on one local model, written for readers outside the repo: 112 sessions on 7 tasks judged by a hidden check, harness × task heatmap, time per task, standard against uncensored pack, the refusal probe of three uncensored packs, agent-turn speed, the 7 failures and three defects found in the benchmark. Static page with inline SVG charts, no JavaScript. Built by `render_report.py --card` from `results/sessions/*.json` and the refusal and speed results of `bench/swift-uncensored-2026-11` | Campaigns `bench/harness-delivery-2026-11` and `bench/swift-uncensored-2026-11` |
| `qwen38-flashnext-rig-card.html` | Model card of Flash-Next (driver: Swift 1.5) on the M4 Max 128 GB, written for readers outside the repo: recommended stack, timeline of runtimes and releases, speed by context, weights, uncensored variants, memory, parameters, effort, parallel sessions, agent work and limits. Self-contained page with inline charts. |
| `flashnext-ngram-table-q8.html` | Precision of the Flash-Next n-gram (PLE) table: the IQ4_NL table of the daily driver until 2026-12-17, third-party IQ4_NL against Q8_0 measurements, community reports and the proposed A/B campaign with its decision rule. Self-contained page with inline charts, edited by hand. Written before the campaign ran | Research note `research/flashnext-ngram-precision-20261209.md` and campaign `bench/flashnext-ngram-q8-2026-12` (done 2026-12-17; its summary has the rig results) |
| `flashnext-vs-qwen4-inkling.html` | Qwen4-35B-A3B and Swift-Inkling-2-Mini against Flash-Next Swift 1.5 on Splash 1.7.7, written for readers outside the repo: memory, agent turn per context size, tokens against time in Claude Code, tool calls with a frequency penalty, the seven adoption rules and when a small model is worth a try. Self-contained page with inline SVG charts, edited by hand | Campaign `bench/stack-updates-2026-12`: the model decision |
| `stack-updates-2026-12.html` | The whole December 2026 campaign, written for readers outside the repo: the four decisions, Splash 1.7.7 against 1.6.1, six quality suites with their minimums, Claude Code pairs, the 168-session agent matrix, the 6 sessions not done and what the results do not cover. Self-contained page with inline SVG charts, edited by hand | Campaign `bench/stack-updates-2026-12` |
| `qwen4-less-thinking-2026-12.html` | Total output tokens, total generation time and right answers of Qwen4-35B-A3B, Kvark-Sparkle-2.1, ThinkingCap and Swift on the same 264 questions, written for readers outside the repo. Self-contained page with inline charts, edited by hand | Campaign `bench/qwen4-less-thinking-2026-12` |
| `nemochonk-omlx-2026-12.html` | Measured results of NemoChonk-Nano 95B-A7B on oMLX 0.8.8, written for readers outside the repo: the eight rules, speed by context, effort high against max, memory per phase and limits. Self-contained page with inline charts, edited by hand | Campaign `bench/nemochonk-omlx-2026-12` |
| `nemochonk-vs-drivers-2026-12.html` | NemoChonk-Nano against Flash-Next and slots 1 and 2 of Qwen4-35B-A3B, written for readers outside the repo: agent turn, right answers with paired tests, thinking, generation time, memory and which model to use. Self-contained page with inline charts, edited by hand | Campaigns `bench/nemochonk-omlx-2026-12`, `bench/flashnext-ngram-q8-2026-12`, `bench/qwen4-less-thinking-2026-12`, `bench/stack-updates-2026-12` |
| `flashnext-uncensored-lora-2026-12.html` | Swift 1.5 Flash-Next without refusals: the Heretic v2 adapter, the mrfakename LoRA and the merged Heretic v2 pack against the driver, with earlier numbers of the base model, written for readers outside the repo. Self-contained page with inline charts, edited by hand | Campaign `bench/flashnext-lora-uncensored-2026-12` |
| `qwen38-flashnext-splash-versions.html` | Splash 1.4.0, 1.5.0, 1.6.0, 1.6.1 and 1.7.7 with the same Swift 1.5 weights, written for readers outside the repo: one session, two 256K sessions, a 64 GB limit, Claude Code with subagents, 1M of context, weights and quality. Self-contained page with inline SVG charts, edited by hand. Add a version here when a campaign measures one | Splash campaigns from October to December 2026 |
| `overview.html` | Older, standalone dashboard on the Qwen3.8-27B prefix-cache, MTP & runtime selection work. Predates the current dashboards above and is **preserved as-is** (not maintained) so the published site keeps its existing URL | Historical: Qwen3.8-27B prefix-cache/MTP runtime selection |
| `perf-lines.html` | Older, standalone dashboard: end-to-end Qwen3.8-27B speed to 256K context across five runtime/quant/prefix-cache/speculation configurations. Predates the current dashboards above and is **preserved as-is** (not maintained) so the published site keeps its existing URL | Historical: Qwen3.8-27B speed-to-256K runtime comparison |

`benchmark-charts.html` and `quality-benchmarks-charts.html` share a common runtime, `charts-common.js`, and the same two-array data model (`MODELS` + `RESULTS`). Each page still has its own roster, colors, and prose — they are not merged — but the machinery (filter bar, chart builders, scoreboard, sortable/best-highlight helpers) lives in one place. A fix to the machinery is a single edit to `charts-common.js`; a data change is an edit to the `RESULTS`/`MODELS` arrays inline in one page.

## Full stack and thinking effort

Every report that compares models has a line with the thinking effort below its header, and ends with the section "Full
stack of every model on this page". `tools/reports/stack.py` writes both from `tools/reports/stacks.yaml`. Edit the YAML
file, not the HTML between the `stack:start` and `effort:start` comments: `catalog.models` has the parameters of each
model, and `catalog.weights` has the packs. Run the tool again after a renderer rebuilds a page:

```bash
uv run tools/reports/stack.py          # write
uv run tools/reports/stack.py --check  # CI check, writes nothing
```

The rule and the columns are in [`AGENTS.md`](../AGENTS.md#reports-thinking-effort-and-full-stack).

## Site favicon

The default is a blue Mac Studio silhouette with a white terminal prompt and
a transparent background, designed for 16 px browser tabs. The SVG lives at `assets/studio-prompt/favicon-prompt.svg`
and works in both light and dark browser themes. The `favicon.ico` at the site
root uses the same design in 16, 32, and 48 px sizes for fallback. The full
Studio Prompt logos and circular variants remain in `assets/studio-prompt/`.

After assembling the site, the publish workflow runs
`python3 tools/publish/add-default-favicon.py site`. It adds relative icon links
to the index, reports, and demo pages, including reused builds. Pages with a
`<link rel="icon">` (or `shortcut icon`) keep their own icon. Demo authors can
declare that link in the demo itself. To preview the default locally, run the
same command on a copy of the assembled tree and serve that copy.

## Architecture

Three files, no build step, no network beyond the two CDN `<script>` tags:

- `charts-common.js` — shared runtime, exposes one global `window.ChartsCommon`. Loaded via a plain `<script src="charts-common.js">` (classic script, **not** an ES module — modules would break `file://` opening under CORS). Holds: theme + datalabels + the `Show data labels` toggle, the global filter state + sticky filter bar, chart builders (`buildGroupedChart`, `buildRankedChart`, `buildScatterChart`, `buildRadarChart`), data derivation (`metricValue`, `seriesFor`, `deriveRanked`), and the scoreboard (`buildScoreboard`, `setupSortableTable`, `highlightBestPerColumn`, `applyTableFilter`).
- `benchmark-charts.html`, `quality-benchmarks-charts.html` — each holds its own `MODELS` + `RESULTS` inline at the bottom of `<main>`'s `<script>`, then a handful of builder calls. Open in a browser or attach via the Launch preview panel.
- Renderer: Chart.js 4.4.1 + chartjs-plugin-datalabels 2.2.0, both via CDN. Keeping the pages offline-capable would only require vendoring those two files into `reports/vendor/` and repointing the `<script src>` — not done today.

### Data model (`MODELS` + `RESULTS`)

Everything on a page — every chart, the scoreboard, the filter bar, the scatter, the radar — derives from two inline arrays. **Numbers live exactly once, in `RESULTS`.**

- **`MODELS`** — one record per model: `{ id, tier, arch, quant, color, label, chartLabel, ... }`.
  - `tier` is `'local' | 'frontier' | 'open'`. `arch` (`'dense'|'moe'`) and `quant` are optional — frontier/open reference models omit them (and therefore always pass the arch/quant filters; the tier pill is what hides them).
  - `label` is the short name (filter checkbox + scoreboard cell). `chartLabel` is the longer legend label for grouped charts. On `benchmark-charts.html`, `refLabel`/`refNote` are the label/footnote used in the ranked "vs frontier" charts; `refExclude:true` keeps a model out of those ranked charts entirely (used for `agents-a1-xl-mlx`).
  - `diskGB` (benchmark page) feeds the scatter bubble radius. `rankedOnly:true` (quality page) keeps a model out of the scoreboard/headline/checkboxes/radar and only shows it in the ranked charts (used for `gemma-4-31b`, which appears only in T-Bench).
  - `provider` and `family` are the identity dimensions surfaced as **filter pills** and as columns in the Models table. `provider` = weights creator/vendor (`Alibaba (Qwen)`, `Google`, `DeepSeek`, `Anthropic`, `OpenAI`, `Meta`, `NVIDIA`, `Moonshot AI`, `InternScience`, `MiniMax`); `family` = model line (`Qwen3-Coder`, `Qwen3.6`, `Gemma 4`, `Agents-A1`, `Claude Opus`, `Claude Sonnet`, `GPT`, `Gemini`, `DeepSeek`, `Llama`, …). Both are optional but should be set on every record so the pills group cleanly.
  - `hf` is the HuggingFace repo URL for the on-disk quant (from `../docs/models/*.md`). The Models-table row wraps the model name in a link to it. Reference (frontier) models omit `hf`.
  - **Telemetry fields** (local models with a qualifying speed probe only): `peakRamGB`, `cpuPct`, `gpuPct`, `powerW`, `probeN` (sample count), `probeDate`, and optional `probeNote`. These populate the **Peak RAM** column and the **Resource usage** section. They are hand-entered from the speed-probe artifacts (see "Speed probe" below) and only added when `probeN ≥ 10`; models below the gate or without a probe omit them and render `—`.
- **`RESULTS`** — one tidy record per measured value: `{ model, metric, value, ...selector, note? }`. `value:null` means "not run" (renders as a gap / `—`). The extra selector key names the axis:
  - benchmark page: `metric:'accuracy'|'toolScore'|'toolTps'|'genTps'|'effTps'|'prefillEffTps'|'probeSeconds'|'probeReasonTok'|'elapsedMin'` with `bench` / `suite` / `scenario` / `context` / `prompt` as appropriate.
  - quality page: `metric:'score'`, `bench` ∈ `{MMLU-Pro, GPQA, SWE-V, AIME, LCB, TBench, MMMU}`.
  - `note` is a per-record footnote (e.g. `"'26"`, `"(measured; comm ~80)"`, `"(P)"`) appended to that model's label **in the ranked chart for that benchmark only** — so a model can carry a different note per benchmark.

A value is fetched with `ChartsCommon.metricValue(RESULTS, id, query)` where `query` is the metric + selector (e.g. `{metric:'accuracy', bench:'MMLU'}`). `seriesFor(...)` returns an ordered array for grouped/line datasets; `deriveRanked(...)` returns the filtered, sorted rows for a ranked chart.

### Filtering & the sticky filter bar

`createFilterBar(...)` renders a sticky bar under the header with: per-model checkboxes (local models only — frontier/open are governed by the tier pills), **All/None**, and pill toggles for **Tier / Provider / Family / Arch / Quant**, plus the section anchor-nav. A model is visible when `checked ∧ tier ∧ provider ∧ family ∧ arch ∧ quant` all pass. Each pill group only renders when the roster has ≥2 distinct values for it, so a page with a single provider simply won't show the Provider pills. Every chart, the scoreboard, the Models table, and the Resource-usage table react instantly:

- **Grouped bar / line charts** keep every dataset and hide filtered ones in place (`setDatasetVisibility`) — the legend stays complete (struck-through when hidden), and clicking a **local** model's legend entry toggles it globally across all charts + the checkboxes.
- **Ranked horizontal charts** drop filtered rows and re-rank.
- **The scoreboard** hides filtered rows and recomputes the green best-per-column highlight over the visible rows.
- **The Models table and the Resource-usage table** hide filtered rows the same way (`applyTableFilter` by `data-model-id`).
- **The radar** has its own separate 2–3 model picker; the global filter only constrains which models the picker offers.

### New visualizations

- **Quality-vs-speed scatter** (`benchmark-charts.html` only — the quality page has no throughput data): benchmark score vs generation tok/s, bubble radius ∝ disk GB. The y-axis `<select>` picks a benchmark; **Composite** averages the six accuracy suites (skipping any that are missing, flagged in the tooltip).
- **Model radar** (both pages): up to 3 models across the 0–100 benchmark axes. Axes are **fixed 0–100** — every axis is already a percentage, and fixed bounds keep the polygon shapes comparable no matter which models are selected (min-max normalization would silently change a model's shape when the comparison set changes). No throughput axis; the scatter covers that.
- **Resource usage** (both pages): a static, sortable, filter-aware table (`#telemetryTable`) with **Peak RAM / Avg CPU % / Avg GPU % / Peak power / Samples / Probe date** per local model. Unlike the charts it is **not** derived from `RESULTS` — the rows are hand-authored HTML (one `<tr data-model-id="…">` per model, matching the `MODELS` telemetry fields), because telemetry only exists for the subset of models with a speed probe. Models without a qualifying probe (`probeN < 10` or none) still get a row, rendered as `—`, so the filter and the roster stay complete. Wire it with `C.setupSortableTable('telemetryTable')` + `state.onChange(st => C.applyTableFilter('telemetryTable', state, {}))`.
- **Category anchor-nav**: the section links in the filter bar scroll to full-width `<h2 class="category-heading">` headings. These are plain scroll anchors, not show/hide tabs — a `display:none` container renders a Chart.js canvas at 0×0, and anchors also keep Cmd+F / full-page printing working.

## Where the data comes from

### 1. Accuracy benchmarks (HumanEval, MMLU, MATH, DROP, GPQA, LiveCodeBench) and tool-calling

**Source dir:** `local-llm-bench-m4-32gb/benchmarks/runs/`

**Benchmark list as of 2026-05-17:** `mmlu`, `math`, `humaneval`, `gpqa`, `drop`, `livecodebench`.
`livecodebench` is loaded directly from `livecodebench/code_generation_lite` on HuggingFace
Hub (the dataset's loading script is no longer accepted by modern `datasets`; the loader
reads the JSONL shards via `huggingface_hub.hf_hub_download`). Use `--lcb-version
release_v6` (default) for the broadest, most contamination-resistant snapshot. The
summary JSON keeps the same shape as the other accuracy benchmarks.

Each run produces three files:
- `<bench>_<model>_<timestamp>.jsonl` — per-question log
- `<bench>_<model>_<timestamp>_summary.json` — **the canonical scoreboard for that run**
- `console_<bench>_<model>.log` — live stdout (useful when the summary hasn't been written yet)

The summary JSON has this shape (extract from `humaneval_qwen_qwen3-coder-next_20260517_153426_summary.json`):

```json
{
  "benchmark": "humaneval",
  "model": "qwen/qwen3-coder-next",
  "score": 0.89,
  "score_pct": "89.0%",
  "correct": 89,
  "total": 100,
  "elapsed_min": 16.6,
  "model_config": { "size_gb": 60.3, "params": "80B", ... },
  "hardware": { "cpu": "Apple M4 Max", "total_ram_gb": 128, ... }
}
```

Tool-calling summaries (`toolcall_<suite>_<model>_<timestamp>_summary.json`) additionally have:
- `suite` ("jdhodges" or "veerman")
- `by_category` (per-skill breakdown: tool_selection, argument_accuracy, multi_tool, edge_cases, format_compliance)
- `fresh_tok_weighted_tps` — the throughput number plotted in the tool-calling tps chart

**Quick extraction command:**

```bash
for f in local-llm-bench-m4-32gb/benchmarks/runs/*_summary.json; do
  jq -r '[.benchmark // .suite, .model, .score_pct, .elapsed_min, (.fresh_tok_weighted_tps // "-")] | @tsv' "$f"
done | column -t
```

If a run is in progress (no `_summary.json` yet), tail the matching `console_*.log` and read the running score from the last line (format: `... score: NN%`).

### 1b. Terminal-Bench 2.0 (on-rig Phase A)

**Source dirs:**
- Canonical headline summaries: `tools/local-llm-bench-m4-32gb/benchmarks/runs/tbench_<model>_<timestamp>_summary.json` (same schema as the other accuracy benches — `score`, `score_pct`, `correct`, `total`, `elapsed_min`).
- Raw run dirs (per-task transcripts, logs, lockfiles): `bench/terminal-bench/logs/tbench-runs<run-name>/` with a `result.json` at the root.
- Driver scripts that launched each run: `bench/terminal-bench/logs/run-tbench-<run-name>.sh` — use these as templates when adding new models.

**Harness:** Harbor + LiteLLM proxy → LM Studio, terminus-2 agent in Docker (linux/amd64), `--concurrency 1`, `--agent-timeout-multiplier 0.5` (caps the 14 long-budget tasks; full-budget would land ≤5 pp higher). N=89 vanilla T-Bench 2.0 task set.

**Pass-rate extraction (from `result.json`):**

```bash
python3 -c "import json,sys; d=json.load(open(sys.argv[1])); ev=next(iter(d['stats']['evals'].values())); print(f\"{ev['metrics'][0]['mean']*100:.1f}% ({len(ev['reward_stats']['reward'].get('1.0',[]))}/{ev['n_trials']})\")" bench/terminal-bench/logs/tbench-runs<run-name>/result.json
```

…or just read the `_summary.json` if it exists (the runner writes one once the run finishes).

**Standings** — Phase A + B (7 models, on-rig 2026-05-24 → 2026-05-29) plus Phase-5 MiniMax-M2.5 (both GGUF quants, remote-model / MBP-Docker, 2026-07) and `qwen3.5-122b-a10b` (GGUF Q4_K_S, backfilled 2026-07-12). All live in `benchmark-charts.html` chartTBench + scoreboard and `quality-benchmarks-charts.html` chartTBench:

| Run dir | Model | Score |
|---|---|---|
| `coder-next` | qwen/qwen3-coder-next | **32.6 %** (29/89) |
| `qwen-27b` | qwen3.6-27b | **31.5 %** (28/89) |
| `qwen-35b-a3b-6bit` | qwen3.6-35b-a3b@6bit | **28.1 %** (25/89) |
| _(rig-side)_ | minimax-m2.5@q3_k_s | **25.8 %** (23/89) |
| `minimax-m2.5-iq2m-remote` | minimax-m2.5@iq2_m | **25.8 %** (23/89) |
| `qwen3.5-122b-a10b` | qwen3.5-122b-a10b (GGUF Q4_K_S) 🔴 | **24.7 %** (22/89) |
| `gemma-31b` | gemma-4-31b-it-mlx | **22.5 %** (20/89) |
| `gemma-26b-a4b-6bit` | gemma-4-26b-a4b-it-mlx@6bit | **21.3 %** (19/89) |
| `gemma-26b-a4b-4bit` | gemma-4-26b-a4b-it-mlx@4bit | **20.2 %** (18/89) |
| `gemma-e4b` | gemma-4-e4b-it-mlx | **4.5 %** (4/89) |

The two MiniMax-M2.5 quants **tie exactly at 25.8 % (23/89)** — the 78 GB UD-IQ2_M matches the 98.69 GB Q3_K_S on the agentic-shell loop, so the 2-bit quant costs nothing measurable on T-Bench. The IQ2_M run's initial 16 `EnvironmentStartTimeoutError` trials (a Docker LinuxKit VM wedge, not model failures) were recovered on a clean-Docker resume before scoring.

> **Budget diagnostic (why 25.8 % and not vendor's 51.7 %).** IQ2_M logged **46 `AgentTimeoutError`** at our standard `--agent-timeout-multiplier 0.5`, and `46/89 = 51.7 %` — tempting to blame the clock. Re-running timeout tasks at full (`1.0×`) and generous (`1.5×`) budget recovers only **~25–33 %** of them: the tight budget cost a few real points (verified-recoverable ≈ **27/89 = 30.3 %**, budget-boosted — not comparable to the `0.5×` cohort), but the rest of the gap is **structural** — throughput (2-bit @ ~40 t/s over LAN), tool-call JSON-format instability, and genuine capability misses; vendor's number is full-precision on datacenter GPUs. More budget mostly lets it *finish and be wrong*. Full analysis + failure taxonomy: [`bench/minimax-m2.5/iq2m-tbench-budget-diagnostic.md`](../bench/minimax-m2.5/iq2m-tbench-budget-diagnostic.md).

Full write-up (Phase A/B cohort): [`tools/local-llm-bench-m4-32gb/results/M4_MAX_128GB_NOTES.md`](../tools/local-llm-bench-m4-32gb/results/M4_MAX_128GB_NOTES.md). MiniMax-M2.5 T-Bench detail: the [budget diagnostic](../bench/minimax-m2.5/iq2m-tbench-budget-diagnostic.md) (both quants tie; the timeout-budget probes) and the [Docker-wedge recovery](../bench/minimax-m2.5/plan-iq2m-envfail-retry.md). For wall-clock per run, see the matching `tbench_<model>_<timestamp>_summary.json`.

**To refresh after a new run completes:**

1. Confirm the summary JSON exists at `tools/local-llm-bench-m4-32gb/benchmarks/runs/tbench_<model>_<timestamp>_summary.json`. If only the raw `result.json` is available, the score is `stats.evals.<key>.metrics[0].mean`.
2. In `benchmark-charts.html`, update (or add) the T-Bench `RESULTS` record: `{ model:'<id>', metric:'accuracy', bench:'TBench', value:<n> }`. The scoreboard T-Bench column reads it automatically. For the `chartTBench` bar's `— NN/89` suffix, update the `TB_ORDER` entry for that model (the order + fractions are chart-specific display, so they live in that one array).
3. In `quality-benchmarks-charts.html`, update (or add) `{ model:'<id>', metric:'score', bench:'TBench', value:<n>, note:'…' }` in `RESULTS`. The scoreboard and the `chartTBench` ranked chart both re-derive from it.
4. Refresh the subtitle of both T-Bench cards and the scoreboard hints with the new headline numbers (prose is not auto-derived).

### 2. Speed probe (3-prompt cold latency, system metrics)

**Source dir:** `local-llm-bench-m4-32gb/results/speed_probe/`

Pattern: `<model>_<timestamp>_results.json` + `<model>_<timestamp>_macmon.jsonl` (macmon power/temp samples).

The `results.json` has the three prompts (`trivial`, `mmlu_atmosphere`, `code_second_largest`) with per-prompt `elapsed`, `completion_tokens`, `reasoning_tokens` — that last field is what drives the "reasoning tokens emitted" chart.

System metrics block: `peak_ram_gb`, `peak_swap_gb`, `avg_gpu_pct`, `peak_power_w`, `samples`. **Trust nothing under ~10 samples** — that's a known quality issue for short runs (the coder-next probe only has 2 samples and the RAM/power numbers are statistically meaningless).

This block is also the source for the **Resource usage** table and the Models-table **Peak RAM** column (the `MODELS` telemetry fields `peakRamGB` / `gpuPct` / `powerW` / `probeN`). One field is **not** in `results.json`: **Avg CPU %** — `system_metrics` has no CPU aggregate, so compute it as the mean of per-sample `cpu_usage_pct` (a 0–1 fraction) from the matching `*_macmon.jsonl`, ×100. Cross-check: the mean of the macmon `gpu_usage[1]` fractions should match `avg_gpu_pct`. Extraction one-liner (run against the source dir, pick the run with `samples ≥ 10`):

```bash
python3 - "$STEM" <<'PY'
import json, sys
stem = sys.argv[1]  # e.g. qwen3.6-27b_20260517_172229
sm = json.load(open(stem + "_results.json"))["system_metrics"]
cpu = [json.loads(l)["cpu_usage_pct"] for l in open(stem + "_macmon.jsonl") if l.strip()]
print(f"peakRamGB={sm['peak_ram_gb']} gpuPct={sm['avg_gpu_pct']} powerW={sm['peak_power_w']} "
      f"probeN={sm['samples']} cpuPct={sum(cpu)/len(cpu)*100:.1f}")
PY
```

Note that some historical probe filenames (e.g. the 2026-04-08 `google_gemma-4-26b-a4b` run) did not record the quant — attribute those with a `probeNote` rather than guessing a precise quant match.

### 3. Throughput benchmarks (creative-writing, doc-summary, ops-agent, prefill-test)

**Source dir:** `benchmarking/local-llm-bench/results/<model-slug>/<scenario>/`

Each scenario directory contains:
- `<machine-config>_<backend>.json` — raw per-turn measurements
- `<machine-config>_<backend>.md` — pre-rendered markdown table
- `<machine-config>_<backend>_responses.md` — full model responses for sanity-checking

Backend suffix matters: `lmstudio` (default), `lmstudio-mlx` (explicit MLX path), `ollama`, `omlx`. Match what the model card / current rig uses.

The markdown summaries already have the headline numbers — read them, don't re-derive. The four numbers per scenario that the chart consumes:

- **Avg generation tok/s** — pure decode speed, headline of every `.md`
- **Avg effective tok/s** — end-to-end including prefill, headline of every `.md`
- For `prefill-test` specifically, the per-turn `Effective tok/s` column at context [655, 1453, 3015, 8496] feeds the prefill-degradation line chart.

### 4. Third-party reference scores (frontier + open-weight)

The reference numbers in the "Local vs frontier" section came from a **research subagent web-search pass on 2026-05-17**. They are inlined into `RESULTS` in each HTML page: on `benchmark-charts.html` as `{metric:'accuracy', bench:…}` records for the frontier/open `MODELS` entries (which carry a `refNote`), and on `quality-benchmarks-charts.html` as `{metric:'score', bench:…}` records with a per-record `note`.

Refresh procedure:

1. Spawn a research agent with this brief:

> Find current published benchmark scores for major frontier and open-weight LLMs on MMLU, HumanEval, MATH, DROP, GPQA Diamond. Prefer first-party model cards, system cards, or technical reports. Return JSON array with shape `{model, provider, tier, scores: {MMLU, HumanEval, MATH, DROP, GPQA}, sources, notes}`. Use `null` for unverified — do NOT guess. Note when MMLU is actually MMMLU, MATH is actually MATH-500 or AIME 2025, GPQA is not Diamond.

2. The Anthropic **Sonnet 4.6 system card** (search for the latest PDF on anthropic.com/news) is the single best source — Table 2.1.A has apples-to-apples numbers for Opus 4.5/4.6, Sonnet 4.5/4.6, Gemini 3 Pro, GPT-5.2 on the same harness.

3. Other primary sources to crosswalk:
   - OpenAI: `openai.com/index/introducing-<model>/` blog posts + system cards
   - Google DeepMind: `blog.google/products/gemini/` + `storage.googleapis.com/deepmind-media/gemini/` tech reports
   - DeepSeek: HF model cards (`huggingface.co/deepseek-ai/<model>`) + arXiv tech reports
   - Meta: `llama.com/models/<version>/` + HF model cards
   - Qwen: HF model cards (`huggingface.co/Qwen/<model>`)

4. Convention reminders:
   - **GPQA**: always plot Diamond (198q). If a source reports the 448q Main set, note in the model's `note` field, do not mix axes.
   - **MATH**: original MATH for local/legacy; mark `†` for MATH-500, `‡` for AIME 2025.
   - **MMLU**: mark `*` if it's actually MMMLU (multilingual — Anthropic 4.x and recent Google standard).
   - **DROP / HumanEval**: expect nulls. Most frontier providers stopped reporting these after mid-2024.
   - **Reasoning models** (o3, R1, Claude with thinking, Gemini 2.5/3, GPT-5): note in `note` that scores reflect test-time compute. They are **not** comparable to single-pass forward inference.

## Page structure — where to edit what

`benchmark-charts.html` groups its cards under four category headings (the filter-bar nav jumps to them). Charts derive from `RESULTS` unless noted:

| Section (anchor) | Cards | Source |
|---|---|---|
| **Overview** (`sec-overview`) | System card (hard-coded markup), **Models benchmarked** (hard-coded `<table id="modelsTable">`, editorial), **Benchmark scoreboard** (`#scoreboardMain`, generated), **Quality-vs-speed scatter** (`chartScatter`) | machine-configuration.md / local-llm-reference.md / `RESULTS` |
| **Coding** (`sec-coding`) | `chartLCB` (local), `chartRefHumanEval`, `chartRefLCB` | §1 + §4 |
| **Knowledge & reasoning** (`sec-knowledge`) | `chartAccuracy`, `chartRefMMLU/MATH/DROP/GPQA`, **Model radar** (`chartRadar`) | §1 + §4 |
| **Tool use & agents** (`sec-tools`) | `chartTBench` (local), `chartToolScore`, `chartToolTps` | §1b + §1 |
| **Performance** (`sec-performance`) | `chartGenTps`, `chartEffectiveTps`, `chartPrefill`, `chartProbeTotal`, `chartProbeReason`, `chartElapsed` | §3 / §2 |

The six `chartRef*` charts are built by `buildRankedChart(...)` over the full `MODELS` list (local + frontier + open), querying `{metric:'accuracy', bench:…}`. Local models supply the same values as the grouped `chartAccuracy`; frontier/open models supply the published `RESULTS` records.

`quality-benchmarks-charts.html` follows the same category shape (Overview / Knowledge / Coding & agents / Caveats & verdict): Scope card, editorial Models card (`#modelsTable`), Legend card, generated scoreboard (`#scoreboardQuality`, mixes local + frontier + open rows), the `chartHeadline` grouped bar, then `buildRankedChart` charts for MMLU-Pro / GPQA / AIME / MMMU / SWE-V / LCB / T-Bench, the Model radar, and finally the quant-caveats panel and verdict table.

The toggle `Show data labels on bars` (header) flips the shared `labelsOn` inside `charts-common.js` via `ChartsCommon.bindLabelToggle(...)`. Every chart built through the helpers is auto-registered, so no wiring is needed when adding one. The scoreboard is an HTML table, so the toggle does not affect it.

## Artifacts gallery (`artifacts.html`)

One page showing what the models made, across three campaigns: screenshots of the five Agent Build-Off games, the SVGBench drawings from `bench/harness-matrix/logs/`, and screenshots of the twenty Layout Skill Bench landing pages. Each artifact sits next to its score or its source. Drawings without a verdict are marked unscored and stay outside score means.

The page is self-contained, but its data block is generated:

```bash
python3 tools/artifacts_data.py           # regenerate the data block in reports/artifacts.html
python3 tools/artifacts_data.py --check   # exit 0 if the block matches the sources
```

Run it after any change to `bench/harness-matrix/results/svgbench/scores.json`, `bench/agent-build-off/results/arms.json`, or `bench/layout-skill-bench/results/arms.json`. `python3 tools/tests/test_artifacts_data.py` runs the generator's tests on the standard library alone.

**Drawings views.** `Last take` (the drawing each pair ended on, an animated one preferred), `Best take`, `All takes`, `Take evolution` and `By model`. `Best take` excludes an unscored pair because it has no score to rank. Take evolution reads one chain at a time — one pair's takes of one drawing, in the order it made them, each captioned with the score change. An unscored chain says `Not scored` instead. A chain of one take is left out. The chain key is the take's `base` slug, and the order is the `rank` the generator writes on every take.

**Controls in the nav.** The floating nav carries the current section's own filter: `Show` while the drawings are on screen, `Group` in the skills section, nothing in the game section. The section head keeps its own copy of the same control; both write the same state, and the state travels in the URL hash.

Each section opens with the session's participants and a short summary. The participant rows come from `bench/harness-matrix/results/svgbench/participants.json` for the drawings, and from the `config` block on each arm in the two `arms.json` files. Those blocks are transcribed by hand from the per-arm reports named in their `source` field; a field a report does not state stays `null` and the page prints "not recorded". Two pairs record a thinking level. `hosted` is transcribed per pair rather than inferred from the harness: qwen3.8-flash-next and qwen3.8-27b-8bit ran on the rig under MLX, and the other pairs used hosted providers. The summaries are computed from the same data, so they cannot drift from it.

Each build-off arm also carries `skills`, the skill libraries loaded in that session. Three of the four ran with superpowers; `opencode-qwen38` is the arm without it, so that pair is the skills comparison and the section note says so. The field was stated by the operator, not transcribed from the per-arm reports, and `skillsNote` in `arms.json` records that.

Each session block also carries a chart per measured quantity and that competitor's own numbers beside their name. A bar wears its competitor's colour and repeats that colour in the avatar beside the row name; the name and the number are always written out, so the colour reinforces the identity and never carries it alone. A bar drawn as an outline with a dagger is a number whose results row adds a caveat. Two measures never share an axis; each gets its own small chart.

**Marks.** Each family wears its own logo, so a reader spots the model without reading the label. All three come from Wikimedia Commons and are used unmodified apart from the fill, which follows the family tone: [Qwen_logo.svg](https://commons.wikimedia.org/wiki/File:Qwen_logo.svg), [Claude_AI_symbol.svg](https://commons.wikimedia.org/wiki/File:Claude_AI_symbol.svg) and [ChatGPT-Logo.svg](https://commons.wikimedia.org/wiki/File:ChatGPT-Logo.svg), the OpenAI mark, for the GPT models. The Qwen mark's negative space paints in `--chip`, the disc colour, so the logo reads on a tinted chip. DeepSeek has no brand mark on the page: its chip is a plain circle with a wave (`m-deepseek`).

Each symbol's `viewBox` is a square centred on the mark's **dense core**, not on its bounding box. The core is measured by rasterising the mark, blurring the mask twice and taking the ink centroid weighted by that density, so thin rays lose weight and the hub keeps it — the Claude sunburst is centred on where its rays converge, which is 3 units right and 2 up of its bounding-box centre. The square is then padded per mark so a dense logo does not out-weigh a sparse one, which is the only optical tuning. Measured in the browser, all three centre in the chip within 0.01 px and render within 1 px of the same height.

**The teaser band.** A full-width strip under the headline that scrolls artifacts past before the reader reaches them: one drawing per stack, one screenshot per skill, and the four games — of which three play as clips, the local model's first, so the hero costs three videos instead of four. A drawing in the band wears no frame: the artwork is the tile. The tiles round-robin between the three campaigns so no two neighbours come from the same one. Everything in the strip appears again in its own section. Each tile is a button: hover lifts it and draws a ring, and a click scrolls the page to the same artifact and marks it for a moment. When the current view or filter hides that artifact, the click scrolls to its section. The track holds the list twice so the loop joins; only the first copy is in the tab order and the accessibility tree. Hover stops it, and `prefers-reduced-motion` stops it for good. The tile list is built from the data block, so a new artifact reaches the band by regenerating.

**Section order.** Game, then drawings, then layout. The island nav, the contents bullets and the section observer use the same order.

**Contents.** Three bullets between the opening paragraph and the stack line, one per section: the title, linked, and how much is in it. The titles are read from the sections' own `h2`, so renaming a section renames its bullet, and the counts come from the data block.

**The stack line.** One line under the opening: model, serving runtime, machine, decode range. The range is generated — `build_rig()` scans every `.jsonl` under `bench/qwen38-flash-next/results/`, keeps the rows on the runtime and quantisation the campaigns ran (`mlx-serve`, `MLX-Serve-mixed-4-8bit`) at up to 128k context, and rounds the ends outward so the printed band never claims a speed no run reached. The 262k rows are excluded: that configuration is not what any campaign here used, and it would drag the low end to 11 tok/s. No measurements, no range, and the line simply omits it.

**Collapsed by default.** A session block opens as a strip: the competitors as chips, each with the one number that campaign leads on, a count line, and the lead chart in full. What follows stays in the flow, clipped and faded, so the block shows there is more without saying so; `More detail` opens the full roster, the remaining charts, `Highs and lows` and the caveat. The drawings and layout blocks add `chart-only`, so collapsed they show the chart alone: every artifact under them already names the stack or the skill it came from, and the chips repeated it. The game block keeps its chips, where the artifacts carry no such caption. The cut is measured, not guessed — the page reads the bottom of the lead chart and clips just below it, so the featured chart is never sliced, and it measures again after the fonts land and on resize. The fade only appears when something is actually cut.

The lead chart is named in the generator (`LEAD_METRIC`), not in the results files, because it is a presentation choice. Drawings lead on mean requirements met, the only quality measure on the page. Game and skills lead on output tokens: every arm reports it and the spread reads at a glance, where wall time would lead with a 682-minute bar that is a raw span around a nine-hour laptop sleep and flattens the other three.

**Colour.** `tools/artifacts_data.py` holds one hue per model family (`FAMILY_RAMP`) and one tone per stack inside it (`TONE`). Two arms of the same model — plain Qwen3.8 against Qwen3.8 with the superpowers skills, or the same local model under each of three design skills — read as two or three tones of one hue. The tone is keyed by the model, or by the arm id where a campaign held the model fixed, so a colour follows its entity and no filter can repaint it. The three family hues pass every check in the `dataviz` palette validator on a light surface, all pairs. The tones inside one family sit about 12 ΔE apart, which the validator's categorical floor of 15 would reject: they are a ramp rather than a categorical palette, and every row carrying a tone also carries the model name, the family mark and the number in text. The game arms take this ramp rather than the series colours in `arms.json`, which the other reports still use.

The frames take each drawing's own ratio, read from its `viewBox`, so nothing is letterboxed. Every row of drawings hangs at one height with widths varying by ratio, so the frames line up. The `Size` control in the nav sets that height and the game grid's columns; it starts at `S`, and the choice travels in the URL hash. The game tiles play a 60 fps loop from `bench/agent-build-off/results/clips/<arm>.mp4` when one exists, falling back to the still. The loop shows the game running, not its title screen: three of the five games only update the world once play starts, so a title-screen recording was a still frame. The capture script starts each game and refuses a clip whose mean inter-frame luma difference falls below 0.5. Regenerate the clips with `bench/agent-build-off/scripts/capture-clips.sh`.

The screenshots are captured by two scripts, one per campaign. Each builds or serves the arm's demo and writes WebP files into that campaign's `results/shots/`:

```bash
bench/agent-build-off/scripts/capture-shots.sh      # -> results/shots/<arm>.webp
bench/layout-skill-bench/scripts/capture-shots.sh   # -> results/shots/<arm>-<n>.webp
```

**Path convention.** Like `harness-matrix-svgbench.html`, the page addresses every asset and source link as `../bench/<campaign>/...` so it works when opened straight from the repo. Publishing flattens `reports/` to the site root, where `../bench` would resolve above it — so `.github/workflows/publish-pages.yml` exports the three `bench/` subtrees into `site/bench/` with `git archive` and rewrites `../bench/` to `bench/` in the assembled `site/artifacts.html`. Keep new links in the `../bench/` form; the workflow handles the rest.

## Models card — Best for / Expected usage

Both files use a **wide** card (`<section class="card wide">`) for the model table so the qualitative-description columns have room to breathe. The two right-most cells per row carry the editorial copy:

- **`<td class="bestfor">`** — short phrase, 1 sentence: what tasks this model is good at. Lead with the strength, not the spec.
- **`<td class="usage">`** — 1–2 sentences: how to actually use it in rotation (decode speed, when to pick it, caveats, known regressions).

CSS clamps `max-width` so the column doesn't stretch into a single long line — let the browser wrap.

Conventions:
- Keep "Best for" assertive ("Coding ceiling at 80 %", not "It performs well at coding").
- Put concrete numbers in "Expected usage" so the reader can act ("decode ~20 t/s", "MATH collapses to 14 %").
- If the model is demoted, say so explicitly ("Skip in normal use") — vague hedging is worse than a clear "don't use this".
- When you change benchmark scores, re-read these two cells and update them if the assertion no longer holds. They're not auto-derived.

The `.model-table-wrap` div around the table provides horizontal scroll on narrow viewports — keep it when adding rows.

## Sortable scoreboard

A single HTML table (`#scoreboardMain` in `benchmark-charts.html`, `#scoreboardQuality` in `quality-benchmarks-charts.html`) summarizing every model × every benchmark. The `<thead>` (with `<th data-sort="…">`) is hard-coded; the `<tbody>` is **generated** by `ChartsCommon.buildScoreboard(tableEl, models, results, columns)` from a column spec. Four helpers in `charts-common.js` (not duplicated between pages) do the work:

- **`buildScoreboard(tableEl, models, results, columns)`** — emits one `<tr data-model-id="…" class="tier-…">` per model (in `MODELS` order), with a swatch model cell followed by one cell per `columns` entry: `{kind:'str', get:m=>…}` for a text column (e.g. Tier), or `{kind:'num', query:{…}, fmt?:fn}` for a metric column. `fmt` defaults to `fmt1` (one decimal, but keeps extra precision like `89.75`); pass `C.fmtInt` for integer columns. Missing values render as `<td class="num dash">—</td>`.
- **`setupSortableTable(tableId, defaultSortCol?, defaultDir?)`** — click-to-sort. `data-sort="num"` pushes NaN/`—` to the bottom; `data-sort="str"` is `localeCompare`. First click on a numeric column sorts **descending**; subsequent clicks toggle; **double-click resets** to `MODELS` order.
- **`highlightBestPerColumn(tableId)`** — adds `best` (green, bold) to the max cell of every numeric column. It **clears prior highlights and ignores `.filtered-out` rows**, so it re-runs on every filter change.
- **`applyTableFilter(tableId, state, {highlight})`** — toggles `.filtered-out` on rows by `data-model-id`; wire it via `state.onChange(...)`. It also filters the editorial `#modelsTable` (rows without a `data-model-id` stay visible).

### Adding a new column

1. Add a `<th class="num" data-sort="num">…</th>` to the `<thead>`.
2. Add a matching entry to the `columns` array in the page's `buildScoreboard(...)` call (`{kind:'num', query:{metric:…, bench:…}}`). No per-row markup — the cell is generated from `RESULTS`.

### Changing the displayed metric

The throughput columns (`Gen t/s` / `Eff t/s`) in `benchmark-charts.html` show the **creative-writing** scenario — change the `scenario` in that column's `query`. If you swap scenarios, update the `<p class="sub">` blurb so the reader knows which one.

## How to add a new model run

1. **Run the benchmarks.** For accuracy: `python local-llm-bench-m4-32gb/scripts/bench2.py <bench> --model <model_id>`. For throughput: see `benchmarking/local-llm-bench/README.md`. For speed probe: `local-llm-bench-m4-32gb/scripts/speed_probe.py`.

2. **Add one `MODELS` entry** at the top of the page's inline `<script>`: pick an `id`, `tier`, `arch`/`quant` (omit for frontier/open), a `color`, and `label`/`chartLabel`. Set `provider` and `family` (drives the pills). For local models add `hf` (the on-disk quant's HuggingFace repo, from `../docs/models/*.md`). On `benchmark-charts.html` add `diskGB` (for the scatter) and, if it's a frontier/open reference, `refNote`. If a speed probe with `probeN ≥ 10` exists, add the telemetry fields `peakRamGB` / `cpuPct` / `gpuPct` / `powerW` / `probeN` / `probeDate` (extraction one-liner under "Speed probe" above).

3. **Add `RESULTS` records** — one per measured value: `{ model:'<id>', metric:'accuracy'|'score', bench:'…', value:<n> }`, plus tool/throughput/etc. records on the benchmark page. Use `value:null` for a run you want to show explicitly as "not run"; omit the record otherwise. That single edit feeds the scoreboard, every chart, the scatter, and the radar.

4. **Add the editorial Models-table row** (`#modelsTable`) with a `data-model-id="<id>"` matching the new `MODELS` id and the swatch color — this is the one place prose still lives. Include the Provider, Family, and Peak RAM cells and wrap the model name in the `<a class="model-link" href="<hf>">…<span class="ext">↗ HF</span></a>` link. The Best/Expected-usage cells are not auto-derived (see "Models card" above).

5. **Add the Resource-usage row** (`#telemetryTable`) with a matching `data-model-id="<id>"`: fill Peak RAM / Avg CPU / Avg GPU / Peak power / Samples / Probe date if you have a qualifying probe, otherwise emit `<td class="num dash">—</td>` cells and a short reason (`n=… (below gate)` / `no probe`) so the row stays in the filterable roster.

6. **Grouped charts only:** the grouped `datasets` arrays (`chartAccuracy`, `chartGenTps`, prefill, …) are still listed explicitly per chart so each keeps its bespoke legend label — add a `dset(...)` line for the new model where you want it to appear. The ranked charts, scoreboard, scatter, and radar pick the model up automatically from `MODELS`/`RESULTS`.

7. **Re-read the Best for / Expected usage cells and chart subtitles.** New numbers may invalidate an old assertion (e.g. "highest GPQA on the rig").

## How to add a new benchmark

The pages already plot accuracy (HumanEval/MMLU/MATH/DROP/GPQA/LCB), Terminal-Bench, the two tool-calling suites, throughput, and (quality page) MMLU-Pro/GPQA/SWE-V/AIME/MMMU. To add another benchmark:

1. Run it on each local model and produce a `_summary.json` in the usual dir & shape.
2. Add `{ model:'<id>', metric:'accuracy'|'score', bench:'<NewBench>', value:<n>, note?:'…' }` records to `RESULTS` for every model that has a score.
3. Add a chart card with its own `<canvas id>`, then one `buildRankedChart('<canvasId>', { state, models: MODELS, results: RESULTS, query:{metric:'…', bench:'<NewBench>'}, axisLabel:'<NewBench>', labelFn })` call — it sorts, colors, and filters itself.
4. To add it as a scoreboard column, add a `<th data-sort="num">` and a `{kind:'num', query:{…}}` entry (see "Adding a new column"). To add it as a radar axis, add `{ label:'<NewBench>', query:{…} }` to the page's `buildRadarChart` `axes`.

## Caveats & gotchas

- The directory name `local-llm-bench-m4-32gb` is misleading — the actual hardware reported in every run's summary is the **128GB** Mac Studio. Don't rename without checking that scripts don't hard-code the path.
- Bench timestamps look like ISO but use `_` separators (`20260517_153426`). Sort lexically and they sort chronologically — that's already enough.
- The `model_config` block reports `size_gb` from the on-disk file. For MoE models this is total weights, not active — don't quote it as the "active footprint."
- The HumanEval scoring branch in `bench2.py` runs the generated code in a subprocess. If you swap in a new code benchmark, make sure the sandbox model matches what the benchmark expects (some need pytest, some need a clean cwd).
- macmon system metrics with `samples < 10` are noise. Always check `system_metrics.samples` before quoting RAM/power.
- The throughput benchmark in `benchmarking/local-llm-bench/` uses a different harness from the accuracy one. Don't try to merge them — they measure different things and write to different schemas.

## Quick refresh commands

```bash
# 1. List all run summaries with scores
ls -t local-llm-bench-m4-32gb/benchmarks/runs/*_summary.json | head -20 | xargs -I{} jq -r '[.benchmark // .suite, .model, .score_pct] | @tsv' {}

# 2. List throughput summary headlines
grep -A2 "Avg effective" benchmarking/local-llm-bench/results/*/*/m4-max-128gb-40gpu_lmstudio*.md

# 3. List speed probe runs
ls local-llm-bench-m4-32gb/results/speed_probe/*_results.json
```

## opencode usage as a performance data source

`opencode-metrics.html` does not come from a controlled benchmark. It reads the
local opencode SQLite database and reports **observed field performance** per
model and provider: what actually happened during day-to-day opencode use.

- **Source**: `~/.local/share/opencode/opencode.db` (or `$OPENCODE_DATA_DIR`).
  Read-only. Every metric is derived per assistant message from the `message`
  and `part` tables.
- **Builder**: `../tools/opencode_metrics.py` extracts a `metrics.json`;
  `../tools/build_opencode_metrics.sh` injects it into
  `opencode-metrics.template.html` and writes the self-contained
  `opencode-metrics.html`. Re-run the build script to refresh.
- **Metrics**: TPS, TTFT, prefill, TPS/context, context size, cache hit ratio,
  reasoning ratio, tool latency, cost. Aggregated by model, by provider, and by
  day. Medians and p90, not means.
- **Caveats**: this is uncontrolled usage, so context length, prompt, network,
  and concurrency vary run to run — treat it as a trend, not a clean
  benchmark. TTFT and prefill are proxies: opencode does not record the real
  first stream token, so values under 50 ms (typical of remote providers) are
  dropped and only local runtimes give reliable TTFT. Cost is `$0` for any
  provider not priced in models.dev.
- **Not committed like benchmark results**: the source DB is personal and
  machine-local. The dashboard is a snapshot regenerated on demand, not an
  irreplaceable measurement under the results boundary.

## Source-of-truth files outside this directory

- `../docs/local-llm-reference.md` — model lineup, params, quant, disk size, context window, vision/tool support. The "Models benchmarked" table in `benchmark-charts.html` and the "Local models in this comparison" table in `quality-benchmarks-charts.html` both mirror this. The Best for / Expected usage columns are editorial and do **not** live in any source-of-truth file — they're maintained inline in the HTML.
- `../docs/machine-configuration.md` — chip, RAM, OS. The "System" card mirrors this.
- `../research/quality-benchmarks-2026-05.md` — citations and provenance for every published score plotted on `quality-benchmarks-charts.html`. When refreshing frontier numbers, update there first, then mirror into the inline `RESULTS` records.
- `../tools/local-llm-bench-m4-32gb/results/reference_scores.md` — older third-party comparison notes (Claude 3.x / GPT-4o era). Useful for context but the inline `RESULTS` records in the HTML are fresher.
- `../docs/testing-plan.md` — what's intended to run, what's pending.
