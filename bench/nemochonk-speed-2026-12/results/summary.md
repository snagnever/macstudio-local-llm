# NemoChonk-Nano base on Splash 1.9.3, the search for the fastest configuration: summary (2026-12-31 to 2027-01-01)

**Answer:** the pack GSQ-RCO IQ3_XXS makes NemoChonk-Nano base faster than the pack oQ4e. At 128K, the agent turn takes 5.16 s against 5.84 s:
a ratio of 0.890 (95% interval 0.833 to 0.950), likely real. The two new drafts and the BF16 KV cache gave no gain.

**Verdict of the fixed rule: `propose for the slot`, after a quality test.** The pack stores each parameter in about 3.1 bits on average, against
4.9 (size on disk over parameters), and this campaign did not measure the quality of its answers. Slot 0/o does not change now.

| GSQ-RCO IQ3_XXS over oQ4e, new starts | 32K, ratio (95% interval) | 128K, ratio (95% interval) | Reading |
|---|---|---|---|
| Agent turn, `T_turno` (less is better) | 0.877 (0.837 to 0.918) | 0.890 (0.833 to 0.950) | likely real |
| Warm decode in the turn (more is better) | 1.175 (1.111 to 1.244) | 1.155 (1.060 to 1.259) | likely real |
| Writing speed over 8 types of text (more is better) | 1.158 (1.137 to 1.177) | 1.133 (1.102 to 1.165) | likely real |
| Cold first token (less is better) | 1.002 (1.001 to 1.002) | 1.002 (1.001 to 1.002) | likely real, 0.2% slower |

- **The gain shows in every text.** All 8 types of text are faster at 32K and at 128K, from 1.05 to 1.21 times.
- **The pack also takes less memory:** 38.9 GB after loading against 55.0 GB.
- **Against Flash-Next Swift 1.5 (the driver, recorded):** the turn at 128K is within noise, 5.16 s against 5.47 s. With the oQ4e pack, the campaign of
  2026-12-30 had NemoChonk-Nano 1.096 times slower.

**Effort:** `high` for NemoChonk-Nano, `xhigh` for Flash-Next. **Quantization:** named in each table. One request at a time, text only.

## The rule, fixed before the run

| Condition | Result | Statistic | Verdict |
|---|---|---|---|
| Validity: no error, right keys, warm cache of at least 0.90, empty cold cache | 46 valid starts, 568 records with no error | does not apply | passes |
| Agent turn at 128K of at most 0.95 times the base, with the whole interval below 1 | 0.890 | 95% interval 0.833 to 0.950 | passes |
| The winner uses the pack GSQ-RCO or the state in BF16 | yes, the pack | does not apply | a quality test comes first |

No limit and no rule changed.

## The iterations

Each iteration compares the best configuration with the same one plus one change. Writing speed is the mean over 8 types of text at 128K, with 1 start per
side. The agent turn has 2 starts per side. The limit for a new best is 1.04 times the writing speed with the whole interval above 1, and a turn of at most 1.05 times.

| | Change | Against | Writing speed at 128K, ratio (95% interval) | Reading | Agent turn at 128K, ratio (95% interval) | Reading | Result |
|---|---|---|---|---|---|---|---|
| 1 | pack GSQ-RCO IQ3_XXS | pack oQ4e, tlwu draft | 1.105 (1.043 to 1.176) | likely real | 0.851 (0.703 to 1.031) | not enough data | new best |
| 2 | draft v13 | GSQ-RCO IQ3_XXS, tlwu draft | 1.014 (0.976 to 1.056) | within noise | 1.009 (0.497 to 2.048) | not enough data | no gain |
| 3 | draft v12 | GSQ-RCO IQ3_XXS, tlwu draft | 0.974 (0.934 to 1.009) | within noise | 1.006 (0.900 to 1.125) | not enough data | no gain |
| 4 | KV cache in BF16 | GSQ-RCO IQ3_XXS, KV cache in int8 | 1.003 (0.976 to 1.029) | within noise | 1.045 (0.630 to 1.734) | not enough data | no gain |

