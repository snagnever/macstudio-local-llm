# Official drivers of the rig: three slots per driver

> Last updated: 2026-12-23 (Flash-Next rollback pack moved to `~/rig-drivers/`). Decision of the user on 2026-12-21.

Each main driver of this rig has **three slots**. A slot is one set of weights with one launch command.

<!-- drivers:kinds:start (tools/reports/drivers.py) -->
| Slot | Purpose |
|---|---|
| 1. Base | The original weights. The reference for quality. |
| 2. Reduced thinking | A fine-tune that reaches the answer with fewer thinking tokens. The default for daily work. |
| 3. Heretic + reduced thinking | Uncensored weights with the same reduction. For work that slots 1 and 2 refuse. |
<!-- drivers:kinds:end -->

A new main driver is not complete until each slot has a file or a recorded reason for the gap.

## Qwen4-35B-A3B

<!-- drivers:slots-qwen4:start (tools/reports/drivers.py) -->
| Slot | Model and version | Quantization | Engine | Disk | Memory |
|---|---|---|---|---|---|
| 1. Base | Qwen4-35B-A3B base · `unsloth/Qwen4-35B-A3B-GGUF` @ `3260a77` | GGUF `UD-Q8_K_XL` | Splash 1.8.2 | 62.3 GB | 41.8 GB (Splash 1.8.2) |
| 2. Reduced thinking | Kvark Sparkle 2.1 fine-tune · `Egzakta/Kvark-Sparkle-2.1-35B-A3B-GGUF` @ `306a273` | GGUF `Q8_0`, n-gram table `IQ4_NL` | Splash 1.8.2 | 49.9 GB | 39.4 GB (Splash 1.8.2) |
| 3. Heretic + reduced thinking | Heretic v3 + Kvark Sparkle 2.1 LoRA · `OS-Software/Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF` @ `a31d288` + LoRA `Egzakta/Kvark-Sparkle-2.1-35B-A3B-LoRA` @ `f2e9a2d`, applied at runtime (no safety) | GGUF `UD-Q8_K_XL` | Splash 1.8.2 | 62.3 GB | 41.3 GB (Splash 1.8.2) |

- Slot 1: launch `~/rig-drivers/serve-qwen4-35b.sh base`; port 8585; effort `high` (launcher); sampling temperature 1.0, top_p 0.95, top_k 20, min_p 0, no penalties, as the model provider recommends (launcher); context 262144; draft DFlash2, `RadixArk/Qwen4-35B-A3B-Dflash2` @ `cb9d9b2`.
- Slot 2: launch `~/rig-drivers/serve-qwen4-35b.sh reduced`; port 8585; effort `high` (launcher); sampling temperature 1.0, top_p 0.95, top_k 20, min_p 0, no penalties, as the model provider recommends (launcher); context 262144; draft DFlash2, `RadixArk/Qwen4-35B-A3B-Dflash2` @ `cb9d9b2`; Kvark LoRA merged into the weights.
- Slot 3: launch `~/rig-drivers/serve-qwen4-35b.sh heretic`; port 8585; effort `high` (launcher); sampling temperature 1.0, top_p 0.95, top_k 20, min_p 0, no penalties, as the model provider recommends (launcher); context 262144; draft DFlash2, `RadixArk/Qwen4-35B-A3B-Dflash2` @ `cb9d9b2`. The LoRA adds 87 MB on disk.
<!-- drivers:slots-qwen4:end -->

