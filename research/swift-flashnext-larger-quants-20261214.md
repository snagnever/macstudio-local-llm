# Swift 1.5 Flash-Next: quants maiores que o `IQ4_XS` para o rig (2026-12-14)

**Resposta curta.** Nenhum quant maior do Swift 1.5 Flash-Next merece um braço antes da campanha aprovada [flashnext-ngram-q8-2026-12](../bench/flashnext-ngram-q8-2026-12/plan.md). O quant maior com melhor KLD que cabe no rig é o **`Q4_K_L`** do ukisai (139.3 GB): a KLD a 32K cai de 0.0929 para 0.0740 [fabricante]. Esse ganho vem quase todo da tabela n-gram em `Q8_0`, e não dos experts. O `Q4_K_L` usa os mesmos experts do `Q4_K_M`, que tem KLD pior que o `IQ4_XS`. A campanha aprovada já troca só a tabela do `k2` para `Q8_0` (pack `t8`), e usa o próprio shard da tabela do `Q4_K_L`. Os quants intermediários `Q4_K_M`, `Q5_K_S` e `Q5_K_M` também ficam fora: são maiores que o `IQ4_XS` e têm KLD **pior** [fabricante]. O único passo maior que sobra é o **`Q5_K_L`** (151.1 GB): experts em Q5 com a tabela em `Q8_0`. Ele exige um wired limit de ~119 GB e só faz sentido depois do veredito do `t8`.

**Procedência.** Buscas de 14/12 pela API do Hugging Face (`/api/models?search=`, `?blobs=true`) e pelos cards dos repos. Os cabeçalhos GGUF foram lidos por HTTP range com o [gguf_header.py](../bench/swift-uncensored-2026-11/scripts/gguf_header.py) (`check`). Um script avulso usou a mesma leitura para somar o tamanho de cada tensor pelos offsets. Nenhum peso foi baixado e nada rodou no rig. A linha de base é o `k2` = `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS` `0142554c963a8653912c0c8283f05f13f63653f3`, o driver diário no Splash 1.7.7 ([summary.md](../bench/stack-updates-2026-12/results/summary.md)). A precisão da tabela n-gram está em [flashnext-ngram-precision-20261209.md](flashnext-ngram-precision-20261209.md). As marcas seguem as notas anteriores: **fabricante** é o autor do modelo ou do pack, **terceiro** cobre card de terceiros e issue, **medido-no-rig** vem das campanhas deste repo, e **estimado** é conta desta nota.

## A conta de memória

O arquivo GGUF do Flash-Next tem dois blocos de tamanho parecido: o núcleo (experts, atenção, SSM, MTP) e a tabela n-gram (`per_layer_token_embd`, ~51B parâmetros). Com `--ple-memory auto`, o Splash deixa a tabela no SSD ([nota de 09/12](flashnext-ngram-precision-20261209.md)). O `k2` tem 97.7 GB em disco e 83.3 GB de wired peak a 256K [medido-no-rig]. O núcleo dele soma 68.5 GB [estimado, offsets do cabeçalho]. A diferença de 14.8 GB cobre KV, workspace e margem. Esta nota estima, para os outros quants:

`wired(256K) ≈ núcleo + 14.8 GB`

O limite padrão de wired no rig é 107.5 GB. O `sudo sysctl iogpu.wired_limit_mb=124518` sobe o limite para ~119 GB ([references.md](../bench/qwen38-flash-next/references.md)).

## Quants do ukisai

KLD contra o BF16 do Swift 1.5, do card do [ukisai GGUF](https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF) [fabricante]. `@32k` = wikitext-2, 9 janelas de 32 768 tokens, pontuando a segunda metade. Núcleo e tamanho da tabela vêm dos cabeçalhos [estimado]. Os tipos da tabela vêm da nota de 09/12. Todos passam na regra do Splash: `hc_*_inject` em `F32`, `BF16` ou `Q8_0`, e indexer fora de `F16`.

