# Splash 1.9.2 com o driver Flash-Next (Swift 1.5) e velocidade dos slots: resumo (2026-12-26/27)

**Effort:** `xhigh` no Flash-Next e `high` no Qwen4, o padrão de cada launcher. **Quantização:** Flash-Next Swift 1.5 em `IQ4_XS` com tabela n-gram `Q8_0`; Qwen4 1/c em `Q8_0`; Qwen4 3/uc em `UD-Q8_K_XL`. Todas as medidas são só de texto.

## Vereditos

- **Parte A: PASSA em todas as regras.** O Splash 1.9.2 mantém o decode, a memória e as duas sessões do driver. Ele corta o primeiro token frio a 128K em 16% e o turno em 5,5%.
- **Parte C: medida completa.** Os quatro slots têm agora velocidade nas faixas do plano, com 3 boots por faixa, sem erro e sem swap.
- **Etapa 9: PASSA nos dois drivers.** Os 50 pedidos com imagem estão certos, e o Qwen4 1/c fica mais rápido na 1.9.2.
- **Os cinco slots do Splash rodam a 1.9.2 desde 27/12**, por decisão do usuário. A 1.8.2 continua instalada para o rollback.
- **Esta campanha não mediu a qualidade das respostas.** A [splash192-quality-2026-12](../../splash192-quality-2026-12/results/summary.md) mediu depois o Flash-Next 1/c na 1.9.2: PASS, 252 contra 255 de 264, dentro do ruído. Os outros slots continuam sem essa medida.

## Parte A: Flash-Next Swift 1.5 no Splash 1.8.2 e no 1.9.2

A 128K, cada versão tem 3 boots intercalados. O valor é a mediana dos boots. O intervalo é o da razão das médias geométricas (`tools/bench/stats.py`).

| regra | condição | Splash 1.8.2 | Splash 1.9.2 | razão (IC 95%) | leitura | veredito |
|---|---|---:|---:|---|---|---|
| Validade | zero erro, chaves certas, cache ≥ 0,90 | sim | sim | — | — | passa |
| Memória: pico de wired | ≤ +1,0 GB | 78,5 GB | 77,87 GB | −0,63 GB | ruído não medido | passa |
| Memória: swap Δ | ≤ 0,5 GB | 0,0 GB | 0,0 GB | — | — | passa |
| `T_turno` a 128K | ≤ 1,05 × | 5,79 s | 5,47 s | 0,945 (0,897 a 0,986) | provavelmente real | passa |
| Decode quente a 128K | ≥ 0,95 × | 119,7 tok/s | 121,2 tok/s | 1,013 (0,965 a 1,087) | dentro do ruído | passa |
| Cold TTFT a 128K | ≤ 1,05 × | 158,1 s | 132,9 s | 0,840 (0,839 a 0,842) | provavelmente real | passa |
| Duas sessões: TTFT da segunda | ≤ 1,10 × | 2047 ms | 2066 ms, com `--decode-gap 500` | 1,009 | ver abaixo | passa |
| Tool calls | ≥ 19 de 20, sem turno só de thinking | — | 20 de 20, zero | — | — | passa |

São três comparações com intervalo. `T_turno` é a mediana do TTFT do `tool_turn` mais 512 tokens divididos pela mediana do decode quente. O controle do mesmo dia repete a referência antiga do driver (5,8 s, 158 s e 119 tok/s).

**Ruído entre boots.** O decode dos três boots da 1.9.2 varia 4,9% (127,0, 121,1 e 121,2 tok/s). O limite do plano para uma regra inconclusiva é 5%.

**256K, só conferência.** Um boot por versão, sem medida de ruído. Não há falha de memória nem perda.

| medida | Splash 1.8.2 | Splash 1.9.2 | razão |
|---|---:|---:|---:|
| `T_turno` | 5,86 s | 5,43 s | 0,93 |
| Decode quente | 118,2 tok/s | 123,6 tok/s | 1,05 |
| Cold TTFT | 332,7 s | 276,9 s | 0,83 |

**Duas sessões a 128K.** Um boot e 8 rodadas válidas por braço. A faixa mostra o ruído entre rodadas; o ruído entre boots não foi medido.

