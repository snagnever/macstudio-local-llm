| braço | contexto | T_turno | cold TTFT | warm TTFT | hit | decode | MTP acc | wired peak | swap Δ | HTTP errs | needles |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| h8k | 256K | 5.9 s | 332.4 s | 1.50 s | 1.00/1.00 | 117.8 | — | 82.4 GB | 0.00 GB | 0 | 13/13 |
| t8k | 256K | 5.9 s | 332.2 s | 1.50 s | 1.00/1.00 | 117.4 | — | 81.3 GB | 0.00 GB | 0 | 13/13 |

- h8k @ 256K: livre mínimo 6.07 GB; gates passa; alertas —
- t8k @ 256K: livre mínimo 7.45 GB; gates passa; alertas —

VERDICT: fail (uses 1.1 GB more > 1.0 @ 256K)