Two starts per side give a wide interval for the turn. [comparison.md](comparison.md) and the script call those ratios "within noise". The campaign stopped
after 3 iterations in a row with no gain, at 2.7 h of its limit of 8 h. With four comparisons, one low interval can be chance, so only the confirmation
with new starts counts as the result.

## Why the pack is faster

Splash writes in cycles. The draft proposes tokens, the model checks them, and the cycle ends with the accepted tokens. Counters over the 8 types of text at 128K:

| Configuration | Run | Tokens per cycle | Time per cycle |
|---|---|---:|---:|
| Pack oQ4e, tlwu draft | confirmation, 2 starts | 2.47 and 2.47 | 28.9 and 28.8 ms |
| Pack GSQ-RCO IQ3_XXS, tlwu draft | confirmation, 2 starts | 2.24 and 2.21 | 22.8 and 22.4 ms |
| Pack GSQ-RCO IQ3_XXS, tlwu draft | iterations 1 to 4 | 2.21 to 2.24 | 22.6 to 22.9 ms |
| Pack GSQ-RCO IQ3_XXS, draft v13 | iteration 2 | 2.23 | 22.9 ms |
| Pack GSQ-RCO IQ3_XXS, draft v12 | iteration 3 | 2.23 | 23.2 ms |
| Pack GSQ-RCO IQ3_XXS, KV cache in BF16 | iteration 4 | 2.26 | 22.9 ms |

Each cycle of the GSQ-RCO pack takes about 22% less time and gives about 10% fewer tokens. The cause of the lower count was not verified. The drafts v13 and v12
should have raised the tokens per cycle, and they did not with this pack.

## Agent turn, confirmation

Median of 3 interleaved starts per side. The ratio uses the geometric means of the starts.

| Context | Measure | Pack oQ4e | Pack GSQ-RCO IQ3_XXS | Ratio (95% interval) | Reading |
|---|---|---:|---:|---|---|
| 32K | Agent turn, `T_turno` | 5.52 s | 4.85 s | 0.877 (0.837 to 0.918) | likely real |
| | Warm decode | 112.6 tok/s | 131.8 tok/s | 1.175 (1.111 to 1.244) | likely real |
| | Cold first token | 22.29 s | 22.33 s | 1.002 (1.001 to 1.002) | likely real |
| 128K | Agent turn, `T_turno` | 5.84 s | 5.16 s | 0.890 (0.833 to 0.950) | likely real |
| | Warm decode | 108.3 tok/s | 126.4 tok/s | 1.155 (1.060 to 1.259) | likely real |
| | Cold first token | 107.6 s | 107.8 s | 1.002 (1.001 to 1.002) | likely real |

`T_turno` is the time to the first token of `tool_turn` plus 512 tokens at the warm decode speed.

**A calculation after the run, outside the rule.** With the mean writing speed of the 8 types of text in place of the decode of the turn probe, the turn at 128K goes from
7.20 s to 6.49 s, 0.90 times. At 32K it goes from 6.83 s to 6.03 s, 0.88 times. The gain is about the same in the two probes.

## Writing speed by type of text, confirmation

8 texts, 2 starts per side, in tok/s. The intervals of the means come from the variation between the texts. One text alone has no measure of noise.