| braço | TTFT da segunda sessão, mediana (faixa) | maior pausa da primeira sessão | pico de wired |
|---|---:|---:|---:|
| Splash 1.8.2 | 2047 ms (2033 a 2066) | 919 ms | 79,94 GB |
| Splash 1.9.2, `--decode-gap 500` (padrão) | 2066 ms (2046 a 2091) | 679 ms | 79,36 GB |
| Splash 1.9.2, `--decode-gap 5000` | 1279 ms (1271 a 1293) | 1318 ms | 79,17 GB |

- Com o padrão, a segunda sessão espera o mesmo que na 1.8.2, e a primeira sessão pausa menos.
- Com 5000 ms, a segunda sessão responde 0,8 s antes, e a primeira pausa 0,6 s a mais. O padrão já passa, então a troca não precisa da flag.
- O TTFT de 5,2 a 6,3 s dos relatos #1380 e #1387 não apareceu neste teste.

**Tool calls.** As 20 sessões são curtas, com 593 a 1.111 tokens de prompt. O 1.8.2 não rodou esta sonda aqui; a referência dele é 20 de 20 em outra campanha. O pico de wired foi 80,93 GB, o maior da campanha.

## Parte C: velocidade dos slots

Mediana de 3 boots, com o menor e o maior. O slot Flash-Next 1/c a 128K e 256K vem da parte A.

| slot | Splash | contexto | prefill frio | cold TTFT | decode quente | `T_turno` | pico de wired |
|---|---|---:|---:|---:|---:|---:|---:|
| Qwen4 1/c, Kvark Sparkle 2.1 `Q8_0` | 1.8.2 | 32K | 1787 tok/s | 15,3 s | 188,5 tok/s (187,8 a 198,5) | 3,39 s | 43,39 GB |
| | 1.8.2 | 128K | 1679 tok/s | 74,8 s | 184,0 tok/s (180,1 a 195,2) | 3,51 s | 44,71 GB |
| | 1.8.2 | 256K | 1606 tok/s | 159,8 s | 182,9 tok/s (179,2 a 203,7) | 3,57 s | 45,88 GB |
| Qwen4 3/uc, Heretic v3 `UD-Q8_K_XL` com a LoRA do Kvark | 1.8.2 | 32K | 1737 tok/s | 15,7 s | 156,0 tok/s (148,9 a 168,8) | 3,97 s | 44,86 GB |
| | 1.8.2 | 128K | 1635 tok/s | 76,8 s | 163,2 tok/s (159,7 a 167,5) | 3,88 s | 46,08 GB |
| | 1.8.2 | 256K | 1565 tok/s | 164,0 s | 157,1 tok/s (153,5 a 164,4) | 4,05 s | 47,62 GB |
| Flash-Next 1/c, Swift 1.5 `IQ4_XS` | 1.9.2 | 32K | 975 tok/s | 28,0 s | 124,0 tok/s (123,1 a 125,1) | 5,33 s | 74,80 GB |
| | 1.9.2 | 128K | 945 tok/s | 132,9 s | 121,2 tok/s (121,1 a 127,0) | 5,47 s | 76,99 GB |
| | 1.9.2 | 256K, 1 boot | 927 tok/s | 276,9 s | 123,6 tok/s | 5,43 s | 77,87 GB |
| Flash-Next 3/uc, os pesos do 1/c com a LoRA Heretic v2 | 1.9.2 | 32K | 975 tok/s | 28,0 s | 124,1 tok/s (122,0 a 126,3) | 5,33 s | 74,83 GB |
| | 1.9.2 | 128K | 945 tok/s | 132,9 s | 127,4 tok/s (125,8 a 127,8) | 5,27 s | 76,01 GB |

As linhas do Flash-Next 1/c na 1.8.2, da parte A, estão em [part-c.md](part-c.md).

**Slot 3/uc contra o 1/c do mesmo modelo.** O plano não tem regra para esta comparação, e os boots dos slots não foram intercalados. São 15 comparações, então uma leitura isolada pode ser acaso.

