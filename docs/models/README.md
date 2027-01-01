# Model Cards

Per-model deep dives for every model with local experience on this rig (Mac Studio M4 Max, 128 GB unified — see [machine-configuration.md](../machine-configuration.md)). Each card combines **official source documentation** (fetched from HuggingFace / upstream, with source links) and **local experience** (measured benchmarks, throughput, feasibility verdicts, bugs found + patches, client configs, memory math).

**Relationship to other docs:** these cards are the per-model deep dive. [official-drivers.md](../official-drivers.md) is the only source for the models that the rig uses, and [local-llm-reference.md](../local-llm-reference.md) tells how to connect to them. [M4_MAX_128GB_NOTES.md](../../tools/local-llm-bench-m4-32gb/results/M4_MAX_128GB_NOTES.md) is the append-only benchmark log the cards cite as ground truth.

## Verdict at a glance

### In use

The drivers have more slots than this table. Read [official-drivers.md](../official-drivers.md).

| Model | Status | Role | HumanEval | LCB v6 | T-Bench | eff t/s | Disk | In memory after load | Runtime |
|---|---|---|---|---|---|---|---|---|---|
| [qwen3.8-flash-next](qwen3.8-flash-next.md) | 🟢 DAILY DRIVER | **Responsiveness default** — Swift 1.5 GGUF `IQ4_XS` (ukisai) with a `Q8_0` n-gram table on Splash 1.9.2 (Splash driver since 2026-11-12, this table since 2026-12-17, this release since 2026-12-27), port 8585: T_turno 5.5 s @128K; on 1.8.2, 5.6 s @256K; on 1.7.8, a pair of Claude Code sessions 22% faster than in sequence; on 1.7.7, T_turno 5.9 s @32K / 6.1 s @128K / 6.1 s @256K, two 256K sessions without memory wait, 4-hour agent load stable on 1.6.1. Rollback: Splash 1.7.8 with the ukisai pack, or Swift 1.5 MLX on mlx-serve 26.10.1, port 11234. Terminal-Bench 2.1 not measured on this stack. | — | — | — | — | 123.3 GB | 71.6 GB | Splash 1.8.2 |
| [embeddinggemma-2](embeddinggemma-2.md) | 🟢 ACTIVE | Embeddings, router name `embed`: 0.610 nDCG@10 against 0.444 of [nomic-embed-text-v1.5](nomic-embed-text-v1.5.md), which it replaced on 2026-12-25 | — | — | — | — | 0.31 GB | 1.57 GB | llama-server b11609 |

### Measured on LM Studio, not in use

