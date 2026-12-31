# NemoChonk-Nano base no Splash 1.9.3 contra o oMLX 0.8.9: resumo (2026-12-29/30)

**Resposta:** o Splash é mais rápido com o mesmo pack. A 128K, o turno de agente leva 5,92 s contra 7,16 s no oMLX: razão de 0,825 (IC 95% de 0,811 a 0,840), provavelmente real.

| Splash 1.9.3 sobre oMLX 0.8.9 | 32K, razão (IC 95%) | 128K, razão (IC 95%) | leitura |
|---|---|---|---|
| Turno de agente, `T_turno` (menor é melhor) | 0,841 (0,772 a 0,915) | 0,825 (0,811 a 0,840) | provavelmente real |
| Decode quente (maior é melhor) | 1,164 (1,048 a 1,291) | 1,160 (1,129 a 1,193) | provavelmente real |
| Primeiro token frio (menor é melhor) | 0,793 (0,792 a 0,793) | 0,794 (0,787 a 0,800) | provavelmente real |
| Decode por tipo de texto, 8 tarefas (maior é melhor) | 1,015 (0,964 a 1,081) | 1,041 (0,991 a 1,096) | **dentro do ruído** |

- **O ganho do prefill é claro.** O ganho do decode depende do texto: aparece na sonda de turno e não aparece na média de 8 tipos de texto.
- **Veredito da regra fixada: `test the quality`.** As duas condições passam. O próximo passo é o teste de qualidade, e o motor do slot 0/o não muda agora.
- **O Flash-Next Swift 1.5 continua mais rápido no turno a 128K:** o NemoChonk leva 1,096 × o tempo dele (1,038 a 1,156), provavelmente real. A 32K, a diferença está dentro do ruído.

**Effort:** `high` no NemoChonk, nos dois motores; `xhigh` no Flash-Next. **Quantização:** NemoChonk em oQ4e; Flash-Next Swift 1.5 em `IQ4_XS` com tabela n-gram `Q8_0`. Um pedido por vez, só texto.

## Regra fixada antes do run

| condição | resultado | estatística | veredito |
|---|---|---|---|
| Validade: zero erro, chaves certas, cache ≥ 0,90, cache frio vazio | 14 starts de turno e 128 respostas de decode, sem erro | — | passa |
| `T_turno` a 128K ≤ 0,90 ×, com o IC inteiro abaixo de 1 | 0,825 | IC 95% de 0,811 a 0,840 | passa |
| `T_turno` a 32K ≤ 1,05 × | 0,841 | IC 95% de 0,772 a 0,915 | passa |

São 14 comparações com intervalo: 6 entre motores, 6 com o Flash-Next e 2 por tipo de texto. Uma leitura isolada pode ser acaso.

**Uma conta feita depois do run, fora da regra.** O `T_turno` usa o decode da sonda de turno. Com o decode médio dos 8 tipos de texto, o turno a 128K iria de 7,99 s para 7,25 s, 0,91 ×. A 32K, iria de 7,32 s para 6,93 s, 0,95 ×. O veredito não muda, porque a regra é a do plano. Mas o ganho em texto comum deve ficar mais perto de 9% que de 17%.

## Turno de agente

Mediana de 3 starts intercalados por motor. A 256K há um start por motor, então **o ruído não foi medido**.

| contexto | medida | oMLX 0.8.9 | Splash 1.9.3 | razão | leitura |
|---|---|---:|---:|---:|---|
| 32K | `T_turno` | 6,56 s | 5,60 s | 0,841 | provavelmente real |
| | Decode quente | 96,9 tok/s | 110,6 tok/s | 1,164 | provavelmente real |
| | Primeiro token frio | 28,1 s | 22,3 s | 0,793 | provavelmente real |
| 128K | `T_turno` | 7,16 s | 5,92 s | 0,825 | provavelmente real |
| | Decode quente | 92,0 tok/s | 106,5 tok/s | 1,160 | provavelmente real |
| | Primeiro token frio | 135,4 s | 107,7 s | 0,794 | provavelmente real |
| 256K, 1 start | `T_turno` | 8,60 s | 5,94 s | 0,690 | ruído não medido |
| | Decode quente | 77,5 tok/s | 111,7 tok/s | 1,441 | ruído não medido |
| | Primeiro token frio | 293,2 s | 233,7 s | 0,797 | ruído não medido |

