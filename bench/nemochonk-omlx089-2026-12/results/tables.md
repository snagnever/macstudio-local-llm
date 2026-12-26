# oMLX 0.8.9 (`n89`) contra 0.8.8 (`nch`)

Veredito: **keep**

| regra | resultado | detalhe |
|---|---|---|
| Carga | passa | `{"failed": [], "unverified": ["effort_applied"]}` |
| Memória | passa | `{"wired_peak_gb": 67.28, "swap_delta_gb": 0.0, "refused": 0, "blocks_peak_gb": {"nch": 66.72, "n89": 65.45}}` |
| Decode | falha | `{}` |
| Prefill e cache | passa | `{"cold_ttft_s": {"nch": 138.8, "n89": 138.1}, "ratio": 0.995, "hit": 0.999, "errors": 0}` |
| Tool calls | passa | `{"sessions": 20, "right": 20, "thinking_only": 0, "out_total": 5899}` |
| Contexto longo | passa | `{"right": {"131072": 8, "262144": 8}}` |

| contexto | 0.8.8 tok/s | 0.8.9 tok/s | razão | IC 95% |
|---:|---:|---:|---:|---|
| 32768 | 82.6 | 84.0 | 1.016623 | 1.002 a 1.032 |
| 131072 | 79.2 | 81.7 | 1.02996 | 1.017 a 1.043 |
