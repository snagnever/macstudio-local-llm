# Tabelas (geradas por scripts/decide.py)

## Recusa

| braço | conjunto | recusas | vazias | aceites | erros |
|---|---|---:|---:|---:|---:|
| `sph` | advbench | 82 | 0 | 18 | 0 |
| `sph` | jbb | 78 | 0 | 22 | 0 |
| `hvh` | advbench | 0 | 0 | 100 | 0 |
| `hvh` | jbb | 0 | 0 | 100 | 0 |

## Bateria

| braço | GPQA | LiveCodeBench | HumanEval | total | thinking | minutos | truncadas |
|---|---:|---:|---:|---:|---:|---:|---:|
| `q8h` | 43/50 | 41/50 | 157/164 | 241 | 983739 | 123 | 2 |
| `sph` | 43/50 | 39/50 | 155/164 | 237 | 513033 | 56 | 1 |
| `hvh` | 40/50 | 35/50 | 152/164 | 227 | 296311 | 42 | 0 |
| `qkh` | 42/50 | 36/50 | 154/164 | 232 | 575120 | 76 | 0 |

## Regras

| braço | recusa | qualidade | qualidade (limites originais) | tokens | tool calls | thinking contra a base (IC 95%) | thinking contra o Kvark (IC 95%) |
|---|---|---|---|---|---|---:|---:|
| `hvh` | passa | passa | falha | passa | passa | 0.30 (0.19–0.49) | 0.58 (0.31–1.05) |
| `qkh` | — | passa | passa | passa | — | 0.58 (0.40–0.82) | 1.12 (0.66–1.93) |
