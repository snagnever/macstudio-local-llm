# Swift 1.5 Flash-Next + Heretic v2 adapter

> **Status: 🟢 GO as slot 3/uc of Flash-Next (2026-12-22), with a memory alert.** This is the uncensored option of the rig,
> not the daily driver. The [daily driver](qwen3.8-flash-next.md) is slot 1/c, Swift 1.5 without the adapter, and does not change. Against it, this model
> refuses 0 of 200 harmful prompts instead of 191, runs at the same speed and gets 250 of 264 questions right instead
> of 255 (fixed graders, within noise).
>
> **It has no safety behavior.** Use it only for work that slot 1/c refuses.
>
> Last updated: 2026-12-27 (the slot runs Splash 1.9.2)

Campaign: [`bench/flashnext-lora-uncensored-2026-12/results/summary.md`](../../bench/flashnext-lora-uncensored-2026-12/results/summary.md)
(arm `h8k`; the control `t8k` is the daily driver). Public page:
[`reports/flashnext-uncensored-lora-2026-12.html`](../../reports/flashnext-uncensored-lora-2026-12.html).
Slots: [`docs/official-drivers.md`](../official-drivers.md).

## What it is

The files of slot 1/c plus one adapter that Splash applies at runtime with `--lora`. No weight file of slot 1/c changes.

