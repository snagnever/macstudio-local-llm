summarize_driver: aviso: k2h@32768 mistura session_id ['20261206T180938Z-k2h-32768-t1.0-h1', '20261206T182418Z-k2h-32768-t1.0-h4'] (execucoes diferentes no mesmo grupo)
summarize_driver: aviso: k2j@32768 mistura session_id ['20261206T181441Z-k2j-32768-t1.0-j2', '20261206T182010Z-k2j-32768-t1.0-j3'] (execucoes diferentes no mesmo grupo)
summarize_driver: aviso: k2h@262144 mistura session_id ['20261206T185351Z-k2h-262144-t1.0-h2', '20261206T190901Z-k2h-262144-t1.0-h3'] (execucoes diferentes no mesmo grupo)
summarize_driver: aviso: k2j@262144 mistura session_id ['20261206T183825Z-k2j-262144-t1.0-j1', '20261206T191818Z-k2j-262144-t1.0-j4'] (execucoes diferentes no mesmo grupo)
| braço | contexto | T_turno | cold TTFT | warm TTFT | hit | decode | MTP acc | wired peak | swap Δ | HTTP errs | needles |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| k2h | 32K | 6.0 s | 33.1 s | 1.50 s | 0.96/0.96 | 112.4 | — | 78.1 GB | 0.00 GB | 0 | 9/9 |
| k2j | 32K | 6.1 s | 33.1 s | 1.50 s | 0.96/0.96 | 110.8 | — | 77.0 GB | 0.00 GB | 0 | 9/9 |
| k2h | 256K | 6.2 s | 337.2 s | 1.60 s | 1.00/1.00 | 110.4 | — | 82.5 GB | 0.00 GB | 0 | 9/9 |
| k2j | 256K | 6.2 s | 337.9 s | 1.60 s | 1.00/1.00 | 111.3 | — | 81.4 GB | 0.00 GB | 0 | 9/9 |

- k2h @ 32K: livre mínimo 0.06 GB; gates passa; alertas —
- k2j @ 32K: livre mínimo 0.06 GB; gates passa; alertas —
- k2h @ 256K: livre mínimo 0.06 GB; gates passa; alertas —
- k2j @ 256K: livre mínimo 0.06 GB; gates passa; alertas —

| razão `T_turno(k2j) / T_turno(k2h)` | 32K | 256K |
|---|---:|---:|
| k2j | 1.017 | 1.000 |

Regra: ≤ 1.03 em 32K, 256K, gates do candidato e da base, `[spec-stats]`.
VERDICT: pass
## Task 2 — k2j (1.7.7) contra k2h (1.6.1)

| braço | contexto | T_turno | cold TTFT | warm TTFT | hit | decode | MTP acc | wired peak | swap Δ | HTTP errs | needles |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| k2h | 32K | 6.0 s | 33.1 s | 1.50 s | 0.96/0.96 | 112.4 | — | 78.1 GB | 0.00 GB | 0 | 9/9 |
| k2j | 32K | 6.1 s | 33.1 s | 1.50 s | 0.96/0.96 | 110.8 | — | 77.0 GB | 0.00 GB | 0 | 9/9 |
| k2h | 256K | 6.2 s | 337.2 s | 1.60 s | 1.00/1.00 | 110.4 | — | 82.5 GB | 0.00 GB | 0 | 9/9 |
| k2j | 256K | 6.2 s | 337.9 s | 1.60 s | 1.00/1.00 | 111.3 | — | 81.4 GB | 0.00 GB | 0 | 9/9 |

- k2h @ 32K: livre mínimo 0.06 GB; gates passa; alertas —
- k2j @ 32K: livre mínimo 0.06 GB; gates passa; alertas —
- k2h @ 256K: livre mínimo 0.06 GB; gates passa; alertas —
- k2j @ 256K: livre mínimo 0.06 GB; gates passa; alertas —

| razão `T_turno(k2j) / T_turno(k2h)` | 32K | 256K |
|---|---:|---:|
| k2j | 1.017 | 1.000 |

Regra: ≤ 1.03 em 32K, 256K, gates do candidato e da base, `[spec-stats]`.
VERDICT: pass

