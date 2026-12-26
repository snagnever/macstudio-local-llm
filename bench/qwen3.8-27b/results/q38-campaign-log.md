# Qwen3.8-27B campaign log

Running record for the Qwen3.8-27B MLX 6-bit evaluation against the incumbent
Qwen3.6-27B MLX 6-bit. Plan: [plan.md](../plan.md). Config: LM Studio MLX,
ctx 65,536, `--parallel 1`, MTP off, thinking at model default.

Baseline to beat (Qwen3.6-27B MLX 6-bit): knowledge avg 85.8 %, LCB v6 62 %,
T-Bench 2.0 31.5 %, jdhodges 95 %, ~20 t/s gen.

---

## Task 1 — preflight + speed probe (2026-08-15)

**Preflight:** 577 GB disk free (≥150 gate ✅); sole-model (no `mlx_lm.server`,
`lms ps` empty) ✅; loaded in 4.58 s, **21.24 GiB resident**, ctx 65,536,
parallel 1, MTP off ✅.

**Thinking is ON by default and it is terse.** LM Studio exposes it in a separate
`reasoning` field, *not* as an inline `<think>` block in `content` — so harnesses
that strip `<think>` from content will silently see clean output while still
paying for the tokens. Reasoning budget scales sanely with difficulty: 32 tokens
on "2+2", 38 on the MMLU item, 102 on the coding item. That is a visible
behavioural change from the 3.6, whose thinking spirals truncated 15/100 GPQA
questions at the 32k cap.

**Speed probe** (`speed_probe.py`, temp 0, warmup 1.83 s) — 3/3 correct:

| Question | tokens (reasoning) | elapsed | tok/s | answer |
|---|---|---|---|---|
| trivial (2+2) | 36 (32) | 2.21 s | 16.3 | `4` ✅ |
| mmlu_atmosphere | 42 (38) | 2.75 s | 15.3 | `A` ✅ |
| code_second_largest | 150 (102) | 7.71 s | 19.5 | correct Python ✅ |

Short gens are dominated by per-request overhead, so Task 1b added the two numbers
that actually decide this model's role.

**Sustained decode + prefill** (`q38_prefill_probe.py`, streaming, TTFT measured
directly):

| Probe | prompt | TTFT | gen | decode t/s | effective t/s |
|---|---|---|---|---|---|
| sustained_decode | 89 | 0.77 s | 1,599 | **20.5** | 20.3 |
| prefill_8k5 | 9,593 | 40.40 s | 91 | 20.6 | 2.0 |

Prefill rate confirmed flat across depth on two further points with distinct
filler text (no prompt-cache reuse): 6,303 tok → 26.54 s (**237.5 t/s**);
15,182 tok → 65.20 s (**232.8 t/s**). Three independent reads land at
**~236 tok/s prefill**.

**Memory:** 21.24 GiB weights; system peak RAM 53.9 GB, swap 0.0 GB, no spill,
GPU 94.8 %, 44.8 W. Enormous headroom on the 128 GB rig.

### The control run — and the finding it overturned

The 3.6 card records **67 s prefill @ 8.5k** (≈127 tok/s), measured 2026-05.
Against that, 3.8's 236 tok/s reads as a **1.9× prefill win** — which would be the
headline result, since prefill is precisely what cost the 3.6 the agent slot.

It is not the model. Re-probing the incumbent **today, same script, same stack**:

| Model (both MLX 6-bit, 22.80 GB) | sustained decode | prefill |
|---|---|---|
| `qwen3.8-27b-mlx@6bit` | 20.5 t/s | 236 tok/s (9,593 tok → 40.4 s) |
| `qwen3.6-27b` (control) | **20.4 t/s** | **239.6 tok/s** (9,551 tok → 39.9 s) |

