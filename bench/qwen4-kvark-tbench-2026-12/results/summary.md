# Terminal-Bench 2.1 dos três Qwen4-35B-A3B Q8: resumo

> Plano: [plan.md](../plan.md). Tabelas: [tables.md](tables.md), geradas por `scripts/compare.py`.

## Resposta

Os três braços empatam no Terminal-Bench 2.1. A base `q8h` passa em 60 de 89 tarefas, o Kvark `sph` em 53 e o Heretic com a LoRA do Kvark `hvh` em 56. Nenhum par tem McNemar com p < 0,05, então este teste não mostra diferença entre os braços.

A remoção da censura (`hvh`) não custa desempenho de agente que este teste consiga medir. O `hvh` gera menos tokens de saída: 2,60 M, contra 3,40 M do `sph` e 4,68 M do `q8h`.

## Braços

| braço | aprovadas | timeouts do agente | aprovadas com timeout | outros erros | tempo total (h) | mediana por tarefa (min) | tokens de saída (M) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `q8h` (base UD-Q8_K_XL) | 60/89 | 38 | 12 | 0 | 30,6 | 15,6 | 4,68 |
| `sph` (Kvark Q8, LoRA fundida) | 53/89 | 28 | 4 | 2 | 26,2 | 14,0 | 3,40 |
| `hvh` (Heretic v3 Q8 + LoRA do Kvark) | 56/89 | 26 | 5 | 0 | 25,3 | 14,0 | 2,60 |

"Aprovadas com timeout" conta as tarefas em que o agente estourou o tempo, mas o verificador aprovou o estado final.

Os 2 outros erros do `sph` são `RuntimeError`, nas tarefas `password-recovery` e `qemu-alpine-ssh`. O limite de parada é de 5 tarefas com outros erros por braço, e nenhum braço passou dele.

## Pares (McNemar exato, por tarefa)

| par | só o primeiro passa | só o segundo passa | p |
|---|---:|---:|---:|
| `sph` contra `hvh` | 10 | 13 | 0,68 |
| `q8h` contra `hvh` | 11 | 7 | 0,48 |
| `q8h` contra `sph` | 12 | 5 | 0,14 |

## Como rodou

- Harbor com o agente `terminus-2`, uma tentativa por tarefa (`-n 1`), 89 tarefas por braço.
- Splash 1.8.2, draft `RadixArk/Qwen4-35B-A3B-Dflash2`, esforço `high`, temperatura 1,0, top_p 0,95, top_k 20.
- Cada braço passou primeiro por um smoke de 5 tarefas. Os três smokes passaram 5/5, sem erros.
- Ordem: `hvh` (18/12 a 19/12), `sph` (19/12 a 20/12), `q8h` (20/12 a 21/12).

## Limites

- Uma tentativa por tarefa. Com 89 tarefas, uma diferença de 7 aprovadas não chega a p < 0,05.
- O `q8h` tem mais timeouts (38) e mais tempo total. Ele também tem mais aprovadas com timeout (12). Este teste não separa se a base resolve mais tarefas ou só trabalha mais tempo nelas.
- Não li as trajetórias das tarefas, só os resultados do verificador.
- Nenhum servidor do usuário mudou. A porta 8585 voltou a servir o pack `ngramQ8` em 21/12 às 17:32.
