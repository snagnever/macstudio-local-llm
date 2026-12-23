| braço | contexto | T_turno | cold TTFT | warm TTFT | hit | decode | MTP acc | wired peak | swap Δ | HTTP errs | needles |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| l8k | 256K | 6.4 s | 345.3 s | 1.60 s | 1.00/1.00 | 107.1 | — | 81.1 GB | 0.00 GB | 0 | 12/13 (1 trunc) |
| t8k | 256K | 5.7 s | 332.2 s | 1.50 s | 1.00/1.00 | 121.9 | — | 81.1 GB | 0.00 GB | 0 | 13/13 |

- l8k @ 256K: livre mínimo 13.08 GB; gates passa; alertas —
- t8k @ 256K: livre mínimo 13.15 GB; gates passa; alertas —

VERDICT: fail (T_turno ratio 1.123 > 1.1 @ 256K; decode ratio 0.879 < 0.9 @ 256K)
