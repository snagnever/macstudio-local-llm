# Entrega por harness — resumo

Sessões: 168. Pesos: `k2`, `q4`, `i2s`. Cada célula mostra tarefas prontas / sessões e a mediana de tempo das sessões prontas.

## Harness × peso

| harness | `k2` prontas | `k2` mediana (s) | `q4` prontas | `q4` mediana (s) | `i2s` prontas | `i2s` mediana (s) |
|---|---:|---:|---:|---:|---:|---:|
| claude | 14/14 | 39.0 | 14/14 | 61.0 | 14/14 | 42.3 |
| dsh | 14/14 | 75.8 | 13/14 | 61.2 | 14/14 | 38.2 |
| opencode | 13/14 | 35.8 | 12/14 | 31.2 | 13/14 | 30.0 |
| pi | 13/14 | 51.0 | 14/14 | 15.1 | 14/14 | 27.4 |

## Por tarefa

| tarefa | `k2` prontas | `q4` prontas | `i2s` prontas | mediana (s) |
|---|---:|---:|---:|---:|
| a | 8/8 | 8/8 | 8/8 | 19.1 |
| b | 7/8 | 8/8 | 8/8 | 20.1 |
| c | 8/8 | 8/8 | 8/8 | 83.3 |
| d | 8/8 | 7/8 | 8/8 | 153.8 |
| T1 | 8/8 | 8/8 | 8/8 | 16.9 |
| T5 | 7/8 | 7/8 | 7/8 | 51.6 |
| T7 | 8/8 | 7/8 | 8/8 | 45.2 |

## Motivos de falha

| motivo | sessões |
|---|---:|
| declarou pronto sem estar | 6 |

## Regras

- **Reserva** (`q4` contra `k2`): passa. Prontas 53 contra 54, tolerância 3; razão de tempo 0.754 (limite 1.25); por tarefa, de 0.63 a 1.61.
- **Reserva** (`i2s` contra `k2`): passa. Prontas 55 contra 54, tolerância 3; razão de tempo 0.638 (limite 1.25); por tarefa, de 0.47 a 1.18.
- **Harness**, da melhor para a pior: pi (41 prontas, mediana 26.8 s); claude (42 prontas, mediana 48.6 s); dsh (41 prontas, mediana 51.1 s); opencode (38 prontas, mediana 31.6 s).
- **Válido**: sim. O peso base fecha pelo menos 1 tarefa difícil.

Com 2 repetições por combinação, uma diferença de 1 tarefa entre dois harnesses ou entre dois pesos não dá veredito. A razão de tempo junta todas as tarefas: o peso que falha uma tarefa lenta fica com a mediana menor.