| Quant | Arquivo | Núcleo | Tabela n-gram | KLD @512 | KLD @32k | 99% KLD @32k | Top-1 @32k | Wired 256K | Veredito |
|---|---:|---:|---|---:|---:|---:|---:|---:|---|
| `IQ4_XS` (`k2`) | 97.7 GB | 68.5 GB | 28.8 GB `IQ4_NL` | 0.1305 | 0.0929 | 1.010 | 88.91% | 83.3 GB [medido] | referência |
| `IQ4_NL` | 100.3 GB | 71.1 GB | 28.8 GB | 0.1261 | 0.0926 | 1.010 | 88.96% | ~86 GB | igual ao `k2` |
| `Q4_K_S` | 113.1 GB | 77.5 GB | 35.2 GB | 0.1779 | 0.1311 | 1.420 | 87.01% | ~92 GB | pior |
| `Q4_K_M` | 119.6 GB | 84.0 GB | 35.2 GB `Q5_0` | 0.1512 | 0.1100 | 1.254 | 88.20% | ~99 GB | pior |
| `Q5_K_S` | 128.1 GB | 89.3 GB | 38.4 GB | 0.1777 | 0.1482 | 1.763 | 86.92% | ~104 GB | pior |
| `Q5_K_M` | 134.7 GB | 95.8 GB | 38.4 GB `Q5_1` | 0.1641 | 0.1386 | 1.654 | 87.34% | ~111 GB | pior |
| `Q4_K_L` | 139.3 GB | 84.1 GB | 54.4 GB `Q8_0` | 0.1051 | 0.0740 | 0.791 | 90.14% | ~99 GB | coberto pelo `t8` |
| **`Q5_K_L`** | **151.1 GB** | **96.0 GB** | **54.4 GB `Q8_0`** | **0.0788** | **0.0575** | **0.610** | **91.61%** | **~111 GB** | **ideia, depois do `t8`** |
| `Q6_K` | 168.1 GB | 113.1 GB | 54.4 GB `Q8_0` | 0.0324 | 0.0252 | 0.256 | 94.34% | ~128 GB | não cabe |