| modelo e contexto | `T_turno` (IC 95%) | decode quente (IC 95%) | cold TTFT | leitura |
|---|---|---|---:|---|
| Qwen4, 32K | 1,18 (1,02 a 1,36) | 0,82 (0,69 a 0,98) | 1,03 | provavelmente real nas três medidas |
| Qwen4, 128K | 1,11 (1,04 a 1,20) | 0,88 (0,80 a 0,96) | 1,03 | provavelmente real nas três medidas |
| Qwen4, 256K | 1,15 (0,99 a 1,34) | 0,84 (0,69 a 1,02) | 1,03 | decode e turno dentro do ruído; cold TTFT provavelmente real |
| Flash-Next, 32K | 1,00 (0,96 a 1,04) | 1,00 (0,95 a 1,05) | 1,00 | dentro do ruído |
| Flash-Next, 128K | 0,98 (0,92 a 1,03) | 1,03 (0,96 a 1,11) | 1,00 | dentro do ruído |

No Qwen4, os dois slots usam pesos, quantização e LoRA diferentes. O teste não separa a causa da diferença. No Flash-Next, os pesos são os mesmos, e a LoRA Heretic v2 não mostra custo de velocidade.

## Etapa 9: os launchers na 1.9.2

As regras são de antes do run. A saída completa está em [switch.md](switch.md), e as notas em [etapa9-notes.md](etapa9-notes.md).

| regra | condição | resultado | leitura |
|---|---|---|---|
| Imagens, Flash-Next 1/c e 3/uc | ≥ 9 de 10 em cada slot | 10 e 10 | passa |
| Imagens, Qwen4 0/o, 1/c e 3/uc | ≥ 9 de 10 em cada slot | 10, 10 e 10 | passa |
| Qwen4 1/c a 128K, `T_turno` | ≤ 1,10 × | 3,51 → 2,94 s; 0,837 (0,783 a 0,917) | passa, provavelmente real |
| Qwen4 1/c a 128K, decode quente | ≥ 0,90 × | 184,0 → 218,9 tok/s; 1,190 (1,059 a 1,292) | passa, provavelmente real |
| Qwen4 1/c a 128K, cold TTFT | ≤ 1,10 × | 74,8 → 63,3 s; 0,846 (0,845 a 0,846) | passa, provavelmente real |
| Qwen4 1/c, validade e memória | regras da parte A | sem erro; pico de wired 44,71 → 43,72 GB | passa |
| Qwen4 1/c, tool calls | ≥ 19 de 20 | 20 de 20 | passa |

- Os boots das duas versões do Qwen4 não foram intercalados. Uma diferença entre a madrugada e a manhã pode entrar na razão.
- O Qwen4 3/uc tem um boot na 1.9.2 a 128K: `T_turno` de 3,49 s, decode de 178,2 tok/s e cold TTFT de 65,5 s.
- As imagens são fáceis. Elas mostram que a entrada de imagem funciona, não a qualidade da leitura.

## O que falhou ou se repetiu

Nenhuma linha das filas falhou ou se repetiu: 40 linhas das partes A e C e 10 da etapa 9, com exit 0, swap Δ 0,0 GB em todas.

- **Carga externa na parte A.** O build e os testes de outro projeto usaram a CPU em um boot de cada versão a 128K: o primeiro da 1.9.2 e o terceiro da 1.8.2. O cold TTFT desses boots não mudou. O efeito no decode não foi medido.
- **Parte C sem carga externa.** A potência da CPU ficou abaixo de 5 W em todos os 27 boots.
- **O painel não foi travado**, porque o bloqueio precisa da chave dele. Nenhum outro modelo subiu durante a campanha.
- **A 1.9.2 reescreveu o registro do pack** em `~/Library/Application Support/Splash/models`, que as duas versões usam. Os pesos não mudaram, e a 1.8.2 carregou o driver depois disso.
- **O rig usa macOS 26.7.5**, e o plano dizia 26.6.2.

## Estado do rig no fim

| item | antes | depois |
|---|---|---|
| modelo | `flashnext-concise`, Splash 1.8.2, porta 8585, processo 48002 | o mesmo slot, versão e porta, processo 90893 |
| serviço de embedding | porta 8589, processo 1364 | porta 8589, processo 91333 |

Um pedido curto à porta 8585 e um à 8589 responderam em 2026-12-27 às 03:31. A 1.9.2 fica instalada em `~/.local/opt/qwen38/splash-v1.9.2/`.

**Depois da troca, em 2026-12-27:** `flashnext-concise` no Splash 1.9.2, porta 8585, processo 88549, carregado pelo painel. Um pedido de texto e um com imagem deram a resposta certa. O serviço de embedding está no processo 86432.

