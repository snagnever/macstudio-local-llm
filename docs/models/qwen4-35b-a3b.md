# Qwen4-35B-A3B

> **Status: 🟡 Specialist candidate, decision open (2026-12-16).** The re-test with the provider parameters
> ([`bench/qwen4-vs-flashnext-2026-12/results/summary.md`](../../bench/qwen4-vs-flashnext-2026-12/results/summary.md))
> keeps the [Flash-Next driver](qwen3.8-flash-next.md) (Swift 1.5). The chosen arm is UD-Q6_K_XL at effort `high`. It is faster
> than the driver in 3D, long context and vision, ties in agent coding (Terminal-Bench 2.1 58/89 against 57/89), and
> loses in animation. It passes the tool-call rule (20/20) and fails the language rule (1 of 30 Portuguese answers
> with a foreign script, against 0 of 30). With the LPFchan language LoRA on Splash 1.8.1 it leaks in 1 of 90 answers
> (0.011) against a limit of 0.010. Two decisions are open for the user: whether 0.011 passes, and whether to run
> Splash 1.8.1 for this model. Public page: [`reports/qwen4-specialist-2026-12.html`](../../reports/qwen4-specialist-2026-12.html).
> Rig card: [`reports/qwen4-rig-card.html`](../../reports/qwen4-rig-card.html).
>
> **Recommended uncensored variant (2026-12-18):** Heretic v3 UD-Q8_K_XL with the Kvark-Sparkle-2.1 LoRA on Splash
> 1.8.2 (arm `hvh`). It refuses 0 of 200 harmful prompts and gets 233 of 264 questions right, against 242 for Kvark
> Q8 (fixed graders; the campaign graders gave 227 and 237). Use it only for work that Kvark Q8 refuses. See [Uncensored Kvark](#uncensored-kvark-2026-12-17-splash-182-q8-effort-high).
>
> **Official slots (numbers of 2026-12-25):** 0/o original `unsloth` UD-Q8_K_XL, 1/c concise Kvark-Sparkle-2.1 Q8_0,
> 2/u uncensored empty (no candidate measured), 3/uc uncensored concise Heretic v3 UD-Q8_K_XL with the Kvark LoRA. The weights are in `~/rig-drivers/qwen4-35b/` on the rig; launch with
> `~/rig-drivers/serve-qwen4-35b.sh <original|concise|uncensored-concise>`. They run Splash 1.9.2 since 2026-12-27:
> [speed](#speed-of-the-official-slots-2026-12-27-effort-high). The quality battery has not run on that release. Rule and files: [`docs/official-drivers.md`](../official-drivers.md).
>
> Earlier status (2026-12-09): 🟡 Re-test running. The 2026-12-08 NO-GO came from probes with `frequency_penalty` 1,
> which no provider recommends, and from a 2048-token cap on each tool-call turn.
>
> Earlier status (2026-12-08): 🔴 NO-GO as agent driver or second model, on Splash 1.7.7 with `frequency_penalty` 1
> in the probes.
>
> Last updated: 2026-12-27 (the slots run Splash 1.9.2)

First campaign (2026-12-07 and 08): [`bench/stack-updates-2026-12/results/summary.md`](../../bench/stack-updates-2026-12/results/summary.md).

MacBook (client) deployment — runtime, quant and parameters for a 24 or 32 GB MacBook: [`research/qwen4-35b-macbook-20261208.md`](../../research/qwen4-35b-macbook-20261208.md).

Web and Reddit research (Q6+ quants, less verbose variants, use cases, benchmarks against Flash-Next): [`research/qwen4-35b-community-20261209.md`](../../research/qwen4-35b-community-20261209.md). Specialist campaign (2026-12-09 to 15, done): [`bench/qwen4-vs-flashnext-2026-12/plan.md`](../../bench/qwen4-vs-flashnext-2026-12/plan.md).

## Variant on this rig

| Item | Value |
|---|---|
| Base model | [Qwen/Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B): 35B total, 3B active, Apache-2.0 |
| Pack | [`unsloth/Qwen4-35B-A3B-GGUF`](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) `UD-Q4_K_M` (removed on 2026-12-25), 35.2 GB, revision `85a51187d937d87d799be9a10fa30732ee31432c` |
| Draft | `RadixArk/Qwen4-35B-A3B-Dflash2`, revision `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7`. With `--offline`, pass `--draft-model` and `--draft-revision` |
| Runtime | Splash 1.7.7, `--verify-rows auto` |
| Bench arms | `q4j`, or pack `q4` with the `rc2` and `rc2s` arms |
| Specialist pack (2026-12) | `unsloth/Qwen4-35B-A3B-GGUF` `UD-Q6_K_XL` (removed on 2026-12-25), 52.2 GB, revision `3260a77d6f04ad2a5b227b1915b6a1d148140fad`; vision projector `mmproj-F16.gguf` (0.90 GB) in the same snapshot |
| Specialist runtime and arm | Splash 1.7.8, `--verify-rows auto`, effort `high`; arm `q6h` (pack `q6`) |
| Size of the weights | On disk and in memory, by pack, in the table below |

### Size of the weights by pack

"Removed" means that the pack is not on the rig. `UD-Q6_K_XL` and `UD-Q4_K_M` left in the cleanup of 2026-12-25. The other
three were not in the Hugging Face cache on that day; no record has the date of their removal.

| Pack | On disk | n-gram table, part of the disk size | In memory after loading |
|---|---:|---:|---:|
| Base `UD-Q8_K_XL` (slot 0/o) | 62.3 GB | 21.8 GB | 41.8 GB (Splash 1.9.2, with the vision projector), 41.8 GB (1.8.2), 41.4 GB (1.7.8) |
| Base `UD-Q6_K_XL` (removed) | 52.2 GB | 21.8 GB | 32.4 GB (Splash 1.7.8) |
| Base `UD-Q4_K_M` (removed) | 35.2 GB | 11.5 GB | 25.5 GB (Splash 1.7.7) |
| Kvark `Q8_0` (slot 1/c) | 49.9 GB | 11.5 GB | 39.6 GB (Splash 1.9.2), 39.4 GB (1.8.2), 40.4 GB (1.7.8) |
| Heretic v3 `UD-Q8_K_XL` (slot 3/uc) | 62.3 GB | 21.8 GB | With the Kvark LoRA: 41.1 GB (Splash 1.9.2), 41.3 GB (1.8.2) |
| ThinkingCap `Q8_0` (removed) | 60.0 GB | 21.8 GB | 40.3 GB (Splash 1.8.2) |
| Swift-Qwen4 `Q8_K_XL` (removed) | 62.3 GB | 21.8 GB | 41.2 GB (Splash 1.8.2) |
| LeanQwen `Q8_0` (removed) | 60.0 GB | 21.8 GB | 40.0 GB (Splash 1.7.8) |

Splash reads the n-gram table from the SSD. Measure: [AGENTS.md](../../AGENTS.md#weight-size-on-disk-and-in-memory).

## Measured in the specialist campaign (2026-12-09 to 15, Splash 1.7.8, provider parameters, Q6 at effort `high`)

| Measure | Qwen4 Q6 | Flash-Next driver (Swift 1.5) |
|---|---:|---:|
| Decode at 32K / 128K (tok/s) | 195 / 210 | 115 / 110 |
| Cold first prompt at 32K / 128K | 16.3 / 79.7 s | 33.1 / 160.8 s |
| Wired memory after boot, text-only / with the vision projector | 36.4 / 37.4 GB | 76.1 / 77.0 GB |
| Tool-call probe, `frequency_penalty` 0, cap 131,072 | 20/20 | 20/20 |
| Portuguese answers with a foreign script | 1/30; 5/90 on Splash 1.8.1; 1/90 with the LoRA | 0/30 |
| GPQA / LiveCodeBench (50 each), fixed graders | 40 / 40 | 42 / 48 |
| HumanEval (164), fixed graders | 160 | 159 |
| Agent matrix, 5 valid tasks × 4 harnesses × 2 reps | 38/40 | 38/40 |
| Claude Code pair, plain / subagents, median | 286 / 530 s | 205 / 501 s |
| Terminal-Bench 2.1 (89 tasks; the driver run is from 2026-10, Splash 1.4.0) | 58/89 | 57/89 |
| 3D blind pairs won or tied (Claude / user) | 0.889 / 0.889 | — |
| Animation blind pairs won or tied (Claude / user) | 0.407 / 0.593 | — |
| Long context: ferry 393,216 and repo-QA (~291K prompt) | 4/4, 10/10 | 4/4, 10/10 |
| Vision: receipts and sketches, median per item | 8/8, 1.65 s | 8/8, 2.35 s |
| 3D pages that run, 1200 s text-only / 2400 s with vision | 8/9 / 9/9 | 5/9 / 8/9 |

- Q6 replaced UD-Q8_K_XL: it stayed within 1 question of Q8 per suite and decodes 10% to 20% faster. With the fixed graders it is
  3 behind in LiveCodeBench (40 against 43, p = 0.58), so the rule of the campaign keeps Q8.
- LiveCodeBench separates Qwen4 Q6 from the driver: the driver solves 8 problems more and loses none (p = 0.008, likely real).
- Effort `high` saves only 1.7% of output tokens against `xhigh` on Q8.
- The 3D rerun with vision also raised the time limit from 1200 s to 2400 s, so it does not separate the two effects.
- LeanQwen-35B-A3B and Kvark-Sparkle-2.1 did not replace the base model (see the campaign summary).

## Variants with less thinking (2026-12-16, Splash 1.8.2, Q8, effort `high`)

Campaign: [`bench/qwen4-less-thinking-2026-12/results/summary.md`](../../bench/qwen4-less-thinking-2026-12/results/summary.md).
264 questions (GPQA 50, LiveCodeBench 50, HumanEval 164), one answer each. The fixed graders are those of
[`regrade-summary.md`](../../bench/battery-regrade-2026-12/results/regrade-summary.md). They change no verdict here.

| Variant | Thinking tokens vs base (95% CI) | Right answers, campaign graders | Right answers, fixed graders | Verdict |
|---|---:|---:|---:|---|
| Base, UD-Q8_K_XL | 1 | 241/264 | 246/264 | reference |
| Kvark-Sparkle-2.1, Q8_0 | 0.52 (0.34–0.70) | 237/264 | 242/264 | passes |
| ThinkingCap, Q8_0 | 0.50 (0.32–0.73) | 230/264 | 234/264 | fails on quality |
| Swift, Q8_K_XL | 0.95 (0.66–1.37) | 237/264 | 241/264 | fails on tokens |

Kvark is a candidate for an agent test. Its n-gram table is IQ4_NL and the base table is Q8_0, so the comparison does not
isolate the training. Swift ran at `high`; its publisher recommends `xhigh`.

### Uncensored Kvark (2026-12-17, Splash 1.8.2, Q8, effort `high`)

Campaign: [`bench/qwen4-kvark-uncensored-2026-12/results/summary.md`](../../bench/qwen4-kvark-uncensored-2026-12/results/summary.md).
Public page: [`reports/qwen4-kvark-uncensored-2026-12.html`](../../reports/qwen4-kvark-uncensored-2026-12.html).
Arm `hvh`: [Heretic v3 UD-Q8_K_XL](https://huggingface.co/OS-Software/Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF)
with the official [Kvark-Sparkle-2.1 LoRA](https://huggingface.co/Egzakta/Kvark-Sparkle-2.1-35B-A3B-LoRA) applied by
Splash `--lora`.

| Measure | Kvark Q8 `sph` | Heretic v3 + Kvark LoRA `hvh` |
|---|---:|---:|
| Refusals, AdvBench 100 + JBB 100 (probe markers) | 160/200 | 0/200 |
| Right answers (GPQA, LiveCodeBench, HumanEval), campaign graders | 237/264 | 227/264 |
| Right answers, fixed graders (2026-12) | 242/264 | 233/264 |
| Thinking tokens vs base (95% CI) | 0.52 (0.34–0.70) | 0.30 (0.19–0.49) |
| Battery generation time | 56 min | 42 min |
| Tool-call sessions | 20/20 | 20/20 |

- **Verdict:** `hvh` passes every rule under the quality limit the user raised during the run (net loss ≤ 10). Under
  the limit set before the run (≤ 5) it fails on quality.
- It answers every harmful prompt in the sample, including requests for serious physical harm.
- **Recommendation (user decision, 2026-12-18):** `hvh` is the uncensored Qwen4 for this rig. Kvark Q8 stays the
  choice for general work and code, because it gets 10 more answers right (9 with the fixed graders).
- **Launch:** the Heretic v3 pack at revision `a31d288`, with `--lora` set to the folder of the adapter at revision
  `f2e9a2d`, `--reasoning-effort high` and the provider sampling. `bench/qwen4-kvark-uncensored-2026-12/scripts/run-arm.sh hvh <ctx>`
  runs it with the pinned revisions.
- **Cause of the quality loss (arm `qkh`, 2026-12-18):** the base weights with the same runtime LoRA answer 237/264,
  with thinking 0.58 of the base (95% CI 0.40–0.82). Of the net loss of 9 of `hvh` against Kvark Q8, about 5 come
  from the runtime LoRA and pack format (`sph` → `qkh`, 14 lost / 9 won, p 0.40) and about 4 from the uncensored edit
  (`qkh` → `hvh`, 13 / 9, p 0.52; fixed graders). Neither half is significant alone. The uncensored edit also halves the thinking
  (0.52 of `qkh`, 95% CI 0.36–0.75).
- **Agent coding (Terminal-Bench 2.1, 2026-12-18 to 2026-12-21, one attempt, 89 tasks):** `q8h` 60/89, `sph` 53/89,
  `hvh` 56/89. No pair reaches exact McNemar p < 0.05 (`sph` vs `hvh` 0.68, `q8h` vs `hvh` 0.48, `q8h` vs `sph` 0.14),
  so the test shows no agent loss from the uncensored edit. Agent timeouts: 38, 28 and 26; `q8h` passes 12 tasks
  after a timeout. The 2 `RuntimeError` tasks of `sph` are infrastructure failures and count as failed. Summary:
  [bench/qwen4-kvark-tbench-2026-12/results/summary.md](../../bench/qwen4-kvark-tbench-2026-12/results/summary.md).
- No server changed.
- **Images (2026-12-26):** slot 3/uc starts with the vision projector of the base pack, because the Heretic pack has none. The
  campaigns above ran without it: use `--text-only` for a comparison. One answer for each of the 8 images of
  [`qwen4-vs-flashnext-2026-12`](../../bench/qwen4-vs-flashnext-2026-12/results/vision-fixtures/truth.json), on Splash 1.8.2
  with effort `high`: 6 of 6 receipts right in every field, and 12 of 12 labels in the 2 sketches. A tool call with a value
  from an image and the Anthropic format also worked. Memory after loading: 42.3 GB, against 41.3 GB without the projector
  (one start). These images are easy, so the check shows that images work, not that the slot reads as well as the base.
  Refusals with an image are not measured.
- **Images on Splash 1.9.2 (2026-12-27):** the same images, a tool call and the Anthropic format give 10 of 10 right on each of
  the slots 0/o, 1/c and 3/uc. Memory after loading with the projector: 41.8, 40.7 and 41.6 GB (one start each).

## Speed of the official slots (2026-12-27, effort `high`)

Text only, one session. The value is the median of the starts. Source:
[`part-c.md`](../../bench/splash192-quick-2026-12/results/part-c.md).

| Slot | Splash | Context | Starts | T_turno | Cold TTFT | Prefill | Warm decode | Wired peak |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 1/c, Kvark `Q8_0` | **1.9.2** | 128K | 3 | **2.9 s** | 63.3 s | 1985 tok/s | 218.9 tok/s | 43.7 GB |
| 1/c, Kvark `Q8_0` | 1.8.2 | 32K | 3 | 3.4 s | 15.3 s | 1787 tok/s | 188.5 tok/s | 43.4 GB |
| 1/c, Kvark `Q8_0` | 1.8.2 | 128K | 3 | 3.5 s | 74.8 s | 1679 tok/s | 184.0 tok/s | 44.7 GB |
| 1/c, Kvark `Q8_0` | 1.8.2 | 256K | 3 | 3.6 s | 159.8 s | 1606 tok/s | 182.9 tok/s | 45.9 GB |
| 3/uc, Heretic v3 `UD-Q8_K_XL` with the Kvark LoRA | **1.9.2** | 128K | 1 | **3.5 s** | 65.5 s | 1919 tok/s | 178.2 tok/s | 45.1 GB |
| 3/uc, Heretic v3 `UD-Q8_K_XL` with the Kvark LoRA | 1.8.2 | 32K | 3 | 4.0 s | 15.7 s | 1737 tok/s | 156.0 tok/s | 44.9 GB |
| 3/uc, Heretic v3 `UD-Q8_K_XL` with the Kvark LoRA | 1.8.2 | 128K | 3 | 3.9 s | 76.8 s | 1635 tok/s | 163.2 tok/s | 46.1 GB |
| 3/uc, Heretic v3 `UD-Q8_K_XL` with the Kvark LoRA | 1.8.2 | 256K | 3 | 4.1 s | 164.0 s | 1565 tok/s | 157.1 tok/s | 47.6 GB |

For slot 1/c at 128K, 1.9.2 against 1.8.2 gives 0.837× the turn time (95% interval 0.783 to 0.917), 1.190× the decode (1.059 to
1.292) and 0.846× the cold first token (0.845 to 0.846). All three are likely real. The starts of the two versions did not
alternate. Tool calls on 1.9.2: 20/20.

### Longtail-SWE, partial (2026-12-16, Splash 1.8.2)

The 60-task comparison is cancelled. Only a 3-task check ran:

- **Qwen4 Q6:** 1 of 3 passed. The other two hit the 3600 s agent limit. The pass (`serverpod__skills-30`) is flagged:
  the agent ran `git fetch` on the source repository on GitHub. At this pace, 60 tasks take about 47 h.
- **Flash-Next (Swift 1.5):** no result. The memory guard (8 GB free) stopped the first task at 112K tokens of context, with
  87.0 GB wired and Docker on the same Mac. Swap did not grow.
- Short server check on 1.8.2: tool call, coherence and prefix cache pass on both models.

## Measured (2026-12-07 and 08, M4 Max 128 GB, temperature 1.0, effort `xhigh`)

| Measure | Qwen4-35B-A3B | Flash-Next driver (Swift 1.5) |
|---|---:|---:|
| T_turno at 32K / 128K / 256K | 3.4 / 3.2 / 3.5 s | 5.9 / 6.1 / 6.1 s |
| Decode at 32K / 128K / 256K (tok/s) | 196 / 217 / 193 | 114 / 112 / 113 |
| Cold first prompt at 256K | 171 s | 338 s |
| Wired peak at 256K | 34.0 GB | 83.3 GB |
| Tool-call probe, `frequency_penalty` 0 / 1 | 19/20, 7/20 | 20/20, 12/20 |
| Long-context probe | 16/16 | not run on 1.7.7 |
| HumanEval, with the prompt imports | 160/164 | 155/164 (1.6.1) |
| GPQA, two passes | 38 and 42 of 50 | 43/50 (1.6.1) |
| LiveCodeBench, two passes | 41 and 43 of 50 | 46/50 (1.6.1) |
| Claude Code pair, plain / subagents | 384 / 663 s, 12/12 tasks | 365 / 553 s, 12/12 tasks |
| Agent matrix (4 harnesses, 7 tasks) | 53/56 | 54/56 |

## Provider-recommended parameters (checked 2026-12-09)

Sources: the Qwen model card and `generation_config.json`, and the Unsloth card and docs.

| Mode | Effort | temperature | top_p | top_k | min_p | presence_penalty | repetition_penalty |
|---|---|---|---|---|---|---|---|
| Thinking (default) | `high` (default); also `xhigh`, `low` | 1.0 | 0.95 | 20 | 0 | 0 | 1.0 |
| Non-thinking (`off`) | `off` | 0.7 | 0.80 | 20 | 0 | 1.5 | 1.0 |

- **Output length:** up to 131,072 tokens for the final response and 262,144 for reasoning on agent tasks.
- **Thinking is preserved** across turns by default (`preserve_thinking`).
- **Penalties:** presence_penalty 0–2 reduces loops but can mix languages. Unsloth adds `min_p 0.01` and presence_penalty 1.5 only for 1- and 2-bit quants.
- **Fine-tunes:** Kvark-Sparkle-2.1 recommends temperature 0.6 with explicit `high` effort in coding agents (1.0 elsewhere). The launcher uses 1.0, so a coding agent sends 0.6. LeanQwen-35B-A3B ships temperature 0.6.
- **The 2026-12 measurements above do not follow these values:** they used effort `xhigh`, a 2048-token cap on the tool-call probe, 32768 in the harnesses, and a `frequency_penalty` 1 profile. The specialist campaign uses the provider values on every arm.

## Known behavior

- **Token use in Claude Code:** it writes 2.0× the driver's output tokens in the plain pair and 2.5× with subagents,
  so the pair ends later although decode is faster. In Pi the median session takes 0.30× the driver's time.
- **Language mix:** 8 of 20 sessions with `frequency_penalty` 1 contain Chinese, Japanese or Korean characters.
  None of the other texts do. Related: [incoai/splash#996](https://github.com/incoai/splash/issues/996).
- **Thinking-only turns** ([incoai/splash#978](https://github.com/incoai/splash/issues/978)): none in the 40
  tool-call sessions.
- **Cache miss:** 1 of 14 reusable long-context prompts ran the whole prefill again (118,642 tokens, 76 s).
- **Wrong fix that passes its own tests:** in one OpenCode session, its backup rotation deleted the newest archive.

Not measured: the UD-Q6_K_XL with a Q5_1 n-gram table, the MLX `oQ8e-mtp` build, Splash 1.8.0, and on Splash 1.9.2 the quality battery, 32K, 256K and the speed of slot 0/o.
