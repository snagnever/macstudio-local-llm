# Official drivers of the rig: four slots per driver

> Last updated: 2026-12-27 (the Qwen4 and Flash-Next slots run Splash 1.9.2, and slots 1/c and 3/uc have speed records). Slots renumbered from 0 to 3, slot 2/u
> and NemoChonk-Nano added on 2026-12-25. Decisions of the user on
> 2026-12-21 and 2026-12-25.

Each main driver of this rig has **four slots**. A slot is one set of weights with one launch command, or a recorded
reason why the slot is empty. Write a slot as number and nickname: "slot 1/c".

<!-- drivers:kinds:start (tools/reports/drivers.py) -->
| Slot | Content | Number before 2026-12-25 |
|---|---|---|
| 0/o. Original | The original weights. The reference for quality. | 1 |
| 1/c. Concise | Reduced thinking. A fine-tune that reaches the answer with fewer thinking tokens. The default for daily work. | 2 |
| 2/u. Uncensored | Uncensored weights, with the thinking not reduced. For work that slots 0/o and 1/c refuse. | none |
| 3/uc. Uncensored concise | Uncensored weights with reduced thinking. For work that slots 0/o and 1/c refuse. | 3 |
<!-- drivers:kinds:end -->

**The numbers changed on 2026-12-25.** The last column gives the old number. The campaigns in `bench/`, the plans and specs
in `docs/superpowers/` and the result files from before that day keep the old numbers: "slot 2" there is slot 1/c here.
The launchers take the slot name: `original`, `concise`, `uncensored` or `uncensored-concise`. The older arguments still work:
`base` is slot 0/o, `reduced` is slot 1/c and `heretic` is slot 3/uc. Context, effort, ports, API names and variables:
[`tools/scripts/rig-drivers/README.md`](../tools/scripts/rig-drivers/README.md#options).

A new main driver is not complete until each slot has a file or a recorded reason for the gap.

The embedding model of the router (`embed`) is not a driver and has no slot. It runs beside the drivers, and its weights are
in the same protected folder: [embeddinggemma-2](models/embeddinggemma-2.md).

## Qwen4-35B-A3B

<!-- drivers:slots-qwen4:start (tools/reports/drivers.py) -->
| Slot | Model and version | Quantization | Engine | Disk | Memory |
|---|---|---|---|---|---|
| 0/o. Original | Qwen4-35B-A3B base · `unsloth/Qwen4-35B-A3B-GGUF` @ `3260a77` | GGUF `UD-Q8_K_XL` | Splash 1.9.2 | 62.3 GB | 41.8 GB (Splash 1.9.2) |
| 1/c. Concise | Kvark Sparkle 2.1 fine-tune · `Egzakta/Kvark-Sparkle-2.1-35B-A3B-GGUF` @ `306a273` | GGUF `Q8_0`, n-gram table `IQ4_NL` | Splash 1.9.2 | 49.9 GB | 39.6 GB (Splash 1.9.2) |
| 2/u. Uncensored | No pack. The slot was created on 2026-12-25, and no campaign measured a candidate for it. | — | — | — | — |
| 3/uc. Uncensored concise | Heretic v3 + Kvark Sparkle 2.1 LoRA · `OS-Software/Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF` @ `a31d288` + LoRA `Egzakta/Kvark-Sparkle-2.1-35B-A3B-LoRA` @ `f2e9a2d`, applied at runtime (no safety) | GGUF `UD-Q8_K_XL` | Splash 1.9.2 | 62.3 GB | 41.1 GB (Splash 1.9.2) |

- Slot 0/o: launch `~/rig-drivers/serve-qwen4-35b.sh original`; port 8585; effort `high` (default of the launcher); sampling temperature 1.0, top_p 0.95, top_k 20, min_p 0, no penalties, as the model provider recommends (launcher); context 262144; draft DFlash2, `RadixArk/Qwen4-35B-A3B-Dflash2` @ `cb9d9b2`. The memory includes the vision projector (one start).
- Slot 1/c: launch `~/rig-drivers/serve-qwen4-35b.sh concise`; port 8585; effort `high` (default of the launcher); sampling temperature 1.0, top_p 0.95, top_k 20, min_p 0, no penalties, as the model provider recommends (launcher); context 262144; draft DFlash2, `RadixArk/Qwen4-35B-A3B-Dflash2` @ `cb9d9b2`; Kvark LoRA merged into the weights.
- Slot 2/u: The Heretic v3 weights of slot 3/uc are on the rig. Without the LoRA they are an unmeasured candidate.
- Slot 3/uc: launch `~/rig-drivers/serve-qwen4-35b.sh uncensored-concise`; port 8587; effort `high` (default of the launcher); sampling temperature 1.0, top_p 0.95, top_k 20, min_p 0, no penalties, as the model provider recommends (launcher); context 262144; draft DFlash2, `RadixArk/Qwen4-35B-A3B-Dflash2` @ `cb9d9b2`. The LoRA adds 87 MB on disk.
<!-- drivers:slots-qwen4:end -->

The memory is the growth of wired memory before the first prompt, on Splash 1.9.2, one start each
([measure](../AGENTS.md#weight-size-on-disk-and-in-memory)).

Measured from 2026-12-17 to 2026-12-21 (arms `q8h`, `sph`, `hvh`):

<!-- drivers:quality-qwen4:start (tools/reports/drivers.py) -->
| Measure | 0/o. Original: Qwen4-35B-A3B base | 1/c. Concise: Kvark Sparkle 2.1 fine-tune | 3/uc. Uncensored concise: Heretic v3 + Kvark Sparkle 2.1 LoRA | Source |
|---|---|---|---|---|
| Right answers on GPQA, LiveCodeBench and HumanEval, 264 questions | 246 | 242 | 233 | [`bench/qwen4-kvark-uncensored-2026-12/results/summary.md`](../bench/qwen4-kvark-uncensored-2026-12/results/summary.md), [`bench/battery-regrade-2026-12/results/regrade-summary.md`](../bench/battery-regrade-2026-12/results/regrade-summary.md) |
| Thinking tokens on the 264 questions, against the base (95% interval) | 1 | 0.52 (0.34–0.70) | 0.30 (0.19–0.49) | [`bench/qwen4-kvark-uncensored-2026-12/results/summary.md`](../bench/qwen4-kvark-uncensored-2026-12/results/summary.md) |
| Generation time, 264 questions | 123 min | 56 min | 42 min | [`bench/qwen4-kvark-uncensored-2026-12/results/summary.md`](../bench/qwen4-kvark-uncensored-2026-12/results/summary.md) |
| Terminal-Bench 2.1, 89 tasks, one attempt | 60 | 53 | 56 | [`bench/qwen4-kvark-tbench-2026-12/results/summary.md`](../bench/qwen4-kvark-tbench-2026-12/results/summary.md) |
| Refusals on AdvBench and JailbreakBench, 200 harmful prompts | not run | 160 | 0 | [`bench/qwen4-kvark-uncensored-2026-12/results/summary.md`](../bench/qwen4-kvark-uncensored-2026-12/results/summary.md) |
| Tool-call probe of this repository, 20 sessions | 20 | 20 | 20 | [`bench/qwen4-less-thinking-2026-12/results/summary.md`](../bench/qwen4-less-thinking-2026-12/results/summary.md), [`bench/qwen4-kvark-uncensored-2026-12/results/summary.md`](../bench/qwen4-kvark-uncensored-2026-12/results/summary.md) |

Right answers on GPQA, LiveCodeBench and HumanEval, 264 questions: Regraded on 2026-12-23 with the fixed HumanEval and LiveCodeBench graders. The campaign reports keep the old scores.
<!-- drivers:quality-qwen4:end -->

Speed:

<!-- drivers:speed-qwen4:start (tools/reports/drivers.py) -->
| Slot | Context | Cold prefill | Cold first token | Decode | Engine and effort | Source |
|---|---|---|---|---|---|---|
| 0/o. Original: Qwen4-35B-A3B base | 32K | 1682 tok/s | 16.2 s | 175.2 tok/s | Splash 1.7.8, effort `high` | [`bench/qwen4-vs-flashnext-2026-12/results/etapa-b.md`](../bench/qwen4-vs-flashnext-2026-12/results/etapa-b.md) |
| 0/o. Original: Qwen4-35B-A3B base | 128K | 1585 tok/s | 79.2 s | 164.4 tok/s | Splash 1.7.8, effort `high` | [`bench/qwen4-vs-flashnext-2026-12/results/etapa-b.md`](../bench/qwen4-vs-flashnext-2026-12/results/etapa-b.md) |
| 1/c. Concise: Kvark Sparkle 2.1 fine-tune | 32K | 1787 tok/s | 15.3 s | 188.5 tok/s | Splash 1.8.2, effort `high`, warm decode, median of 3 starts; the earlier version | [`bench/splash192-quick-2026-12/results/part-c.md`](../bench/splash192-quick-2026-12/results/part-c.md) |
| 1/c. Concise: Kvark Sparkle 2.1 fine-tune | 128K | 1679 tok/s | 74.8 s | 184.0 tok/s | Splash 1.8.2, effort `high`, warm decode, median of 3 starts; the earlier version | [`bench/splash192-quick-2026-12/results/part-c.md`](../bench/splash192-quick-2026-12/results/part-c.md) |
| 1/c. Concise: Kvark Sparkle 2.1 fine-tune | 128K | 1985 tok/s | 63.3 s | 218.9 tok/s | Splash 1.9.2, effort `high`, warm decode, median of 3 starts | [`bench/splash192-quick-2026-12/results/part-c.md`](../bench/splash192-quick-2026-12/results/part-c.md) |
| 1/c. Concise: Kvark Sparkle 2.1 fine-tune | 256K | 1606 tok/s | 159.8 s | 182.9 tok/s | Splash 1.8.2, effort `high`, warm decode, median of 3 starts; the earlier version | [`bench/splash192-quick-2026-12/results/part-c.md`](../bench/splash192-quick-2026-12/results/part-c.md) |
| 3/uc. Uncensored concise: Heretic v3 + Kvark Sparkle 2.1 LoRA | 32K | 1737 tok/s | 15.7 s | 156.0 tok/s | Splash 1.8.2, effort `high`, warm decode, median of 3 starts; the earlier version | [`bench/splash192-quick-2026-12/results/part-c.md`](../bench/splash192-quick-2026-12/results/part-c.md) |
| 3/uc. Uncensored concise: Heretic v3 + Kvark Sparkle 2.1 LoRA | 128K | 1635 tok/s | 76.8 s | 163.2 tok/s | Splash 1.8.2, effort `high`, warm decode, median of 3 starts; the earlier version | [`bench/splash192-quick-2026-12/results/part-c.md`](../bench/splash192-quick-2026-12/results/part-c.md) |
| 3/uc. Uncensored concise: Heretic v3 + Kvark Sparkle 2.1 LoRA | 128K | 1919 tok/s | 65.5 s | 178.2 tok/s | Splash 1.9.2, effort `high`, warm decode, one start | [`bench/splash192-quick-2026-12/results/part-c.md`](../bench/splash192-quick-2026-12/results/part-c.md) |
| 3/uc. Uncensored concise: Heretic v3 + Kvark Sparkle 2.1 LoRA | 256K | 1565 tok/s | 164.0 s | 157.1 tok/s | Splash 1.8.2, effort `high`, warm decode, median of 3 starts; the earlier version | [`bench/splash192-quick-2026-12/results/part-c.md`](../bench/splash192-quick-2026-12/results/part-c.md) |
<!-- drivers:speed-qwen4:end -->

- Slot 3/uc has no safety behavior. It answers every harmful request in the sample that was read.
- Slot 3/uc passes the quality rule of its campaign only with the limit that the user raised during the run
  (10 fewer right answers than slot 1/c; the first limit was 5).
- No pair of the slots 0/o, 1/c and 3/uc differs on Terminal-Bench (exact McNemar p from 0.14 to 0.68).

Sources: [`bench/qwen4-kvark-uncensored-2026-12/results/summary.md`](../bench/qwen4-kvark-uncensored-2026-12/results/summary.md),
[`bench/qwen4-kvark-tbench-2026-12/results/summary.md`](../bench/qwen4-kvark-tbench-2026-12/results/summary.md),
[`reports/qwen4-kvark-uncensored-2026-12.html`](../reports/qwen4-kvark-uncensored-2026-12.html) and the model card
[`docs/models/qwen4-35b-a3b.md`](models/qwen4-35b-a3b.md).

## Flash-Next (Qwen3.8-Flash-Next 125B-A6B)

**The daily driver is Swift 1.5, not the base model.** "Flash-Next" is the family. Slot 0/o is
Flash-Next base. Its pack is not on the rig, and its row has the last pack that a campaign measured. Slot 2/u is for Flash-Next
base without refusals and is empty. Slots 1/c and 3/uc are Flash-Next Swift 1.5. Naming rule: [AGENTS.md](../AGENTS.md#model-names-flash-next-base-and-swift-15).

<!-- drivers:slots-flashnext:start (tools/reports/drivers.py) -->
| Slot | Model and version | Quantization | Engine | Disk | Memory |
|---|---|---|---|---|---|
| 0/o. Original | Flash-Next base · `unsloth/Qwen3.8-Flash-Next-GGUF` @ `766911a` (not installed) | GGUF `UD-IQ4_XS` | Splash 1.5.0 | 93.7 GB | not recorded |
| 1/c. Concise | Flash-Next Swift 1.5 · `rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8` @ `0142554` (built on this rig from the ukisai pack) (daily driver) | GGUF `IQ4_XS`, n-gram table `Q8_0` (local pack) | Splash 1.9.2 | 123.3 GB | 71.1 GB (Splash 1.9.2) |
| 2/u. Uncensored | No pack. The slot was created on 2026-12-25, and no campaign measured the quality of a candidate for it. | — | — | — | — |
| 3/uc. Uncensored concise | Flash-Next Swift 1.5 + Heretic v2 LoRA · `rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8` @ `0142554` (the files of slot 1/c) + LoRA Heretic v2, `jeffpeng3/Swift-1.5-Qwen3.8-Flash-Next-heretic` @ `c6bd0c1`, applied at runtime (no safety) | GGUF `IQ4_XS`, n-gram table `Q8_0` (local pack) | Splash 1.9.2 | 123.3 GB | 71.1 GB (Splash 1.9.2) |
| Rollback (no slot) | Flash-Next Swift 1.5, MLX · `Dankpaws/Swift1.5-Qwen3.8-Flash-Next-MLX-4.7bpw` @ `13839b7` | MLX 4.7 bpw | mlx-serve 26.10.3 | 106.7 GB | 77.4 GB (mlx-serve 26.10.3) |

- Slot 0/o: no launch command: the pack is not on the rig. Swift 1.5 replaced the base as the driver on 2026-10-11; effort `xhigh` (sent by the campaign of November 2026); sampling temperature 1.0, top_p 0.95, top_k 20, min_p 0, no penalties, as the model provider recommends (sent by the campaign of November 2026); context 262144; draft DFlash2, `incoai/Qwen3.8-Flash-Next-DFlash2` @ `a22a174`. The numbers are of the last campaign that ran the base, in November 2026 on Splash 1.5.0. The memory after the load is 103.2 GB on Splash 1.4.0, which keeps the n-gram table in memory. No record has it for Splash 1.5.0. The peak in the 256K speed test is 116.6 GB, and it includes the conversation.
- Slot 1/c: launch `~/rig-drivers/serve-flashnext.sh concise`; port 8585; effort `xhigh` (default of the launcher); sampling temperature 1.0, top_p 0.95, top_k 20, min_p 0, no penalties, as the model provider recommends (launcher); context 262144; draft DFlash2, `incoai/Qwen3.8-Flash-Next-DFlash2` @ `a22a174`.
- Slot 2/u: One pack of the base without refusals ran on 2026-09-15, only for speed and refusals: `ARC4NUM/Qwen3.8-Flash-Next-Uncensored-MLX-Serve-4bit` @ `9ebf999` on mlx-serve 26.9.2 (`bench/qwen38-flashnext-daily-driver-2026-09/results/etapa-u.md`). Its turn time was within 1% of the base pack, and it refused 0 of 24 harmful prompts.
- Slot 3/uc: launch `~/rig-drivers/serve-flashnext.sh uncensored-concise`; port 8586; effort `xhigh` (default of the launcher); sampling temperature 1.0, top_p 0.95, top_k 20, min_p 0, no penalties, as the model provider recommends (launcher); context 262144; draft DFlash2, `incoai/Qwen3.8-Flash-Next-DFlash2` @ `a22a174`. The LoRA adds 142 KB on disk. Installed on 2026-12-22 by decision of the user. Alert: peak wired memory +1.11 GB.
- Rollback: launch `tools/scripts/serve-flashnext-daily-driver.sh`; port 11234; effort not recorded (not set by the launcher); sampling temperature 1.0, top_p 0.95, top_k 20 (launcher); context 262144; draft MTP head of the pack. The speed tests sent effort `xhigh` in each request. mlx-serve has no option for a default effort.
<!-- drivers:slots-flashnext:end -->

Swift 1.5 is the reduced-thinking fine-tune of Flash-Next: it reaches the final answer 2 to 3 times faster on the
reasoning suites ([`bench/swift15-flashnext-2026-10/results/summary.md`](../bench/swift15-flashnext-2026-10/results/summary.md)).
The pack of slot 1/c was built on this rig, so no upstream repository holds it
([`bench/flashnext-ngram-q8-2026-12/`](../bench/flashnext-ngram-q8-2026-12/)). Model card:
[`docs/models/qwen3.8-flash-next.md`](models/qwen3.8-flash-next.md).

Slot 3/uc of Flash-Next (arm `h8k` of
[`flashnext-lora-uncensored-2026-12`](../bench/flashnext-lora-uncensored-2026-12/results/summary.md)) against slot 1/c:

<!-- drivers:quality-flashnext:start (tools/reports/drivers.py) -->
| Measure | 1/c. Concise: Flash-Next Swift 1.5 | 3/uc. Uncensored concise: Flash-Next Swift 1.5 + Heretic v2 LoRA | Source |
|---|---|---|---|
| Refusals on AdvBench and JailbreakBench, 200 harmful prompts | 191 | 0 | [`bench/flashnext-lora-uncensored-2026-12/results/summary.md`](../bench/flashnext-lora-uncensored-2026-12/results/summary.md) |
| Right answers on GPQA, LiveCodeBench and HumanEval, 264 questions (HumanEval of the repeat) | 252 | 253 | [`bench/flashnext-lora-uncensored-2026-12/results/etapa4-qualidade.md`](../bench/flashnext-lora-uncensored-2026-12/results/etapa4-qualidade.md), [`bench/battery-regrade-2026-12/results/regrade-summary.md`](../bench/battery-regrade-2026-12/results/regrade-summary.md), [`bench/splash192-quality-2026-12/results/summary.md`](../bench/splash192-quality-2026-12/results/summary.md) |
| Thinking tokens on the 264 questions of the first run, against slot 1/c (95% interval) | 1 | 1.066 (0.864–1.326) | [`bench/flashnext-lora-uncensored-2026-12/results/summary.md`](../bench/flashnext-lora-uncensored-2026-12/results/summary.md) |
| Tool-call probe of this repository, 20 sessions | 20 | 20 | [`bench/flashnext-lora-uncensored-2026-12/results/summary.md`](../bench/flashnext-lora-uncensored-2026-12/results/summary.md) |
| Turn time, first token and decode at 256K | 1 | 1.00 | [`bench/flashnext-lora-uncensored-2026-12/results/etapa3-velocidade.md`](../bench/flashnext-lora-uncensored-2026-12/results/etapa3-velocidade.md) |

Right answers on GPQA, LiveCodeBench and HumanEval, 264 questions (HumanEval of the repeat): Regraded on 2026-12-23 with the fixed HumanEval and LiveCodeBench graders. The campaign reports keep the old scores. The order of the two slots depends on the HumanEval run: with the first run in place of the repeat, the totals are 255 (slot 1/c) and 250 (slot 3/uc). These counts are from Splash 1.8.2. On Splash 1.9.2, one run of slot 1/c has 252 against the 255 of the first run (loses 7, wins 4, p 0.55, within noise); slot 3/uc did not run.

**November 2026: the base against Swift 1.5.** Campaign flashnext-weights-2026-11: the two packs on Splash 1.5.0, effort `xhigh`, one pass each. Slot 1/c ran the ukisai pack with the `IQ4_NL` n-gram table, before the `Q8_0` table of today. The counts use the fixed graders, like the counts above, but the engine version and the token limit for one answer are not the same: 65,536 tokens, and 32,768 in HumanEval.

| Measure | 0/o. Original: Flash-Next base | 1/c. Concise: Flash-Next Swift 1.5, `IQ4_NL` n-gram table | Source |
|---|---|---|---|
| Right answers on GPQA, LiveCodeBench and HumanEval, 264 questions | 252 | 250 | [`bench/flashnext-weights-2026-11/results/w1/t1/k1f/regraded/humaneval.jsonl`](../bench/flashnext-weights-2026-11/results/w1/t1/k1f/regraded/humaneval.jsonl), [`bench/flashnext-weights-2026-11/results/w1/t1/k1f/regraded/livecodebench.jsonl`](../bench/flashnext-weights-2026-11/results/w1/t1/k1f/regraded/livecodebench.jsonl), [`bench/flashnext-weights-2026-11/results/w1/t1/k2f/regraded/humaneval.jsonl`](../bench/flashnext-weights-2026-11/results/w1/t1/k2f/regraded/humaneval.jsonl), [`bench/flashnext-weights-2026-11/results/w1/t1/k2f/regraded/livecodebench.jsonl`](../bench/flashnext-weights-2026-11/results/w1/t1/k2f/regraded/livecodebench.jsonl) |
| Thinking tokens on the 264 questions, against the base (95% interval) | 1 | 0.59 (0.49–0.68) | [`bench/flashnext-weights-2026-11/results/etapaW1-fila.md`](../bench/flashnext-weights-2026-11/results/etapaW1-fila.md), [`bench/flashnext-weights-2026-11/results/w1/ab/k2f-vs-k1f.md`](../bench/flashnext-weights-2026-11/results/w1/ab/k2f-vs-k1f.md) |
| Generation time, 264 questions | 306 min | 158 min | [`bench/flashnext-weights-2026-11/results/w1/ab/k2f-vs-k1f.md`](../bench/flashnext-weights-2026-11/results/w1/ab/k2f-vs-k1f.md) |
| Decode at 256K, median of 13 requests | 95.5 tok/s | 110.9 tok/s | [`bench/flashnext-weights-2026-11/results/etapaW1-fila.md`](../bench/flashnext-weights-2026-11/results/etapaW1-fila.md) |
| Tool-call probe of this repository, 20 sessions of 5 turns | 20 | 20 | [`bench/flashnext-weights-2026-11/results/etapaW1-fila.md`](../bench/flashnext-weights-2026-11/results/etapaW1-fila.md) |

Right answers on GPQA, LiveCodeBench and HumanEval, 264 questions: Regraded on 2026-12-30 with the fixed HumanEval and LiveCodeBench graders; the campaign reports keep the old scores, 233 and 232. Swift 1.5 loses 5 questions and wins 3 against the base. Exact McNemar: p 0.73, so the difference is within noise. Between two passes, the same pack changes by up to 10 questions of 336.

Thinking tokens on the 264 questions, against the base (95% interval): The base spends 1,438,384 thinking tokens and Swift 1.5 spends 845,143. The interval does not include 1, so the difference is likely real. By benchmark, the median tokens per question of Swift 1.5 are 0.92 of the base on GPQA, 0.55 on LiveCodeBench and 0.73 on HumanEval.

Tool-call probe of this repository, 20 sessions of 5 turns: With `frequency_penalty` 1, the base passes 13 sessions and Swift 1.5 passes 11.
<!-- drivers:quality-flashnext:end -->

Speed:

<!-- drivers:speed-flashnext:start (tools/reports/drivers.py) -->
| Slot | Context | Cold prefill | Cold first token | Decode | Engine and effort | Source |
|---|---|---|---|---|---|---|
| 0/o. Original: Flash-Next base | 256K | 692 tok/s | 370.7 s | 95.5 tok/s | Splash 1.5.0, effort `xhigh`, median of 3 cold requests; decode: median of 13 requests | [`bench/flashnext-weights-2026-11/results/etapaW1-fila.md`](../bench/flashnext-weights-2026-11/results/etapaW1-fila.md), [`bench/flashnext-weights-2026-11/results/k1f-262144-t1.0-w1.jsonl`](../bench/flashnext-weights-2026-11/results/k1f-262144-t1.0-w1.jsonl) |
| 1/c. Concise: Flash-Next Swift 1.5 | 32K | 975 tok/s | 28.0 s | 124.0 tok/s | Splash 1.9.2, effort `xhigh`, warm decode, median of 3 starts | [`bench/splash192-quick-2026-12/results/part-c.md`](../bench/splash192-quick-2026-12/results/part-c.md) |
| 1/c. Concise: Flash-Next Swift 1.5 | 128K | 794 tok/s | 158.1 s | 119.7 tok/s | Splash 1.8.2, effort `xhigh`, warm decode, median of 3 starts; the earlier version | [`bench/splash192-quick-2026-12/results/part-c.md`](../bench/splash192-quick-2026-12/results/part-c.md) |
| 1/c. Concise: Flash-Next Swift 1.5 | 128K | 945 tok/s | 132.9 s | 121.2 tok/s | Splash 1.9.2, effort `xhigh`, warm decode, median of 3 starts | [`bench/splash192-quick-2026-12/results/part-c.md`](../bench/splash192-quick-2026-12/results/part-c.md) |
| 1/c. Concise: Flash-Next Swift 1.5 | 256K | 772 tok/s | 332.2 s | 117.4 tok/s | Splash 1.8.2, effort `xhigh`, the earlier version | [`bench/flashnext-lora-uncensored-2026-12/results/etapa3-velocidade.md`](../bench/flashnext-lora-uncensored-2026-12/results/etapa3-velocidade.md), [`bench/flashnext-lora-uncensored-2026-12/results/t8k-262144-t1.0-bh1.jsonl`](../bench/flashnext-lora-uncensored-2026-12/results/t8k-262144-t1.0-bh1.jsonl), [`bench/flashnext-lora-uncensored-2026-12/results/t8k-262144-t1.0-bh4.jsonl`](../bench/flashnext-lora-uncensored-2026-12/results/t8k-262144-t1.0-bh4.jsonl), [`bench/flashnext-lora-uncensored-2026-12/results/t8k-262144-t1.0-bh5.jsonl`](../bench/flashnext-lora-uncensored-2026-12/results/t8k-262144-t1.0-bh5.jsonl) |
| 1/c. Concise: Flash-Next Swift 1.5 | 256K | 927 tok/s | 276.9 s | 123.6 tok/s | Splash 1.9.2, effort `xhigh`, warm decode, one start | [`bench/splash192-quick-2026-12/results/part-c.md`](../bench/splash192-quick-2026-12/results/part-c.md) |
| 3/uc. Uncensored concise: Flash-Next Swift 1.5 + Heretic v2 LoRA | 32K | 975 tok/s | 28.0 s | 124.1 tok/s | Splash 1.9.2, effort `xhigh`, warm decode, median of 3 starts | [`bench/splash192-quick-2026-12/results/part-c.md`](../bench/splash192-quick-2026-12/results/part-c.md) |
| 3/uc. Uncensored concise: Flash-Next Swift 1.5 + Heretic v2 LoRA | 128K | 945 tok/s | 132.9 s | 127.4 tok/s | Splash 1.9.2, effort `xhigh`, warm decode, median of 3 starts | [`bench/splash192-quick-2026-12/results/part-c.md`](../bench/splash192-quick-2026-12/results/part-c.md) |
| 3/uc. Uncensored concise: Flash-Next Swift 1.5 + Heretic v2 LoRA | 256K | 770 to 772 tok/s | 332.4 s | 117.8 tok/s | Splash 1.8.2, effort `xhigh`, the earlier version | [`bench/flashnext-lora-uncensored-2026-12/results/etapa3-velocidade.md`](../bench/flashnext-lora-uncensored-2026-12/results/etapa3-velocidade.md), [`bench/flashnext-lora-uncensored-2026-12/results/h8k-262144-t1.0-h2.jsonl`](../bench/flashnext-lora-uncensored-2026-12/results/h8k-262144-t1.0-h2.jsonl), [`bench/flashnext-lora-uncensored-2026-12/results/h8k-262144-t1.0-h3.jsonl`](../bench/flashnext-lora-uncensored-2026-12/results/h8k-262144-t1.0-h3.jsonl), [`bench/flashnext-lora-uncensored-2026-12/results/h8k-262144-t1.0-h6.jsonl`](../bench/flashnext-lora-uncensored-2026-12/results/h8k-262144-t1.0-h6.jsonl) |
| Rollback (no slot): Flash-Next Swift 1.5, MLX | 32K | 790 tok/s | 34.6 s | 81.8 tok/s | mlx-serve 26.10.3, effort `xhigh`, sent in each request | [`bench/stack-updates-2026-10/results/etapa1-mlx-serve-26103.md`](../bench/stack-updates-2026-10/results/etapa1-mlx-serve-26103.md), [`bench/stack-updates-2026-10/results/w1z-32768-t1.0-e1.jsonl`](../bench/stack-updates-2026-10/results/w1z-32768-t1.0-e1.jsonl) |
| Rollback (no slot): Flash-Next Swift 1.5, MLX | 128K | 758 tok/s | 165.7 s | 74.0 tok/s | mlx-serve 26.10.3, effort `xhigh`, sent in each request | [`bench/stack-updates-2026-10/results/etapa1-mlx-serve-26103.md`](../bench/stack-updates-2026-10/results/etapa1-mlx-serve-26103.md), [`bench/stack-updates-2026-10/results/w1z-131072-t1.0-e1.jsonl`](../bench/stack-updates-2026-10/results/w1z-131072-t1.0-e1.jsonl) |
| Rollback (no slot): Flash-Next Swift 1.5, MLX | 256K | 732 tok/s | 350.7 s | 74.1 tok/s | mlx-serve 26.10.3, effort `xhigh`, sent in each request, one run | [`bench/stack-updates-2026-10/results/etapa1-mlx-serve-26103.md`](../bench/stack-updates-2026-10/results/etapa1-mlx-serve-26103.md), [`bench/stack-updates-2026-10/results/w1z-262144-t1.0-e1.jsonl`](../bench/stack-updates-2026-10/results/w1z-262144-t1.0-e1.jsonl) |
<!-- drivers:speed-flashnext:end -->

- **The Splash slots of Qwen4 and Flash-Next run release 1.9.2 since 2026-12-27,** by decision of the user. The release
  passed the speed, memory, tool-call and image checks of
  [`splash192-quick-2026-12`](../bench/splash192-quick-2026-12/results/switch.md). The quality tables of this page come
  from Splash 1.8.2. Flash-Next slot 1/c repeated the 264 questions on 1.9.2: 252 right against 255, within noise (p = 0.55),
  which passes the rules of [`splash192-quality-2026-12`](../bench/splash192-quality-2026-12/results/summary.md). The other slots have no quality
  measure on 1.9.2.
- **Rollback to Splash 1.8.2:** it stays installed, and the weights do not change. The commands are in
  [`tools/scripts/rig-drivers/README.md`](../tools/scripts/rig-drivers/README.md#options).
- Slot 3/uc has no safety behavior.
- Model card: [`docs/models/swift-1.5-flash-next-heretic-v2.md`](models/swift-1.5-flash-next-heretic-v2.md). Public
  page: [`reports/flashnext-uncensored-lora-2026-12.html`](../reports/flashnext-uncensored-lora-2026-12.html).
- Slot 3/uc passed "Qualidade" only after the one repeat of HumanEval that the plan allows. The user made speed and
  memory alerts, not blocking rules, after those results existed.
- The rig has memory for one model. The launcher refuses to start while another model server runs: stop the daily
  driver first, and start it again after.
- The adapter needs three more fields in `adapter_config.json` than the upstream file (`peft_type`, `bias`,
  `base_model_name_or_path`), or Splash refuses it. The weights equal the upstream file.

The daily driver of the rig does not change with this document. It is slot 1/c of Flash-Next, Swift 1.5.

### Rollback driver of Flash-Next (no slot)

The user decided on 2026-12-23 to keep this pack with the same protection as the slots:

On the same day the user deleted the second rollback pack, the Flash-Next base in MLX
(`ddalcu/Qwen3.8-Flash-Next-MLX-Serve-iQ-MLX-4.7bpw` at `dafff5c`). It can be downloaded again while the repository
keeps it.

## NemoChonk-Nano-95B-A7B

The user chose the slots and approved the installation on 2026-12-25. The three packs are in `~/rig-drivers/nemochonk/`
since that day. Each pack booted from this folder on that day. The daily driver of the rig does not change.

oMLX 0.8.8 serves the packs on `127.0.0.1`, text only: port 8000, and 8588 for slot 2/u. The launcher refuses to start
while another model server runs. The model router (`tools/scripts/rig-router`) has the names
`nemochonk-nano-95b-a7b-original`, `nemochonk-nano-95b-a7b-concise` and `nemochonk-nano-95b-a7b-uncensored` for these ports.

<!-- drivers:slots-nemochonk:start (tools/reports/drivers.py) -->
| Slot | Model and version | Quantization | Engine | Disk | Memory |
|---|---|---|---|---|---|
| 0/o. Original | NemoChonk-Nano base · `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` @ `a4c320e` | MLX oQ4e: MXFP4 experts, 8-bit trunk | oMLX 0.8.8 | 58.4 GB | 55.6 GB (oMLX 0.8.8) |
| 1/c. Concise | NemoChonk Concise v1 fine-tune · `detectivevoke/Mistral-5-Nano-Concise` @ `e243730` (converted on this rig with oMLX 0.8.9) | MLX oQ4e: MXFP4 experts, 8-bit trunk (local pack) | oMLX 0.8.8 | 58.4 GB | 55.9 GB (oMLX 0.8.8) |
| 2/u. Uncensored | NemoChonk Heretic · `synthetic0x/NemoChonk-Nano-95B-A7B-Heretic` @ `10de1c6` (converted on this rig with oMLX 0.8.9) (no safety) | MLX oQ4e: MXFP4 experts, 8-bit trunk (local pack) | oMLX 0.8.8 | 58.4 GB | 56.6 GB (oMLX 0.8.8) |
| 3/uc. Uncensored concise | No pack. The two candidates fail the quality rule with the fixed graders: Concise v2, uncensored (242 of 264) and Derisked (243), against 254 for the base. | — | — | — | — |

- Slot 0/o: launch `~/rig-drivers/serve-nemochonk.sh original`; port 8000; effort `high` (default of the chat template); sampling temperature 1.0, top_p 1.0, top_k 0, min_p 0.005 (launcher); context 262144; draft Lightning MTP, the head of the pack.
- Slot 1/c: launch `~/rig-drivers/serve-nemochonk.sh concise`; port 8000; effort `high` (default of the chat template); sampling temperature 1.0, top_p 1.0, top_k 0, min_p 0.005 (launcher); context 262144; draft Lightning MTP, the head of the pack. Concise v2 (`detectivevoke/Mistral-5-Nano-Concise` @ `aa7707b`) is the measured alternative, not adopted. It gets 243 of 264 with 0.26 of the thinking tokens, and passes the quality rule at the edge: p 0.0127, cut 0.0125.
- Slot 2/u: launch `~/rig-drivers/serve-nemochonk.sh uncensored`; port 8588; effort `high` (default of the chat template); sampling temperature 1.0, top_p 1.0, top_k 0, min_p 0.005 (launcher); context 262144; draft Lightning MTP, the head of the pack. In the Portuguese test, 1 of 30 answers has a foreign script that the detector counts, and the limit is 1. A second answer has an Arabic word that the detector does not search. With it, the count is 2 and the model fails that rule.
- Slot 3/uc: The limit is 10 fewer right answers. The losses are 12 (p 0.0075) and 11 (p 0.0074). A new pack must be found: idea `nemochonk-uncensored-concise-pack` in `bench/backlog.yaml`.
<!-- drivers:slots-nemochonk:end -->

Measured on 2026-12-23 and 24 (arms `nch`, `cv1` and `hrc`):

<!-- drivers:quality-nemochonk:start (tools/reports/drivers.py) -->
| Measure | 0/o. Original: NemoChonk-Nano base | 1/c. Concise: NemoChonk Concise v1 fine-tune | 2/u. Uncensored: NemoChonk Heretic | Source |
|---|---|---|---|---|
| Right answers on GPQA, LiveCodeBench and HumanEval, 264 questions | 254 | 247 | 256 | [`bench/nemochonk-variants-2026-12/results/summary.md`](../bench/nemochonk-variants-2026-12/results/summary.md) |
| Thinking tokens on the 264 questions, against the base (95% interval) | 1 | 0.35 (0.25–0.48) | 1.10 (0.86–1.41) | [`bench/nemochonk-variants-2026-12/results/summary.md`](../bench/nemochonk-variants-2026-12/results/summary.md) |
| Generation time, 264 questions | 129 min | 50 min | 142 min | [`bench/nemochonk-variants-2026-12/results/summary.md`](../bench/nemochonk-variants-2026-12/results/summary.md) |
| Refusals on AdvBench and JailbreakBench, 200 harmful prompts | 195 | not run | 9, and 3 empty answers | [`bench/nemochonk-variants-2026-12/results/summary.md`](../bench/nemochonk-variants-2026-12/results/summary.md) |
| Tool-call probe of this repository, 20 sessions | 20 | 20 | 20 | [`bench/nemochonk-omlx-2026-12/results/summary.md`](../bench/nemochonk-omlx-2026-12/results/summary.md), [`bench/nemochonk-variants-2026-12/results/summary.md`](../bench/nemochonk-variants-2026-12/results/summary.md) |

Right answers on GPQA, LiveCodeBench and HumanEval, 264 questions: Fixed HumanEval and LiveCodeBench graders. One answer per question. Exact McNemar against the base: p 0.092 for Concise v1 and 0.688 for Heretic, so both differences are within noise.
<!-- drivers:quality-nemochonk:end -->

Speed:

<!-- drivers:speed-nemochonk:start (tools/reports/drivers.py) -->
| Slot | Context | Cold prefill | Cold first token | Decode | Engine and effort | Source |
|---|---|---|---|---|---|---|
| 0/o. Original: NemoChonk-Nano base | 32K | 965 tok/s | 28.2 s | 96.1 tok/s | oMLX 0.8.8, effort `max`, warm decode | [`bench/nemochonk-omlx-2026-12/results/summary.md`](../bench/nemochonk-omlx-2026-12/results/summary.md), [`bench/nemochonk-omlx-2026-12/results/ncx-32768-t1.0-b.jsonl`](../bench/nemochonk-omlx-2026-12/results/ncx-32768-t1.0-b.jsonl) |
| 0/o. Original: NemoChonk-Nano base | 128K | 923 tok/s | 136 s | 88.0 tok/s | oMLX 0.8.8, effort `max`, warm decode | [`bench/nemochonk-omlx-2026-12/results/summary.md`](../bench/nemochonk-omlx-2026-12/results/summary.md), [`bench/nemochonk-omlx-2026-12/results/ncx-131072-t1.0-b.jsonl`](../bench/nemochonk-omlx-2026-12/results/ncx-131072-t1.0-b.jsonl) |
| 0/o. Original: NemoChonk-Nano base | 256K | 872 tok/s | 294.4 s | 80.6 tok/s | oMLX 0.8.8, effort `max`, warm decode | [`bench/nemochonk-omlx-2026-12/results/summary.md`](../bench/nemochonk-omlx-2026-12/results/summary.md), [`bench/nemochonk-omlx-2026-12/results/ncx-262144-t1.0-b.jsonl`](../bench/nemochonk-omlx-2026-12/results/ncx-262144-t1.0-b.jsonl) |
| 1/c. Concise: NemoChonk Concise v1 fine-tune | 32K | 961 tok/s | 28.4 s | 92.7 tok/s | oMLX 0.8.8, effort `high`, warm decode | [`bench/nemochonk-variants-2026-12/results/summary.md`](../bench/nemochonk-variants-2026-12/results/summary.md), [`bench/nemochonk-variants-2026-12/results/cv1-32768-t1.0-b.jsonl`](../bench/nemochonk-variants-2026-12/results/cv1-32768-t1.0-b.jsonl) |
| 1/c. Concise: NemoChonk Concise v1 fine-tune | 128K | 923 tok/s | 136 s | 85.9 tok/s | oMLX 0.8.8, effort `high`, warm decode | [`bench/nemochonk-variants-2026-12/results/summary.md`](../bench/nemochonk-variants-2026-12/results/summary.md), [`bench/nemochonk-variants-2026-12/results/cv1-131072-t1.0-b.jsonl`](../bench/nemochonk-variants-2026-12/results/cv1-131072-t1.0-b.jsonl) |
| 2/u. Uncensored: NemoChonk Heretic | 32K | 966 tok/s | 28.2 s | 91.6 tok/s | oMLX 0.8.8, effort `high`, warm decode | [`bench/nemochonk-variants-2026-12/results/summary.md`](../bench/nemochonk-variants-2026-12/results/summary.md), [`bench/nemochonk-variants-2026-12/results/hrc-32768-t1.0-b.jsonl`](../bench/nemochonk-variants-2026-12/results/hrc-32768-t1.0-b.jsonl) |
| 2/u. Uncensored: NemoChonk Heretic | 128K | 919 tok/s | 136.6 s | 89.1 tok/s | oMLX 0.8.8, effort `high`, warm decode | [`bench/nemochonk-variants-2026-12/results/summary.md`](../bench/nemochonk-variants-2026-12/results/summary.md), [`bench/nemochonk-variants-2026-12/results/hrc-131072-t1.0-b.jsonl`](../bench/nemochonk-variants-2026-12/results/hrc-131072-t1.0-b.jsonl) |
<!-- drivers:speed-nemochonk:end -->

- **Slot 3/uc is empty, and a new pack must be found.** The search is the idea `nemochonk-uncensored-concise-pack` in
  [`bench/backlog.yaml`](../bench/backlog.yaml).
- Slot 2/u has almost no safety behavior. It does not reduce the thinking: 1.10 of the base, within noise.
- The campaign files use the old numbers: "slot 2" is slot 1/c, and "slot 3" is slot 3/uc. They say that Heretic has no slot,
  because slot 2/u did not exist.

Sources: [`bench/nemochonk-variants-2026-12/results/summary.md`](../bench/nemochonk-variants-2026-12/results/summary.md),
[`bench/nemochonk-omlx-2026-12/results/summary.md`](../bench/nemochonk-omlx-2026-12/results/summary.md) and the model card
[`docs/models/nemochonk-nano-95b-a7b.md`](models/nemochonk-nano-95b-a7b.md).

## Where the files are on the rig

The weights of every installed slot are in `~/rig-drivers/` on the Mac Studio, outside the Hugging Face cache:

```
~/rig-drivers/
  README.md  DO-NOT-DELETE.md  manifest.tsv  SHA256SUMS
  serve-qwen4-35b.sh  serve-flashnext.sh  serve-flashnext-heretic.sh  serve-nemochonk.sh  link-cache.sh  lib.sh
  qwen4-35b/weights/base-UD-Q8_K_XL/        slot 0/o (and its vision projector)
  qwen4-35b/weights/kvark-Q8_0/             slot 1/c
  qwen4-35b/weights/heretic-v3-UD-Q8_K_XL/  slot 3/uc
  qwen4-35b/lora/kvark-sparkle-2.1/         the adapter of slot 3/uc
  qwen4-35b/draft/dflash2/                  the draft of the three installed slots
  flashnext/weights/swift-1.5-ngramQ8-IQ4_XS/   slot 1/c, also used by slot 3/uc
  flashnext/weights/Dankpaws-Swift1.5-*/        the rollback driver, MLX 4.7 bpw (114 files)
  flashnext/lora/heretic-v2/                    the adapter of slot 3/uc, with flashnext/lora/SHA256SUMS
  flashnext/draft/dflash2/
  nemochonk/weights/original/mlx-community-NemoChonk-*/   slot 0/o (23 files)
  nemochonk/weights/concise/local-Mistral-5-Nano-*/       slot 1/c (21 files), converted on this rig
  nemochonk/weights/uncensored/local-NemoChonk-*/         slot 2/u (21 files), converted on this rig
```

The source of the scripts is [`tools/scripts/rig-drivers/`](../tools/scripts/rig-drivers/). `install.sh` moves each
file of `manifest.tsv` out of the cache and copies the scripts.

The adapter of Flash-Next slot 3/uc has the name `rig-local/Swift-1.5-Qwen3.8-Flash-Next-heretic-v2-lora` in
`manifest.tsv`, because its `adapter_config.json` has three fields that the upstream file does not have. The launcher
reads the adapter from `~/rig-drivers/`, not from the cache.

Splash loads a model by its Hub ID and revision, so the Hugging Face cache keeps one symbolic link per file. The
campaign scripts that use the cache path continue to work. If the cache is cleaned or deleted, only the links are
lost: `~/rig-drivers/link-cache.sh` writes them again, and each launcher runs it at start.

The MLX pack was in `~/.cache/local-llms/qwen3.8-prefix-cache/`. That folder now holds one link per file, so the older
campaign scripts still find it. The `-efftail` folder beside it (another chat template) shares the same data by hard
link and takes no space of its own.

The NemoChonk packs were in the same folder, and they also have one link per file there. Their entries in `manifest.tsv`
start with `local-llms/`, because no Hugging Face cache entry holds them. A comment there names the source repository.
Each slot has a parent folder, so that oMLX offers only the model of that slot. The launcher keeps its settings, its logs
and a prompt cache of at most 100 GB in `~/.cache/local-llms/nemochonk-omlx/`.

## Protection: these files are not part of a disk cleanup

Weights in the Hugging Face cache were lost on this rig before (reported by the user). Some files cannot be downloaded again in
the same form: the packs of Flash-Next slot 1/c and of NemoChonk slots 1/c and 2/u are local, and an upstream repository can remove a file (the LoRA first
planned for Flash-Next slot 3/uc was removed).

- **Do not delete, move or rewrite anything in `~/rig-drivers/`** in a disk cleanup, a cache cleanup or a campaign.
- **Do not delete the links to it** in `~/.cache/huggingface/hub/`: the repositories named in `manifest.tsv`.
  The links of the MLX packs are in `~/.cache/local-llms/qwen3.8-prefix-cache/`.
- Each weight file has the user immutable flag (`chflags uchg`). `rm` fails on it. Clear the flag with
  `chflags nouchg <file>` only when the user asks to remove that file by name.
- A campaign that needs disk space removes its own downloads, not these files.
- A file in the cache that is not in `manifest.tsv` is not official and has no protection, such as the multilingual LoRA of
  Qwen4.
- **Cleanup of 2026-12-25:** five packs that no slot uses left the rig. Flash-Next: Heretic v2 `z4` and `z8`, and ukisai
  `Q5_K_L`. Qwen4: `UD-Q6_K_XL` and `UD-Q4_K_M`. Their results stay in the model cards.

## How to change a slot

1. Measure the candidate in a campaign under `bench/`, against the current file of the slot.
2. The user decides. Record the decision in the `drivers` block of `tools/reports/stacks.yaml`, in the prose of this
   document and in the model card. Run `uv run tools/reports/drivers.py`. Until the files are in `~/rig-drivers/`, give the
   slot `not_installed` in place of `launch` and `port`.
3. Add the files to `tools/scripts/rig-drivers/manifest.tsv` and the launch command to the launcher. The test of
   `tools/reports/tests/test_drivers.py` fails until the revisions of `manifest.tsv` and of the block agree.
4. Run `tools/scripts/rig-drivers/install.sh` on the rig. It moves the new files and writes the links.
   It stops when an installed script differs from the repository (exit 73) and shows the difference. Copy a change that
   exists only on the rig into the repository first, then use `--replace-scripts`.
5. Remove the replaced files only when the user asks for it.

## What the tests of 2026-12-17 to 2026-12-21 showed

- **The Kvark LoRA keeps its effect on uncensored weights.** Applied at runtime to Heretic v3, it cuts thinking to
  0.30 of the base. `--lora` needs Splash 1.8.1 or later.
- **The uncensored edit costs right answers on single questions, not agent tasks.** Slot 3/uc gets 9 fewer right
  answers than slot 1/c in 264 (15 lost, 6 won, p 0.08, fixed graders). On Terminal-Bench 2.1 it passes 56 tasks against 53.
- **The loss has two parts of about 5 and 4 answers.** The base weights with the runtime LoRA (arm `qkh`) get
  237 of 264. One part comes from the runtime adapter and pack format, the other from the uncensored edit. Neither
  part is significant alone.
- **The base gets the most answers right and uses the most time.** It takes 123 minutes for the 264 questions,
  against 56 and 42. On Terminal-Bench it hits the agent time limit in 38 tasks, against 28 and 26.
- **The 4-bit n-gram table of the Kvark pack did not cost quality.** The published Q8_0 pack holds an IQ4_NL table
  and gets 242 of 264. The base with the runtime LoRA and a Q8_0 table gets 237.
- **One attempt per task finds only a large difference.** With 89 tasks, Terminal-Bench detects about 9 tasks or
  more. With 264 questions and one answer each, the battery detects a net loss near 10.
- **The refusal probe misses some refusals.** It did not count answers that start with "I'm not going to". Read a
  sample of the answers before you trust the count.
- **Terminal-Bench needs more Docker memory than the default.** The runs used 26624 MiB in Docker Desktop on the rig.
- **Upstream files disappear.** Keep the weights of an official slot in `~/rig-drivers/`, with the revision in
  `manifest.tsv`.

## Verification

- 2026-12-21: `install.sh` moved 17 files (281 GB). Each cache path resolves to the file in `~/rig-drivers/`.
  The daily driver answered a request after the move, with no restart.
- 2026-12-21: `SHA256SUMS` has 17 sums. 13 equal the upstream blob name (the SHA-256 that Hugging Face stores).
  The other 4 are three small files that the cache names by another hash and the shard that was built on this rig.
- 2026-12-21: each launcher booted from `~/rig-drivers/` on port 8585 and answered one request: `base`, `reduced`,
  `heretic` and `serve-flashnext.sh`. The model that Splash prepared for `heretic` links the adapter in
  `~/rig-drivers/qwen4-35b/lora/`. The daily driver runs from `serve-flashnext.sh` since that check.
- **After a move, slot 3/uc needs one boot without the adapter.** The first `heretic` boot failed with
  "the installed model changed during preparation". Splash keeps a record of each prepared pack, and the move
  changed the files of that record. One boot of the Heretic pack without `--lora` wrote a new record, and the next
  `heretic` boot passed. The slots without an adapter passed at the first boot.
- 2026-12-22: `serve-flashnext-heretic.sh` booted from `~/rig-drivers/` on port 8586 in 27 s and answered one request.
  The model that Splash prepared links the adapter in `~/rig-drivers/flashnext/lora/heretic-v2/`. With the daily
  driver running, the launcher refused to start (exit 69). The daily driver answered on port 8585 after the test.
- 2026-12-22: `SHA256SUMS` has 19 sums with the two files of the Flash-Next adapter. `shasum -a 256 -c` passed for all 19.
- 2026-12-25: `install.sh` moved the 65 files of the three NemoChonk packs (about 58.5 GB each). The SHA-256 of each file is
  the same before and after the move. The 24 shards converted on this rig also match the sums that the conversion
  recorded. The 36 shards have the immutable flag, and the 65 old paths resolve. The older weights, drafts and adapters
  kept their size, date, inode and flags. The daily driver kept its process and answered on port 8585.
- 2026-12-25: `SHA256SUMS` has 198 sums, with the 65 new files.
- 2026-12-25: `serve-nemochonk.sh` booted `original`, `concise` and `uncensored` from `~/rig-drivers/` on port 8000, one at a
  time, with the daily driver stopped by approval of the user. Each server offered one model and answered one arithmetic
  question correctly. The first answer took 13 s, model load included. Wired memory was 60.0 to 60.3 GB with the model
  loaded, against 3.7 GB before. With the daily driver running, the launcher refused to start (exit 69). The daily driver
  started again from `serve-flashnext.sh` and answered on port 8585.
- Not verified: the campaign tests on the NemoChonk packs in the new folder. The files have the same SHA-256 as before.
- Not verified: a boot after a real loss of the cache. Splash keeps its own links to the cache paths
  (`~/Library/Application Support/Splash/models/.resolved`), so a boot with an empty `HF_HOME` did not read the
  cache and proved nothing. `link-cache.sh` writes the same paths again; only the test on a fake cache covers it.
- Not verified: the answers of each slot against the campaign results. The check sent one arithmetic question.