| Model | Status | Role | HumanEval | LCB v6 | T-Bench | eff t/s | Disk | In memory after load | Runtime |
|---|---|---|---|---|---|---|---|---|---|
| [qwen3-coder-next](qwen3-coder-next.md) | 🔵 MEASURED, not in use | **Agent** (T-Bench #1) | 89% | 84% | **32.6%** | 55.8 | 64.76 GB (6-bit) | not recorded | MLX |
| [qwen3.6-27b](qwen3.6-27b.md) | 🔵 MEASURED, not in use | **Planning / knowledge** (85.8% avg, top of rig) | 93% | 88% | 31.5% | 16.2 | 22.80 GB | not recorded | MLX |
| [gemma-4-26b-a4b](gemma-4-26b-a4b/README.md) | 🔵 MEASURED, not in use | **Code** (@6bit LCB 88%, ties 27b; @4bit fastest on rig) | 97–98% | **88%** @6bit / 76% @4bit | 21.3 / 20.2% | 66.6 / **80.7** | 21.81 / 15.64 GB | not recorded | MLX |
| [qwen3.6-35b-a3b](qwen3.6-35b-a3b.md) | 🔵 MEASURED, not in use | Fast generalist (@8bit quant A/B pending) | 87% | 82% | 28.1% | 71.4 | 29.09 GB (6-bit) | not recorded | MLX |
| [gemma-4-e4b](gemma-4-e4b.md) | 🔵 MEASURED, not in use | Tiny / FIM / quick tool-calls (⚠ MATH 14%) | 91% | 74% | 4.5% | 62.9 | 8.97 GB | not recorded | MLX |

### Tested, parked
| Model | Status | Why | Headline | Disk | In memory after load | Runtime |
|---|---|---|---|---|---|---|
| [minimax-m2.5](minimax-m2.5.md) | 🟢 GO via GGUF (MLX 🔴 NO-GO: kernel panic ×3) | MMLU pending; Terminal-Bench NO-GO (memory); ctx ≤64k (60k rec.) | jdhodges 95%, HumanEval 94%, LCB 78% @60k (74% @32k), 36.8 t/s | 98.7 GB | 98.69 GB "resident" | llama.cpp |
| [deepseek-v4-flash](deepseek-v4-flash/README.md) | 🟢 GO via GGUF / 🟡 CONSTRAINED MLX (OOM patched; 2-bit loops) | LCB tail in progress; sole-model only | jdhodges 87.5%, HumanEval 88%, ~10 t/s non-thinking | 81 GB (GGUF) / 96.53 GB (MLX) | 82.3 GB "resident" (GGUF) | llama.cpp 2.24.0 / patched mlx-lm |
| [agents-a1-xl](agents-a1-xl.md) | 🟡 GO (marginal) | thinking tax; expensive tail deferred | jdhodges 92.5%, HumanEval 97%, LCB 82%, eff 35.9 t/s | 27.8 GB | 29.90 GB "resident" | MLX |
| [gemma-4-31b](gemma-4-31b.md) | 🟡 DEMOTED (MLX) / ⚪ QAT GGUF planned | dense tax: 6× slower than 26b-a4b@6bit, +2 pp LCB only | LCB 90%, 13.7 t/s | 33.80 GB | not recorded | MLX |
| [hermes-4-70b](hermes-4-70b/README.md) | 🔴 BLOCKED | minja template render error (fix documented, unbenched) | tool-calling 0% pre-fix (render error, not quality) | 57.3 GB | not recorded | MLX |
| [qwen3.8-27b](qwen3.8-27b.md) | 🔴 NO-GO as agentic driver (alternative model: image input, ~60 GB free RAM) | Fastest 27B stack is Splash 1.3.1 + DFlash2 (8-bit), but the agent turn is still about 2.6–2.9× the Qwen3.8-Flash-Next daily driver (Swift 1.5, 6.1 s @128K on Splash 1.7.7); reopen rule ≤ 1.25× not met (`P5_GO=0`). Quality not measured on Splash; Terminal-Bench 2.0 21.3% on mlx-vlm (2026-08, Qwen3.6-27B 31.5%) | T_turno (`xhigh`) 13.3 s @32K / 17.7 s @128K, 0.69× the mlx-dspark baseline at 128K; 49.8 tok/s decode @128K | ~28 GB + 3.6 GB draft (8-bit) | not recorded | Splash 1.3.1 |
| [swift-1.5-flash-next-heretic-v2](swift-1.5-flash-next-heretic-v2.md) | 🟢 GO as Flash-Next slot 3/uc (2026-12-22), with a memory alert; not the daily driver | The driver pack with the Heretic v2 adapter. Only for work that the driver refuses. No safety behavior | 0 of 200 harmful prompts refused (driver 191); 250/264 right against 255 (fixed graders); 1.066× the thinking tokens; T_turno 5.9 s @256K | 142 KB on top of the driver pack | 71.6 GB with the driver pack | Splash 1.8.2 |
| [qwen4-35b-a3b](qwen4-35b-a3b.md) | 🟡 Specialist candidate, decision open (2026-12-15); the Flash-Next driver (Swift 1.5) stays | With the provider parameters (UD-Q6_K_XL, effort `high`): tool calls 20/20; fails the language rule (1/30 foreign script; 1/90 with the LoRA on Splash 1.8.1, limit 0.010). Faster than the driver in 3D, long context and vision; loses in animation; writes 2.4× the tokens in Claude Code | Decode 195 / 210 tok/s @32K / 128K, cold prefill 2× the driver, 36.4 GB wired; matrix 38/40 (= driver); Terminal-Bench 2.1 58/89 (driver 57/89) | 52.2 GB (`UD-Q6_K_XL`) | 41.8 GB (Q8), 32.4 GB (Q6), 25.5 GB (Q4) | Splash 1.7.8 |
| [swift-inkling-2-mini](swift-inkling-2-mini.md) | 🟡 Verdict suspended (2026-12-09), no re-test scheduled; previous status 🔴 NO-GO (2026-12-08) | Ran at effort `xhigh` (provider: `max`) and outside the parameter recommendation. Slower than the driver at 128K (1.33×) and 256K (1.87×); 11/12 Claude Code tasks | Agent matrix 55/56 at 0.64× the driver's time; T_turno 5.5 s @32K; 32 GB wired | 18.7 GB (`Q4_K_M`) | 20.0 GB | Splash 1.7.7 |
| [nemochonk-nano-95b-a7b](nemochonk-nano-95b-a7b.md) | 🟡 Second-model candidate (2026-12-23); the Flash-Next driver stays. Slots (2026-12-25, in `~/rig-drivers/`, boot from there not verified): 0/o base, 1/c Concise v1, 2/u Heretic, 3/uc empty (a new pack must be found) | On oMLX 0.8.8 at 256K it fails only the speed rule: agent turn 1.28 × the driver at 128K and 1.42 × at 256K. On Splash 1.9.3 (2026-12-30) the turn of the base takes 0.825 × the time of oMLX 0.8.9 at 128K. The pack GSQ-RCO IQ3_XXS (2027-01-01) takes 0.890 × the turn of the oQ4e pack on Splash 1.9.3, and waits for a quality test ([summary](../../bench/nemochonk-speed-2026-12/results/summary.md)) | Battery 235/264 against 236; tool calls 20/20; long context 16/16; wired peak 71.4 GB; effort `high` gives 236/264 in 129 min of generation (driver: 160). Fixed graders, effort `high`: base 254, Concise v2 243, Concise v1 247, Heretic 256. **On Splash 1.9.3:** 118 of 125 hard code problems, against 108 for the driver and 78 for Qwen4; 145 wrong answers in 600 rare facts, against 286 and 110 ([summary](../../bench/nemochonk-stress-2026-12/results/summary.md)) | 58.4 GB (each variant too); GSQ-RCO IQ3_XXS: 37.0 GB | 55.6 GB (variants: 55.9 to 56.6 GB); base on Splash 1.9.3: 55.0 GB, GSQ-RCO IQ3_XXS 38.9 GB | oMLX |
| [minicpm5-2b](minicpm5-2b.md) | 🔴 NO-GO as support (functional, parked) | driver loses 43–66% of decode under continuous concurrency; fits at every context tested (32K–512K) but still costs +31–50% T_turno — a speed gate, not memory. Viable only ≤32K with turns ≥1 s apart (+12%) | 159.7 tok/s solo @400; PT format/lang 100% | 1.8 GB (OptiQ-4bit) | not recorded | optiq serve |

### NO-GO / removed
| Model | Status | Why | Runtime |
|---|---|---|---|
| [qwen3.5-122b-a10b](qwen3.5-122b-a10b.md) | 🔴 NO-GO (2026-07-12) | Planning-slot challenger: LCB 62% (lower bound: no saved answers to regrade; 27B regraded to 88%), ~2× faster, but weaker agent (T-Bench **24.7%**, #5) + truncation liability + sole-model 75 GB. Faster sidegrade, not an upgrade — test newest gen, not biggest old model | llama.cpp (GGUF Q4_K_S) |
| [kimi-dev-72b](kimi-dev-72b.md) | 🔴 NO-GO (2026-07-05) | ~7 t/s — slowest on rig; disqualified at speed gate | llama.cpp |
| [nemotron-3-nano-omni](nemotron-3-nano-omni.md) | ⚫ REMOVED 2026-05-18 | dropped in inventory pass, never benched | GGUF |

### Planned
| Model | Status | Next step |
|---|---|---|
| [mellum2-12b](mellum2-12b.md) | ⚪ PLANNED (Phase 5 seq 5) | load-probe — `mellum` arch likely needs the maintainer's mlx-lm fork |
| [gemma-4-31b](gemma-4-31b.md) QAT GGUF | ⚪ PLANNED (Phase 5 seq 2) | engine A/B (llama.cpp Q4_0 QAT vs MLX 8-bit) |

## Cross-cutting patches & upstream contributions

Model-specific patches live in each card's Known issues section. These span models / the runtime itself (all under [`fixes/mlx-lm/`](../../fixes/mlx-lm)):

| Artifact | What it fixes | Upstream |
|---|---|---|
| [`mlx-lm-find-negative-start.patch`](../../fixes/mlx-lm/mlx-lm-find-negative-start.patch) | 404 on short prompts (<11 tokens) in `mlx_lm.server` | — |
| [`mlx-lm-xtc-special-tokens-flatten.patch`](../../fixes/mlx-lm/mlx-lm-xtc-special-tokens-flatten.patch) | XTC sampling vs special tokens | — |
| [`mlx-lm-server-seed-fix-NOTE.md`](../../fixes/mlx-lm/mlx-lm-server-seed-fix-NOTE.md) | server seed handling note | — |
| Tool-call marker merge fix ([writeup](../mlx-lm/tool-call-marker-merge-writeup.md)) | tool calls silently dropped when the tokenizer merges the marker's closing `>` with the next byte — affects **any** model whose `<tool_call>` markers aren't atomic special tokens (DS4-Flash: 0→82% jdhodges) | [issue #1335](https://github.com/ml-explore/mlx-lm/issues/1335) · [PR #1336](https://github.com/ml-explore/mlx-lm/pull/1336) |
| DeepSeek-V4 cache-materialize fix ([card](deepseek-v4-flash/README.md)) | Metal `resource_limit` live-buffer leak (~1 buffer/layer/decode-step) | [issue #1332](https://github.com/ml-explore/mlx-lm/issues/1332) · [Blaizzy/mlx-lm#25](https://github.com/Blaizzy/mlx-lm/pull/25) · vs [PR #1192](https://github.com/ml-explore/mlx-lm/pull/1192) |

## Conventions
- **Size:** every card states the weight size on disk and in memory after loading. The rule and the measure are in [AGENTS.md](../../AGENTS.md#weight-size-on-disk-and-in-memory). "Resident" marks an older record with another measure.
- **Badges:** 🟢 DAILY DRIVER (only a model of [official-drivers.md](../official-drivers.md)) / GO / ACTIVE · 🔵 MEASURED, not in use · 🟡 GO (marginal) / DEMOTED / NICHE / CONSTRAINED · 🔴 NO-GO / BLOCKED · ⚫ REMOVED · ⚪ PLANNED
- **Bench config** unless noted: temp=0, seed=42, ctx 32,768; n=100 (HumanEval/MMLU/MATH/DROP/GPQA), n=50 (LCB v6; regraded 2026-10-14 with the official import prelude, see [regrade](../../bench/lcb-regrade-2026-10/results/regrade-summary.md) — earlier LCB numbers were 6–28 pp low), n=40 (jdhodges), n=12 (Veerman). "eff t/s" = effective throughput in the ops-agent scenario harness.
- **Provenance:** every local number traces to a repo file; every official spec traces to a fetched URL; vendor claims are labeled *vendor*. Variants name their exact source repo (author/name on HF) — conversion-level quirks attach to the source repo, not the vendor.
- **Pinned HF revisions:** each card's Variants section records the HF commit sha of the local snapshot (short sha linked to the full commit tree) plus the download date. Method: LM Studio stores no revision metadata, so pinning is established by cross-referencing local weight-file mtimes against the HF API's `sha`/`lastModified` — when no upstream commit postdates the download, local snapshot = that sha (verified 2026-07-06 for all 18 on-disk source repos). If a converter later force-pushes, re-verify before trusting the pin.