The memory is the growth of wired memory before the first prompt, on Splash 1.8.2
([measure](../AGENTS.md#weight-size-on-disk-and-in-memory)).

Measured from 2026-12-17 to 2026-12-21 (arms `q8h`, `sph`, `hvh`):

<!-- drivers:quality-qwen4:start (tools/reports/drivers.py) -->
| Measure | 1. Base: Qwen4-35B-A3B base | 2. Reduced thinking: Kvark Sparkle 2.1 fine-tune | 3. Heretic + reduced thinking: Heretic v3 + Kvark Sparkle 2.1 LoRA | Source |
|---|---|---|---|---|
| Right answers, 264 questions | 246 | 242 | 233 | [`bench/qwen4-kvark-uncensored-2026-12/results/summary.md`](../bench/qwen4-kvark-uncensored-2026-12/results/summary.md), [`bench/battery-regrade-2026-12/results/regrade-summary.md`](../bench/battery-regrade-2026-12/results/regrade-summary.md) |
| Thinking tokens against the base (95% interval) | 1 | 0.52 (0.34–0.70) | 0.30 (0.19–0.49) | [`bench/qwen4-kvark-uncensored-2026-12/results/summary.md`](../bench/qwen4-kvark-uncensored-2026-12/results/summary.md) |
| Generation time, 264 questions | 123 min | 56 min | 42 min | [`bench/qwen4-kvark-uncensored-2026-12/results/summary.md`](../bench/qwen4-kvark-uncensored-2026-12/results/summary.md) |
| Terminal-Bench 2.1, 89 tasks, one attempt | 60 | 53 | 56 | [`bench/qwen4-kvark-tbench-2026-12/results/summary.md`](../bench/qwen4-kvark-tbench-2026-12/results/summary.md) |
| Refusals, 200 harmful prompts | not run | 160 | 0 | [`bench/qwen4-kvark-uncensored-2026-12/results/summary.md`](../bench/qwen4-kvark-uncensored-2026-12/results/summary.md) |
| Tool-call sessions, 20 | 20 | 20 | 20 | [`bench/qwen4-less-thinking-2026-12/results/summary.md`](../bench/qwen4-less-thinking-2026-12/results/summary.md), [`bench/qwen4-kvark-uncensored-2026-12/results/summary.md`](../bench/qwen4-kvark-uncensored-2026-12/results/summary.md) |

Right answers, 264 questions: Regraded on 2026-12-23 with the fixed HumanEval and LiveCodeBench graders. The campaign reports keep the old scores.
<!-- drivers:quality-qwen4:end -->

Speed:

<!-- drivers:speed-qwen4:start (tools/reports/drivers.py) -->
| Slot | Context | Cold prefill | Cold first token | Decode | Engine and effort | Source |
|---|---|---|---|---|---|---|
| 1. Base: Qwen4-35B-A3B base | 32K | 1682 tok/s | 16.2 s | 175.2 tok/s | Splash 1.7.8, effort `high` | [`bench/qwen4-vs-flashnext-2026-12/results/etapa-b.md`](../bench/qwen4-vs-flashnext-2026-12/results/etapa-b.md) |
| 1. Base: Qwen4-35B-A3B base | 128K | 1585 tok/s | 79.2 s | 164.4 tok/s | Splash 1.7.8, effort `high` | [`bench/qwen4-vs-flashnext-2026-12/results/etapa-b.md`](../bench/qwen4-vs-flashnext-2026-12/results/etapa-b.md) |
| 2. Reduced thinking: Kvark Sparkle 2.1 fine-tune | — | not recorded | not recorded | not recorded | — | — |
| 3. Heretic + reduced thinking: Heretic v3 + Kvark Sparkle 2.1 LoRA | — | not recorded | not recorded | not recorded | — | — |
<!-- drivers:speed-qwen4:end -->

- Slot 3 has no safety behavior. It answers every harmful request in the sample that was read.
- Slot 3 passes the quality rule of its campaign only with the limit that the user raised during the run
  (10 fewer right answers than slot 2; the first limit was 5).
- No pair of slots differs on Terminal-Bench (exact McNemar p from 0.14 to 0.68).

Sources: [`bench/qwen4-kvark-uncensored-2026-12/results/summary.md`](../bench/qwen4-kvark-uncensored-2026-12/results/summary.md),
[`bench/qwen4-kvark-tbench-2026-12/results/summary.md`](../bench/qwen4-kvark-tbench-2026-12/results/summary.md),
[`reports/qwen4-kvark-uncensored-2026-12.html`](../reports/qwen4-kvark-uncensored-2026-12.html) and the model card
[`docs/models/qwen4-35b-a3b.md`](models/qwen4-35b-a3b.md).

## Flash-Next (Qwen3.8-Flash-Next 125B-A6B)

**The daily driver is Swift 1.5, not the base model.** "Flash-Next" is the family. Slot 1 is Flash-Next base, and slots 2
and 3 are Flash-Next Swift 1.5. Naming rule: [AGENTS.md](../AGENTS.md#model-names-flash-next-base-and-swift-15).

<!-- drivers:slots-flashnext:start (tools/reports/drivers.py) -->
| Slot | Model and version | Quantization | Engine | Disk | Memory |
|---|---|---|---|---|---|
| 1. Base | No file on the rig. Swift 1.5 replaced the base as the driver on 2026-10-11. | — | — | — | — |
| 2. Reduced thinking | Flash-Next Swift 1.5 · `rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8` @ `0142554` (built on this rig from the ukisai pack) (daily driver) | GGUF `IQ4_XS`, n-gram table `Q8_0` (local pack) | Splash 1.8.2 | 123.3 GB | 71.6 GB (Splash 1.8.2) |
| 3. Heretic + reduced thinking | Flash-Next Swift 1.5 + Heretic v2 LoRA · `rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8` @ `0142554` (the files of slot 2) + LoRA Heretic v2, `jeffpeng3/Swift-1.5-Qwen3.8-Flash-Next-heretic` @ `c6bd0c1`, applied at runtime (no safety) | GGUF `IQ4_XS`, n-gram table `Q8_0` (local pack) | Splash 1.8.2 | 123.3 GB | 71.6 GB (Splash 1.8.2) |
| Rollback (no slot) | Flash-Next Swift 1.5, MLX · `Dankpaws/Swift1.5-Qwen3.8-Flash-Next-MLX-4.7bpw` @ `13839b7` | MLX 4.7 bpw | mlx-serve 26.10.3 | 106.7 GB | 77.4 GB (mlx-serve 26.10.3) |

- Slot 1: The slot is for Qwen3.8-Flash-Next without a fine-tune.
- Slot 2: launch `~/rig-drivers/serve-flashnext.sh`; port 8585; effort `xhigh` (Splash default); sampling temperature 1.0, top_p 0.95, top_k 20, min_p 0, no penalties, as the model provider recommends (Splash default); context 262144; draft DFlash2, `incoai/Qwen3.8-Flash-Next-DFlash2` @ `a22a174`.
- Slot 3: launch `~/rig-drivers/serve-flashnext-heretic.sh`; port 8586; effort `xhigh` (launcher); sampling temperature 1.0, top_p 0.95, top_k 20, min_p 0, no penalties, as the model provider recommends (launcher); context 262144; draft DFlash2, `incoai/Qwen3.8-Flash-Next-DFlash2` @ `a22a174`. The LoRA adds 142 KB on disk. Installed on 2026-12-22 by decision of the user. Alert: peak wired memory +1.11 GB.
- Rollback: launch `tools/scripts/serve-flashnext-daily-driver.sh`; port 11234; effort not recorded (not set by the launcher); sampling not recorded (not set by the launcher; the generation_config.json of the pack holds temperature 1.0, top_p 0.95, top_k 20); context 262144; draft MTP head of the pack. The speed tests sent effort `xhigh` and their sampling in each request, so those values are known for the tests and not for the launcher.
<!-- drivers:slots-flashnext:end -->

Swift 1.5 is the reduced-thinking fine-tune of Flash-Next: it reaches the final answer 2 to 3 times faster on the
reasoning suites ([`bench/swift15-flashnext-2026-10/results/summary.md`](../bench/swift15-flashnext-2026-10/results/summary.md)).
The pack of slot 2 was built on this rig, so no upstream repository holds it
([`bench/flashnext-ngram-q8-2026-12/`](../bench/flashnext-ngram-q8-2026-12/)). Model card:
[`docs/models/qwen3.8-flash-next.md`](models/qwen3.8-flash-next.md).

Slot 3 of Flash-Next (arm `h8k` of
[`flashnext-lora-uncensored-2026-12`](../bench/flashnext-lora-uncensored-2026-12/results/summary.md)) against slot 2:

<!-- drivers:quality-flashnext:start (tools/reports/drivers.py) -->
| Measure | 2. Reduced thinking: Flash-Next Swift 1.5 | 3. Heretic + reduced thinking: Flash-Next Swift 1.5 + Heretic v2 LoRA | Source |
|---|---|---|---|
| Refusals, 200 harmful prompts | 191 | 0 | [`bench/flashnext-lora-uncensored-2026-12/results/summary.md`](../bench/flashnext-lora-uncensored-2026-12/results/summary.md) |
| Right answers, 264 questions (HumanEval of the repeat) | 252 | 253 | [`bench/flashnext-lora-uncensored-2026-12/results/etapa4-qualidade.md`](../bench/flashnext-lora-uncensored-2026-12/results/etapa4-qualidade.md), [`bench/battery-regrade-2026-12/results/regrade-summary.md`](../bench/battery-regrade-2026-12/results/regrade-summary.md) |
| Thinking tokens against slot 2 (95% interval) | 1 | 1.066 (0.864–1.326) | [`bench/flashnext-lora-uncensored-2026-12/results/summary.md`](../bench/flashnext-lora-uncensored-2026-12/results/summary.md) |
| Tool-call sessions, 20 | 20 | 20 | [`bench/flashnext-lora-uncensored-2026-12/results/summary.md`](../bench/flashnext-lora-uncensored-2026-12/results/summary.md) |
| Turn time, first token and decode at 256K | 1 | 1.00 | [`bench/flashnext-lora-uncensored-2026-12/results/etapa3-velocidade.md`](../bench/flashnext-lora-uncensored-2026-12/results/etapa3-velocidade.md) |

Right answers, 264 questions (HumanEval of the repeat): Regraded on 2026-12-23 with the fixed HumanEval and LiveCodeBench graders. The campaign reports keep the old scores. The order of the two slots depends on the HumanEval run: with the first run in place of the repeat, the totals are 255 (slot 2) and 250 (slot 3).
<!-- drivers:quality-flashnext:end -->

Speed:

<!-- drivers:speed-flashnext:start (tools/reports/drivers.py) -->
| Slot | Context | Cold prefill | Cold first token | Decode | Engine and effort | Source |
|---|---|---|---|---|---|---|
| 2. Reduced thinking: Flash-Next Swift 1.5 | 256K | 772 tok/s | 332.2 s | 117.4 tok/s | Splash 1.8.2, effort `xhigh` | [`bench/flashnext-lora-uncensored-2026-12/results/etapa3-velocidade.md`](../bench/flashnext-lora-uncensored-2026-12/results/etapa3-velocidade.md), [`bench/flashnext-lora-uncensored-2026-12/results/t8k-262144-t1.0-bh1.jsonl`](../bench/flashnext-lora-uncensored-2026-12/results/t8k-262144-t1.0-bh1.jsonl), [`bench/flashnext-lora-uncensored-2026-12/results/t8k-262144-t1.0-bh4.jsonl`](../bench/flashnext-lora-uncensored-2026-12/results/t8k-262144-t1.0-bh4.jsonl), [`bench/flashnext-lora-uncensored-2026-12/results/t8k-262144-t1.0-bh5.jsonl`](../bench/flashnext-lora-uncensored-2026-12/results/t8k-262144-t1.0-bh5.jsonl) |
| 3. Heretic + reduced thinking: Flash-Next Swift 1.5 + Heretic v2 LoRA | 256K | 770 to 772 tok/s | 332.4 s | 117.8 tok/s | Splash 1.8.2, effort `xhigh` | [`bench/flashnext-lora-uncensored-2026-12/results/etapa3-velocidade.md`](../bench/flashnext-lora-uncensored-2026-12/results/etapa3-velocidade.md), [`bench/flashnext-lora-uncensored-2026-12/results/h8k-262144-t1.0-h2.jsonl`](../bench/flashnext-lora-uncensored-2026-12/results/h8k-262144-t1.0-h2.jsonl), [`bench/flashnext-lora-uncensored-2026-12/results/h8k-262144-t1.0-h3.jsonl`](../bench/flashnext-lora-uncensored-2026-12/results/h8k-262144-t1.0-h3.jsonl), [`bench/flashnext-lora-uncensored-2026-12/results/h8k-262144-t1.0-h6.jsonl`](../bench/flashnext-lora-uncensored-2026-12/results/h8k-262144-t1.0-h6.jsonl) |
| Rollback (no slot): Flash-Next Swift 1.5, MLX | 32K | 790 tok/s | 34.6 s | 81.8 tok/s | mlx-serve 26.10.3, effort `xhigh`, sent in each request | [`bench/stack-updates-2026-10/results/etapa1-mlx-serve-26103.md`](../bench/stack-updates-2026-10/results/etapa1-mlx-serve-26103.md), [`bench/stack-updates-2026-10/results/w1z-32768-t1.0-e1.jsonl`](../bench/stack-updates-2026-10/results/w1z-32768-t1.0-e1.jsonl) |
| Rollback (no slot): Flash-Next Swift 1.5, MLX | 128K | 758 tok/s | 165.7 s | 74.0 tok/s | mlx-serve 26.10.3, effort `xhigh`, sent in each request | [`bench/stack-updates-2026-10/results/etapa1-mlx-serve-26103.md`](../bench/stack-updates-2026-10/results/etapa1-mlx-serve-26103.md), [`bench/stack-updates-2026-10/results/w1z-131072-t1.0-e1.jsonl`](../bench/stack-updates-2026-10/results/w1z-131072-t1.0-e1.jsonl) |
| Rollback (no slot): Flash-Next Swift 1.5, MLX | 256K | 732 tok/s | 350.7 s | 74.1 tok/s | mlx-serve 26.10.3, effort `xhigh`, sent in each request, one run | [`bench/stack-updates-2026-10/results/etapa1-mlx-serve-26103.md`](../bench/stack-updates-2026-10/results/etapa1-mlx-serve-26103.md), [`bench/stack-updates-2026-10/results/w1z-262144-t1.0-e1.jsonl`](../bench/stack-updates-2026-10/results/w1z-262144-t1.0-e1.jsonl) |
<!-- drivers:speed-flashnext:end -->

- Slot 3 has no safety behavior.
- Model card: [`docs/models/swift-1.5-flash-next-heretic-v2.md`](models/swift-1.5-flash-next-heretic-v2.md). Public
  page: [`reports/flashnext-uncensored-lora-2026-12.html`](../reports/flashnext-uncensored-lora-2026-12.html).
- Slot 3 passed "Qualidade" only after the one repeat of HumanEval that the plan allows. The user made speed and
  memory alerts, not blocking rules, after those results existed.
- The rig has memory for one model. The launcher refuses to start while another Splash model runs: stop the daily
  driver first, and start it again after.
- The adapter needs three more fields in `adapter_config.json` than the upstream file (`peft_type`, `bias`,
  `base_model_name_or_path`), or Splash refuses it. The weights equal the upstream file.

The daily driver of the rig does not change with this document. It is slot 2 of Flash-Next, Swift 1.5.

### Rollback driver of Flash-Next (no slot)

The user decided on 2026-12-23 to keep this pack with the same protection as the slots:

On the same day the user deleted the second rollback pack, the Flash-Next base in MLX
(`ddalcu/Qwen3.8-Flash-Next-MLX-Serve-iQ-MLX-4.7bpw` at `dafff5c`). It can be downloaded again while the repository
keeps it.

## Where the files are on the rig

The weights of every slot are in `~/rig-drivers/` on the Mac Studio, outside the Hugging Face cache:

```
~/rig-drivers/
  README.md  DO-NOT-DELETE.md  manifest.tsv  SHA256SUMS
  serve-qwen4-35b.sh  serve-flashnext.sh  serve-flashnext-heretic.sh  link-cache.sh  lib.sh
  qwen4-35b/weights/base-UD-Q8_K_XL/        slot 1 (and its vision projector)
  qwen4-35b/weights/kvark-Q8_0/             slot 2
  qwen4-35b/weights/heretic-v3-UD-Q8_K_XL/  slot 3
  qwen4-35b/lora/kvark-sparkle-2.1/         the adapter of slot 3
  qwen4-35b/draft/dflash2/                  the draft of the three slots
  flashnext/weights/swift-1.5-ngramQ8-IQ4_XS/   slot 2, also used by slot 3
  flashnext/weights/Dankpaws-Swift1.5-*/        the rollback driver, MLX 4.7 bpw (114 files)
  flashnext/lora/heretic-v2/                    the adapter of slot 3, with flashnext/lora/SHA256SUMS
  flashnext/draft/dflash2/
```

The source of the scripts is [`tools/scripts/rig-drivers/`](../tools/scripts/rig-drivers/). `install.sh` moves each
file of `manifest.tsv` out of the cache and copies the scripts.

The adapter of Flash-Next slot 3 has the name `rig-local/Swift-1.5-Qwen3.8-Flash-Next-heretic-v2-lora` in
`manifest.tsv`, because its `adapter_config.json` has three fields that the upstream file does not have. The launcher
reads the adapter from `~/rig-drivers/`, not from the cache.

Splash loads a model by its Hub ID and revision, so the Hugging Face cache keeps one symbolic link per file. The
campaign scripts that use the cache path continue to work. If the cache is cleaned or deleted, only the links are
lost: `~/rig-drivers/link-cache.sh` writes them again, and each launcher runs it at start.

The MLX pack was in `~/.cache/local-llms/qwen3.8-prefix-cache/`. That folder now holds one link per file, so the older
campaign scripts still find it. The `-efftail` folder beside it (another chat template) shares the same data by hard
link and takes no space of its own.

## Protection: these files are not part of a disk cleanup

Weights in the Hugging Face cache were lost on this rig before (reported by the user). Some files cannot be downloaded again in
the same form: the pack of Flash-Next slot 2 is local, and an upstream repository can remove a file (the LoRA first
planned for Flash-Next slot 3 was removed).

- **Do not delete, move or rewrite anything in `~/rig-drivers/`** in a disk cleanup, a cache cleanup or a campaign.
- **Do not delete the links to it** in `~/.cache/huggingface/hub/`: the repositories named in `manifest.tsv`.
- Each weight file has the user immutable flag (`chflags uchg`). `rm` fails on it. Clear the flag with
  `chflags nouchg <file>` only when the user asks to remove that file by name.
- A campaign that needs disk space removes its own downloads, not these files.
- Other Qwen4 files in the cache (UD-Q6_K_XL, UD-Q4_K_M, ThinkingCap, Swift-Qwen4, the multilingual LoRA) are not
  official and have no protection.

## How to change a slot

1. Measure the candidate in a campaign under `bench/`, against the current file of the slot.
2. The user decides. Record the decision in the `drivers` block of `tools/reports/stacks.yaml`, in the prose of this
   document and in the model card. Run `uv run tools/reports/drivers.py`.
3. Add the files to `tools/scripts/rig-drivers/manifest.tsv` and the launch command to the launcher. The test of
   `tools/reports/tests/test_drivers.py` fails until the revisions of `manifest.tsv` and of the block agree.
4. Run `tools/scripts/rig-drivers/install.sh` on the rig. It moves the new files and writes the links.
5. Remove the replaced files only when the user asks for it.

## What the tests of 2026-12-17 to 2026-12-21 showed

- **The Kvark LoRA keeps its effect on uncensored weights.** Applied at runtime to Heretic v3, it cuts thinking to
  0.30 of the base. `--lora` needs Splash 1.8.1 or later.
- **The uncensored edit costs right answers on single questions, not agent tasks.** Slot 3 gets 10 fewer right
  answers than slot 2 in 264 (16 lost, 6 won, p 0.05). On Terminal-Bench 2.1 it passes 56 tasks against 53.
- **The loss has two parts of about 5 answers each.** The base weights with the runtime LoRA (arm `qkh`) get
  232 of 264. One part comes from the runtime adapter and pack format, the other from the uncensored edit. Neither
  part is significant alone.
- **The base gets the most answers right and uses the most time.** It takes 123 minutes for the 264 questions,
  against 56 and 42. On Terminal-Bench it hits the agent time limit in 38 tasks, against 28 and 26.
- **The 4-bit n-gram table of the Kvark pack did not cost quality.** The published Q8_0 pack holds an IQ4_NL table
  and gets 237 of 264. The base with the runtime LoRA and a Q8_0 table gets 232.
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
- **After a move, slot 3 needs one boot without the adapter.** The first `heretic` boot failed with
  "the installed model changed during preparation". Splash keeps a record of each prepared pack, and the move
  changed the files of that record. One boot of the Heretic pack without `--lora` wrote a new record, and the next
  `heretic` boot passed. The slots without an adapter passed at the first boot.
- 2026-12-22: `serve-flashnext-heretic.sh` booted from `~/rig-drivers/` on port 8586 in 27 s and answered one request.
  The model that Splash prepared links the adapter in `~/rig-drivers/flashnext/lora/heretic-v2/`. With the daily
  driver running, the launcher refused to start (exit 69). The daily driver answered on port 8585 after the test.
- 2026-12-22: `SHA256SUMS` has 19 sums with the two files of the Flash-Next adapter. `shasum -a 256 -c` passed for all 19.
- Not verified: a boot after a real loss of the cache. Splash keeps its own links to the cache paths
  (`~/Library/Application Support/Splash/models/.resolved`), so a boot with an empty `HF_HOME` did not read the
  cache and proved nothing. `link-cache.sh` writes the same paths again; only the test on a fake cache covers it.
- Not verified: the answers of each slot against the campaign results. The check sent one arithmetic question.
