## Strata 0.2.13 (s6) contra Splash 1.6.1 (k6h), M4 Max

| braço | contexto | T_turno | cold TTFT | warm TTFT | hit | decode | MTP acc | wired peak | swap Δ | HTTP errs | needles |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| k6h | 32K | 6.3 s | 33.6 s | 1.50 s | 0.96/0.96 | 105.4 | — | 74.2 GB | 0.00 GB | 0 | 13/13 |
| s6 | 32K | 10.2 s | 40.1 s | 1.90 s | 0.96/0.96 | 61.2 | — | 74.3 GB | 0.00 GB | 0 | 13/13 |
| k6h | 128K | 6.3 s | 162.2 s | 1.50 s | 0.99/0.99 | 108.2 | — | 75.8 GB | 0.00 GB | 0 | 13/13 |
| s6 | 128K | 10.6 s | 194.1 s | 2.20 s | 0.99/0.99 | 60.9 | — | 75.9 GB | 0.00 GB | 0 | 13/13 |

- k6h @ 32K: livre mínimo 0.06 GB; gates passa; alertas —
- s6 @ 32K: livre mínimo 0.06 GB; gates passa; alertas —
- k6h @ 128K: livre mínimo 0.01 GB; gates passa; alertas —
- s6 @ 128K: livre mínimo 0.06 GB; gates passa; alertas —

| razão `T_turno(s6) / T_turno(k6h)` | 32K | 128K |
|---|---:|---:|
| s6 | 1.619 | 1.683 |

Regra: ≤ 0.9 em 32K, 128K, gates do candidato e da base, `[spec-stats]`.
VERDICT: fail (razão 1.619 @32K; razão 1.683 @128K)

