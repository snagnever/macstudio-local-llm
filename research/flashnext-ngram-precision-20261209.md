# Precisão da tabela n-gram do Flash-Next (2026-12-09)

**A tabela n-gram do driver está em `IQ4_NL` (4,5 bits por peso). Uma tabela `Q8_0` deve dar um ganho pequeno e medido
de qualidade, e no rig o custo dela é só disco.** Fora do rig, a medição mais controlada é a do Delgon: só a tabela
muda, e a referência tem a tabela BF16. Nela, a `Q8_0` corta cerca de um terço da KLD da `IQ4_NL` e ganha 1,2 ponto
de top-1, sem perder velocidade. A tabela fica no SSD com `--ple-memory auto`, então a troca custa ~26 GB de SSD e
pouca RAM. A campanha [flashnext-ngram-q8-2026-12](../bench/flashnext-ngram-q8-2026-12/plan.md) testa a troca no rig.

**Atualização de 16/12:** o ganho total deve ser menor que "um terço", porque a medição do Delgon isola o erro da tabela.
Contra o BF16 inteiro, ele fica entre 5% e 10%. O Splash carrega a tabela `Q8_0`. Detalhes na [seção de 16/12](#atualização-de-1612).

**Procedência.** Leitura de cabeçalhos GGUF e de linhas da tabela no Hugging Face, cards no HF, issues no GitHub e
posts do r/LocalLLaMA, em 09/12. As marcas seguem as notas anteriores: **terceiro** cobre card, release, issue e post;
**medido-aqui** vem de bytes lidos para esta nota. Nada rodou no rig para esta nota: o SSH do rig não respondia.

## O pack do driver

- **medido-aqui.** O `IQ4_XS` do Swift 1.5 (`0142554`) guarda `per_layer_token_embd.weight` (`[160, 320001536]`) em
  `IQ4_NL`, com 27.466 MiB. Esse é o número que o Splash mostra no boot. O nome `IQ4_XS` vale para o resto do pack.
- **medido-aqui.** O repo do ukisai usa precisões diferentes para a tabela conforme o pack. `IQ4_XS`: `IQ4_NL`.
  `Q4_K_M`: `Q5_0`. `Q5_K_M`: `Q5_1`. `Q4_K_L` e `Q5_K_L`: `Q8_0`. Pelo tamanho do shard (54,4 GB), `Q2_K_L`, `Q3_K_XL`,
  `Q6_K` e `Q8_0` também usam `Q8_0`. Os packs `_L` sobem ainda `token_embd` e `output` para `Q8_0`.
- **medido-aqui.** A tabela do Swift é a tabela do modelo base. Em 4.000 linhas, lidas em quatro pontos da tabela,
  os bytes do `IQ4_XS` do Swift e do `engram-IQ4_NL` do Unsloth são iguais. O mesmo vale para o shard `Q8_0` do
  `Q4_K_L` do Swift contra o `engram-Q8_0` do Unsloth (revisão `f5d175d`). As medições feitas com o modelo base valem
  para o driver.
- **terceiro.** O card do ukisai mede, a 32K, KLD 0,0929 no `IQ4_XS` e 0,0740 no `Q4_K_L`. A diferença mistura a
  tabela com o `token_embd` e o `output`, e o `Q4_K_L` ocupa 139 GB contra 98 GB.

## Medições da tabela no Flash-Next

| fonte | comparação | resultado | marca |
|---|---|---|---|
| [Delgon](https://huggingface.co/Delgon/Qwen3.8-Flash-Next-PLE-GGUF) | `IQ4_NL` → `Q8_0`, pesos `UD-Q4_K_XL`, referência com a tabela BF16, 150 chunks de texto posterior ao treino | KLD 0,0255 → 0,0162; top-1 95,02% → 96,20%; razão de PPL 1,0022 → 1,0019. Prefill, decode e aceitação do MTP iguais | terceiro |
| [Atomic-Germ APEX](https://huggingface.co/Atomic-Germ/Qwen3.8-Flash-Next-APEX-GGUF) | `Q8_0` → `IQ4_NL`, dois builds que diferem só na tabela, wikitext-2 | KLD +0,0324, PPL +0,71%, −6% de top-1. O autor conclui que a tabela é o lugar mais barato para cortar bits | terceiro |
| [AtomicChat](https://huggingface.co/AtomicChat/Qwen3.8-Flash-Next-GGUF) | 6 bits contra 8,5 bits | KLD mudou 0,0005, dentro do erro | terceiro |
| [qtum](https://huggingface.co/qtum/Qwen3.8-Flash-Next-GGUF) | `Q8_0` → `Q4_0` | "não custa nada", sem números | terceiro |
| [darrellbest](https://huggingface.co/darrellbest/Qwen3.8-Flash-Next-Magma-Coder-GGUF-PerExpert) | `Q8_0` contra BF16 | KLD 0,171 e −13 pontos de top-1, com 2 chunks. Diverge das outras fontes por um fator de 10; tratado como ponto fora da curva | terceiro |
| [Unsloth engram](https://huggingface.co/unsloth/Qwen3.8-Flash-Next-GGUF/blob/main/engram/README.md) | erro por linha contra BF16 | RMSE relativo: `Q8_0` 0,0053, `Q5_1` 0,0376, `IQ4_NL` 0,0757 | terceiro |

A tabela não recebe importance matrix: o llama.cpp lê a tabela com `GET_ROWS`, sem multiplicação de matrizes, e o
`llama-imatrix` não coleta estatística dela ([AtomicChat](https://huggingface.co/AtomicChat/Qwen3.8-Flash-Next-GGUF),
[llama.cpp #27742](https://github.com/ggml-org/llama.cpp/pull/27742)). As linhas têm 160 valores, então só tipos de
bloco 32 servem (`IQ4_NL`, `Q5_x`, `Q8_0`, BF16). As fontes concordam na direção: a `Q8_0` fica mais perto do BF16. Elas
discordam no tamanho do ganho. Nenhuma fonte mediu tarefas de agente com a tabela isolada.

## Reddit e comunidade

A discussão no r/LocalLLaMA é quase toda sobre o Qwen4-35B, que tem a mesma arquitetura de tabela.

- **ISTA-DASLab (PSA, terceiro).** Os quants GSQ-RCO do Qwen4 foram calibrados contra a tabela BF16. O grupo recomenda
  BF16, diz que `Q8_0` serve para quem tem pouco disco e desaconselha 4 bits. A regra vale para aquele build. No
  Flash-Next, os GSQ-RCO do ISTA usam a tabela `IQ4_NL` em todos os níveis
  ([card](https://huggingface.co/ISTA-DASLab/Qwen3.8-Flash-Next-GSQ-RCO-GGUF)). Fonte: [resumo AINews](https://wpnews.pro/news/ainews-nano-banana-3-editability-is-all-you-need).
- **Logs de agentes de código (terceiro).** Um usuário diz que a tabela `IQ4_NL` causa "major degradation" no Qwen4 e
  que `Q8_0` e BF16 empatam. Ele não publicou dados
  ([post](https://www.reddit.com/r/LocalLLaMA/comments/1ygjqh6/unsloth_qwen4_35b_findings_from_huge_quantities/)).
- **Custo escondido do SSD (terceiro).** Um usuário diz que, no Flash-Next, o offload no SSD parecia grátis porque o
  page cache escondia as leituras. Com o cache desligado, a latência subiu. Uma linha `Q8_0` tem 170 bytes, contra 90
  da `IQ4_NL`.
- **Compressão da tabela BF16 (terceiro).** Um post mostra compressão sem perda de 35% da tabela BF16 do Qwen4, útil só
  para guardar o arquivo. Um comentário diz que a compressão transparente do sistema de arquivos cortou o prefill para
  1/4 com a tabela no SSD
  ([post](https://www.reddit.com/r/LocalLLaMA/comments/1ygl022/lossless_compression_of_bf16_engram_table_by_35/)).

## Leitura para o rig

- **Vale testar a `Q8_0`; BF16 não.** A `Q8_0` tem 0,5% de erro por linha contra o BF16 e ocupa 54,4 GB, contra
  102,4 GB.
- **O Splash 1.7.7 não lê uma tabela separada do pack.** Ele não tem `--ple` nem flag parecida
  ([help](../bench/stack-updates-2026-12/results/splash-177-help.txt)). O braço com `Q8_0` precisa de um pack local: os
  pesos do `IQ4_XS` com a tabela trocada no shard 1, como o `z4` da
  [swift-uncensored](../bench/swift-uncensored-2026-11/plan.md). O shard 1 passa de 44,8 para 70,4 GB.
- **Não se sabe se o Splash aceita a tabela em `Q8_0`.** As notas registram que tabelas BF16 e F16 carregam desde a
  1.6.x ([rig-stack-updates-20261103](rig-stack-updates-20261103.md)). A campanha começa por esse smoke.
- **A troca do pack inteiro para `Q4_K_L` não serve.** Ele ocupa ~41 GB a mais e põe mais pesos na RAM.

## Atualização de 16/12

Busca na web e leitura de cards, PRs e releases em 16/12. Tudo é **terceiro**. Nada rodou no rig.

**Qualidade.** O tamanho do ganho depende da referência da KLD.

| fonte | modelo e referência | `IQ4_NL` → `Q8_0` |
|---|---|---|
| [Vardaan97](https://huggingface.co/Vardaan97/Qwen3.8-Flash-Next-Splash-GGUF) | Flash-Next `UD-Q4_K_XL`, contra o BF16 inteiro, 178 mil tokens | KLD 0,0223 → 0,0210 (−5,6%); top-1 94,66% → 94,81% |
| mesma fonte | Flash-Next com experts em Q5, contra o BF16 inteiro | KLD 0,0154 → 0,0138 (−10,0%); top-1 95,56% → 95,74% |
| [Delgon](https://huggingface.co/Delgon/Qwen3.8-Flash-Next-PLE-GGUF) | Flash-Next `UD-Q4_K_XL`, contra os mesmos pesos com a tabela BF16 | KLD 0,0255 → 0,0162 (−36%) |
| [sanmai, llama.cpp #31185](https://github.com/ggml-org/llama.cpp/pull/31185#issuecomment-6649104403) | Flash-Next, `IQ4_NL` contra a tabela `Q8_0` | KLD 0,025; top-1 95,1%. O mesmo tamanho de erro que um KV `q4_0` (0,027) |
| [Unsloth](https://unsloth.ai/docs/models/qwen4) | Qwen4-35B `UD-Q4_K_XL`, 11 conjuntos | KLD 0,0375 → 0,0352 (−6%); BF16 também dá 0,0352. No `UD-Q8_K_XL`, descer para `IQ4_NL` sobe a KLD em 33% |
| [CarloArpini, splash #1069](https://github.com/incoai/splash/pull/1069) | Qwen4-35B `UD-IQ4_XS` no Splash, M3 Ultra, contra a tabela BF16 | KL 2,32e-2 → 1,78e-2 a 8K e 1,80e-2 → 1,31e-2 a 32K. A `Q8_0` fica no piso de ruído do Splash |

- **Leitura.** Os pesos de 4 bits dominam o erro total, então a tabela corrige uma parte pequena dele. Quanto mais
  preciso o corpo, mais a tabela pesa. O corpo do driver (`IQ4_XS`) é menor que o `UD-Q4_K_XL`, então o ganho relativo
  no driver deve ficar perto de 5% ou abaixo. Essa última frase é uma inferência: ninguém mediu o `IQ4_XS` do Swift.
- **BF16.** Unsloth e CarloArpini não separam a BF16 da `Q8_0`. A [ISTA-DASLab](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/discussions/14)
  recomenda BF16 para os builds dela, quantizados contra essa tabela, e não publica números.
- **Agentes.** Nenhuma fonte compara as duas tabelas em tarefas de agente ou em tool calls. Os 16 testes do Vardaan97
  usam a `Q8_0` em todos os braços.

**Velocidade e memória no Splash.**

- M3 Ultra, Qwen4, seis amostras por tabela: TTFT de 16K em 6104 ms (`IQ4_NL`) e 6074 ms (`Q8_0`); ciclo de decode em
  20,56 e 20,84 ms (#1069).
- M1 Pro, Qwen4, num port da 1.7.7: 54,9 contra 54,0 tok/s. O cache de linhas sobe de 198 para 336 MiB (#1069).
- Com a tabela `Q8_0` do Flash-Next, o cache de linhas é de 409 MiB num M4 Pro (#1069).
- M5 Max, Flash-Next: o pico do Splash é de 80,9 GiB com as duas tabelas (Vardaan97, Splash 1.4.0).

**Suporte.** O Vardaan97 serviu o Flash-Next com a tabela `Q8_0` no Splash 1.4.0 de fábrica, com 4 de 4 checagens e 256K
de contexto. Isso responde à dúvida "não se sabe se o Splash aceita a tabela em `Q8_0`" desta nota. O `--ple` segue
aberto no [#1069](https://github.com/incoai/splash/pull/1069). A 1.8.0 criou o sufixo `-ngram-Q8_0`, só para repos com a
tabela na pasta `ngram/` ([#1106](https://github.com/incoai/splash/pull/1106)), e passou a ler as linhas em blocos
alinhados de 4 KiB ([#1093](https://github.com/incoai/splash/pull/1093)). A campanha usa a 1.8.2, a mais nova em 16/12.

## Fontes

- Cards no HF: [Delgon PLE tables](https://huggingface.co/Delgon/Qwen3.8-Flash-Next-PLE-GGUF),
  [Unsloth engram](https://huggingface.co/unsloth/Qwen3.8-Flash-Next-GGUF/blob/main/engram/README.md),
  [Atomic-Germ APEX](https://huggingface.co/Atomic-Germ/Qwen3.8-Flash-Next-APEX-GGUF),
  [AtomicChat](https://huggingface.co/AtomicChat/Qwen3.8-Flash-Next-GGUF),
  [qtum](https://huggingface.co/qtum/Qwen3.8-Flash-Next-GGUF),
  [darrellbest](https://huggingface.co/darrellbest/Qwen3.8-Flash-Next-Magma-Coder-GGUF-PerExpert),
  [ISTA-DASLab](https://huggingface.co/ISTA-DASLab/Qwen3.8-Flash-Next-GSQ-RCO-GGUF),
  [ukisai Swift 1.5 GGUF](https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF).
- GitHub: [llms-on-crypto-mining-rigs #529](https://github.com/Cinderella-Man/llms-on-crypto-mining-rigs/issues/529)
  (mesma pergunta, ainda planejada), [gufo #884](https://github.com/gufo-org/gufo/pull/884) (loaders que só aceitavam
  `IQ4_NL` ou BF16), [llama.cpp #27742](https://github.com/ggml-org/llama.cpp/pull/27742).
- Reddit e resumos: [AINews](https://wpnews.pro/news/ainews-nano-banana-3-editability-is-all-you-need),
  [logs de agentes](https://www.reddit.com/r/LocalLLaMA/comments/1ygjqh6/unsloth_qwen4_35b_findings_from_huge_quantities/),
  [compressão BF16](https://www.reddit.com/r/LocalLLaMA/comments/1ygl022/lossless_compression_of_bf16_engram_table_by_35/),
  [pergunta sobre BF16 no Qwen4](https://yomotherboard.com/question/should-i-use-the-bf16-n-gram-table-with-quantized-qwen4/).
