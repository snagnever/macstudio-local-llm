# Qwen4-35B-A3B no MacBook: runtime, quant e parâmetros (2026-12-08)

O melhor caminho no MacBook (cliente) é o **llama.cpp com a tabela n-gram (engram) no SSD**. Num MacBook de 24 GB, o build com mais qualidade por GB é o **ISTA-DASLab GSQ-RCO `IQ3_XXS`** com a tabela em BF16. Num MacBook de 32 GB, é o **Unsloth `UD-Q4_K_XL`**, ou o **oMLX `oQ4e` com offload** se a visão em MLX for necessária. Nenhum número desta nota foi medido num MacBook. O rig deu NO-GO para o Qwen4 como driver ([card](../docs/models/qwen4-35b-a3b.md)); esta nota trata do MacBook como nó leve ou de uso offline.

**Procedência.** Buscas de 08/12 na web: o guia da Unsloth para o Qwen4, o card do `ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF`, o teste do Flavio Copes num M4 Pro de 48 GB, a matéria da Unite.AI e a nota [`rig-stack-updates-20261204.md`](rig-stack-updates-20261204.md). As marcas seguem as notas anteriores: **fabricante** é o autor do modelo, **terceiro** cobre release, card no HF e blog, e **medido-no-rig** vem das campanhas deste repo. Nenhum teste rodou para esta nota.

**Memória do MacBook não confirmada.** O `AGENTS.md` e as notas antigas divergem (M4 32 GB ou M5 Pro 24 GB). Confirmar com `sysctl hw.memsize` antes de baixar um quant.

## A tabela n-gram muda a conta de memória

- O modelo tem 35B no MoE, 20B na tabela n-gram e 2B no MTP. A tabela lê poucas linhas por token, então pode ficar no SSD via mmap [terceiro].
- No llama.cpp: `--load-mode mmap --lazy-mode on -ot per_layer_token_embd=CPU` [terceiro, Unsloth].
- Com a tabela no SSD, ela não ocupa RAM. Usar a tabela de maior precisão: com o `UD-Q4_K_XL`, a KLD média é 0.0352 com a tabela em BF16 (40.96 GB) ou Q8_0 (21.76 GB), contra 0.0375 em IQ4_NL (11.52 GB) [terceiro, Unsloth]. `--ple <arquivo>` troca a tabela sem trocar o quant.
- O KV cache cresce pouco: ~20 KiB/token, ~2.7 GB a 128K (nota de 04/12 e relatório de pesquisa). Não há ganho em quantizar o KV.

## Quants

Tamanho = shard do modelo, com a tabela n-gram no SSD.

| Build | Tamanho | Qualidade publicada | Alvo |
|---|---:|---|---|
| ISTA GSQ-RCO `IQ2_S` | 13.39 GB | 95.3% de recuperação vs BF16 | 24 GB com contexto longo |
| **ISTA GSQ-RCO `IQ3_XXS`** | **15.54 GB** | **100.2% de recuperação** (DeepSWE 63.7 vs 62.8 do BF16) | **24 GB** |
| ISTA GSQ-RCO `IQ3_S` | 16.61 GB | 98.4% | 24 GB |
| Unsloth `UD-IQ3_XXS` | ~17.2 GB | KLD 0.0760; −0.5 pt de acurácia | 18 GB, contexto curto |
| Unsloth `UD-IQ4_XS` | ~20.5 GB | KLD 0.0532; −0.1 pt | 24 GB (recomendação da Unsloth; apertado) |
| **Unsloth `UD-Q4_K_XL`** | **~24.7 GB** | **KLD 0.0375; −0.3 pt** | **32 GB** |
| oMLX `oQ4e` com offload | ~22.4 GB | — | 32 GB, MLX com visão e MTP |
| Unsloth MLX 4-bit | 34.0 GB | KLD 0.0432 (vs 0.3356 de um `mlx_lm.convert` 4-bit) | não cabe em 24 nem 32 GB; só texto |

Fontes: card da ISTA [terceiro], guia da Unsloth [terceiro], relatório de pesquisa de 08/12 para os builds oMLX.

- A ISTA avalia em tarefas reais (AIME25, GPQA-D, LiveCodeBench v6, Terminal-Bench 2.1, DeepSWE 1.1). O card diz que a diferença entre `IQ3_XXS` e `IQ3_S` está dentro do ruído. Os números são da própria ISTA.
- KLD e perplexidade podem enganar: no Qwen3.5, o `UD-IQ2_XXS` da Unsloth superou o `IQ3_S` da AesSedai em LiveCodeBench e MMLU-Pro, ao contrário do que a KLD indicava [terceiro, Unsloth].
- O `IQ3_XXS` usa ~14 GB de VRAM com `-ngl 99`. MTP soma 0.49 GB e o projetor de visão 0.90 GB [terceiro, ISTA].
- No macOS, a GPU usa por padrão só parte da memória unificada (~17 GB num Mac de 24 GB, estimativa de terceiro). Por isso o `UD-IQ4_XS` deixa pouca folga em 24 GB.