## O que a campanha não mediu

- **Qualidade e contexto longo com respostas longas na 1.9.2.** A release avisa que a saída pode mudar.
- **Qwen4 a 32K e 256K na 1.9.2**, e a velocidade do slot Qwen4 0/o na 1.8.2 e na 1.9.2 (ideia `qwen4-original-splash19` do backlog).
- **Mais de duas sessões**, e duas sessões acima de 128K.

Próximo teste: campanha [splash192-quality-2026-12](../../splash192-quality-2026-12/plan.md).

Detalhes: [pré-voo](etapa0-preflight.md), [smoke](etapa1-smoke.md), [parte A](part-a.md), [parte C](part-c.md).

## Stack completa

**[Qwen3.8-Flash-Next](https://huggingface.co/Qwen/Qwen3.8-Flash-Next)** (Qwen): 125B de parâmetros, 6B ativos, mais 51B da tabela n-gram e 4B de MTP · MoE, 512 experts, 10 + 1 compartilhado ativos por token · 48 camadas · contexto nativo de 262K · Qwen Community 1.0

- **Swift 1.5 (slots 1/c e 3/uc):** `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF` @ `0142554` · GGUF `IQ4_XS`, tabela n-gram `Q8_0` (pack local) · draft DFlash2, `incoai/Qwen3.8-Flash-Next-DFlash2` @ `a22a174` · 123,3 GB em disco, dos quais 54,4 GB são a tabela n-gram
  - Na memória depois da carga: 71,6 GB (Splash 1.8.2, registro anterior; 71,8 GB em 5 boots desta campanha) e 71,1 GB (Splash 1.9.2, 11 boots, 2 deles com a amostra antes do fim da carga).
  - Parte A, slot 1/c: Splash 1.8.2 e 1.9.2, effort `xhigh`.
  - Parte C, slot 1/c: Splash 1.9.2, effort `xhigh`.
  - Parte C, slot 3/uc: Splash 1.9.2, effort `xhigh`, LoRA Heretic v2, `jeffpeng3/Swift-1.5-Qwen3.8-Flash-Next-heretic` @ `c6bd0c1`, aplicada em runtime. Na memória: 71,8 GB, em um boot. Nos outros 5, a última amostra antes do primeiro pedido saiu com a carga incompleta.

**[Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B)** (Qwen): 35B de parâmetros, 3B ativos, mais 20B da tabela n-gram e 2B de MTP · MoE, 256 experts, 8 + 1 compartilhado ativos por token · 40 camadas · contexto nativo de 1M · Apache-2.0. Draft dos dois packs: DFlash2, `RadixArk/Qwen4-35B-A3B-Dflash2` @ `cb9d9b2`

- **Kvark Sparkle 2.1 (slot 1/c):** `Egzakta/Kvark-Sparkle-2.1-35B-A3B-GGUF` @ `306a273` · GGUF `Q8_0`, tabela n-gram `IQ4_NL` · LoRA do Kvark já nos pesos · 49,9 GB em disco, dos quais 11,5 GB são a tabela · 39,8 GB na memória (Splash 1.8.2, 9 boots, 2 deles com a amostra antes do fim da carga)
  - Parte C: Splash 1.8.2, effort `high`.
- **Base, uncensored: Heretic v3 (slot 3/uc):** `OS-Software/Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF` @ `a31d288` · GGUF `UD-Q8_K_XL` · LoRA `Egzakta/Kvark-Sparkle-2.1-35B-A3B-LoRA` @ `f2e9a2d`, aplicada em runtime · 62,3 GB em disco, dos quais 21,8 GB são a tabela · 41,6 GB na memória (Splash 1.8.2, 9 boots)
  - Parte C: Splash 1.8.2, effort `high`.

**Sampling:** temperature 1.0, top_p 0.95, top_k 20, min_p 0, sem penalidades. **Servidor:** contexto 262144, `--language-only`, `--verify-rows auto`, `--idle-release off`. **Ferramentas:** `tools/bench/` nos commits `079e0675`, `70edc2de` e `e5986c19`, sem mudança nas ferramentas entre eles. **Máquina:** Mac Studio M4 Max, 40 núcleos de GPU, 128 GB, macOS 26.7.5.
