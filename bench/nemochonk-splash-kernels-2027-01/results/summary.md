# NemoChonk-Nano base on Splash 1.9.3, two source changes for the M4 Max: summary (2027-01-01)

**Answer:** one of the two changes makes NemoChonk-Nano base write faster on the 40-core M4 Max. Splash 1.9.3 with the experts computed beside the attention writes at
102.6 tok/s against 97.7 tok/s with no change: 1.051 times as fast, likely real. The change that leaves out unlikely draft tokens gives no gain. The two changes together write slightly slower than no change.

**There are two verdicts, because the owner asked for one more test after the first result:**

| Verdict | What decides | Result |
|---|---|---|
| The rule fixed before the run | stage 2 takes out the experts beside the attention, and both changes together with them. Stage 3 finds no gain with fewer verified rows | `keep the release` |
| Stage 4, asked for on 2027-01-01 after the results of stages 2 and 3 | the writing test for the two builds that stage 2 took out, with the limits of stage 3 and five new starts per side | **`propose the build`: experts beside the attention** |

The limits did not change. Stage 4 passes over the filter of stage 2, which measured only cycles of 4 and 8 rows. The gain probably comes from cycles of 1 and 2 rows
([why](#why-the-speed-changes)).

| Build of Splash 1.9.3 | Measure | No change | With the change | Ratio (95% over texts; over starts) | Reading | Result of the rule |
|---|---|---:|---:|---|---|---|
| Experts beside the attention (`paired`), stage 2 | time per cycle with 4 and 8 rows, less is better | 24.15 ms | 24.52 ms | 1.015 (1.000 to 1.030, over the runs) | likely real, slower | out at stage 2 |
| Fewer verified rows, PR 1465 (`floor`), stage 3 | writing speed, more is better | 98.5 tok/s | 98.3 tok/s | 0.999 (0.984 to 1.016; 0.964 to 1.035) | within noise | no gain |
| **Experts beside the attention, stage 4** | writing speed, more is better | 97.7 tok/s | **102.6 tok/s** | **1.051 (1.041 to 1.060; 1.033 to 1.069)** | likely real, faster | **propose the build** |
| Both changes (`both`), stage 4 | writing speed, more is better | 97.7 tok/s | 96.3 tok/s | 0.986 (0.975 to 0.996; 0.972 to 0.999) | likely real, slower | no gain |

**Effort:** `high`. **Quantization:** GSQ-RCO IQ3_XXS, 37.0 GB on disk and 38.9 GB in memory. All builds use the same weights, draft and options. One request
at a time, text only. The campaign made four comparisons for a decision, one per row.

## The rule, fixed before the run

| Step | Condition | Result | Verdict |
|---|---|---|---|
| 1. Correctness | the bitwise test of Splash passes, with and without `MTL_SHADER_VALIDATION=1`, and the server answers at 32K | the four builds pass | all go on |
| 2. Time per cycle, `paired` only | at most 0.98 times the base, the whole interval below 1, and the same output digest | 1.015 (1.000 to 1.030), same digest | out |
| 3. Writing speed, `floor` | at least 1.03 times the base, with both intervals above 1 | 0.999, both intervals cross 1 | no gain |
| 4. Writing speed of `paired` and `both`, added after the result of steps 2 and 3 | the condition of step 3 | 1.051 and 0.986 | propose `paired`; no gain with `both` |
| Check of the base | within 2% of the 98.0 tok/s of the released build | 98.5 tok/s in stage 3, 97.7 tok/s in stage 4 | passes: the compilation does not change the speed by 2% or more |

No limit changed. Step 4 was not in the rule before the run. Its arms, its five starts and its use of starts 4 to 8 only were fixed in the plan before its first start.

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
- **This stage did not measure cycles of 1 and 2 rows.** The gain is there ([why](#why-the-speed-changes)).

## Stage 3: writing speed with fewer verified rows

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

## Stage 4: writing speed of the other two builds

The same 8 types of text, 2 replies each, 5 interleaved starts per side. 540 records, with no error. Starts 1 to 3 of stage 3 do not count here.

| Context | No change | Experts beside the attention | Ratio (95% over texts) | Both changes | Ratio (95% over texts) |
|---|---:|---:|---|---:|---|
| 32K | 100.6 tok/s | 105.8 tok/s | 1.052 (1.040 to 1.063), likely real | 98.4 tok/s | 0.978 (0.963 to 0.992), likely real |
| 128K | 94.7 tok/s | 99.4 tok/s | 1.050 (1.035 to 1.066), likely real | 94.0 tok/s | 0.993 (0.979 to 1.007), within noise |
| **Both** | **97.7 tok/s** | **102.6 tok/s** | **1.051 (1.041 to 1.060)**, likely real | **96.3 tok/s** | **0.986 (0.975 to 0.996)**, likely real |

| Build | Start 4 | Start 5 | Start 6 | Start 7 | Start 8 |
|---|---:|---:|---:|---:|---:|
| No change | 96.9 tok/s | 98.1 tok/s | 97.6 tok/s | 96.5 tok/s | 99.2 tok/s |
| Experts beside the attention | 102.2 tok/s | 105.0 tok/s | 102.0 tok/s | 101.9 tok/s | 102.0 tok/s |
| Both changes | 95.2 tok/s | 96.7 tok/s | 96.3 tok/s | 96.3 tok/s | 96.7 tok/s |

- **The experts beside the attention are faster in all 16 pairs of text and context,** and their slowest start is faster than the fastest start with no change.
- **Noise:** five starts of the same build differ by up to 2.7% (no change), 3.0% (experts beside the attention) and 1.6% (both changes).

Ratio of each type of text over no change. One text alone has no measure of noise.

| Text | Experts beside the attention, 32K | 128K | Both changes, 32K | 128K |
|---|---:|---:|---:|---:|
| Analysis | 1.07 | 1.05 | 0.97 | 0.99 |
| Python | 1.08 | 1.09 | 0.99 | 1.02 |
| SQL | 1.02 | 1.03 | 0.99 | 0.99 |
| Swift | 1.05 | 1.03 | 0.97 | 0.98 |
| Summary of a log | 1.05 | 1.05 | 1.01 | 1.02 |
| Prose in English | 1.06 | 1.08 | 0.98 | 1.01 |
| Prose in Portuguese | 1.06 | 1.06 | 0.94 | 0.96 |
| Refactoring | 1.04 | 1.03 | 0.99 | 0.98 |

## Why the speed changes

Splash writes in cycles. The draft proposes tokens, the model checks them, and the cycle ends with the accepted tokens. Each token that the model checks is a row.
Counters of the engine over each start:

| Build | Tokens per cycle | Time per cycle | Drafted tokens per cycle |
|---|---|---|---|
| Stage 3, no change | 2.22 / 2.30 / 2.22 | 22.55 / 22.97 / 22.63 ms | 3.84 / 4.06 / 3.86 |
| Stage 3, fewer verified rows | 2.45 / 2.50 / 2.44 | 25.02 / 24.87 / 25.07 ms | 4.77 / 4.89 / 4.79 |
| Stage 4, no change | 2.20 / 2.22 / 2.22 / 2.16 / 2.26 | 22.56 / 22.61 / 22.66 / 22.41 / 22.72 ms | 3.86 / 3.87 / 3.91 / 3.74 / 3.92 |
| Stage 4, experts beside the attention | 2.07 / 2.15 / 2.06 / 2.05 / 2.04 | 20.21 / 20.38 / 20.13 / 20.06 / 19.91 ms | 2.92 / 3.06 / 2.89 / 2.87 / 2.80 |
| Stage 4, both changes | 2.41 / 2.45 / 2.43 / 2.45 / 2.44 | 25.23 / 25.26 / 25.31 / 25.33 / 25.30 ms | 4.80 / 4.79 / 4.91 / 4.87 / 4.86 |

| Ratio over no change (95% over starts) | Tokens per cycle | Time per cycle |
|---|---|---|
| Fewer verified rows | 1.096 (1.051 to 1.144) | 1.100 (1.071 to 1.130) |
| Experts beside the attention | 0.938 (0.912 to 0.964) | 0.891 (0.882 to 0.901) |
| Both changes | 1.102 (1.080 to 1.125) | 1.119 (1.112 to 1.127) |

- **Experts beside the attention:** each cycle gives 6% fewer tokens and takes 11% less time. The result is more tokens per second.
- **Fewer verified rows:** each cycle gives about 10% more tokens and takes about 10% more time. The two effects cancel each other. The engine counts more drafted tokens per cycle, not
  fewer. The cause was not verified.
- **Both changes:** each cycle gives 10% more tokens and takes 12% more time.

**The probable cause of the gain is the cost of short cycles.** With `--verify-rows auto`, Splash chooses the number of rows of each cycle from a table of costs, which the first start of each build measures. In
milliseconds, with one request:

| Rows | No change | Fewer verified rows | Experts beside the attention | Both changes |
|---:|---:|---:|---:|---:|
| 1 | 13.89 | 13.62 | **12.48** | **12.44** |
| 2 | 15.58 | 15.36 | **14.00** | **13.96** |
| 3 | 20.17 | 19.79 | 20.07 | 20.00 |
| 8 | 23.98 | 23.67 | 23.80 | 23.71 |
| 16 | 33.72 | 33.62 | 33.60 | 33.56 |

The two builds that compute the experts beside the attention take 8% to 10% less time than the other two with 1 and 2 rows, and about the same time with 3 rows or more. The engine then has a reason to choose more short cycles, and
the counters show fewer drafted tokens per cycle. Stage 2 measured only 4 and 8 rows, where the change gives no gain, so its filter took out the faster build. The engine does not
record the number of rows of each cycle, so this cause is not proven. Each build has one measure of this table, and the one of no change comes from the released 1.9.3, one day before.

## Memory

| | Value |
|---|---|
| Size on disk | 37.0 GB |
| After loading, with the draft | 38.9 GB in the record of the released Splash 1.9.3. In this campaign, one start each: 38.6 GB with no change, 39.1 GB with each of the other builds |
| Peak of wired memory in stages 3 and 4, conversations included | 43.7 GB with no change, with the experts beside the attention and with both changes; 43.8 GB with fewer verified rows |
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

In stages 2 and 3, no slower result goes with this load. The two starts numbered 2 are the fastest of their sides. The two starts numbered 3 had no sample above 40%, and they give 97.4 against 97.6 tok/s.

In stage 4, `mediaanalysisd` ran during 2 of the 15 starts:

| Start | `mediaanalysisd`, samples of 50% or more | Time | Speed in its side |
|---|---|---|---|
| Experts beside the attention, start 5 | 7 of 24, up to 112% | 16:59:39 to 17:03:20 | the fastest |
| No change, start 7 | 4 of 25, up to 110% | 18:00:06 to 18:02:26 | the slowest |

Without these two starts, the experts beside the attention are 1.042 times as fast (1.026 to 1.058 over starts), which is also above the limit of 1.03. Six starts had one sample of another process at 100% or more:
`corespotlightd` in start 5 of both changes, starts 5 and 6 of the experts beside the attention, and start 7 of no change; `signpost_reporter` in start 7 of the experts beside the attention; `PerfPowerServices` in start 8 of no change.

## What failed or ran again

- No line of the four queues failed or ran again, and no person paused the queue.
- Stages 2 and 3 ran 12 hours after stage 1, because of the load above. Stage 1 did not run again.
- After stage 4, the first load of the daily driver failed: the command line of the session had the text that the launcher uses to find another model server. The second load worked. No measurement ran at that time.

## What the campaign did not measure

- **The gain with another measure of the table of costs.** All starts of one build use the same table. A new start that measures it again can choose other numbers of rows.
- **The quality of the answers with the experts beside the attention.** The correctness test passes, and the output is the same with a fixed number of rows. With `--verify-rows auto`, Splash itself says that the text can
  differ from run to run.
- **The pack oQ4e of slot 0/o, other models and other Macs.**
- The time of an agent turn, parallel requests, 256K of context and images. The change acts on the writing only, so the gain of a whole turn is smaller than 5%.
- **The costs per number of rows with a quiet CPU.** The builds with a change measured them in stage 1. The build with no change reused the costs of the released 1.9.3, which has the same source. The costs
  of `floor` are up to 2% lower than those. They steer the number of rows that the engine chooses.

Details: [comparison.md](comparison.md) (stage 3), [comparison-extra.md](comparison-extra.md) (stage 4), [gate.json](gate.json) and [profile.jsonl](profile.jsonl).

## Full stack

**[NemoChonk-Nano-95B-A7B-Preview](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview)** (Mistral): 95.2B parameters, 6.7B active · no n-gram table; parameters of the MTP head: not recorded · MoE, 512 experts, 10 + 1 shared active per token · 40 layers · native context 1M · Mistral 5 Ecosystem Open-Weight

- **Base, pack GSQ-RCO:** `ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF` @ `e914438` · GGUF `IQ3_XXS` · draft DFlash2 `tlwu/NemoChonk-Nano-95B-A7B-DFlash2` @ `9ab9d4a` (1.12 GB on disk) · 37.0 GB on disk · 38.9 GB in memory (Splash 1.9.3)
  - No change (code `base`): Splash 1.9.3 built from `0f6074d4`, effort `high`.
  - Experts beside the attention (code `paired`): the same source with [paired-experts.patch](../scripts/paired-experts.patch), effort `high`.
  - Fewer verified rows (code `floor`): the same source with [PR 1465](https://github.com/incoai/splash/pull/1465) @ `792cdeee`, effort `high`.
  - Both changes (code `both`): the same source with the two patches, effort `high`.

**Builds:** Metal 32023.928, Xcode 27.3, macOS 26.6.2, on a MacBook M5 Pro. The four builds have the same `splash.metallib` (SHA-256 `c59007c7…`); the SHA-256 of `engine/splash` is `7d43f32b…`, `16e1dded…`, `8eba93fe…` and
`8d5a8062…`, in the order above. **Sampling:** temperature 1.0, top_p 1.0, top_k 0, min_p 0.005. **Server:** context 262144, text only, `--verify-rows auto`, `--idle-release off`, KV cache `int8`, state `fp32`. Stage 2 uses `decode-profile` with 4 and 8 fixed rows and no server.
**Tools:** `tools/bench/` at the commits `b8f275a8` (stage 1), `8830958b` (stage 3) and `2a574c31` (stage 4). Between the last two, only the notes of the live page changed. **Machine:** Mac Studio M4 Max, 40 GPU cores, 128 GB, macOS 26.7.5.
