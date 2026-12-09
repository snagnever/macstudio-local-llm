# Qwen4-35B-A3B

> **Status: 🔴 NO-GO as agent driver or second model (2026-12-08).** On Splash 1.7.7 an agent turn takes 0.53–0.58×
> the time of the [Flash-Next driver](qwen3.8-flash-next.md) and uses about 50 GB less wired memory. It fails two
> campaign rules: tool calls (7/20 sessions against 12/20) and language mix. Both failures come from the probes
> with `frequency_penalty` 1. With `frequency_penalty` 0 it completes 19/20 sessions and stays in one language.
> Last updated: 2026-12-08

Campaign: [`bench/stack-updates-2026-12/results/summary.md`](../../bench/stack-updates-2026-12/results/summary.md).

MacBook (client) deployment — runtime, quant and parameters for a 24 or 32 GB MacBook: [`research/qwen4-35b-macbook-20261208.md`](../../research/qwen4-35b-macbook-20261208.md).

Web and Reddit research (Q6+ quants, less verbose variants, use cases, benchmarks against Flash-Next): [`research/qwen4-35b-community-20261209.md`](../../research/qwen4-35b-community-20261209.md). Specialist campaign (approved 2026-12-09, running): [`bench/qwen4-vs-flashnext-2026-12/plan.md`](../../bench/qwen4-vs-flashnext-2026-12/plan.md).

## Variant on this rig

| Item | Value |
|---|---|
| Base model | [Qwen/Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B): 35B total, 3B active, Apache-2.0 |
| Pack | [`unsloth/Qwen4-35B-A3B-GGUF`](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) `UD-Q4_K_M`, 35.2 GB, revision `85a51187d937d87d799be9a10fa30732ee31432c` |
| Draft | `RadixArk/Qwen4-35B-A3B-Dflash2`, revision `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7`. With `--offline`, pass `--draft-model` and `--draft-revision` |
| Runtime | Splash 1.7.7, `--verify-rows auto` |
| Bench arms | `q4j`, or pack `q4` with the `rc2` and `rc2s` arms |

## Measured (2026-12-07 and 08, M4 Max 128 GB, temperature 1.0, effort `xhigh`)

| Measure | Qwen4-35B-A3B | Flash-Next driver |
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

## Known behavior

- **Token use in Claude Code:** it writes 2.0× the driver's output tokens in the plain pair and 2.5× with subagents,
  so the pair ends later although decode is faster. In Pi the median session takes 0.30× the driver's time.
- **Language mix:** 8 of 20 sessions with `frequency_penalty` 1 contain Chinese, Japanese or Korean characters.
  None of the other texts do. Related: [incoai/splash#996](https://github.com/incoai/splash/issues/996).
- **Thinking-only turns** ([incoai/splash#978](https://github.com/incoai/splash/issues/978)): none in the 40
  tool-call sessions.
- **Cache miss:** 1 of 14 reusable long-context prompts ran the whole prefill again (118,642 tokens, 76 s).
- **Wrong fix that passes its own tests:** in one OpenCode session, its backup rotation deleted the newest archive.

Not measured: Terminal-Bench 2.1, other quants, image input.
