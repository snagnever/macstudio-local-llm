# Regras de decisão: `ncx` contra o `t8k`

Veredito: **incomplete**

| regra | resultado | detalhe |
|---|---|---|
| Carga | passa | `{"failed": [], "unverified": ["effort_max", "sampling_forced"]}` |
| Memória | passa | `{"wired_peak_gb": 71.4, "swap_delta_gb": 0.0, "refused": 0}` |
| Velocidade | falha | `{"t_turno_ratio": {"131072": 1.278, "262144": 1.416}}` |
| Tool calls | sem dados | `{"sessions": 0}` |
| Contexto longo | sem dados | `{"band": 131072, "rows": 0}` |
| Qualidade | sem dados | `{"rows": 0, "want": 264}` |
| Idioma | sem dados | `{"rows": 0}` |
| Claude Code | sem dados | `{"missing": "cc-ncx-a.json"}` |

| contexto | `T_turno` s | controle s | razão | cold TTFT s | decode quente tok/s | gates |
|---:|---:|---:|---:|---:|---:|---|
| 32768 | 6.603 | — | — | 28.2 | 96.1 | passa |
| 131072 | 7.41 | 5.8 | 1.278 | 136.0 | 88.0 | passa |
| 262144 | 8.352 | 5.9 | 1.416 | 294.4 | 80.6 | passa |
