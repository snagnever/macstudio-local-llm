# Swift 1.5 Flash-Next: quants maiores que o `IQ4_XS` para o rig (2026-12-14)

**Resposta curta.** O passo maior que vale testar no Swift 1.5 Flash-Next é o **`Q5_K_L`** do ukisai (151.1 GB em disco, corpo de 96.0 GB): experts em Q5 e tabela n-gram em `Q8_0`. Ele fica registrado como ideia, depois da campanha aprovada [flashnext-ngram-q8-2026-12](../bench/flashnext-ngram-q8-2026-12/plan.md), que troca só a tabela do `k2` para `Q8_0` (pack `t8`). Os experts em Q5 são o ganho mais consistente das fontes. No Flash-Next base, com o mesmo corpus, eles cortam 31–34% da KLD, e a tabela `Q8_0` corta só 6–10% [terceiro, Vardaan97]. No Swift, o ukisai mede −22% do `Q4_K_L` para o `Q5_K_L` [fabricante]. Os quants `Q4_K_M`, `Q5_K_S` e `Q5_K_M` do ukisai são maiores que o `IQ4_XS` e têm KLD **pior** [fabricante]. O **unsloth `UD-Q5_K_XL`**, que a comunidade roda em Mac de 128 GB, é do Flash-Next **base**, não do Swift. Ele roda a 256K no Splash num M5 Max de 128 GB, com pico de 100.8 GiB [terceiro].

**Procedência.** Buscas de 14/12 pela API do Hugging Face (`/api/models?search=`, `?blobs=true`), pelos cards dos repos e pela web. Os cabeçalhos GGUF foram lidos por HTTP range com o [gguf_header.py](../bench/swift-uncensored-2026-11/scripts/gguf_header.py) (`check`). Um script avulso usou a mesma leitura para somar o tamanho de cada tensor pelos offsets. Nenhum peso foi baixado e nada rodou no rig. A linha de base é o `k2` = `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS` `0142554c963a8653912c0c8283f05f13f63653f3`, o driver diário no Splash 1.7.7 ([summary.md](../bench/stack-updates-2026-12/results/summary.md)). A precisão da tabela n-gram está em [flashnext-ngram-precision-20261209.md](flashnext-ngram-precision-20261209.md). As marcas seguem as notas anteriores: **fabricante** é o autor do modelo ou do pack, **terceiro** cobre card de terceiros e post, **medido-no-rig** vem das campanhas deste repo, e **estimado** é conta desta nota.

## A conta de memória

O arquivo GGUF do Flash-Next tem dois blocos de tamanho parecido: o corpo (experts, atenção, SSM, MTP) e a tabela n-gram (`per_layer_token_embd`, ~51B parâmetros). Com `--ple-memory auto`, o Splash deixa a tabela no SSD e lê as linhas por um cache ([nota de 09/12](flashnext-ngram-precision-20261209.md)). A tabela não entra na conta de memória, só no download.

Duas calibrações dão duas estimativas:

| Estimativa | Fórmula | Calibração | Uso |
|---|---|---|---|
| Pico do Splash (Metal) | corpo + ~4.4 GB a 256K | Vardaan97 no M5 Max: corpos de 82.5, 92.6 e 103.9 GB dão picos de 80.9, 90.3 e 100.8 GiB [terceiro] | o que o Splash pede do orçamento da GPU |
| Wired do sistema no rig | corpo + ~14.8 GB a 256K | `k2`: corpo de 68.5 GB [estimado] e wired peak de 83.3 GB [medido-no-rig] | limite superior; inclui o resto do sistema |

O limite padrão de wired no rig é 107.5 GB. O `sudo sysctl iogpu.wired_limit_mb=124518` sobe o limite para ~119 GB ([references.md](../bench/qwen38-flash-next/references.md)). O Vardaan97 mediu com o limite em 110 592 MB.

## Quants do ukisai (Swift 1.5)

KLD contra o BF16 do Swift 1.5, do card do [ukisai GGUF](https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF) [fabricante]. `@32k` = wikitext-2, 9 janelas de 32 768 tokens, pontuando a segunda metade. Corpo e tamanho da tabela vêm dos cabeçalhos [estimado]. Os tipos da tabela vêm da nota de 09/12. Todos passam na regra do Splash: `hc_*_inject` em `F32`, `BF16` ou `Q8_0`, e indexer fora de `F16`.