- **O ganho do `Q4_K_L` é da tabela.** Ele tem os mesmos experts do `Q4_K_M` (80.5 GB). A diferença está na tabela `Q8_0` e no `token_embd` e `output` em `Q8_0`. A KLD a 32K cai de 0.110 no `Q4_K_M` para 0.074 no `Q4_K_L`. O Delgon mede o efeito isolado da tabela no Flash-Next base: KLD 0.0255 → 0.0162 [terceiro, via nota de 09/12].
- **O `t8` domina o `Q4_K_L`.** O pack `t8` da campanha aprovada junta os experts do `IQ4_XS` com a tabela `Q8_0` do shard 2 do `Q4_K_L`. Os experts do `IQ4_XS` (imatrix, tipos IQ) têm KLD melhor que os do `Q4_K_M`, e o núcleo é 15.6 GB menor. O `t8` não sobe `token_embd` e `output` (0.7 GB em `Q8_0` no `Q4_K_L`), e essa parte do ganho fica sem medir.
- **O ganho dos experts maiores.** Com a tabela fixa em `Q8_0`, o `Q5_K_L` baixa a KLD a 32K de 0.0740 para 0.0575 (−22%) contra o `Q4_K_L`. Esse é o único ganho de um quant maior que o `t8` não cobre.
- **Card do tsaipifong.** O [MXFP4](https://huggingface.co/tsaipifong/Swift-1.5-Qwen3.8-Flash-Next-MXFP4-GGUF) mede só −1.6% de KLD média ao trocar a tabela de `IQ4_NL` para `Q8_0` [terceiro]. O corpus é outro (código e chinês, 512 tokens). Esse número diverge do Delgon e do ukisai. O `t8` mede a qualidade no rig e decide.

## Outros packs

| Pack | Arquivo | Núcleo | Regra do Splash | Por que fica fora |
|---|---:|---:|---|---|
| [ethanwtodd `Q4_K_XL`](https://huggingface.co/ethanwtodd/Swift-1.5-Qwen3.8-Flash-Next-Q4_K_XL-GGUF) `621c945` | 111.3 GB | 81.8 GB | passa | Layout do Unsloth `UD-Q4_K_XL`, feito para o `gufo` no Strix Halo. Tabela em `IQ4_NL`. Requantizado do Q8_0 com a imatrix do ukisai. Sem KLD contra o BF16 [terceiro]. |
| [tsaipifong MXFP4](https://huggingface.co/tsaipifong/Swift-1.5-Qwen3.8-Flash-Next-MXFP4-GGUF) `69b8e7b`, `ple-IQ4_NL` / `ple-Q8_0` | 99.7 / 125.3 GB | 70.2 GB | passa | Experts em MXFP4, do tamanho do `IQ4_XS`. Não é um quant maior. KLD média 0.1208 no corpus próprio [terceiro]. |
| [jakeatx `ATX-AI4`](https://huggingface.co/jakeatx/qwen3.8-flash-next-Swift1.5-ATX-AI4) `ad38d8c` | 90.8 GB | 61.6 GB | passa | Menor que o `k2`. Feito para o Strata numa RTX 3090. KLD contra o Q8, não contra o BF16 [terceiro]. |
| [Baekpica `MQ-Q5-SSD-PLE-BF16`](https://huggingface.co/Baekpica/Swift1.5-Qwen3.8-Flash-Next-Mixed-Quant-GGUF) `b090c63` | 83.3 GB + 51.2 GB de tabela FP8 | 82.6 GB | — | Formato próprio com a tabela fora do GGUF. Exige o motor `ds4-dfm-rs` (CUDA) [terceiro]. |
| [scottlowry oQ5e-mtp](https://huggingface.co/scottlowry/Swift1.5-Qwen3.8-Flash-Next-oQ5e-mtp) / [oQ6e-mtp](https://huggingface.co/scottlowry/Swift1.5-Qwen3.8-Flash-Next-oQ6e-mtp) | 129.5 / 151.3 GB | — | MLX | O Splash não carrega o Swift 1.5 em MLX (#471 aberta). No mlx-serve, a tabela dentro dos safetensors fica residente por padrão. |
| GSQ-RCO `IQ3_S_G8` | 84.4 GB | — | passa | Já descartado em [rig-stack-updates-20261204.md](rig-stack-updates-20261204.md). |

O repo do ukisai não mudou desde 24/09 (`0142554`). Nenhuma campanha testou um `Q4_K_L` ou um `Q5_K_L` inteiro. O `t8` usa só o shard da tabela do `Q4_K_L`.

## Ideia registrada: `Q5_K_L` depois do `t8`

A ideia `swift-flashnext-q5kl` está em [bench/backlog.yaml](../bench/backlog.yaml). Ela depende do veredito da [flashnext-ngram-q8-2026-12](../bench/flashnext-ngram-q8-2026-12/plan.md).

- **Se o `t8` passar:** o `Q5_K_L` vira a pergunta seguinte. A pergunta é se os experts em Q5 melhoram a qualidade contra o `t8j`, com wired ~111 GB a 256K.
- **Se o `t8` falhar em velocidade ou memória:** o `Q5_K_L` também falha, porque usa a mesma tabela.
- **Custo:** 151.1 GB de download e `iogpu.wired_limit_mb=124518`, com ~8 GB de folga estimada a 256K.
- **Regra de velocidade sugerida:** `T_turno(k10j) ≤ 1.10 × T_turno(t8j)` a 128K e a 256K. O núcleo maior lê ~40% mais bytes de experts por token, então o decode deve cair. A regra é uma proposta e não foi validada.

## Não verificado

- O wired estimado de todos os quants fora o `k2`. Ele supõe o mesmo KV e workspace do `k2` a 256K.
- O decode do Splash com o núcleo de 96 GB do `Q5_K_L`.
- A KLD dos tiers `_L` fora do wikitext.
- A qualidade do ethanwtodd `Q4_K_XL` contra o BF16.

## Fontes

- https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF (card com a tabela de KLD; revisão `0142554`)
- https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF
- https://huggingface.co/ethanwtodd/Swift-1.5-Qwen3.8-Flash-Next-Q4_K_XL-GGUF
- https://huggingface.co/tsaipifong/Swift-1.5-Qwen3.8-Flash-Next-MXFP4-GGUF
- https://huggingface.co/jakeatx/qwen3.8-flash-next-Swift1.5-ATX-AI4
- https://huggingface.co/Baekpica/Swift1.5-Qwen3.8-Flash-Next-Mixed-Quant-GGUF
- https://huggingface.co/scottlowry/Swift1.5-Qwen3.8-Flash-Next-oQ5e-mtp, https://huggingface.co/scottlowry/Swift1.5-Qwen3.8-Flash-Next-oQ6e-mtp
- https://huggingface.co/api/models?search=Swift-1.5-Qwen3.8-Flash-Next (lista de repos em 14/12)