**Parity on both axes.** The ~1.9× prefill gain is a *runtime* improvement in the
LM Studio / mlx-vlm stack since May — it applies to the incumbent equally, and the
67 s figure on the 3.6 card is stale (today the same model prefills 8.5k in ~36 s).
Attributing it to Qwen3.8 would have been a textbook cross-format inference error.

### Verdict

**Qwen3.8-27B is a zero-cost swap on the speed axis: identical decode, identical
prefill, identical footprint.** Nothing about the generation change makes it
faster or slower than the model it would replace. That is a *good* result for a
swap candidate — no speed regression to argue about — but it means the entire case
for 3.8 rests on quality (Tasks 4–6), and the vendor's agentic claims get no
support from anything measured here.

Two follow-ups this raises:
- `docs/models/qwen3.6-27b.md` needs its prefill line corrected (67 s → ~36 s
  @ 8.5k, ~240 tok/s). The "prefill collapse is why it loses the agent slot"
  rationale is now materially weaker for **both** models and should be re-argued
  against fresh numbers, not the May figure.
- Every other rig baseline taken before this runtime change may carry the same
  stale prefill tax. Worth a spot-check before any of them is cited again.

Raw: [`q38-prefill-probe.json`](q38-prefill-probe.json),
[`q36-control-prefill-probe.json`](q36-control-prefill-probe.json),
`tools/local-llm-bench-m4-32gb/results/speed_probe/qwen3.8-27b-mlx@6bit_20260815_170502_*`.

### Gotcha for later tasks

`lms load` takes LM Studio's **model key** (`qwen3.8-27b-mlx@6bit`, what `lms ls`
prints), not the HF repo path — the path fails with "Model not found". The first
run hit this and the probe still succeeded, because LM Studio **JIT-loaded the
model** on the first API call at its own defaults (ctx 65,000, parallel 4) instead
of the requested 65,536/1. A failed load that silently measures a different
configuration is the worst kind; the driver now aborts on load failure and prints
`lms ps` so the actual resident config is in the log.

---

## Task 2 — context-vs-speed sweep (2026-08-15)

Standalone probe (`q38_ctx_probe.py`): per depth a synthetic prompt + 256-token
gen at temp 0, streamed so TTFT (= prefill) is measured directly. **Every depth
uses a distinct filler sentence** so nothing is served from LM Studio's prompt
cache (LM Studio MLX ignores `cache_prompt`, so a shared prefix would make deep
points look artificially fast — the trap the ds4 sweep hit from the other side).
After Task 1, every point was mirrored on the 3.6 incumbent, same script.

| prompt tok | prefill 3.8 | prefill 3.6 | decode 3.8 | decode 3.6 |
|---|---|---|---|---|
| ~500 | 176.5 | 188.5 | 21.3 | 20.9 |
| ~2,000 | 237.2 | 237.9 | 21.1 | 20.7 |
| ~4,300 | 238.7 | 240.0 | 20.7 | 20.4 |
| ~6,600 | 237.1 | 239.0 | 20.5 | 20.3 |
| ~18,000 | 229.3 | 232.0 | 19.8 | 19.4 |
| ~21,000 | 228.7 | 230.7 | 19.6 | 19.3 |
| ~38,500 | 216.0 | 218.6 | 18.4 | 18.3 |
| ~61,500 | 197.4 | 201.2 | 17.3 | 17.0 |

**Decode holds up under depth: 21.3 → 17.3 t/s, a 19 % drop across the full
0 → 61.5k context** — a gentle near-linear decline, no collapse. Prefill peaks
~238 tok/s mid-range and eases to ~197 tok/s at near-full 61.5k (a 61.5k prompt
prefills in ~5.2 min). The ~500-token point (176 t/s) is the expected outlier —
too small to amortize per-request overhead.

**Parity with the incumbent at every single depth**, within ~1 % on both axes —
3.6 is fractionally *ahead* on prefill at every point, 3.8 fractionally ahead on
decode. This extends the Task 1 finding across the whole context range: the two
models share one speed curve. There is no depth at which 3.8 pulls ahead, and
none where it falls behind enough to matter.

