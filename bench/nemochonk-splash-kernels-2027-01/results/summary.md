# NemoChonk-Nano base on Splash 1.9.3, two source changes for the M4 Max: summary (2027-01-01)

**Answer:** neither change makes NemoChonk-Nano base write faster on the 40-core M4 Max. The change that leaves out unlikely draft tokens writes at
98.3 tok/s against 98.5 tok/s with no change: a ratio of 0.999, within noise. The change that computes the experts beside the attention takes 1.5% more
time per cycle, so it left the campaign before the writing test.

**Verdict of the fixed rule: `keep the release`.** The released Splash 1.9.3 stays the version to use for this model. No build of the campaign is proposed.

| Build of Splash 1.9.3 | Measure | No change | With the change | Ratio (95% interval) | Reading | Result of the rule |
|---|---|---:|---:|---|---|---|
| Experts beside the attention (`paired`) | time per cycle, less is better | 24.15 ms | 24.52 ms | 1.015 (1.000 to 1.030) | likely real, slower | out at stage 2 |
| Fewer verified rows, PR 1465 (`floor`) | writing speed, more is better | 98.5 tok/s | 98.3 tok/s | 0.999 (0.984 to 1.016 over texts; 0.964 to 1.035 over starts) | within noise | no gain |
| Both changes (`both`) | | | | | not measured: the rule takes it out with `paired` | out at stage 2 |

**Effort:** `high`. **Quantization:** GSQ-RCO IQ3_XXS, 37.0 GB on disk and 38.9 GB in memory. All builds use the same weights, draft and options. One request
at a time, text only. The campaign made two comparisons for a decision, one per row with numbers.

## The rule, fixed before the run

| Step | Condition | Result | Verdict |
|---|---|---|---|
| 1. Correctness | the bitwise test of Splash passes, with and without `MTL_SHADER_VALIDATION=1`, and the server answers at 32K | the four builds pass | all go on |
| 2. Time per cycle, `paired` only | at most 0.98 times the base, the whole interval below 1, and the same output digest | 1.015 (1.000 to 1.030), same digest | out |
| 3. Writing speed, `floor` | at least 1.03 times the base, with both intervals above 1 | 0.999, both intervals cross 1 | no gain |
| Check of the base | within 2% of the 98.0 tok/s of the released build | 98.5 tok/s | passes: the compilation does not change the speed by 2% or more |

No limit and no rule changed.

## Stage 2: time per cycle with a fixed number of rows

`decode-profile` of Splash: 32K of context, 64 cycles, fixed seed, 4 runs per side, interleaved. Milliseconds of wall time per cycle.

| Rows per cycle | Build | Run 1 | Run 2 | Run 3 | Run 4 |
|---|---|---:|---:|---:|---:|
| 4 | No change | 22.80 | 22.97 | 22.52 | 22.54 |
| | Experts beside the attention | 23.30 | 23.32 | 22.82 | 22.82 |
| 8 | No change | 25.91 | 25.47 | 25.63 | 25.73 |
| | Experts beside the attention | 26.11 | 26.24 | 25.73 | 26.19 |

- **The change is slower in all 8 pairs.** The GPU time gives the same ratio, 1.015 (1.001 to 1.030).
- **The text does not change:** both sides give the same output digest with 4 rows and with 8 rows.
- **The author measured 7% less time per cycle on an M5 Max.** That gain does not show on this M4 Max with 4 or 8 rows.
- **With 1 or 2 rows the change can be faster.** The start of each server measures the cost of each number of rows, one time. There, one row took 12.48 ms against 13.89 ms
  and three rows took 20.07 ms against 20.17 ms. The base value comes from the released build, one day before. This is not enough data for a conclusion.

## Stage 3: writing speed

8 types of text, 2 replies each, 3 interleaved starts per side. 216 records, with no error.

| Context | No change | Fewer verified rows | Ratio (95% interval over texts) | Reading |
|---|---:|---:|---|---|
| 32K | 101.7 tok/s | 101.3 tok/s | 0.997 (0.975 to 1.021) | within noise |
| 128K | 95.3 tok/s | 95.3 tok/s | 1.001 (0.980 to 1.025) | within noise |
| **Both** | **98.5 tok/s** | **98.3 tok/s** | **0.999 (0.984 to 1.016)** | within noise |

| Build | Start 1 | Start 2 | Start 3 |
|---|---:|---:|---:|
| No change | 98.0 tok/s | 99.7 tok/s | 97.6 tok/s |
| Fewer verified rows | 97.5 tok/s | 100.1 tok/s | 97.4 tok/s |

**Noise:** three starts of the same build differ by up to 2.1% (no change) and 2.9% (fewer verified rows). The plan expected an interval of ±1.2% over the starts, and the run gave about
±3.5%. The interval over the texts excludes a gain of 3%. The interval over the starts, which ends at 1.035, does not fully exclude it.

Ratio of each type of text, fewer verified rows over no change. One text alone has no measure of noise.

| Text | 32K | 128K |
|---|---:|---:|
| Analysis | 0.98 | 1.02 |
| Python | 1.00 | 0.97 |
| SQL | 0.95 | 1.01 |
| Swift | 0.99 | 0.96 |
| Summary of a log | 0.98 | 1.07 |
| Prose in English | 1.07 | 0.99 |
| Prose in Portuguese | 1.01 | 0.97 |
| Refactoring | 1.01 | 1.01 |

## Why the speed does not change

