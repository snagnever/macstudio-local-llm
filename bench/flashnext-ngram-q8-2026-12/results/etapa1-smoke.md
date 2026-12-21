# Task 1: smoke do `t8k` a 32K (2026-12-16)

**Regra "Carga": passa.** O Splash 1.8.2 sobe o pack `t8`, e o `/status` mostra a tabela com 51.880 MiB.

Fila: `logs/chain-smoke.log`, 18:00 a 18:16, `rc=0`. Um boot, uma repetição.

| medida | valor | fonte |
|---|---|---|
| início da carga até `Ready` | 25 s (18:13:34 a 18:13:59) | log do boot |
| carga dos pesos | 10,77 s | log do boot |
| `streamed_table.table_bytes` | 54.400.261.120 (51.880 MiB) | último `/status` |
| cache de linhas da tabela | 2.097.152 linhas de capacidade, 430.276.608 bytes; 74.924 linhas em uso, 0 descartes | último `/status` |
| acerto do cache de linhas | prefill 0,954; decode 0,708 | último `/status` |
| leitura da tabela no SSD | 12.737.080 bytes, 0 erros | último `/status` |
| pico de memória wired | 76,46 GB | `smoke.jsonl` |
| swap Δ | 0,0 GB | `smoke.jsonl` |
| needles | 15 de 15 (5 cenários, 3 posições) | `smoke.jsonl` |

| cenário | TTFT (ms) | decode (tok/s) | tokens do cache |
|---|---:|---:|---:|
| cold | 32.475 | 120,4 | 32 |
| identical | 40 | 131,3 | 27.296 |
| append | 1.344 | 135,2 | 27.296 |
| middle_mutation | 32.569 | 124,1 | 32 |
| tool_turn | 1.385 | 117,6 | 27.296 |

- O script não grava o tempo até `/health`. A tabela usa a linha `Ready` do log. Antes da carga, o Splash instalou a
  seleção do pack pela primeira vez, e esse tempo não entra nos 25 s.
- O log tem erros `not_found` em `POST /v1/tokenize`. O Splash não tem essa rota, e os 5 pedidos de chat terminaram sem erro.
- O `run-candidate.sh` avisou que a memória não assentou em 120 s antes do boot e seguiu.
- O smoke não tem um boot do `k2k`. Ele não compara os braços.