**Memory:** system-wide `vm_stat` used memory sat ~78–81 GB during the 3.8 sweep
vs ~60–65 GB during the 3.6 sweep. That 17 GB gap is **not the model** — both
carry 21.24 GiB weights and identical 65k KV. It is other resident apps between
the two runs (the probe reads system-wide used memory, not process RSS, because
MLX holds weights/KV in unified-memory buffers a process's RSS never shows).
Within each sweep the figure is **flat across depth** (KV for 65k is reserved at
load, so deeper prompts don't grow resident memory), which is the property that
matters, and neither run spilled to swap.

**Verdict:** speed scales identically to the incumbent from 0.5k to a near-full
61.5k context — same decode decay, same prefill curve, same flat memory, no swap.
Task 2 adds no reason to prefer or reject 3.8; the swap decision stays entirely on
quality (Tasks 4–6). One practical read for the agent-slot question: even at 94 %
of a 65k window the model still decodes >17 t/s and a full-window prefill is ~5
min — the same viability envelope the 3.6 has.

Raw: [`q38-ctxspeed.json`](q38-ctxspeed.json),
[`q36-control-ctxspeed.json`](q36-control-ctxspeed.json).

---

## Task 3 — MTP A/B (2026-08-16)

Vendor guidance consulted first ([Qwen3.8-27B card](https://huggingface.co/Qwen/Qwen3.8-27B),
[MTP-8bit card](https://huggingface.co/mlx-community/Qwen3.8-27B-MTP-8bit)): the MTP
head is a **draft-only adapter** (31 tensors, reuses the target's embeddings/LM-head,
`mtp_use_dedicated_embeddings=false`), **native block size 3**, paired via
`--draft-model`. Recommended sampling is temp 1.0 (thinking) / 0.7 (instruct) — we
benched temp 0 for a clean speed A/B (greedy = best-case acceptance).

### The finding that shaped the run: MTP is unreachable through LM Studio

The plan assumed `lms load --speculative-draft-mtp` would toggle it. It does not,
for three independently confirmed reasons:

1. **`--speculative-draft-mtp` is a no-op on the 6-bit.** The build carries **0 of
   2180 tensors** for the MTP layer (stripped — that is *why* the head ships
   separately), so the embedded-MTP flag has nothing to attach.
2. **Load-time draft-*model* is llama.cpp-only.** `--speculative-draft-simple
   --speculative-draft-model` errors: *"Load-time draft-model speculative decoding
   is only supported by the llama.cpp engine … use the prediction-time draft-model
   setting for native llama.cpp or MLX models."*
3. **The prediction-time path is blocked by the batched MLX engine.** Setting
   `draftModel` via the `lmstudio` Python SDK (the prediction-time route) returns
   *"Speculative decoding is not supported for **batched MLX models**"* on both
   MLX runtimes that can run 3.8 (1.11.0 and 1.10.0). 1.6.0 is too old to load the
   model at all (vision arch unrecognised). `--parallel 1` does not help — "batched"
   is the engine architecture, not the parallel count.

So on the LM Studio MLX stack the daily driver actually uses, **MTP cannot be
turned on.** Quantified instead via the vendor's documented path, `mlx-vlm 0.6.13`
(`mlx_vlm.generate --draft-model … --draft-kind mtp --draft-block-size N`), same
6-bit weights. Decode t/s measured wall-clock as `(gen−1)/(t_full − t_load)`,
`t_load ≈ 2.4 s` (workload/config-independent). `draft-block-size N` drafts N−1
tokens/round (block2 = 1 draft, block3 = 2 drafts).

### Result — a real 1.7–2.2× decode lever, workload-scaled

| workload | OFF t/s | block3 t/s | speedup | draft acceptance |
|---|---:|---:|---:|---:|
| code (LRU cache) | 21.0 | **46.3** | **2.20×** | 85.2 % |
| prose (expository) | 21.2 | 38.7 | 1.83× | 63.9 % |
| creative (short story) | 21.0 | 36.3 | 1.73× | 56.3 % |
| prose, block2 (1 draft) | 21.2 | 32.4 | 1.53× | 78.8 % |

OFF decode is flat ~21 t/s across workloads (confirms Tasks 1-2). **block3 (2 drafts,
= vendor native block size 3) beats block2** everywhere — the extra accepted draft
outweighs the lower per-draft acceptance. Speedup tracks token predictability: code
(85 % accept) → 2.2×, creative (56 %) → 1.7×. Squarely inside the vendor's 1.4–2.2×
claim and consistent with the 3.6 "per-workload toggle" verdict
([[qwen36-mtp-tuning-verdict]]).

### Verdict

MTP is a **genuine ~1.8× (up to 2.2× on code) decode win** for Qwen3.8-27B — but
**not from the LM Studio MLX server** *as of runtimes 1.10.0 / 1.11.0*, which is
what Tasks 1-2 (and the daily driver) use. This is a current-version limitation,
not permanent — the batched-MLX block reads as "not implemented yet" and a future
LM Studio runtime may add it (re-run the engagement probe on each `lms runtime`
bump). The speed-at-parity verdict stands *for today's LM Studio path*. MTP is
reachable now only if serving moves to **mlx-vlm / mlx-lm** (`mlx_vlm.server` keeps
the same 6-bit weights, OpenAI API) or a GGUF + llama.cpp draft build.

**Daily-realistic number (vendor temp 1.0 / top_p 0.95, thinking ON, via
`mlx_vlm.server`, 2026-08-17):** the temp-0 table above is the acceptance ceiling; at
the vendor's own sampling the win shrinks but survives — **code ~43 t/s (2.05×)**,
**prose ~29.8 t/s (1.42×)**, vs the flat ~21 t/s OFF baseline. Code holds (predictable
tokens survive the sampling noise); prose drops more (1.83× → 1.42×). Sanity: the
server's temp-0 reads matched the Task 3 CLI (code 44.5 vs 46.3, prose 37.8 vs 38.7),
and the server confirmed mlx-vlm's continuous-batching engine *does* speculate (unlike
LM Studio's). top_k 20 not sent (no OpenAI field) → slightly conservative. Two caveats before banking the number: (a) temp 0
greedy is the acceptance ceiling — vendor temps 0.7–1.0 will accept less; (b) the
mlx-vlm harness differs from the LM Studio bench used for the q36-mtp baseline, so
compare the **ratios/acceptance**, not absolute t/s, across generations.

Follow-up flagged: the context-flag anomaly (`--context-length 65536` loads at
262144; API `loaded_context_length=262144`) means Tasks 1-2 may have run at 262k,
not 65k — harmless to those A/Bs (both arms identical) but worth a note.

Raw: [`q38-mtp-ab.json`](q38-mtp-ab.json), logs `mlxvlm-mtp-*.log`.

---

## Task 4 — cheap quality signals = the gate (2026-08-17)

Vendor sampling consulted first (card Best Practices: thinking temp 1.0 / top_p
0.95 / top_k 20; instruct temp 0.7 / top_p 0.80; no coding-specific temp, unlike
3.6). Run in **two phases** on the LM Studio 6-bit, thinking ON (3.8 default —
terse), parallel 1:

- **Phase A (gate)** — temp 0 / seed 42, matched to the 3.6 baseline *exactly*
  (thinking-ON, native LM Studio tool parser, no template surgery — the way 3.6's
  95% was scored). This is the clean, deterministic comparison.
- **Phase B (sensitivity)** — vendor temp 1.0 / top_p 0.95, tool-calling only,
  seeds 1/2/3, to check whether the recommended sampling rescues any regression
  (top_k 20 omitted — the harness sends temp/top_p/seed only).

### Result — below the incumbent on every axis

| suite | 3.8 temp 0 | 3.8 temp 1.0 (mean, seeds) | 3.6-27B baseline | Δ |
|---|---:|---:|---:|---:|
| jdhodges (40) | 87.5 % (35/40) | **92.0 %** (92/92/92) | 95 % (38/40) | −3 to −7.5 pp |
| Veerman (12) | 66.7 % (8/12) | **75.0 %** (67/75/83) | 83.3 % (10/12) | −8 to −16 pp |
| HumanEval (100) | **84 %** (84/100) | — | 93 % | −9 pp |

Vendor temp 1.0 **narrows** the tool-calling gap — jdhodges 87.5 → 92 % (rock-stable
across 3 seeds), Veerman 67 → 75 % mean — but **clears neither baseline**, and
Veerman is high-variance (67-83 %). The two temp-0 Veerman failures were
`no_tool_called` (implicit_weather, redundant_weather): 3.8 thinking-reasons its way
*out* of calling the tool. HumanEval is a saturated bench (LCB is the canonical code
signal) and **1 of its 15 FAILs was a truncation** — Q85 `sort_array` spiraled to
the 16,383-token cap over 822 s (~14 min) and got cut; trunc-adjusted ≈ 86 %, still
under 93 %.

### Verdict — NO-GO, robust to sampling. Gate = STOP.

3.8 is below the 3.6-27B on all three cheap signals, at both temp 0 and the vendor's
own recommended sampling. The vendor's agentic-improvement pitch (Terminal-Bench 2.1
73 vs 63, the entire reason for this campaign) **does not survive local measurement**
on these tool-calling / coding proxies — the same "vendor numbers run hot on this
rig" pattern the 3.6 set (claimed T-Bench 59.3, measured 31.5 %). Per the plan's gate
rule, **do not spend the ~35 h of Task 5 (LCB) + Task 6 (T-Bench)**.

Combined with Tasks 1-3 (speed/memory at parity on the LM Studio path; MTP a real
1.8× lever but only via mlx-vlm), the campaign verdict is: **3.8-27B does not displace
the 3.6-27B for its Planning/agent role.** The only axes left where 3.8 could still
win are **knowledge** (MMLU/MATH/GPQA/DROP — not run, the same untested gap as the
ds4 campaign) and **vision** (new capability, Task 7) — neither justifies the swap for
the current role. Also confirmed: 3.8 did **not** fix the 3.6 thinking-spiral failure
mode (the 14-min HumanEval truncation).

Raw: [`q38-cheap-signals.json`](q38-cheap-signals.json), logs `q38-jdhodges-*.log`,
`q38-veerman-*.log`, `q38-humaneval-t0.log`.

---

## Task 4b — 8-bit quant control (2026-08-17)

Why: the 6-bit gate loss could be *quant* (an early MLX conversion of a days-old
arch) or *model*. The plan earmarked the 8-bit build as the control. Same gate,
same conditions (temp 0, seed 42, thinking ON), on `qwen3.8-27b-mlx@8bit`.

| suite | 6-bit | **8-bit** | 3.6 baseline | quant effect | still vs 3.6 |
|---|---:|---:|---:|---|---:|
| jdhodges (40) | 87.5 % | **90 %** (36/40) | 95 % | **+2.5 pp** (recovers) | −5 pp |
| Veerman (12) | 66.7 % | **75 %** (9/12) | 83.3 % | **+8.3 pp** (recovers) | −8 pp |
| HumanEval (100) | 84 % | **85 %** (85/100) | 93 % | +1 pp (noise) | −8 pp |

### Verdict — quant damage is real but SELECTIVE and PARTIAL

- **Tool-calling is quant-sensitive.** The naive 6-bit conversion cost ~3-8 pp of
  format adherence; the 8-bit recovers it. This is genuine quant damage — the 6-bit
  MLX build of this new arch is *not* the near-lossless quant the 3.6's 6-bit was.
- **Coding is quant-insensitive.** HumanEval 84 → 85 % is noise; both quants sit
  ~8 pp under the 3.6. Pure model. (8-bit also had 0 truncations vs the 6-bit's 1.)
- **Even near-lossless 8-bit clears none of the three 3.6 baselines** (90<95, 75<83,
  85<93). The `no_tool_called` Veerman failures **persist quant-free** (same p12
  redundant_weather) → a model behavior, not quant noise.

**So the expectation gap = ~half quant (tool-calling only) + half model.** 3.8 was
*partly* wronged by the 6-bit conversion, but corrected to 8-bit it is **still
genuinely weaker than the 3.6-27B on pure text**. The residual is the campaign's
causal hypothesis #2 (multimodal/agentic generalist vs text specialist — a 27.8 B
now carrying a vision encoder + agentic RL, trading pure-text tool/code) plus the
thinking-mode "deliberate out of the tool call" behavior. **NO-GO stands, now robust
to quant.** (Note we still did not test 3.8's *claimed* winning axis — agentic loops
/ vision; that was Tasks 6/7, gated out.)

Raw: [`q38-8bit-quant-control.json`](q38-8bit-quant-control.json), logs
`q38-8bit-*.log`.

---

## Task 6 — Terminal-Bench 2.0, the slot-deciding bench (2026-08-17 → 18)

Task 6 was gated out after Task 4, then **run anyway on request**. The reason is
sound: Tasks 4/4b measure single-shot tool-calling and code. They do **not** measure
the agentic loop — the one axis the vendor claims 3.8 improved (T-Bench 2.1 **73.0**
vs the 3.6's 63.4). This run tests that claim directly, and gives 3.8 every
advantage available.

**Config.** `Qwen3.8-27B-MLX-6bit` served by `mlx_vlm.server` with the MTP draft head
(block 3, ~2× decode), vendor thinking sampling (temp 1.0 / top_p 0.95 / top_k 20),
89 tasks via `harbor run --dataset terminal-bench/terminal-bench-2 --agent terminus-2
--agent-timeout-multiplier 0.5`. 22 h 10 min wall clock. Identical dataset, agent and
timeout multipliers to the 3.6 baseline.

| | pass | % | wall |
|---|---:|---:|---:|
| **Qwen3.6-27B** 6-bit (baseline) | 28/89 | **31.5 %** | 18.9 h |
| **Qwen3.8-27B** 6-bit + MTP + vendor sampling | 19/89 | **21.3 %** | 22.2 h |
| | | **−10.2 pp** | |

**Paired analysis (same 89 tasks).** 16 both · **3 only 3.8** (cancel-async-tasks,
custom-memory-heap-crash, prove-plus-comm) · **12 only 3.6** (build-pmars,
build-pov-ray, configure-git-webserver, fix-code-vulnerability, fix-ocaml-gc,
headless-terminal, hf-model-inference, large-scale-text-editing, mcmc-sampling-stan,
pytorch-model-recovery, sqlite-with-gcov, vulnerable-secret). McNemar exact,
**two-sided p = 0.035** — the loss is significant, not sampling noise.

### The two advantages 3.8 held, and lost under anyway

1. **MTP speed.** The agent timeout is wall-clock, so ~2× decode buys more turns.
   The real effect is ~18 %, not 2×, because **prefill dominates** the agent loop
   (9.2 M input vs 0.41 M output tokens) and MTP does not accelerate prefill.
   *(This corrects the "~2× more turns" figure written in the driver script header.)*
2. **Vendor sampling.** Task 4 showed temp 1.0 / top_p 0.95 / top_k 20 **helps** the
   3.8 (jdhodges 87.5 → 92 %). The 3.6 baseline ran terminus-2 defaults.

The token accounting closes the "it ran out of clock" escape: **3.8 emitted 409 k
output tokens against the 3.6's 548 k — 25 % fewer, at twice the decode rate.** It
was not starved for time. It did less work per task.

### Verdict — the agentic claim does not survive local measurement

**Task 6 confirms the Task 4 gate instead of overturning it.** The one axis where 3.8
was supposed to win is the axis where it loses hardest, and by the widest margin of
the campaign. Same trap as the vendor's 3.6 numbers (59.3 claimed, 31.5 % measured):
the headline needs the vendor's own scaffold.

Caveats, in full, in [`q38-tbench-mtp.json`](q38-tbench-mtp.json). The one worth
naming here: the run used **6-bit**, and Task 4b showed the 6-bit specifically costs
3.8 ~3-8 pp on tool-calling. An 8-bit rerun would score higher. It would also break
format parity with the 3.6's 6-bit baseline, and 4b already showed 8-bit clears no
3.6 baseline — so it changes the size of the loss, not its direction.

Raw: [`q38-tbench-mtp.json`](q38-tbench-mtp.json), trials in
`logs/tbench-runs/q38-mtp-tbench/`, driver `logs/q38-tbench-mtp-driver.log`.

---

## Addendum — MTP **and** prefix caching together (2026-08-18)

Checked upstream for anything newer on serving this model with MTP plus a prompt
cache. Two findings, one of which changes the rig's serving defaults.

**LM Studio: unchanged.** MLX runtime 1.11.0 (latest installed) still raises
`SpeculativeDecodingNotSupportedError` on batched MLX; upstream issues
[mlx-engine#269](https://github.com/lmstudio-ai/mlx-engine/issues/269) and
[bug-tracker#1519](https://github.com/lmstudio-ai/lmstudio-bug-tracker/issues/1519)
are open. Still no MLX prefix caching either.

**mlx-vlm 0.6.13 has Automatic Prefix Caching, and it runs alongside MTP.** APC is
off by default, which is why every prior measurement on this rig saw no reuse. Turn
it on with `APC_ENABLED=1` (optional `APC_DISK_PATH` for a disk tier). The server
then logs both `APC enabled (block_size=16, num_blocks=2048, hash=fast, disk=True)`
and `Drafter ready; speculative decoding enabled.`

| test (11.3k-token prefix) | cold | warm | speedup |
|---|---:|---:|---:|
| identical request repeated | 48.33 s | **1.35 s** | 35.9× |
| append-turn (agent loop shape) | 48.33 s | **1.29 s** | 37.6× |
| second append-turn | 48.33 s | **2.00 s** | 24.2× |
| temp 0, outputs compared | 32.27 s | **3.46 s** | 9.3×, **identical output** |

Decode with APC on: 39.3 tok/s code, 33.0 tok/s prose — run-to-run variance against
the 43 / 29.8 measured with APC off. **APC costs MTP nothing.**

Qwen3.8 is a hybrid cache (64 layers = 3× `ArraysCache` for the Gated DeltaNet state
+ 1× `KVCache`, repeating). `ArraysCache` is checkpoint-capable but not pageable, so
APC runs in **`mode=exact`** — whole-prefix reuse, not block-level. Exact mode still
covers the append-only chat shape, which is what the table measures.

### What this means for Task 6

**Task 6 spent ~49 % of its wall clock re-prefilling.** 9.18 M prompt tokens at
~236 tok/s is ~10.8 h of the 22.2 h run. The agent timeout is wall-clock, so that
time came directly out of the turn budget. This does **not** overturn the verdict —
the 3.6 baseline paid the same tax on LM Studio, so the comparison stays fair, and
3.8 emitted 25 % *fewer* output tokens, so it was not clock-starved. But a rerun with
APC on would be a materially different experiment for both models.

**Not verified:** APC hit rate inside the actual terminus-2 loop (it rebuilds its
prompt each turn), disk-tier reuse across restarts, memory pressure over a long run,
and any effect on scores — only speed was measured.

Raw: [`q38-apc-mtp.json`](q38-apc-mtp.json), server log `logs/mlxvlm-apc.log`.
