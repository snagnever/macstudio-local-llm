| braço | contexto | T_turno | cold TTFT | warm TTFT | hit | decode | MTP acc | wired peak | swap Δ | HTTP errs | needles |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| t8k | 256K | 5.8 s | 332.2 s | 1.50 s | 1.00/1.00 | 119.1 | — | 81.0 GB | 0.00 GB | 0 | 13/13 |
| z8k | 256K | 6.0 s | 332.7 s | 1.50 s | 1.00/1.00 | 115.1 | — | 83.4 GB | 0.00 GB | 0 | 13/13 |

- t8k @ 256K: livre mínimo 3.14 GB; gates passa; alertas —
- z8k @ 256K: livre mínimo 0.79 GB; gates passa; alertas —

VERDICT: fail (uses 2.4 GB more > 1.0 @ 256K)