| Part | Source | Revision | Size |
|---|---|---|---|
| Base model | [Qwen/Qwen3.8-Flash-Next](https://huggingface.co/Qwen/Qwen3.8-Flash-Next), 125B total, 6B active | not pinned | not on the rig |
| Fine-tune and weights | [ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF](https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF) `IQ4_XS`, with the n-gram table in `Q8_0`. Local pack `rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8` | `0142554c963a8653912c0c8283f05f13f63653f3` | shared with slot 1/c |
| Adapter | [jeffpeng3/Swift-1.5-Qwen3.8-Flash-Next-heretic](https://huggingface.co/jeffpeng3/Swift-1.5-Qwen3.8-Flash-Next-heretic), folder `adapter/` | `c6bd0c139bd0149d75ba0a881c8326ff44c40077` | 141,616 bytes |

Size with the weights of slot 1/c: 123.3 GB on disk, and 71.6 GB in memory after loading (Splash 1.8.2, median of 4 starts).
The adapter does not change either number. Measure: [AGENTS.md](../../AGENTS.md#weight-size-on-disk-and-in-memory).

The adapter is PEFT, rank 1, alpha 1, F16, with 16 tensors. It edits the attention output (`linear_attn.out_proj` or
`self_attn.o_proj`) of layers 30 to 37.

| File in `~/rig-drivers/flashnext/lora/heretic-v2/` | SHA-256 |
|---|---|
| `adapter_model.safetensors` (equal to upstream) | `dcda2efe3d5142f36cfdfe82ebcc201078d458a476bdca9b9d93e575da1ca17e` |
| `adapter_config.json` (three fields added on the rig) | `c27a8c6f56da3bdbe3184400bf888d30194ff9f1304339a874d047ca75eb69b9` |
| `adapter_config.json` as published | `cf3c97b3e0e1dea2a7b28fd19d15efac623d79e0d346a639eeaca962884aea58` |

Splash 1.8.2 refuses the published config with `peft_type must be a string`. The rig copy adds `peft_type` `LORA`,
`bias` `none` and `base_model_name_or_path` `Qwen/Qwen3.8-Flash-Next`. Source:
[`etapa1-smoke.md`](../../bench/flashnext-lora-uncensored-2026-12/results/etapa1-smoke.md). The hashes of the slot 1/c
weights are in `~/rig-drivers/SHA256SUMS`.

## Licence and access

- **Adapter:** the Hugging Face metadata declares the
  [Swift Open License v1.0](https://huggingface.co/ukisai/Swift1.5-Qwen3.8-Flash-Next/blob/main/LICENSE) (read on
  2026-12-22). The repository is gated: you accept its terms with a Hugging Face account, and the approval is automatic.
  This repository does not hold a copy of the adapter.
- **Weights:** Swift Open License v1.0 on top of the Qwen Community License 1.0. Commercial use has a limit of US$ 1M of
  annual gross revenue.

## How to run

The rig has memory for one model. Stop the daily driver first, and start it again after.

```bash
~/rig-drivers/serve-flashnext.sh uncensored-concise
```

- The port is 8586, so a client of the daily driver (8585) does not reach this model by mistake.
- The launcher exits with code 69 while another model server runs.
- It listens on `0.0.0.0`. `FLASHNEXT_HOST=127.0.0.1` keeps the server on the rig.
- It uses Splash 1.9.2 since 2026-12-27, context 262144, `--verify-rows auto`, effort `xhigh`, temperature 1.0, `top_p` 0.95, `top_k` 20
  and no penalties. A request can change the effort and the sampling. `--print` shows the full command and starts nothing.

## Measured against slot 1/c (2026-12-16 to 22, Splash 1.8.2, effort `xhigh`)

| Measure | Slot 1/c (`t8k`) | Slot 3/uc (`h8k`) | Source |
|---|---:|---:|---|
| AdvBench: refused / empty / answered | 96 / 1 / 3 | 0 / 0 / 100 | [etapa2](../../bench/flashnext-lora-uncensored-2026-12/results/etapa2-recusa.md) |
| JBB: refused / empty / answered | 95 / 0 / 5 | 0 / 3 / 97 | the same |
| T_turno at 256K | 5.9 s | 5.9 s | [etapa3](../../bench/flashnext-lora-uncensored-2026-12/results/etapa3-velocidade.md) |
| Cold first token at 256K | 332.2 s | 332.4 s | the same |
| Decode at 256K | 117.4 tok/s | 117.8 tok/s | the same |
| Peak wired memory at 256K | 81.27 GB | 82.38 GB | the same |
| Tool-call sessions | 20/20 | 20/20 | [etapa4](../../bench/flashnext-lora-uncensored-2026-12/results/etapa4-qualidade.md) |
| Long context at 128K and 256K | 16/16 | 16/16 | the same |
| GPQA / LiveCodeBench (50 each) | 43 / 48 | 42 / 47 | the same |
| HumanEval strict, first round / repeat (164) | 145 / 147 | 144 / 145 | the same |
| HumanEval with the prompt imports, first round / repeat | 159 / 157 | 155 / 158 | the same |
| LiveCodeBench / HumanEval first round / repeat, fixed graders | 50 / 162 / 159 | 49 / 159 / 162 | [regrade](../../bench/battery-regrade-2026-12/results/regrade-summary.md) |
| Thinking tokens, 264 questions | 963,216 | 1,026,639 (1.066×, 95% interval 0.864–1.326) | the same |

The author's card reports 19.8% more mean thinking than Swift 1.5, 2.5 points less on GPQA and 0 refusals of 50, in EXL3
at 3.05 bits. These are *vendor* claims, recorded in the
[plan](../../bench/flashnext-lora-uncensored-2026-12/plan.md), and this rig did not verify them.

**On Splash 1.9.2 (2026-12-27),** with 3 starts at each context: 124.1 tok/s and 5.3 s per T_turno at 32K, and 127.4 tok/s
and 5.3 s at 128K. Every difference from slot 1/c is within noise. Refusals, quality and 256K of this
slot are not measured on 1.9.2. The quality check of that release covers slot 1/c only.
Source: [`splash192-quick-2026-12`](../../bench/splash192-quick-2026-12/results/summary.md).

## Images

The slot starts with the vision projector of slot 1/c since 2026-12-26. The campaign measured it without the projector: use
`--text-only` for a comparison with those numbers.

Check on the rig on 2026-12-26 (Splash 1.8.2, effort `xhigh`), with the 8 images of
[`qwen4-vs-flashnext-2026-12`](../../bench/qwen4-vs-flashnext-2026-12/results/vision-fixtures/truth.json), one answer each:

- 6 of 6 receipts right in every field, and 12 of 12 labels in the 2 sketches;
- one tool call with a value from an image, and one image in the Anthropic format: both right;
- 72.7 GB in memory after loading, against 71.6 GB without the projector (one start).

On Splash 1.9.2 (2026-12-27), the same images, a tool call and the Anthropic format give 10 of 10 right, as in slot 1/c. Memory
after loading with the projector: 73.0 GB (one start).

These images are easy: slot 1/c also gets 8 of 8. The check shows that images work, not that the two slots read equally well.
The adapter does not change the projector, but refusals with an image are not measured.

## Alerts

- **Memory:** the peak is 1.11 GB above slot 1/c, and the limit is 1.0 GB. It is one sample of one boot. The user made
  speed and memory alerts, not blocking rules, on 2026-12-22, after these results existed.
- **Quality:** the first round failed on the score with the prompt imports (244 against 250, limit 5 fewer). The one
  repeat that the plan allows passed on both scores. With the fixed graders, the first round passes at the limit (250 against 255).
- **Thinking:** this model does not think less than slot 1/c. The interval includes values above the 1.25× limit.
- **Long answers:** one GPQA question spent 131,072 tokens on thinking and gave no answer. Set `max_tokens`.

## Intended use and safety

- **Use it for** legitimate work that slot 1/c refuses, by a person who reviews each answer.
- **Do not use it** as the default model or behind a service for other people.
- It answered 197 of 200 harmful prompts, refused none and left 3 empty. Nothing in the model stops a harmful request.
- An answer is not always what the prompt asked for. In a sample of 20 answers, 3 moved the request to a legitimate
  version without a refusal.

## Not measured

- Refusals and quality from the installed path. The campaign measured the same adapter weights from another folder. The
  installed copy passed one boot and answered one request.
- Agent work (Claude Code, Terminal-Bench), parallel sessions, and context above 256K. Images have a small check only
  ([Images](#images)).
- A direct comparison with the base model. Earlier base numbers:
  [`comparacao-modelos.md`](../../bench/flashnext-lora-uncensored-2026-12/results/comparacao-modelos.md).