Splash writes in cycles. The draft proposes tokens, the model checks them, and the cycle ends with the accepted tokens. Counters of the engine over each start:

| Build | Tokens per cycle | Time per cycle | Drafted tokens per cycle |
|---|---|---|---|
| No change | 2.22 / 2.30 / 2.22 | 22.55 / 22.97 / 22.63 ms | 3.84 / 4.06 / 3.86 |
| Fewer verified rows | 2.45 / 2.50 / 2.44 | 25.02 / 24.87 / 25.07 ms | 4.77 / 4.89 / 4.79 |
| Ratio (95% interval over starts) | 1.096 (1.051 to 1.144) | 1.100 (1.071 to 1.130) | not calculated |

Each cycle gives about 10% more tokens and takes about 10% more time, both likely real. The two effects cancel each other. With the change, the engine counts more
drafted tokens per cycle, not fewer. The cause was not verified.

## Memory

| | Value |
|---|---|
| Size on disk | 37.0 GB |
| After loading, with the draft | 38.9 GB in the record of the released Splash 1.9.3. In this campaign, one start each: 38.6 GB with no change, 39.1 GB with each of the other builds |
| Peak of wired memory in stage 3, conversations included | 43.7 GB with no change, 43.8 GB with fewer verified rows |
| Growth of swap | 0.0 GB |

## Other load on the computer

The first attempt stopped at 03:20, before stage 2: `mediaanalysisd`, a service of macOS, used 180% to 400% of CPU for two hours. Stages 2 and 3 started at 13:14, after
it became quiet. By decision of the owner, the measurement did not stop when it came back. [cpu-load.jsonl](cpu-load.jsonl) has one sample every 20 s (100% is one core):

| Measurement | Process, with its highest sample | Time |
|---|---|---|
| Stage 2, runs 3 and 4 | `knowledgeconstructiond`, 50% to 100% | 13:23:05 to 13:29:25 |
| Stage 2, run 4 with 4 rows, no change | `mediaanalysisd`, 53% | 13:28:05 to 13:28:45 |
| No change, start 1 | `searchpartyuseragent` 100%, `corespotlightd` 137% | 13:35:26, 13:36:46 and 13:39:46 |
| Fewer verified rows, start 1 | `mediaanalysisd`, 133% | 13:50:07 |
| Fewer verified rows, start 2 | `mediaanalysisd`, 107% | 14:01:48 |
| No change, start 2 | `mediaanalysisd`, 100% | 14:04:29 |

No slower result goes with this load. The two starts numbered 2 are the fastest of their sides. The two starts numbered 3 had no sample above 40%, and they give 97.4 against 97.6 tok/s.

## What failed or ran again

- No line of the queues failed or ran again, and no person paused the queue.
- Stages 2 and 3 ran 12 hours after stage 1, because of the load above. Stage 1 did not run again.

## What the campaign did not measure

- **The writing speed of `paired` and of `both`.** The rule took them out at stage 2. With `--verify-rows auto` the engine also uses numbers of rows other than 4 and 8.
- **The pack oQ4e of slot 0/o, other models and other Macs.**
- The quality of the answers, the time of an agent turn, parallel requests, 256K of context and images.
- **The costs per number of rows with a quiet CPU.** The builds with a change measured them in stage 1. The build with no change reused the costs of the released 1.9.3, which has the same source. The costs
  of `floor` are up to 2% lower than those. They steer the number of rows that the engine chooses.

Details: [comparison.md](comparison.md), [gate.json](gate.json) and [profile.jsonl](profile.jsonl).

## Full stack

**[NemoChonk-Nano-95B-A7B-Preview](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview)** (Mistral): 95.2B parameters, 6.7B active · no n-gram table; parameters of the MTP head: not recorded · MoE, 512 experts, 10 + 1 shared active per token · 40 layers · native context 1M · Mistral 5 Ecosystem Open-Weight

- **Base, pack GSQ-RCO:** `ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF` @ `e914438` · GGUF `IQ3_XXS` · draft DFlash2 `tlwu/NemoChonk-Nano-95B-A7B-DFlash2` @ `9ab9d4a` (1.12 GB on disk) · 37.0 GB on disk · 38.9 GB in memory (Splash 1.9.3)
  - No change (code `base`): Splash 1.9.3 built from `0f6074d4`, effort `high`.
  - Experts beside the attention (code `paired`): the same source with [paired-experts.patch](../scripts/paired-experts.patch), effort `high`.
  - Fewer verified rows (code `floor`): the same source with [PR 1465](https://github.com/incoai/splash/pull/1465) @ `792cdeee`, effort `high`.
  - Both changes (code `both`): correctness test and one start only, effort `high`.

**Builds:** Metal 32023.928, Xcode 27.3, macOS 26.6.2, on a MacBook M5 Pro. The four builds have the same `splash.metallib` (SHA-256 `c59007c7…`); the SHA-256 of `engine/splash` is `7d43f32b…`, `16e1dded…`, `8eba93fe…` and
`8d5a8062…`, in the order above. **Sampling:** temperature 1.0, top_p 1.0, top_k 0, min_p 0.005. **Server:** context 262144, text only, `--verify-rows auto`, `--idle-release off`, KV cache `int8`, state `fp32`. Stage 2 uses `decode-profile` with 4 and 8 fixed rows and no server.
**Tools:** `tools/bench/` at the commits `b8f275a8` (stage 1) and `8830958b` (stage 3), with no change in the tools between them. **Machine:** Mac Studio M4 Max, 40 GPU cores, 128 GB, macOS 26.7.5.
