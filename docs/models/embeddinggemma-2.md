# EmbeddingGemma 2

> **Status: 🟢 ACTIVE**, the embedding model of the rig. The router name is `embed`.
> Last updated: 2026-12-25

## At a glance (official)

| Field | Value | Source |
|---|---|---|
| Vendor / base model | [google/embeddinggemma-2](https://huggingface.co/google/embeddinggemma-2) | HF card |
| Parameters | 740M in total, 270M for text; 24 layers | HF card |
| Embedding dimensions | 768. For 512, 256 or 128, keep the first values and normalize again | HF card |
| Native context | 8,192 tokens | HF card |
| License | Apache 2.0, with the Gemma Prohibited Use Policy | HF card |

## Variant on this rig

| API id | Source repo | Quant | Disk | In memory after load | Runtime |
|---|---|---|---|---|---|
| `embeddinggemma-2` | `ggml-org/embeddinggemma-2-GGUF` @ `6ea3e3a309d1`, text part only | GGUF Q8_0 | 0.31 GB | 1.57 GB | llama-server b11609, port 8589 |

The launcher and the service are `serve-embed.sh` and `embed-service.sh` in
[tools/scripts/rig-drivers](../../tools/scripts/rig-drivers/README.md#embedding-service).

## Use

- Address: the router, `http://mac-studio:4000/v1/embeddings`, model `embed`.
- **The app writes a prefix before each text.** The server adds none, and a text without it gives worse results:

  | Text | Prefix |
  |---|---|
  | Document of an index | `title: none \| text: ` (or the real title in place of `none`) |
  | Question | `task: search result \| query: ` |
  | Question about code | `task: code retrieval \| query: ` |

- **An index belongs to one model.** The vectors have 768 dimensions, the same as nomic-embed-text-v1.5, so an app reports no
  error when it mixes the two. Build again each index that nomic made.
- A text above 8,192 tokens gives an error. The app must divide it.
- **Index in batch while the driver is idle.** A batch without a pause takes 48% of the decode speed of Flash-Next. Two
  questions per second take 3.5%.

## Measured on this rig

[bench/embed-model-2026-12](../../bench/embed-model-2026-12/results/summary.md), nDCG@10 by exact search:

| Model | Portuguese | English | Code | Mean | Batch, tokens/s | One question, p95 |
|---|---:|---:|---:|---:|---:|---:|
| **EmbeddingGemma 2, Q8_0** | 0.605 | 0.746 | 0.478 | **0.610** | 22,207 | 9.9 ms |
| nomic-embed-text-v1.5, Q4_K_M | 0.435 | 0.656 | 0.242 | 0.444 | 34,061 | 5.1 ms |

The gain over nomic is likely real in the three groups. The summary has the intervals.

**Neural Engine:** a Core ML package of the same model indexes beside the driver with no measurable loss of decode speed.
The user chose llama-server only (2026-12-25), when the only known server was the test server of that campaign.
[ANERun](https://github.com/junmo-kim/ANERun) serves the same package on `/v1/embeddings`, and it was not tested here.

## History

- **2026-12-25** — replaces nomic-embed-text-v1.5 behind the name `embed`.
