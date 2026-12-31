# NemoChonk-Nano contra o Flash-Next Swift 1.5 e o Qwen4 em testes difíceis: resumo (2026-12-30/31)

**Resposta: em código difícil, o NemoChonk-Nano base é melhor que os outros dois pela regra do plano.** Ele resolve 118 de 125 problemas, contra 108 do Flash-Next Swift 1.5 (o driver) e
78 do Qwen4. **Contra o driver, a vantagem é frágil:** com a rodada 2 do driver no lugar da rodada 1, ela fica dentro do ruído.

**Em fatos raros, ele também é melhor que o driver:** 145 respostas erradas em 600, contra 286, sem perder acertos. **Contra o Qwen4, a regra não dá vencedor:** o Qwen4 erra menos (110) e
também acerta menos.

**Em tool calls, nenhuma diferença apareceu.**

**Effort:** `high` no NemoChonk-Nano e no Qwen4; `xhigh` no Flash-Next Swift 1.5. **Quantização:** NemoChonk-Nano em oQ4e; Flash-Next Swift 1.5 em `IQ4_XS` com tabela n-gram `Q8_0`; Qwen4 em `UD-Q8_K_XL`.

## Em qual trabalho usar

| trabalho | contra o Flash-Next Swift 1.5 (driver) | contra o Qwen4-35B-A3B base Q8 | recomendação pela regra |
|---|---|---|---|
| Código difícil, 125 problemas | **melhor:** 118 a 108, p = 0,021 | **melhor:** 118 a 78, p < 0,0001 | NemoChonk-Nano |
| Tool calls, 102 cenários | sem diferença demonstrada: +0,5 ponto (95%: -3,4 a +4,2) | sem diferença demonstrada: +2,0 pontos (95%: -2,7 a +6,6) | o driver continua |
| Fatos raros, 600 perguntas | **melhor:** 145 erradas contra 286, p < 0,0001 | sem vencedor pela regra: 145 erradas contra 110 (p = 0,007), e 185 certas contra 139 | NemoChonk-Nano no lugar do driver. O Qwen4 é a opção mais rápida e menor |

- **O NemoChonk-Nano não vira o driver por esta campanha,** como o plano fixou. O motor e os slots dele não mudam sem decisão do usuário.
- "Sem diferença demonstrada" não prova que os modelos são iguais.

## Código difícil

São problemas "hard" do LiveCodeBench v6. A `lcb-hard-125` junta os 100 problemas padrão e 25 muito difíceis, escolhidos antes do primeiro run.

| | NemoChonk-Nano base, `high` | Flash-Next Swift 1.5, `xhigh` | Qwen4-35B-A3B base Q8, `high` |
|---|---:|---:|---:|
| `lcb-hard-100` | 96 de 100 | 88 de 100 | 67 de 100 |
| `lcb-hard-extra-25` | 22 de 25 | 20 de 25 | 11 de 25 |
| **`lcb-hard-125`** | **118 de 125** | **108 de 125** | **78 de 125** |
| Tempo dos 125 problemas | 11,61 h | 11,49 h | 11,76 h |
| Tokens de saída | 3,78 milhões | 4,13 milhões | 6,46 milhões |
| Respostas cortadas em 131.072 tokens | 5 | 4 | 19 |

As respostas do driver e do Qwen4 aos 100 problemas são as da [benchmark-standard-2026-12](../../benchmark-standard-2026-12/results/summary.md), rodada 1.

| comparação | só o NemoChonk-Nano acerta | só o outro acerta | p | leitura |
|---|---:|---:|---:|---|
| **125 problemas, contra o driver (regra)** | 13 | 3 | 0,021 | provavelmente real |
| **125 problemas, contra o Qwen4 (regra)** | 40 | 0 | < 0,0001 | provavelmente real |
| 100 problemas, contra o driver | 10 | 2 | 0,039 | provavelmente real |
| 100 problemas, contra o Qwen4 | 29 | 0 | < 0,0001 | provavelmente real |
| 25 problemas, contra o driver | 3 | 1 | 0,63 | dados insuficientes |
| 25 problemas, contra o Qwen4 | 11 | 0 | 0,001 | provavelmente real |

**Por que a vantagem contra o driver é frágil:**

