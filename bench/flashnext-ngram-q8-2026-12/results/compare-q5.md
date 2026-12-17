| braço | contexto | T_turno | cold TTFT | warm TTFT | hit | decode | MTP acc | wired peak | swap Δ | HTTP errs | needles |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| t5k | 128K | 6.3 s | 159.6 s | 1.50 s | 0.99/0.99 | 107.2 | — | 106.5 GB | 0.00 GB | 0 | 12/13 (1 trunc) |
| t8k | 128K | 5.8 s | 158.1 s | 1.50 s | 0.99/0.99 | 119.3 | — | 78.5 GB | 0.00 GB | 0 | 13/13 |
| t5k | 256K | 6.3 s | 335.4 s | 1.50 s | 1.00/1.00 | 107.9 | — | 109.0 GB | 0.00 GB | 0 | 13/13 |
| t8k | 256K | 5.9 s | 332.1 s | 1.50 s | 1.00/1.00 | 118.5 | — | 81.3 GB | 0.00 GB | 0 | 13/13 |

- t5k @ 128K: livre mínimo 2.58 GB; gates passa; alertas wired>102
- t8k @ 128K: livre mínimo 30.59 GB; gates passa; alertas —
- t5k @ 256K: livre mínimo 0.06 GB; gates passa; alertas wired>102
- t8k @ 256K: livre mínimo 23.40 GB; gates passa; alertas —

VERDICT: fail (decode ratio 0.899 < 0.9 @ 128K)
