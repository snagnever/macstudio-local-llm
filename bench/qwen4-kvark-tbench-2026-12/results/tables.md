# Tabelas (geradas por scripts/compare.py)

## Braços

| braço | aprovadas | timeouts do agente | outros erros | tempo total (h) | mediana por tarefa (min) | tokens de saída (M) |
|---|---:|---:|---:|---:|---:|---:|
| `q8h` | 60/89 | 38 | 0 | 30.6 | 15.6 | 4.68 |
| `sph` | 53/89 | 28 | 2 | 26.2 | 14.0 | 3.40 |
| `hvh` | 56/89 | 26 | 0 | 25.3 | 14.0 | 2.60 |

## Pares (McNemar exato, por tarefa)

| par | só o primeiro passa | só o segundo passa | p |
|---|---:|---:|---:|
| `sph` contra `hvh` | 10 | 13 | 0.68 |
| `q8h` contra `hvh` | 11 | 7 | 0.48 |
| `q8h` contra `sph` | 12 | 5 | 0.14 |
