# Swift-Inkling-2-Mini

> **Status: 🟡 Verdict suspended (2026-12-09).** The 2026-12-08 campaign ran this model at effort
> `xhigh`, but the ukisai card says it was "benchmarked, trained and made to be used at max reasoning effort". It also
> used the `frequency_penalty` 1 profile (outside every provider's recommendation) in the tool-call probe, capped each
> probe turn at 2048 tokens, and cut some quality answers at 65,536 tokens (GPQA 3, HumanEval 1, LiveCodeBench 2).
> The measured numbers below do not change. The re-test that finished on 2026-12-15
> ([`bench/qwen4-vs-flashnext-2026-12/results/summary.md`](../../bench/qwen4-vs-flashnext-2026-12/results/summary.md)) covered only Qwen4. No Inkling
> re-test at effort `max` is scheduled.
>
> Previous status (2026-12-08): 🔴 NO-GO as agent driver or second model. On Splash 1.7.7 it finishes agent sessions
> sooner than the [Flash-Next driver](qwen3.8-flash-next.md) (Swift 1.5; 0.64× in the agent matrix, 55/56 done) and uses about
> 50 GB less wired memory. It fails two campaign rules: turn speed at 128K (1.33×) and 256K (1.87×), and Claude Code
> tasks (11 of 12 done, the rule asks for all).
>
> Last updated: 2026-12-09

Campaign: [`bench/stack-updates-2026-12/results/summary.md`](../../bench/stack-updates-2026-12/results/summary.md).

## Variant on this rig

| Item | Value |
|---|---|
| Base model | [thinkingmachines/Inkling-2-Mini](https://huggingface.co/thinkingmachines/Inkling-2-Mini): 26.4B total, 3.4B active. Swift fine-tune: [ukisai/Swift-Inkling-2-Mini](https://huggingface.co/ukisai/Swift-Inkling-2-Mini) |
| Pack | [`ukisai/Swift-Inkling-2-Mini-GGUF`](https://huggingface.co/ukisai/Swift-Inkling-2-Mini-GGUF) `Q4_K_M`, 18.7 GB, revision `9200a6d7c23bbc6f9c4438788855b07ec7a645eb` |
| Size of the weights | 18.7 GB on disk. 20.0 GB in memory after loading, with the draft (Splash 1.7.7, median of 10 starts). Measure: [AGENTS.md](../../AGENTS.md#weight-size-on-disk-and-in-memory). |
| Draft | `incoai/Inkling-2-Mini-DFlash2`, revision `4f9088ea66c21f2b99ed657d1941c306b03e84d2`. With `--offline`, pass `--draft-model` and `--draft-revision` |
| Runtime | Splash 1.7.7, `--verify-rows auto` |
| Bench arms | `i2sj`, or pack `i2s` with the `rc2` and `rc2s` arms |

## Measured (2026-12-07 and 08, M4 Max 128 GB, temperature 1.0, effort `xhigh`)

| Measure | Swift-Inkling-2-Mini | Flash-Next driver |
|---|---:|---:|
| T_turno at 32K / 128K / 256K | 5.5 / 8.1 / 11.4 s | 5.9 / 6.1 / 6.1 s |
| Decode at 32K / 128K / 256K (tok/s) | 118 / 86 / 64 | 114 / 112 / 113 |
| Cold first prompt at 256K | 471 s | 338 s |
| Wired peak at 256K | 31.9 GB | 83.3 GB |
| Tool-call probe, `frequency_penalty` 0 / 1 | 20/20, 13/20 | 20/20, 12/20 |
| Long-context probe | 16/16 | not run on 1.7.7 |
| HumanEval, with the prompt imports, two passes | 156 and 155 of 164 | 155/164 (1.6.1) |
| HumanEval, strict grade, two passes | 137 and 136 of 164 | 145/164 (1.6.1) |
| GPQA | 41/50 | 43/50 (1.6.1) |
| LiveCodeBench | 45/50 | 46/50 (1.6.1) |
| Claude Code pair, plain / subagents | 237 / 411 s, 11/12 tasks | 365 / 553 s, 12/12 tasks |
| Agent matrix (4 harnesses, 7 tasks) | 55/56 | 54/56 |

## Known behavior

- **Long context:** the draft accepts as many tokens per cycle at every length. The cycles per second fall from 28.0
  at 32K to 15.3 at 256K.
- **Missing imports:** 19 of its 27 strict HumanEval failures only lack `from typing import`.
- **GPQA thinking:** it writes 2.4× the driver's median tokens.
- **The failed Claude Code task:** it used `head -n -N`, which macOS `head` refuses, and reported success without
  a test of that path.

Not measured: Terminal-Bench 2.1, the base Inkling-2-Mini, other quants.