| Quant | Arquivo | Corpo | Tabela n-gram | KLD @512 | KLD @32k | 99% KLD @32k | Top-1 @32k | Pico Splash 256K | Wired rig 256K | Veredito |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---|
| `IQ4_XS` (`k2`) | 97.7 GB | 68.5 GB | 28.8 GB `IQ4_NL` | 0.1305 | 0.0929 | 1.010 | 88.91% | ~73 GB | 83.3 GB [medido] | referência |
| `IQ4_NL` | 100.3 GB | 71.1 GB | 28.8 GB | 0.1261 | 0.0926 | 1.010 | 88.96% | ~76 GB | ~86 GB | igual ao `k2` |
| `Q4_K_S` | 113.1 GB | 77.5 GB | 35.2 GB | 0.1779 | 0.1311 | 1.420 | 87.01% | ~82 GB | ~92 GB | pior |
| `Q4_K_M` | 119.6 GB | 84.0 GB | 35.2 GB `Q5_0` | 0.1512 | 0.1100 | 1.254 | 88.20% | ~88 GB | ~99 GB | pior |
| `Q5_K_S` | 128.1 GB | 89.3 GB | 38.4 GB | 0.1777 | 0.1482 | 1.763 | 86.92% | ~94 GB | ~104 GB | pior |
| `Q5_K_M` | 134.7 GB | 95.8 GB | 38.4 GB `Q5_1` | 0.1641 | 0.1386 | 1.654 | 87.34% | ~100 GB | ~111 GB | pior |
| `Q4_K_L` | 139.3 GB | 84.1 GB | 54.4 GB `Q8_0` | 0.1051 | 0.0740 | 0.791 | 90.14% | ~89 GB | ~99 GB | abaixo do `Q5_K_L` |
| **`Q5_K_L`** | **151.1 GB** | **96.0 GB** | **54.4 GB `Q8_0`** | **0.0788** | **0.0575** | **0.610** | **91.61%** | **~100 GB** | **~111 GB** | **ideia, depois do `t8`** |
| `Q6_K` | 168.1 GB | 113.1 GB | 54.4 GB `Q8_0` | 0.0324 | 0.0252 | 0.256 | 94.34% | ~118 GB | ~128 GB | não cabe |

- **`Q4_K_M` contra `Q4_K_L`.** Os dois têm os mesmos experts (80.5 GB). O `Q4_K_L` sobe a tabela de `Q5_0` para `Q8_0` e o `token_embd` e o `output` para `Q8_0`. A KLD a 32K cai de 0.110 para 0.074 (−33%). As outras fontes medem menos para a tabela sozinha: Delgon −36%, Vardaan97 −6% a −10%, tsaipifong −1.6% [terceiro]. A evidência sobre a tabela é mista, e o `t8` mede o efeito no rig.
- **`Q4_K_L` contra `Q5_K_L`.** Com a tabela fixa em `Q8_0`, os experts em Q5 baixam a KLD a 32K de 0.0740 para 0.0575 (−22%). O Vardaan97 mede −31% a −34% para o mesmo passo no base. É o ganho mais consistente entre as fontes.
- **O `t8` contra o `Q4_K_L`.** O `t8` junta os experts do `IQ4_XS` com a tabela `Q8_0`. Os experts do `IQ4_XS` têm KLD melhor que os do `Q4_K_M`, e o corpo é 15.6 GB menor. Por isso o `Q4_K_L` inteiro não merece um braço.

## O `UD-Q5_K_XL` do unsloth (Flash-Next base)

É o quant que a comunidade roda em Mac de 128 GB. Ele é do **Qwen3.8-Flash-Next base**, não do Swift. Nenhum repo publica um `UD-Q5_K_XL` do Swift. O ethanwtodd publica um Swift `Q4_K_XL` no layout do unsloth (tabela abaixo).