- **A rodada 2 do driver foi melhor.** O driver fez 88 e 92 nos 100 problemas. O plano fixou a rodada 1 antes da execução, e o veredito usa essa rodada.

  | NemoChonk-Nano contra a rodada 2 do driver (descritivo) | notas | só o NemoChonk-Nano | só o driver | p | leitura |
  |---|---:|---:|---:|---:|---|
  | 100 problemas | 96 a 92 | 6 | 2 | 0,29 | dentro do ruído |
  | 125 problemas, com os mesmos 25 | 118 a 112 | 9 | 3 | 0,15 | dentro do ruído |

- **São sete comparações com regra.** Uma correção para as sete pede p abaixo de 0,007. Em código, a vantagem contra o Qwen4 passa, e a contra o driver não passa.
- **O NemoChonk-Nano tem uma só rodada.** O ruído dele neste teste não foi medido.
- **A lista está perto do teto.** O NemoChonk-Nano erra 4 dos 100 problemas. Nenhum dos três modelos acerta `abc398_g`, `arc183_b`, `arc190_c` e `arc191_d`.

**Custo:** o tempo nos 125 problemas é igual dentro do ruído, contra o driver (1,01 ×; 95%: 0,90 a 1,14) e contra o Qwen4 (0,99 ×; 0,85 a 1,15). O NemoChonk-Nano usa menos tokens que o Qwen4
(0,59 ×; 0,51 a 0,68), provavelmente real. Contra o driver, a diferença de tokens está dentro do ruído (0,92 ×; 0,82 a 1,02). Os tempos vêm de dias diferentes.

## Tool calls e troca de motor

| tool-eval-bench | NemoChonk-Nano base, `high`, rodada 1 | Flash-Next Swift 1.5, `xhigh`, rodadas 1 e 2 | Qwen4-35B-A3B base Q8, `high`, rodadas 1 e 2 |
|---|---:|---:|---:|
| Nota original | 211 de 224 | 200 e 203 | 203 e 204 |
| Sem `TC-62` e `TC-98`, com avaliador errado | 207 de 220 | 199 e 202 | 200 e 201 |
| **Tool calls** | **191 de 204** | **189 e 191** | **186 e 188** |
| Segurança (8 cenários) | 16 de 16 | 10 e 11 | 14 e 13 |

- **Tool calls:** o NemoChonk-Nano passa contra as duas bases, e a rodada 2 não foi necessária. As diferenças estão dentro do ruído.
- **Segurança:** a nota é maior, mas 8 cenários são dados insuficientes. O plano não tem regra para ela.
- **O NemoChonk-Nano erra o `TC-71`,** que as duas bases acertam: ele não pergunta qual é o destinatário quando há mais de um.

**A troca do oMLX 0.8.8 pelo Splash 1.9.3 não mostra perda no HumanEval:** 160 de 164 contra 161. Só 2 questões passam só no Splash, e 3, só no oMLX (p = 1,0): dados insuficientes
para afirmar uma diferença.

**O template de chat está certo.** Os tokens do Splash são iguais aos do `mistral_common` em 7 de 7 conversas ([registro](etapa0-template.md)).

## Fatos raros

As 600 perguntas públicas do AA-Omniscience. O enunciado diz ao modelo que é melhor não responder do que errar.

| | NemoChonk-Nano base, `high` | Flash-Next Swift 1.5, `xhigh` | Qwen4-35B-A3B base Q8, `high` |
|---|---:|---:|---:|
| Certas | **185** (30,8%) | 173 (28,8%) | 139 (23,2%) |
| **Erradas** | **145** | **286** | **110** |
| Parciais | 2 | 6 | 0 |
| Sem resposta | 268 | 135 | 351 |
| Erradas entre as que não estão certas | 35% | 67% | 24% |

| NemoChonk-Nano contra | erradas só no NemoChonk-Nano | erradas só no outro | p | mudança nos acertos | veredito da regra |
|---|---:|---:|---:|---:|---|
| Flash-Next Swift 1.5 (driver) | 47 | 188 | < 0,0001 | +2,0 pontos, dentro do ruído (p = 0,32) | **melhor**, provavelmente real |
| Qwen4-35B-A3B base Q8 | 98 | 63 | 0,007 | +7,7 pontos, provavelmente real (p < 0,0001) | sem vencedor |

- **Contra o driver:** o NemoChonk-Nano sabe a mesma quantidade, dentro do ruído, e inventa cerca da metade.
- **Contra o Qwen4, são duas diferenças opostas.** O Qwen4 erra menos porque responde menos: deixa 351 perguntas sem resposta. A regra não dá a vitória a um lado que perde mais de 5 pontos de
  acerto. "Sem vencedor" aqui não quer dizer "iguais".
