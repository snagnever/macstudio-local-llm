# A fast embedding model for the `embed` route: results (2026-12-25)

**Decision by the fixed rule: EmbeddingGemma 2 (270M, text only, GGUF Q8_0) on `llama-server` b11609.** It has the best mean score,
passes every limit, and costs the driver 3.5% of decode speed at 2 questions per second. Batch indexing takes 48% of the decode
speed, so the rule says: index only while the driver is idle. The user chose this model and engine for the service
([launcher](../../../tools/scripts/rig-drivers/README.md#embedding-service)).

**Second test, by its own fixed rule: the Neural Engine can index beside the driver.** Batch indexing there costs the driver no
measurable decode speed. It does not replace `llama-server`, because its batch speed is 0.77 times as high. See
[Neural Engine](#neural-engine-embeddinggemma-2-only).

Thinking effort does not apply to embedding models. The driver, Flash-Next Swift 1.5, ran in the background and answered as
`flashnext-concise` at temperature 0. The requests sent no effort; the server lists `xhigh` as its default. All numbers are from the Mac Studio (M4 Max, 128 GB). The rules are in
[plan.md](../plan.md).

## Models, all on llama-server b11609

nDCG@10 by exact search. The mean gives the three groups the same weight.

| Model | Quant | Portuguese | English | Code | Mean | Batch, tokens/s | Batch, texts/s | p95, one question | Peak footprint | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **EmbeddingGemma 2** | Q8_0 | 0.605 | 0.746 | 0.478 | **0.610** | 22,207 | 88.6 | 9.9 ms | 0.33 GB | passes, **winner** |
| Harrier v1 0.6B | Q8_0 | 0.633 | 0.744 | 0.375 | 0.584 | 11,395 | 40.1 | 11.0 ms | 1.20 GB | passes |
| Qwen3-Embedding 0.6B | Q8_0 | 0.602 | 0.678 | 0.369 | 0.549 | 11,375 | 40.0 | 11.2 ms | 1.20 GB | passes; not tested beside the driver |
| Granite 311M r2 | Q8_0 | 0.598 | 0.659 | 0.329 | 0.529 | 29,049 | 119.1 | 4.7 ms | 0.33 GB | **fails in English** |
| nomic v1.5 (reference) | Q4_K_M | 0.435 | 0.656 | 0.242 | 0.444 | 34,061 | 98.5 | 5.1 ms | 0.27 GB | reference |

Difference from nomic, with the 95% interval of a paired bootstrap over the questions:

| Model | Portuguese (must be above 0) | English (lower end above −0.02) | Code (lower end above −0.02) |
|---|---:|---:|---:|
| EmbeddingGemma 2 | +0.170 (+0.131 to +0.209) | +0.090 (+0.040 to +0.141) | +0.236 (+0.202 to +0.270) |
| Harrier v1 0.6B | +0.197 (+0.155 to +0.239) | +0.087 (+0.049 to +0.127) | +0.134 (+0.103 to +0.165) |
| Qwen3-Embedding 0.6B | +0.167 (+0.130 to +0.202) | +0.021 (−0.016 to +0.060) | +0.127 (+0.097 to +0.157) |
| Granite 311M r2 | +0.163 (+0.123 to +0.204) | +0.003 (**−0.038** to +0.043) | +0.088 (+0.058 to +0.116) |

- **The winner against the second:** EmbeddingGemma 2 leads Harrier by +0.026 (+0.004 to +0.048), likely real. The lead comes from
  code. In Portuguese, Harrier has the higher score (0.633 against 0.605).
- Granite in English is "not enough data", not "worse than nomic": the interval includes 0 and is wider than the limit.

## Limits, winner on llama-server

| Item | Limit | Measured | |
|---|---|---:|---|
| Quality against nomic | see above | all three groups | passes |
| p95 of one question, driver idle | ≤ 50 ms | 9.9 ms | passes |
| p95 of one question, driver generating | ≤ 200 ms | 77 ms | passes |
| Batch | ≥ 5,000 tokens/s | 22,207 | passes |
| Peak memory of the process | ≤ 2 GB | 0.33 GB footprint; 1.57 GB wired after load | passes with both measures |
| Driver decode, embedding idle | loss ≤ 3% | 1.0% (−0.3% to 3.9%) | passes, within noise |
| Driver decode, 2 questions/s | loss ≤ 5% | 3.5% (0.4% to 5.1%) | passes; a small loss is likely real |
| Driver first token, 2 questions/s | ≤ 10% slower | 0.5% slower | passes |

## Effect on the driver

A new prompt of 7,265 tokens and 512 tokens of answer, 8 repetitions per condition in alternating order. The value is the median ratio
to the same repetition without an embedding server, with the 95% interval. The driver alone does 95 to 98 tokens/s.

| Embedding server (EmbeddingGemma 2 when no model is named) | Idle | 2 questions/s | Batch without a pause | Batch speed beside the driver |
|---|---:|---:|---:|---:|
| llama-server b11609 | 0.990 (0.961–1.003) | 0.965 (0.949–0.996) | **0.522** (0.507–0.543) | 44.5 texts/s |
| LM Studio 0.4.24 | 1.015 (0.968–1.043) | 1.008 (0.956–1.021) | 0.774 (0.751–0.785) | 24.7 texts/s |
| mlx-serve 26.10.3 | 0.993 (0.973–1.028) | 1.004 (0.981–1.018) | 0.359 (0.340–0.365) | 66.1 texts/s |
| mlx-serve 26.12.6, embedding options | 1.006 (0.982–1.041) | 1.019 (0.988–1.042) | 0.354 (0.348–0.361) | 66.2 texts/s |
| Harrier v1 0.6B on llama-server | 1.014 (0.974–1.036) | 1.019 (0.978–1.034) | 0.293 (0.285–0.302) | 26.5 texts/s |

The losses in batch are likely real. The idle and 2 questions/s columns are within noise, except llama-server at 2 questions/s. The
driver slows down more when the embedding engine is faster, because both use the GPU. With 2 questions/s, the p95
of a question is 59 to 84 ms on every server, below the limit of 200 ms.

## Engines, EmbeddingGemma 2 only

LM Studio ran the same GGUF. mlx-serve ran the bf16 MLX weights. Batches have 32 texts, and tokens/s needs the counts that LM Studio
does not report, so compare texts/s.

| Engine | Batch, texts/s | Against llama-server | p95, one question | Peak footprint | Mean nDCG@10 | Verdict |
|---|---:|---:|---:|---:|---:|---|
| **llama-server b11609** | 88.6 and 88.8 | 1 | 9.9 and 9.6 ms | 0.33 GB | 0.610 | **stays** |
| LM Studio 0.4.24 (llama.cpp engine 2.90.0) | 63.6 and 63.5 | 0.72 | 12.8 and 10.3 ms | 1.5 GB | 0.609 | no tie: batch speed below 90% |
| mlx-serve 26.10.3 | 106.6 | 1.20 | 6.3 ms | **11 GB** | 0.613 | fails: memory, and speed below 1.5 times |
| mlx-serve 26.12.6 | 107.5 | 1.21 | 10.0 ms | **3.4 GB** | not measured | fails: same two reasons |
| mlx-serve 26.12.6, embedding options | 107.9 | 1.22 | 10.2 ms | **3.1 GB** | 0.613 | fails: same two reasons |

- **Quality does not separate the engines.** mlx-serve minus llama-server is +0.004 (−0.005 to +0.012); llama-server minus LM Studio is
  +0.001 (−0.007 to +0.008).
- **LM Studio:** `lms load --parallel 4` and `8` change nothing (63.6 and 63.5 texts/s). The first p95 (12.8 ms) misses the limit of the
  tie, and the second (10.3 ms) meets it. The batch speed decides in both cases.
- **The memory of mlx-serve is a reserve of free buffers.** MLX keeps the buffers of finished batches, and mlx-serve allows 1/16 of the
  RAM, at most 8 GB. With `MLX_SERVE_CACHE_LIMIT` at 2 GB the peak is 4.7 GB, and at 512 MB it is 3.2 GB, with no clear loss of speed
  (104.8 and 105.0 texts/s). Version 26.12.6 empties the reserve after each request.
- **The embedding options** of 26.12.6 are `--no-vision --no-pld --warmup-full --embedding-max-length 8192`. They save 0.3 GB and do not
  change the speed. The user asked for this version during the campaign.
- **Batches of 64 texts** do not help: 103.4 texts/s on mlx-serve 26.12.6 (peak 4.7 GB) and 88.9 on llama-server.
- **Slots of llama-server:** 1, 4 and 8 slots give 63.2, 88.6 and 90.8 texts/s. Keep 4; the gain of 8 is 2.5% with one run each.
- The quality step is a longer speed test (52,447 texts, sorted by length): mlx-serve 26.12.6 299 s, mlx-serve 26.10.3 302 s,
  llama-server 390 s, LM Studio 652 s.

## Neural Engine, EmbeddingGemma 2 only

The arm `gemma2@ane` runs a Core ML package (fp16) with a test server of this campaign: `scripts/ane_server.py` and
`scripts/ane_worker.swift`, 315 lines. The rule is in the [plan](../plan.md) and was committed before the first load.

| # | Item | Limit | Neural Engine | llama-server | |
|---|---|---|---:|---:|---|
| 1 | Self-test, cosine | ≥ 0.999 | 0.99997, lowest of 13 functions | | passes |
| 2 | Mean nDCG@10 against llama-server | lower end above −0.02 | 0.606: −0.003 (−0.011 to +0.004) | 0.610 | passes |
| 3 | p95 of one question, driver idle | ≤ 50 ms | 4.3 and 4.0 ms | 9.4 and 9.5 ms | passes |
| 3 | Batch, driver idle | ≥ 5,000 tokens/s | 17,208 and 17,209 | 22,316 and 22,312 | passes |
| 4 | Peak memory | ≤ 2 GB | 1,950 MB: 837 footprint + 1,113 Neural Engine | see [Size](#size-of-the-weights) | passes, **by a small margin** |
| 5 | Driver decode, embedding idle | loss ≤ 3% | none: ×1.001 (0.951–1.026) | ×0.990 | passes, within noise |
| 5 | Driver decode, 2 questions/s | loss ≤ 5% | 0.9%: ×0.991 (0.961–1.029) | ×0.965 | passes, within noise |
| 5 | Driver first token, 2 questions/s | ≤ 10% slower | no change | 0.5% slower | passes |
| 5 | p95 of one question, driver generating | ≤ 200 ms | 13 ms | 77 ms | passes |
| 6 | Driver decode, batch without a pause | loss ≤ 5% | **none: ×1.005 (0.969–1.013)** | ×0.522 | passes, within noise |
| 6 | Driver first token, batch without a pause | ≤ 10% slower | 0.1% slower | 14% slower | passes |

- **"Index beside the driver" passes.** The batch beside the driver does 17,250 tokens/s (68.8 texts/s), the same as with the driver
  idle. llama-server falls from 89 to 44.5 texts/s there.
- **"Replace llama-server" fails.** It needs 1.5 times the batch speed of llama-server, and the Neural Engine has 0.77 times.
- **The memory limit holds only with the functions of up to 512 tokens.** The package has one function per input size. The worker alone
  peaks at 1.6 GB with the functions of up to 512 tokens, 2.7 GB up to 1,280, 3.0 GB up to 2,048 and 4.0 GB with all 13. The Python part
  of the server comes on top. A service within 2 GB must split longer texts. The quality step loaded the larger functions when a text
  needed them, so that both arms read the same text.
- Memory uses the MB of the macOS `footprint` tool, where 2 GB is 2,048 MB. The 1,950 MB add the peak of each part, and the peaks may not
  coincide. After 90 seconds without a request, 446 MB of footprint and 14 MB of the Neural Engine remain.
- **The vectors of the two engines are nearly equal:** on 50 texts, the median cosine is 0.99991 and the minimum 0.99982. So an index
  of one engine should serve the questions of the other. No search with mixed engines was run.
- **The work runs on the Neural Engine.** `MLComputePlan` puts every operation of the 4 functions checked (64, 256, 512 and 2,048
  tokens) there.
- **The first load compiles each function.** The nine largest took 11 minutes, in three processes at a time. With the result in the
  cache, the server starts in 7 seconds. The model card says that a macOS update or another worker binary starts the compilation again.
- Both verdicts need a server for the Neural Engine, so the user decides. **Correction of 2026-12-26:** this summary said that the
  repository would have to maintain that server. [ANERun](https://github.com/junmo-kim/ANERun), by the author of the package, already
  serves the same package on `/v1/embeddings` with macOS 15 or later. It was not tested here; the plan of
  that test is [embed-anerun-2026-12](../../embed-anerun-2026-12/plan.md).

## Size of the weights

"In memory" is the growth of wired memory during the load, median of 3 loads. "Footprint" is what macOS assigns to the process. On
llama-server the footprint leaves out most of the memory of the GPU, so read both.

| Model and pack | Engine | On disk | In memory | Footprint after load |
|---|---|---:|---:|---:|
| EmbeddingGemma 2, Q8_0 | llama-server b11609 | 0.31 GB | 1.57 GB | 0.27 GB |
| EmbeddingGemma 2, Q8_0 | LM Studio 0.4.24 | 0.31 GB | 1.71 GB | 0.87 GB, all processes |
| EmbeddingGemma 2, bf16 with image and audio | mlx-serve 26.10.3 | 1.49 GB | 1.09 GB | 1.35 GB |
| EmbeddingGemma 2, bf16 with image and audio | mlx-serve 26.12.6, `--no-vision` | 1.49 GB | 0.75 GB | 0.81 GB |
| EmbeddingGemma 2, fp16 Core ML | test server, Neural Engine | 0.69 GB | not measured the same way; 1.11 GB of Neural Engine memory at the peak | 0.54 GB |
| Harrier v1 0.6B, Q8_0 | llama-server b11609 | 0.64 GB | 2.35 GB | 1.15 GB |
| Qwen3-Embedding 0.6B, Q8_0 | llama-server b11609 | 0.64 GB | 2.35 GB | 1.15 GB |
| Granite 311M r2, Q8_0 | llama-server b11609 | 0.35 GB | 0.79 GB | 0.27 GB |
| nomic v1.5, Q4_K_M | llama-server b11609 | 0.08 GB | 0.37 GB | 0.21 GB |

The memory limit uses the footprint, as the plan says. With wired memory, Harrier and Qwen3-Embedding would pass 2 GB.

## Published and measured scores

Only CosQA is the same test. The published scores ([MTEB results](https://github.com/embeddings-benchmark/results), read on 2026-12-25)
use weights that are not quantized.

| CosQA, nDCG@10 | EmbeddingGemma 2 | Harrier | Qwen3-Embedding | Granite | nomic |
|---|---:|---:|---:|---:|---:|
| Published | 0.513 | 0.398 | 0.365 | 0.354 | 0.261 |
| Measured here | 0.478 | 0.375 | 0.369 | 0.329 | 0.242 |

EmbeddingGemma 2 leads in both. Its measured score is 0.035 lower, and bf16 on mlx-serve gives 0.488, so the quantization does not
explain most of the gap. The cause was not investigated.

## Noise and number of comparisons

- Quality: 12 differences from nomic decide the limits, 1 decides the winner, and 2 compare the engines.
  With this many, one interval near a limit can be chance: Qwen3-Embedding in English and Granite in English are the two close cases.
- **CosQA has noise of its own.** Its 20,604 documents hold 6,267 different texts, and the right answer of 426 of the 500 questions has
  identical copies that do not count as right. Every other engine gives a different score than llama-server on 283 to 295 of the
  500 questions. The order of the copies is the probable cause; it was not tested alone. Do not read a difference of 0.01 as real.
- Neural Engine: one comparison of quality decides. Portuguese is +0.002 (−0.002 to +0.007), English +0.000 (−0.001 to +0.001), code
  −0.012 (−0.034 to +0.010).
- Batch speed: two runs of the same setup differ by 0.2%. Other setups ran once, so their noise is not measured.
- p95 of one question: two runs of LM Studio gave 12.8 and 10.3 ms. Do not read a difference of 2 ms as real.
- Driver: 8 pairs per condition, 4 limits per arm. An idle server cannot speed the driver up, so ratios up to 1.02 show the noise.

## Events, and what was not measured

- **The driver restarted once.** Between 22:03:50 and 22:04:22 another session, with the approval of the user, replaced process 21203
  with 45826 (same weights and slot, empty cache). Only the driver step of mlx-serve 26.12.6 ran after that. Each ratio compares the same
  repetition of one step, so no ratio mixes the two processes.
- **LM Studio updated itself at its first start**: the llama.cpp engine from 2.37.0 to 2.90.0, and MLX 1.16.1 beside 1.11.0. That was
  about 0.29 GB. With mlx-serve 26.12.6 (0.14 GB, at the request of the user), the downloads reached about 3.9 GB, above the 3.5 GB of the
  plan.
- **LM Studio did not quit on request**, also not on SIGTERM. It was ended with SIGKILL, with no model loaded and the server stopped. Its
  server configuration is back to the original.
- **mlx-serve 26.10.3 passed 4 GB**, where the stop rule ends a candidate. Its queue had already run the quality and driver steps, and the
  records are kept. No other stop rule fired: swap stayed at 247 MB, the driver gave no error, and the rig time was 2 h 08 min with the pause.
- LM Studio logs that the last token of the texts is not the separator. The scores of 7 sets are the same as on llama-server; CosQA is
  0.475 against 0.478. The cause was not investigated.
- A first trial of the speed step ran without `--cache-ram 0` and does not count: Harrier and Qwen3-Embedding reached 11 GB
  ([plan](../plan.md)).
- Script changes during the run: a count of requests from other clients to the driver (0 in all 192 records), the `loaded` step, the
  `--batch` option, and the arms for `--parallel`, the buffer reserve and mlx-serve 26.12.6.
- Not measured: Qwen3-Embedding beside the driver, oMLX (it was only for Granite), quality of mlx-serve 26.12.6 without the embedding
  options, clients in parallel, and dimensions below 768.
- Not measured on the Neural Engine: questions during a batch on the same server, a search with mixed engines, power, and the package of
  FluidInference. The test took about 25 minutes of rig time and 0.69 GB of download, and swap stayed at 247 MB.

## Full stack

| Model | Maker and license | Parameters | Layers | Dimensions | Native context | Weights and revision | Quantization | Engine |
|---|---|---|---|---|---|---|---|---|
| EmbeddingGemma 2, text part | Google, Apache 2.0 | 270M | 24 | 768 | 8,192 | Base, `ggml-org/embeddinggemma-2-GGUF` @ `6ea3e3a309d1` | GGUF Q8_0 | llama-server b11609 (`fcac19079`); LM Studio 0.4.24+1, llama.cpp engine 2.90.0 |
| EmbeddingGemma 2, with image and audio | Google, Apache 2.0 | 740M, 270M for text | 24 for text | 768 | 8,192 | Base, `mlx-community/embeddinggemma-2-bf16` @ `1a4ffddb7905` | bf16 | mlx-serve 26.10.3 and 26.12.6 |
| EmbeddingGemma 2, text part | Google, Apache 2.0 | 270M | 24 | 768 | 8,192 | Base, `junmo-k/embeddinggemma-2-ane` @ `97558c0a567b` | fp16, token table bf16 | Core ML of macOS 26.6.2 on the Neural Engine, `scripts/ane_server.py` |
| Harrier v1 0.6B | Microsoft, MIT | 596M | 28 | 1,024 | 32,768 | Base, `mradermacher/harrier-oss-v1-0.6b-GGUF` @ `d79decec1ab9` | GGUF Q8_0 | llama-server b11609 |
| Qwen3-Embedding 0.6B | Qwen, Apache 2.0 | 596M | 28 | 1,024 | 32,768 | Base, `Qwen/Qwen3-Embedding-0.6B-GGUF` @ `370f27d7550e` | GGUF Q8_0 | llama-server b11609 |
| Granite Embedding 311M multilingual r2 | IBM, Apache 2.0 | 312M | 22 | 768 | 32,768 | Base, `mykor/granite-embedding-311m-multilingual-r2-GGUF` @ `4413a1d4c63e` | GGUF Q8_0 | llama-server b11609 |
| nomic-embed-text v1.5 | Nomic, Apache 2.0 | 137M | 12 | 768 | 2,048 | Base, the SHA-256 is the one of `nomic-ai/nomic-embed-text-v1.5-GGUF` @ `0188c9bf4097` | GGUF Q4_K_M | llama-server b11609 |
| Qwen3.8-Flash-Next, the driver in the background | Qwen, Qwen Community 1.0 | 125B, 6B active | 48 | does not apply | 262K | Swift 1.5 fine-tune, `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF` @ `0142554` | GGUF IQ4_XS, n-gram table Q8_0 (local pack), 123.3 GB on disk, 71.6 GB in memory | Splash 1.8.2 |

- The embedding models have no experts, adapter, draft or thinking effort. Disk and memory are in [Size of the weights](#size-of-the-weights).
- The driver has 512 experts (10 + 1 active) and a 51B n-gram embedding. These values and its sizes come from `tools/reports/stacks.yaml`.
- Context in the test: 8,192 tokens, and 2,048 for nomic. Pooling and prefixes are in the [plan](../plan.md).
- llama-server: `--embedding --pooling <mean|last|cls> -c 8192 -b 8192 -ub 8192 --parallel 4 --kv-unified --cache-ram 0`.
- Machine: Mac Studio, M4 Max, 128 GB, macOS 26.6.2. Client: Python with numpy on the same machine, over HTTP on localhost.
- Records: [check](check.jsonl), [quality](quality.jsonl), [speed](speed.jsonl), [loaded](loaded.jsonl), [driver](driver.jsonl),
  [ane-selftest](ane-selftest.jsonl), [ane-memory](ane-memory.jsonl) and [cosine](cosine.jsonl).
  `scripts/summarize.py` writes the tables from them.
