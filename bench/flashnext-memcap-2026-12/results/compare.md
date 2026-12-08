| braço | contexto | T_turno | cold TTFT | warm TTFT | hit | decode | MTP acc | wired peak | swap Δ | HTTP errs | needles |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| k2j | 256K | 6.2 s | 337.7 s | 1.60 s | 1.00/1.00 | 110.5 | — | 81.1 GB | 0.00 GB | 0 | 13/13 |
| k2j64 | 256K | 7.2 s | 341.7 s | 1.70 s | 1.00/1.00 | 94.2 | — | 72.1 GB | 0.00 GB | 0 | 13/13 |

- k2j @ 256K: livre mínimo 5.43 GB; gates passa; alertas —
- k2j64 @ 256K: livre mínimo 14.48 GB; gates passa; alertas —

VERDICT: fail (T_turno ratio 1.161 > 1.1)