## Runtime

| Runtime | Situação no MacBook |
|---|---|
| **llama.cpp** (master ≥ PR 33626; v1.1.1 / b12977) | Recomendado. Engram no SSD, MTP embutido no GGUF, visão por `--mmproj`. |
| Splash 1.7.7 | Carrega o Qwen4 e reusa o estado entre turnos (#947 fechada). Não lista o GSQ-RCO (#1003). Bug aberto de turno só com thinking (#978). Sem medição em 24 ou 32 GB. |
| oMLX 0.8.5 | Kernels Metal para QSA e gated residual, imagem, MTP e offload da tabela para o SSD [terceiro, Unite.AI]. Melhor opção MLX em 32 GB. |
| Ollama 0.40.21 | Não recomendado: o build padrão é NVFP4 de 35 GB, sem flag de MTP; o autor do teste recomenda 32 GB ou mais [terceiro, Flavio Copes]. |
| mlx-lm | Sem release com `qwen4_exp`; a Unsloth MLX exige `patch_qwen4_moe()`. |

Comando para 24 GB:

```bash
hf download ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF \
  --include "*IQ3_XXS*.gguf" "ngram/*BF16*" --local-dir .

llama-server -m Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf \
  --ple ngram/Qwen4-35B-A3B-ngram-BF16.gguf -ngl 99 \
  --load-mode mmap --lazy-mode on -ot per_layer_token_embd=CPU \
  --spec-type draft-mtp --spec-draft-n-max 2 \
  -c 131072 --jinja \
  --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0
# visão: --mmproj mmproj-BF16.gguf
```

Para 32 GB, trocar o modelo por `-hf unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_XL` e manter o resto.

## Parâmetros

- **Thinking ligado para código.** Thinking: temperature 1.0, top_p 0.95, top_k 20, min_p 0, sem presence nem repetition penalty. Sem thinking (`--reasoning off`): temperature 0.7, top_p 0.80, top_k 20, presence_penalty 1.5 [terceiro, Unsloth]. No teste do Flavio Copes, sem thinking passou 4/5 e com `low` ou `high` passou 5/5.
- **`reasoning_effort`:** só `xhigh`, `high` (padrão), `low` ou `off`. `medium` quebra o template oficial.
- **`frequency_penalty` 0.** Na campanha [`stack-updates-2026-12`](../bench/stack-updates-2026-12/results/summary.md), as falhas de tool call e a mistura de idioma vieram das sondas com `frequency_penalty` 1. Sem a penalidade: 19/20 sessões e um idioma só [medido-no-rig].
- **MTP com profundidade 2.** 3 e 4 foram mais lentas [terceiro, Unsloth].
- **Contexto:** 64K–128K em 24 GB.
- **Limite da GPU em 24 GB:** `sudo sysctl iogpu.wired_limit_mb=19456`. Volta ao padrão no reboot.
- **Energia:** rodar no carregador. Na issue incoai/splash#37, o decode caiu de 84 para 16 tok/s numa fonte USB-C de 15 W.
- **Builds uncensored:** evitar. Perdem fidelidade e tiram recusas, o que é arriscado com tools de shell e arquivo [terceiro, Flavio Copes].

## Não verificado

- Velocidade no MacBook (M5 Pro 24 GB ou M4 32 GB). Os números publicados são de M4 Pro 48 GB, M5 Max e M4 Max.
- Qualidade do Qwen4 como nó leve. A campanha do rig mediu o papel de driver.
- Se o llama.cpp aceita o LoRA `LPFchan/Qwen4-35B-A3B-Multilingual-Fix-LoRA` (incoai/splash#996).

## Fontes

- [Unsloth — Qwen4 35B-A3B: How to Run Locally](https://unsloth.ai/docs/models/qwen4)
- [ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF)
- [Flavio Copes — A deep dive into Qwen4-35B-A3B](https://flaviocopes.com/qwen4-35b-a3b/)
- [Unite.AI — Qwen4-35B-A3B Brings 1M-Token Multimodal AI to Local Machines](https://unite.ai/qwen4-35b-a3b-brings-1m-token-multimodal-ai-to-local-machines/)
- [Unsloth — Qwen3.5 GGUF benchmarks](https://unsloth.ai/docs/models/qwen3.5/gguf-benchmarks)
- [`research/rig-stack-updates-20261204.md`](rig-stack-updates-20261204.md)
- [`bench/stack-updates-2026-12/results/summary.md`](../bench/stack-updates-2026-12/results/summary.md)
