# Etapa 3 — velocidade dos pesos novos (07/12/2026)

**O `q4j` passa na regra "Velocidade": o turno dele leva de 0,53 a 0,58 do tempo do `k2j` nas três faixas. O
`i2sj` falha: ele ganha a 32K (0,93), mas perde a 128K (1,33) e a 256K (1,87).**

Todos os braços usam o Splash 1.7.7. `k2j` = Swift 1.5 Flash-Next, `q4j` = Qwen4-35B-A3B, `i2sj` =
Swift-Inkling-2-Mini. `cache_probe`, 27 boots (3 por braço e faixa), na ordem do plano, todos com `rc=0`. O
segundo e o terceiro boot de um braço numa faixa pulam o `middle_mutation`, então cada linha tem 13 requests.
Fila `logs/chain-t3.sh`.

## Medidas

| Braço | Contexto | `T_turno` | Razão contra o `k2j` | Cold TTFT | Warm TTFT | Hit (append / tool) | `tool_turn` inteiro | Decode | Wired peak | Livre mínimo | Swap Δ | Needles |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| `k2j` | 32K | 5,9 s | — | 33,1 s | 1,4 s | 0,96/0,96 | 6,1 s | 113,9 | 76,7 GB | 0,06 GB | 0 | 13/13 |
| `q4j` | 32K | 3,4 s | **0,576** | 16,4 s | 0,7 s | 0,96/0,96 | 2,8 s | 195,7 | 30,2 GB | 44,5 GB | 0 | 13/13 |
| `i2sj` | 32K | 5,5 s | **0,932** | 24,4 s | 1,2 s | 0,96/0,96 | 7,3 s | 117,9 | 25,8 GB | 49,0 GB | 0 | 13/13 |
| `k2j` | 128K | 6,1 s | — | 160,8 s | 1,5 s | 0,99/0,99 | 7,2 s | 112,2 | 81,3 GB | 11,6 GB | 0 | 13/13 |
| `q4j` | 128K | 3,2 s | **0,525** | 80,0 s | 0,8 s | 0,99/0,99 | 3,4 s | 216,8 | 32,3 GB | 62,2 GB | 0 | 13/13 |
| `i2sj` | 128K | 8,1 s | **1,328** | 162,2 s | 2,1 s | 0,99/0,99 | 15,1 s | 85,7 | 28,5 GB | 66,9 GB | 0 | 13/13 |
| `k2j` | 256K | 6,1 s | — | 338,0 s | 1,6 s | 1,00/1,00 | 14,5 s | 112,7 | 83,3 GB | 15,0 GB | 0 | 13/13 |
| `q4j` | 256K | 3,5 s | **0,574** | 170,5 s | 0,9 s | 1,00/1,00 | 7,2 s | 193,2 | 34,0 GB | 63,6 GB | 0 | 13/13 |
| `i2sj` | 256K | 11,4 s | **1,869** | 470,8 s | 3,4 s | 1,00/1,00 | 18,1 s | 64,0 | 31,9 GB | 67,3 GB | 0 | 12/13 |

- **`T_turno`** usa um tamanho fixo de resposta. O "`tool_turn` inteiro" é a mediana do tempo real, que muda
  com o número de tokens que cada peso escreve.
- **Needle do `i2sj` a 256K:** o `middle_mutation` do primeiro boot parou por `length` em 4096 tokens. É um
  corte, não uma resposta errada. Nenhum erro HTTP em 117 requests.
- **Memória:** o `q4j` e o `i2sj` usam cerca de 50 GB a menos de memória wired que o `k2j`.

## Por que o `i2sj` perde em contexto longo

O log do servidor dá tokens por segundo e tokens aceitos por ciclo do draft. A divisão dos dois dá os ciclos
por segundo. Médias dos 13 requests de contexto cheio:

| Braço | Ciclos/s a 32K | a 128K | a 256K | Tokens por ciclo (32K / 128K / 256K) |
|---|---:|---:|---:|---|
| `k2j` | 29,0 | 28,4 | 27,8 | 3,92 / 3,90 / 4,04 |
| `q4j` | 45,2 | 42,7 | 42,3 | 4,33 / 4,88 / 4,58 |
| `i2sj` | 28,0 | 20,7 | 15,3 | 4,18 / 4,22 / 4,12 |

O draft do `i2sj` acerta o mesmo em todas as faixas. O que cai é o número de ciclos por segundo: 45% a menos a
256K que a 32K. O `k2j` e o `q4j` perdem de 4% a 6%.

A variação de decode entre boots do mesmo braço vem do texto: a sonda usa `temperature 1.0`, e o draft acerta
mais ou menos tokens conforme a resposta.

## Idioma (Step 2)

Sem medida. O `cache_probe` só guarda o texto das respostas erradas. A regra "Idioma" usa as sessões de tool da
etapa 4, as respostas da bateria e os transcripts da matriz.

## Vereditos

| Regra | `q4j` | `i2sj` |
|---|---|---|
| **Velocidade** (`T_turno` ≤ o do `k2j` a 128K e a 256K, com todos os gates) | **passa** (0,525 e 0,574) | **falha** (1,328 e 1,869) |

O `decide.py` confere também 32K; os dois braços passam nessa faixa. Fontes: `*-t3p*.jsonl` nesta pasta.