| Text | 32K: oQ4e | 32K: GSQ-RCO | Ratio | 128K: oQ4e | 128K: GSQ-RCO | Ratio |
|---|---:|---:|---:|---:|---:|---:|
| Analysis | 77.4 | 92.1 | 1.19 | 71.8 | 86.8 | 1.21 |
| Python | 94.6 | 108.6 | 1.15 | 87.2 | 103.3 | 1.18 |
| SQL | 105.1 | 121.0 | 1.15 | 101.2 | 112.3 | 1.11 |
| Swift | 85.9 | 102.9 | 1.20 | 87.6 | 96.3 | 1.10 |
| Summary of a log | 95.5 | 105.4 | 1.10 | 89.1 | 100.1 | 1.12 |
| Prose in English | 79.7 | 90.5 | 1.14 | 82.0 | 86.2 | 1.05 |
| Prose in Portuguese | 81.7 | 94.1 | 1.15 | 75.4 | 87.0 | 1.15 |
| Refactoring | 82.4 | 97.9 | 1.19 | 81.2 | 92.5 | 1.14 |
| **Mean** | **87.3** | **101.1** | **1.158** | **84.0** | **95.2** | **1.133** |

## Against Flash-Next Swift 1.5

The Flash-Next numbers are the ones recorded in [splash192-quick-2026-12](../../splash192-quick-2026-12/results/summary.md). They did not run again.

| Context | Measure | Flash-Next Swift 1.5, IQ4_XS, Splash 1.9.2, effort `xhigh` | NemoChonk-Nano base, GSQ-RCO IQ3_XXS, Splash 1.9.3, effort `high` | Ratio (95% interval) | Reading |
|---|---|---:|---:|---|---|
| 32K | Agent turn, `T_turno` | 5.33 s | 4.85 s | 0.915 (0.877 to 0.955) | likely real |
| | Warm decode | 124.0 tok/s | 131.8 tok/s | 1.057 (1.002 to 1.114) | likely real |
| | Cold first token | 28.0 s | 22.3 s | 0.798 (0.797 to 0.798) | likely real |
| 128K | Agent turn, `T_turno` | 5.47 s | 5.16 s | 0.961 (0.902 to 1.024) | within noise |
| | Warm decode | 121.2 tok/s | 126.4 tok/s | 1.017 (0.939 to 1.102) | within noise |
| | Cold first token | 132.9 s | 107.8 s | 0.811 (0.810 to 0.813) | likely real |

The two sides differ in the model, the effort, the sampling, the version of Splash and the day. The table gives the speed of writing tokens. It does not give the time to
finish a task, because each model writes a different number of tokens for the same task.

## Memory

| | Pack oQ4e | Pack GSQ-RCO IQ3_XXS |
|---|---:|---:|
| Size on disk | 58.4 GB | 37.0 GB |
| After loading, with the draft | 55.0 GB (54.9 to 55.0) | 38.9 GB (38.6 to 39.2) |
| Peak of wired memory in the confirmation, conversations included | 59.7 GB | 43.6 GB |
| Growth of swap | 0.0 GB | 0.0 GB |

Three of the base starts at 32K read 34.9 to 35.2 GB, because the last sample came in the middle of a fast load. The value of 55.0 GB leaves them out.

## What failed or ran again

- **The drafts v13 and v12 did not load as published.** Splash 1.9.3 refused both in the smoke: `draft config attention_bias must be false`. Their `config.json` has no such field.
  [`complete_draft.py`](../scripts/complete_draft.py) makes a folder with the weights of the author and a completed `config.json`. It adds 11 absent
  fields with the values of the tlwu draft: `hidden_act`, `rope_parameters`, `max_position_embeddings`, `attention_bias`, `attention_dropout`,
  `initializer_range`, `tie_word_embeddings`, `bos_token_id`, `eos_token_id`, `pad_token_id` and `dtype`. It changes no field of the author.
- **Two smoke lines ran again,** one per draft, after that correction. Both passed. No other line failed or ran again.
- **The order changed.** Iteration 1 ran the GSQ-RCO pack while the two drafts were out of the list. The plan put the drafts first.
- No person paused the queue, and no newer stable Splash came out during the campaign.

## What the campaign did not measure

