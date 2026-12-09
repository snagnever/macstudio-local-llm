# Qwen4-35B-A3B

> **Status: 🟡 Re-test running (2026-12-09).** The 2026-12-08 NO-GO came from probes with `frequency_penalty` 1,
> which no provider recommends, and from a 2048-token cap on each tool-call turn (the failures counted as "turn cut
> without a tool" were cuts at that cap). With `frequency_penalty` 0 it completed 19/20 sessions against 20/20 for
> the driver, which passes the campaign's own rule, and it did not mix languages. The campaign also ran effort `xhigh`
> (provider default: `high`) and cut some quality answers at 65,536 tokens. Re-test:
> [`bench/qwen4-vs-flashnext-2026-12/plan.md`](../../bench/qwen4-vs-flashnext-2026-12/plan.md), Q6/Q8 with the provider
> parameters on Splash 1.7.8.
>
> Previous status (2026-12-08): 🔴 NO-GO as agent driver or second model. On Splash 1.7.7 an agent turn takes
> 0.53–0.58× the time of the [Flash-Next driver](qwen3.8-flash-next.md) and uses about 50 GB less wired memory. It
> fails two campaign rules: tool calls (7/20 sessions against 12/20) and language mix. Both failures come from the
> probes with `frequency_penalty` 1. With `frequency_penalty` 0 it completes 19/20 sessions and stays in one language.
>
> Last updated: 2026-12-09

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

## Provider-recommended parameters (checked 2026-12-09)

Sources: the Qwen model card and `generation_config.json`, and the Unsloth card and docs.

| Mode | Effort | temperature | top_p | top_k | min_p | presence_penalty | repetition_penalty |
|---|---|---|---|---|---|---|---|
| Thinking (default) | `high` (default); also `xhigh`, `low` | 1.0 | 0.95 | 20 | 0 | 0 | 1.0 |
| Non-thinking (`off`) | `off` | 0.7 | 0.80 | 20 | 0 | 1.5 | 1.0 |

- **Output length:** up to 131,072 tokens for the final response and 262,144 for reasoning on agent tasks.
- **Thinking is preserved** across turns by default (`preserve_thinking`).
- **Penalties:** presence_penalty 0–2 reduces loops but can mix languages. Unsloth adds `min_p 0.01` and presence_penalty 1.5 only for 1- and 2-bit quants.
- **Fine-tunes:** Kvark-Sparkle-2.1 recommends temperature 0.6 with explicit `high` effort in coding agents (1.0 elsewhere). LeanQwen-35B-A3B ships temperature 0.6.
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

Not measured: Terminal-Bench 2.1, other quants, image input.