`T_turno` é o tempo até o primeiro token do `tool_turn` mais 512 tokens no decode quente. A razão é a das médias geométricas dos starts.

## Decode por tipo de texto

8 tarefas × 2 respostas × 2 starts por motor, de até 1.024 tokens. O intervalo da tabela do início vem da variação entre as 8 tarefas.

| texto | 32K: oMLX | 32K: Splash | razão | 128K: oMLX | 128K: Splash | razão |
|---|---:|---:|---:|---:|---:|---:|
| SQL | 87,7 | 106,4 | 1,21 | 86,9 | 104,3 | 1,20 |
| Resumo do log | 89,6 | 97,5 | 1,09 | 83,1 | 90,2 | 1,09 |
| Python | 87,0 | 90,0 | 1,03 | 82,6 | 87,4 | 1,06 |
| Swift | 85,9 | 85,2 | 0,99 | 83,1 | 84,5 | 1,02 |
| Refatoração | 85,2 | 83,4 | 0,98 | 79,6 | 78,5 | 0,99 |
| Prosa em português | 78,4 | 76,5 | 0,98 | 74,4 | 75,7 | 1,02 |
| Prosa em inglês | 83,2 | 76,8 | 0,92 | 74,8 | 79,8 | 1,07 |
| Análise | 81,3 | 76,6 | 0,94 | 77,2 | 70,9 | 0,92 |

Valores em tok/s. Uma tarefa isolada não tem medida de ruído. SQL e o resumo do log favorecem o Splash nos dois contextos, e a análise favorece o oMLX nos dois.

**Os contadores dos motores são coerentes com essa diferença entre as sondas** ([draft-stats.json](draft-stats.json)):

| | Tokens por ciclo: oMLX | Splash | Tempo por ciclo: oMLX | Splash |
|---|---:|---:|---:|---:|
| Sonda de turno, 128K | 2,23 a 2,50 | 3,30 a 3,38 | 24,2 a 25,8 ms | 30,0 a 30,8 ms |
| 8 tipos de texto, 32K e 128K | 1,85 a 1,87 | 2,38 a 2,46 | 21,8 a 22,5 ms | 28,6 a 28,7 ms |

Cada ciclo do Splash entrega mais tokens e demora mais. No texto da sonda de turno, os tokens a mais pagam a demora. Nos 8 tipos de texto, os dois efeitos quase se anulam.

## Distância até o Flash-Next Swift 1.5

Os dois modelos rodam no Splash. As medidas do Flash-Next são as gravadas em [splash192-quick-2026-12](../../splash192-quick-2026-12/results/summary.md), no Splash 1.9.2.

| contexto | medida | Flash-Next Swift 1.5, effort `xhigh` | NemoChonk base, effort `high` | razão (IC 95%) | leitura |
|---|---|---:|---:|---|---|
| 32K | `T_turno` | 5,33 s | 5,60 s | 1,030 (0,931 a 1,141) | dentro do ruído |
| | Decode quente | 124,0 tok/s | 110,6 tok/s | 0,914 (0,807 a 1,034) | dentro do ruído |
| | Primeiro token frio | 28,0 s | 22,3 s | 0,796 (0,796 a 0,797) | provavelmente real |
| 128K | `T_turno` | 5,47 s | 5,92 s | 1,096 (1,038 a 1,156) | provavelmente real |
| | Decode quente | 121,2 tok/s | 106,5 tok/s | 0,865 (0,808 a 0,927) | provavelmente real |
| | Primeiro token frio | 132,9 s | 107,7 s | 0,810 (0,808 a 0,812) | provavelmente real |
| 256K, 1 start | `T_turno` | 5,43 s | 5,94 s | 1,093 | ruído não medido |
| | Decode quente | 123,6 tok/s | 111,7 tok/s | 0,904 | ruído não medido |
| | Primeiro token frio | 276,9 s | 233,7 s | 0,844 | ruído não medido |

Esta comparação é entre modelos, com efforts, versões do Splash e dias diferentes. Ela mede a velocidade de gerar tokens, não o tempo para terminar uma tarefa. O decode por tipo de texto do Flash-Next não foi medido.

