# Task 4: smoke do `t5k` a 256K (2026-12-17)

**`SMOKE t5k: pass`.** O `Q5_K_L` carrega e responde a 256K sem aumentar o swap. A fila `q5-speed` pode rodar.

Fila: `logs/chain-q5-smoke.log`, 04:55 a 05:19, `rc=0`. Um boot, uma repetição, `iogpu.wired_limit_mb` = 124518.

| medida | valor | fonte |
|---|---:|---|
| pico de memória wired | 109,23 GB | `logs/t5k-262144-t1.0-smoke-mem.jsonl` |
| menor valor de "Pages free" | 0,06 GB | mesmo arquivo |
| memória fora de wired e do compressor, no pior caso | 26,1 GB | 137,44 − 109,23 − 2,11 |
| swap antes, máximo e Δ | 0,79, 0,79 e 0,0 GB | mesmo arquivo e `smoke.jsonl` |
| pesos do modelo no plano do Splash | 96,54 GB | último `/status` |
| orçamento máximo do Splash | 123,70 GB | último `/status` |
| needles | 15 de 15 | `smoke.jsonl` |

| cenário | TTFT (ms) | decode (tok/s) | tokens do prompt |
|---|---:|---:|---:|
| cold | 335.388 | 95,4 | 256.657 |
| identical | 85 | 101,3 | 256.657 |
| append | 1.483 | 108,3 | 257.689 |
| middle_mutation | 335.509 | 104,3 | 256.696 |
| tool_turn | 1.546 | 96,4 | 257.727 |

- "Pages free" não separa os braços: `k2k` e `t8k` também chegam a 0,06 GB. O macOS usa as páginas livres como cache de
  arquivo e pode recuperar essas páginas. A linha de 26,1 GB inclui esse cache e a memória dos outros processos.
- O smoke não mede a bateria. Na etapa 1, a bateria subiu o wired a ~108,5 GB. Com o limite novo, o Splash pode usar até
  123,70 GB. Se ele usar esse valor, restam 13,7 GB para o macOS e os outros processos. A Task 6 precisa conferir o swap.
- O smoke não tem um boot do `t8k`. Ele não compara os braços.

## Espera antes das filas

O smoke teve a espera fixa de 10 min. O usuário pediu que as filas seguintes comecem sem ela. Por isso, `q5-speed` e
`q5-quality` usam `idle-gate.sh --minutes 0`. Os limites de temperatura da GPU, memória livre e portas não mudaram, nem a
pausa de 2 min entre boots. Na `q5-speed`, os dois braços rodam na mesma fila, com a mesma condição.