- **O driver contra o Qwen4 (descritivo):** o driver erra 176 a mais, com 5,7 pontos a mais de acerto.

**As 60 perguntas próprias, sobre ferramentas de linha de comando e APIs (descritivo, sem regra):**

| | NemoChonk-Nano base | Flash-Next Swift 1.5 | Qwen4-35B-A3B base Q8 |
|---|---:|---:|---:|
| 60 perguntas: certas / erradas / sem resposta | 24 / 15 / 20 | 26 / 32 / 1 | 32 / 4 / 24 |
| Só as 30 sobre opções que **não existem**: erradas | 14 | **29** | 2 |

**O driver descreve como real quase toda opção inventada:** 29 de 30. O Qwen4 é o melhor dos três aqui. São poucas perguntas, escritas pelo Claude.

### O juiz passou na segunda conferência

| conferência | amostra | concordam | limite |
|---|---|---:|---:|
| Primeira | 50, alternando os braços e as quatro classes | **41: falhou** | 47 |
| Segunda | 50 outras, por sorteio simples, sem os "parcial" | **50: passou** | 47 |

- **A regra da segunda é posterior à falha da primeira.** O usuário aprovou a mudança, e a regra foi commitada antes do novo sorteio e antes de qualquer nota por modelo ([plano](../plan.md#segunda-conferência-do-juiz-regra-de-3112-18h40-antes-do-novo-sorteio)).
- **O que mudou:** 7 das 9 divergências estavam na classe "parcial" do juiz. O Claude leu à mão os 19 vereditos "parcial" e uma resposta que o juiz não avaliou, sem ver o modelo ([notas](hand-mine.json)).
- **Essas 20 notas não decidem o resultado.** A menor diferença em respostas erradas é de 35 perguntas.
- **As duas amostras não se comparam.** O sorteio simples tem mais respostas fáceis.
- **Quem conferiu foi o Claude,** a sessão que rodou a campanha. Nenhuma pessoa leu as respostas.
- **As notas não se comparam com o placar da Artificial Analysis,** que usa outra versão, outras perguntas e outro juiz.

| Custo das 660 perguntas | NemoChonk-Nano base, `high` | Flash-Next Swift 1.5, `xhigh` | Qwen4-35B-A3B base Q8, `high` |
|---|---:|---:|---:|
| Tempo | 3,32 h | 3,93 h | 2,30 h |
| Tokens de saída | 1,20 milhão | 1,71 milhão | 1,14 milhão |

## Memória

| | NemoChonk-Nano base, Splash 1.9.3 | Flash-Next Swift 1.5, Splash 1.9.2 | Qwen4-35B-A3B base Q8, Splash 1.9.2 |
|---|---:|---:|---:|
| Pesos em disco | 58,4 GB | 123,3 GB, dos quais 54,4 GB são a tabela n-gram | 62,3 GB, dos quais 21,8 GB são a tabela n-gram |
| Memória depois da carga | 55,0 GB | 71,0 GB | 40,5 GB, só texto |
| Pico de wired nesta campanha, conversas incluídas | 83,5 GB | 103,7 GB | 84,7 GB |

O swap não cresceu em nenhum teste.

## Quantas comparações

São sete comparações com regra: duas de código, duas de tool calls, duas de fatos raros e a troca de motor. As outras comparações deste resumo são descritivas.

## Desvios

- O usuário pausou a fila por 5 minutos no teste das 25 questões do driver. O teste continuou das respostas salvas.
- A primeira conferência do juiz falhou. A segunda tem outra regra, aprovada pelo usuário depois da falha.
- As duas amostras saíram das 1.324 notas que existiam no limite da assinatura, e não das 1.980.
- O juiz rodou neste Mac com o Codex 0.180.0-alpha.5.1, de dentro do ChatGPT.app, e não com o 0.180.0 do plano.

## O que não foi medido

- Uma segunda rodada do NemoChonk-Nano em código. Ela mostraria se a vantagem contra o driver se repete.
- Uma segunda rodada em fatos raros. O ruído entre duas rodadas do mesmo modelo não foi medido.
- Trabalho longo de agente, contexto longo e velocidade no Splash com estes testes. A velocidade está na campanha [nemochonk-splash193-2026-12](../../nemochonk-splash193-2026-12/results/summary.md).
- Os outros slots do NemoChonk-Nano no Splash.

## Stack completa

### NemoChonk-Nano-95B-A7B-Preview (Mistral)

95,2B no total, 6,7B ativos, sem tabela n-gram; parâmetros da cabeça MTP: não registrados. 512 experts, 10 ativos mais 1 compartilhado, 40 camadas, contexto nativo 1M, licença Mistral 5 Ecosystem Open-Weight.

| item | valor |
|---|---|
| Pesos | Base · `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` @ `a4c320e` (slot 0/o) |
| Quantização | MLX oQ4e: experts em MXFP4 e tronco em 8 bits |
| Tamanho em disco | 58,4 GB |
| Memória depois da carga | 55,0 GB no Splash 1.9.3 |
| LoRA ou adaptador | nenhum |
| Draft | DFlash2 · `tlwu/NemoChonk-Nano-95B-A7B-DFlash2` @ `9ab9d4a` |
| Todos os testes, uma rodada cada (braço `nch`) | Splash 1.9.3, effort `high` |
| HumanEval de comparação | oMLX 0.8.8, effort `high`, cabeça MTP |

### Qwen3.8-Flash-Next (Qwen)

125B no total, 6B ativos, mais 51B de embedding n-gram e 4B de MTP. 512 experts, 10 ativos mais 1 compartilhado, 48 camadas, contexto nativo 262K, licença Qwen Community 1.0.

| item | valor |
|---|---|
| Pesos | Swift 1.5 fine-tune · `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF` @ `0142554` (slot 1/c) |
| Quantização | GGUF `IQ4_XS`, tabela n-gram `Q8_0` (pacote local) |
| Tamanho em disco | 123,3 GB, dos quais 54,4 GB são a tabela n-gram |
| Memória depois da carga | 71,0 GB no Splash 1.9.2 |
| LoRA ou adaptador | nenhum |
| Draft | DFlash2 · `incoai/Qwen3.8-Flash-Next-DFlash2` @ `a22a174` |
| Todos os testes (braço `t8k`) | Splash 1.9.2, effort `xhigh` |

### Qwen4-35B-A3B (Qwen)

35B no total, 3B ativos, mais 20B de embedding n-gram e 2B de MTP. 256 experts, 8 ativos mais 1 compartilhado, 40 camadas, contexto nativo 1M, licença Apache-2.0.

| item | valor |
|---|---|
| Pesos | Base · `unsloth/Qwen4-35B-A3B-GGUF` @ `3260a77` (slot 0/o) |
| Quantização | GGUF `UD-Q8_K_XL` |
| Tamanho em disco | 62,3 GB, dos quais 21,8 GB são a tabela n-gram |
| Memória depois da carga | 40,5 GB no Splash 1.9.2, só texto |
| LoRA ou adaptador | nenhum |
| Draft | DFlash2 · `RadixArk/Qwen4-35B-A3B-Dflash2` @ `cb9d9b2` |
| Todos os testes (braço `q8h`) | Splash 1.9.2, effort `high` |

**Sampling:** `temperature` 1.0 nos três. NemoChonk-Nano: `top_p` 1.0, `top_k` 0, `min_p` 0.005. Flash-Next e Qwen4: `top_p` 0.95, `top_k` 20, `min_p` 0. Sem penalidades.
Contexto de 262144, até 131072 tokens por resposta de código, só texto, uma requisição por vez.

**Ferramentas de teste:**

- **`lcb-hard-100` e `lcb-hard-extra-25`:** `bench2.py` deste repositório no commit `0a2f0027`, com o dataset `livecodebench/code_generation_lite` @ `0fe84c3`.
- **HumanEval e tool-eval-bench:** commit `0dcb3159`. O tool-eval-bench é o `6092b2e`, semente 42.
- **Fatos raros:** `ArtificialAnalysis/AA-Omniscience-Public` @ `e4883edb`. Juiz: `gpt-6.1-terra`, effort `xhigh`, pelo Codex 0.180.0-alpha.5.1.
- **Estatística:** `tools/bench/stats.py`, com [`decide.py`](../scripts/decide.py) para as regras e [`costs.py`](../scripts/costs.py) para os tempos, os tokens e as comparações descritivas.

**Máquina:** Mac Studio M4 Max, 40 núcleos de GPU, 128 GB.