## Memória

| | oMLX 0.8.9 | Splash 1.9.3 |
|---|---:|---:|
| Depois da carga | 55,8 GB (8 starts, 55,3 a 56,8) | 55,0 GB (3 starts, 54,7 a 55,1) |
| Pico de wired nos testes, conversas incluídas | 67,1 GB | 59,9 GB |
| Crescimento do swap | 0,0 GB | 0,0 GB |

Depois do primeiro start, o Splash carrega o pack em menos de 10 s, e a amostra é de 5 em 5 s. Em 5 dos 8 starts de turno, a última amostra antes do primeiro pedido saiu no meio da carga, e eles ficam fora do valor.

## O que falhou ou se repetiu

- **Nenhuma linha falhou ou se repetiu:** 2 do smoke e 18 da medida, todas com exit 0. Nenhum script da medida mudou depois do smoke.
- **O smoke confirmou o draft.** O registro do Splash aponta para a revisão `9ab9d4a`, e o `/status` mostra tokens propostos e aceitos. O Splash informa 0,51 GB para o draft, e o arquivo tem 1,12 GB. A causa dessa diferença não foi verificada.
- **`draft_stats.py` é posterior ao run.** Ele só lê os logs.

## O que a campanha não mediu

- **Qualidade e tool calls no Splash.** O motor escreve o prompt com um template próprio e guarda o KV em `int8`. As notas do oMLX não valem para ele.
- **Ruído a 256K**, sessões paralelas, imagens e os outros slots do NemoChonk.

Detalhes: [comparison.md](comparison.md), que o `compare.py` escreve.

## Stack completa

**[NemoChonk-Nano-95B-A7B-Preview](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview)** (Mistral): 95,2B de parâmetros, 6,7B ativos · sem tabela n-gram; parâmetros da cabeça MTP: não registrados · MoE, 512 experts, 10 + 1 compartilhado ativos por token · 40 camadas · contexto nativo de 1M · Mistral 5 Ecosystem Open-Weight

- **Base (slot 0/o):** `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` @ `a4c320e` · MLX oQ4e, experts em MXFP4 e tronco em 8 bits · 58,4 GB em disco · 55,0 GB na memória (Splash 1.9.3) e 55,8 GB (oMLX 0.8.9)
  - Turno de agente e decode por tipo de texto, braço `splash`: Splash 1.9.3, effort `high`, draft DFlash2 `tlwu/NemoChonk-Nano-95B-A7B-DFlash2` @ `9ab9d4a` (1,12 GB em disco).
  - Turno de agente e decode por tipo de texto, braço `omlx`: oMLX 0.8.9, effort `high`, Lightning MTP com a cabeça do pack.

**[Qwen3.8-Flash-Next](https://huggingface.co/Qwen/Qwen3.8-Flash-Next)** (Qwen): 125B de parâmetros, 6B ativos, mais 51B da tabela n-gram e 4B de MTP · MoE, 512 experts, 10 + 1 compartilhado ativos por token · 48 camadas · contexto nativo de 262K · Qwen Community 1.0

- **Swift 1.5 (slot 1/c):** `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF` @ `0142554` · GGUF `IQ4_XS`, tabela n-gram `Q8_0` · draft DFlash2, `incoai/Qwen3.8-Flash-Next-DFlash2` @ `a22a174` · 123,3 GB em disco, dos quais 54,4 GB são a tabela n-gram · 71,1 GB na memória (Splash 1.9.2)
  - Turno de agente, medida gravada: Splash 1.9.2, effort `xhigh`.

**Sampling:** NemoChonk com temperature 1.0, top_p 1.0, top_k 0, min_p 0.005; Flash-Next com temperature 1.0, top_p 0.95, top_k 20, min_p 0. **Servidor:** contexto 262144, só texto. Splash com `--verify-rows auto` e `--idle-release off`; oMLX com `--max-concurrent-requests 1`, `--memory-guard balanced` e `--paged-ssd-cache-max-size 100GB`. **Ferramentas:** `tools/bench/` nos commits `50779d28` (smoke) e `9309b7a1` (medida), sem mudança nas ferramentas entre eles. **Máquina:** Mac Studio M4 Max, 40 núcleos de GPU, 128 GB, macOS 26.7.5.