KLD contra o BF16 do base, medida pelo [Vardaan97](https://huggingface.co/Vardaan97/Qwen3.8-Flash-Next-Splash-GGUF): texto neutro, 87 blocos de 4096 tokens, 178 089 tokens pontuados [terceiro]. O corpus é outro: não compare estes números com a KLD do ukisai.

| Pack (base) | Download | Corpo | Tabela | KLD | Top-1 | Pico Splash 256K (M5 Max) | Decode, 1 stream |
|---|---:|---:|---|---:|---:|---:|---:|
| [unsloth `UD-Q5_K_XL`](https://huggingface.co/unsloth/Qwen3.8-Flash-Next-GGUF) `f5d175d` | 158.3 GB | 103.9 GB | `Q8_0` | 0.012496 | 95.96% | 100.8 GiB | 125.7 tok/s |
| Vardaan97 `Q5-PLE8` (corpo Q5 aparado) | 147.0 GB | 92.6 GB | `Q8_0` | 0.013842 | 95.74% | 90.3 GiB | — |
| Vardaan97 `Q5-PLE4` | 121.4 GB | 92.6 GB | `IQ4_NL` | 0.015382 | 95.56% | 90.3 GiB | — |
| Vardaan97 `Q4-PLE8` (= `UD-Q4_K_XL` + tabela `Q8_0`) | 136.9 GB | 82.5 GB | `Q8_0` | 0.021037 | 94.81% | 80.9 GiB | 134.0 tok/s |
| Vardaan97 `Q4-PLE4` (= `UD-Q4_K_XL`) | 111.3 GB | 82.5 GB | `IQ4_NL` | 0.022283 | 94.66% | 80.9 GiB | — |

- **Splash.** O shard 1 do upload do unsloth termina 6 bytes antes do offset de dados, e o Splash 1.4.0 recusa o arquivo. O [repack do Vardaan97](https://huggingface.co/Vardaan97/Qwen3.8-Flash-Next-UD-Q5_K_XL-Splash-GGUF) `df09bde` só acrescenta esses 6 bytes. Os outros shards são idênticos aos do unsloth. A regra de tensores do Splash passa [estimado, cabeçalho].
- **Medições do Vardaan97.** M5 Max 128 GB, Splash pré-1.4.0 e 1.4.0, DFlash2, int8 KV, wired limit 110 592 MB, um boot por modelo. O `UD-Q5_K_XL` sobe com contexto de 256K e passa em 4 checks curtos. O decode é 6% menor que o do `Q4-PLE8` num stream, e 11–16% menor com 2 a 4 streams [terceiro].
- **Outros relatos.** Um guia mede ~79 tok/s com o Strata e o `UD-Q5_K_XL` em 128 GB ([DEV](https://dev.to/seppegadeyne/run-qwen38-flash-next-at-79-toks-with-strata-and-a-5-bit-quant-on-128-gb-of-ram-4a81)). Outro diz que o Strata faz stream do `UD-Q5_K_XL` do SSD em 128 GB ([modelfit](https://modelfit.io/blog/strata-qwen38-flash-next-mac/)) [terceiro]. O rig usa o Splash.
- **Para o rig.** Um braço com o `UD-Q5_K_XL` mudaria duas coisas ao mesmo tempo: o modelo (base contra Swift) e o quant. O driver é Swift pela economia de tokens de thinking. O `Q5_K_L` do ukisai é o equivalente Swift, com corpo 7.9 GB menor.

## Outros packs

| Pack | Arquivo | Corpo | Regra do Splash | Por que fica fora |
|---|---:|---:|---|---|
| [ethanwtodd `Q4_K_XL`](https://huggingface.co/ethanwtodd/Swift-1.5-Qwen3.8-Flash-Next-Q4_K_XL-GGUF) `621c945` (Swift) | 111.3 GB | 81.8 GB | passa | Layout do unsloth `UD-Q4_K_XL`, feito para o `gufo` no Strix Halo. Tabela em `IQ4_NL`. Requantizado do Q8_0 com a imatrix do ukisai. Sem KLD contra o BF16 [terceiro]. |
| [tsaipifong MXFP4](https://huggingface.co/tsaipifong/Swift-1.5-Qwen3.8-Flash-Next-MXFP4-GGUF) `69b8e7b`, `ple-IQ4_NL` / `ple-Q8_0` | 99.7 / 125.3 GB | 70.2 GB | passa | Experts em MXFP4, do tamanho do `IQ4_XS`. Não é um quant maior. KLD média 0.1208 no corpus próprio [terceiro]. |
| [jakeatx `ATX-AI4`](https://huggingface.co/jakeatx/qwen3.8-flash-next-Swift1.5-ATX-AI4) `ad38d8c` | 90.8 GB | 61.6 GB | passa | Menor que o `k2`. Feito para o Strata numa RTX 3090. KLD contra o Q8, não contra o BF16 [terceiro]. |
| [Baekpica `MQ-Q5-SSD-PLE-BF16`](https://huggingface.co/Baekpica/Swift1.5-Qwen3.8-Flash-Next-Mixed-Quant-GGUF) `b090c63` | 83.3 GB + 51.2 GB de tabela FP8 | 82.6 GB | — | Formato próprio com a tabela fora do GGUF. Exige o motor `ds4-dfm-rs` (CUDA) [terceiro]. |
| [scottlowry oQ5e-mtp](https://huggingface.co/scottlowry/Swift1.5-Qwen3.8-Flash-Next-oQ5e-mtp) / [oQ6e-mtp](https://huggingface.co/scottlowry/Swift1.5-Qwen3.8-Flash-Next-oQ6e-mtp) | 129.5 / 151.3 GB | — | MLX | O Splash não carrega o Swift 1.5 em MLX (#471 aberta). No mlx-serve, a tabela dentro dos safetensors fica residente por padrão. |
| GSQ-RCO `IQ3_S_G8` | 84.4 GB | — | passa | Já descartado em [rig-stack-updates-20261204.md](rig-stack-updates-20261204.md). |

O repo do ukisai não mudou desde 24/09 (`0142554`). Nenhuma campanha testou um `Q4_K_L`, um `Q5_K_L` ou um `UD-Q5_K_XL` inteiro. O `t8` usa só o shard da tabela do `Q4_K_L`.

## Ideia registrada: `Q5_K_L` depois do `t8`

**Atualização de 16/12:** a ideia saiu do backlog e virou a etapa 2 da [flashnext-ngram-q8-2026-12](../bench/flashnext-ngram-q8-2026-12/plan.md), no Splash 1.8.2. O braço se chama `t5k`.

- **Se o `t8` passar:** o `Q5_K_L` vira a pergunta seguinte. A pergunta é se os experts em Q5 melhoram a qualidade contra o `t8k`.
- **Se o `t8` falhar em velocidade ou memória:** o `Q5_K_L` também falha, porque usa a mesma tabela.
- **Custo:** 151.1 GB de download. O pico estimado do Splash é ~100 GB a 256K, e o wired do sistema fica até ~111 GB. O braço roda com `iogpu.wired_limit_mb=124518`, como o Vardaan97 fez com 110 592 MB.
- **Regra de velocidade sugerida:** `T_turno(t5k) ≤ 1.10 × T_turno(t8k)` a 128K e a 256K. O corpo maior lê ~40% mais bytes de experts por token. O Vardaan97 mede −6% de decode do Q4 para o Q5 num stream, no M5 Max. A regra é uma proposta e não foi validada.

## Não verificado

- O pico e o wired estimados de todos os quants fora o `k2`. O rig não registra o pico de Metal do Splash, e a calibração do Vardaan97 vem de um M5 Max.
- O decode do Splash no M4 Max com corpos acima de 90 GB.
- A KLD dos tiers `_L` fora do wikitext.
- A qualidade do ethanwtodd `Q4_K_XL` contra o BF16.
- Um `UD-Q5_K_XL` do Swift não existe. Montar um exigiria requantizar o `Q8_0` do ukisai (188.3 GB) com a lista de tipos do unsloth, como fez o ethanwtodd para o `Q4_K_XL`.

## Fontes

- https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF (card com a tabela de KLD; revisão `0142554`)
- https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF
- https://huggingface.co/unsloth/Qwen3.8-Flash-Next-GGUF (revisão `f5d175d`)
- https://huggingface.co/Vardaan97/Qwen3.8-Flash-Next-UD-Q5_K_XL-Splash-GGUF, https://huggingface.co/Vardaan97/Qwen3.8-Flash-Next-Splash-GGUF
- https://huggingface.co/ethanwtodd/Swift-1.5-Qwen3.8-Flash-Next-Q4_K_XL-GGUF
- https://huggingface.co/tsaipifong/Swift-1.5-Qwen3.8-Flash-Next-MXFP4-GGUF
- https://huggingface.co/jakeatx/qwen3.8-flash-next-Swift1.5-ATX-AI4
- https://huggingface.co/Baekpica/Swift1.5-Qwen3.8-Flash-Next-Mixed-Quant-GGUF
- https://huggingface.co/scottlowry/Swift1.5-Qwen3.8-Flash-Next-oQ5e-mtp, https://huggingface.co/scottlowry/Swift1.5-Qwen3.8-Flash-Next-oQ6e-mtp
- https://dev.to/seppegadeyne/run-qwen38-flash-next-at-79-toks-with-strata-and-a-5-bit-quant-on-128-gb-of-ram-4a81
- https://modelfit.io/blog/strata-qwen38-flash-next-mac/
- https://huggingface.co/api/models?search=Swift-1.5-Qwen3.8-Flash-Next (lista de repos em 14/12)