- **Quality and tool calls with the GSQ-RCO pack.** Its author reports 99.8% of the base over five benchmarks. Nobody checked that number on this rig.
- **The state in BF16.** It passed the smoke, and the campaign stopped before its iteration.
- **The drafts v13 and v12 and the BF16 KV cache with the oQ4e pack.** They ran only with the GSQ-RCO pack, except for one smoke start each.
- **The values of the 11 added fields.** The author of v13 and v12 did not confirm them. A wrong value could hide a gain of a draft.
- 256K of context, parallel sessions, images and the cost of the sensors in the speed.

## Next steps, each with an approval of the user

1. The quality test of the GSQ-RCO pack, HumanEval, tool-eval-bench and agent tasks: idea `nemochonk-gsq-quality` of the [backlog](../../backlog.yaml).
2. If it passes, the change of slot 0/o, which also needs the change of its engine from oMLX to Splash.

Details: [comparison.md](comparison.md), which `iterate.py final` writes, and [iterations.json](iterations.json).

## Full stack

**[NemoChonk-Nano-95B-A7B-Preview](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview)** (Mistral): 95.2B parameters, 6.7B active · no n-gram table; parameters of the MTP head: not recorded · MoE, 512 experts, 10 + 1 shared active per token · 40 layers · native context 1M · Mistral 5 Ecosystem Open-Weight

- **Base, pack oQ4e (slot 0/o; code `base`):** `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` @ `a4c320e` · MLX oQ4e, MXFP4 experts and 8-bit trunk · 58.4 GB on disk · 55.0 GB in memory (Splash 1.9.3)
  - Agent turn and writing speed: Splash 1.9.3, effort `high`, draft DFlash2 `tlwu/NemoChonk-Nano-95B-A7B-DFlash2` @ `9ab9d4a` (1.12 GB on disk).
- **Base, pack GSQ-RCO (code `gsq`):** `ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF` @ `e914438` · GGUF `IQ3_XXS` · 37.0 GB on disk · 38.9 GB in memory (Splash 1.9.3)
  - Agent turn and writing speed: Splash 1.9.3, effort `high`, the same tlwu draft.
  - Iteration 2 (code `v13_gsq`): draft DFlash2 `andginja/NemoChonk-Nano-95B-A7B-DFlash2-v13` @ `8375e95` (1.12 GB on disk), completed `config.json`.
  - Iteration 3 (code `v12_gsq`): draft DFlash2 `andginja/NemoChonk-Nano-95B-A7B-DFlash2-v12` @ `4afc550` (1.12 GB on disk), completed `config.json`.
  - Iteration 4 (code `gsq_kv16`): the tlwu draft and `--kv-format bf16`.

**[Qwen3.8-Flash-Next](https://huggingface.co/Qwen/Qwen3.8-Flash-Next)** (Qwen): 125B parameters, 6B active, plus 51B of the n-gram table and 4B of MTP · MoE, 512 experts, 10 + 1 shared active per token · 48 layers · native context 262K · Qwen Community 1.0

- **Swift 1.5 fine-tune (slot 1/c):** `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF` @ `0142554` · GGUF `IQ4_XS`, n-gram table `Q8_0` · draft DFlash2 `incoai/Qwen3.8-Flash-Next-DFlash2` @ `a22a174` · 123.3 GB on disk, of which 54.4 GB is the n-gram table · 71.1 GB in memory (Splash 1.9.2)
  - Agent turn, recorded: Splash 1.9.2, effort `xhigh`.

**Sampling:** NemoChonk-Nano with temperature 1.0, top_p 1.0, top_k 0, min_p 0.005; Flash-Next with temperature 1.0, top_p 0.95, top_k 20, min_p 0. **Server:** context 262144, text only, `--verify-rows auto`, `--idle-release off`, KV cache `int8` and state `fp32` when the row names no other format. **Tools:** `tools/bench/` at the commits `1d57e656` (first smoke) to `55edd9b2` (confirmation), with no change in the tools between them. **Machine:** Mac Studio M4 Max, 40 GPU cores, 128 GB, macOS 26.7.5.
