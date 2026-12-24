# Regras de decisão: `cv1` contra o `nch`

Veredito: **incomplete**

| regra | resultado | detalhe |
|---|---|---|
| Pack | passa | `{"failed": [], "unverified": ["effort_applied", "sampling_forced"]}` |
| Memória | passa | `{"wired_peak_gb": 63.72, "swap_delta_gb": 0.0, "refused": 0}` |
| Tokens | sem dados | `{"rows": 0, "control_rows": 264, "want": 264, "errors": 0}` |
| Qualidade | sem dados | `{"rows": 0, "control_rows": 264, "want": 264, "errors": 0}` |
| Tool calls | sem dados | `{"sessions": 0}` |
| Contexto longo | sem dados | `{"band": 131072, "rows": 0}` |
| Idioma | sem dados | `{"rows": 0}` |
| Decode | sem dados | `{"tok_s": {"32768": null, "131072": null}, "min_tok_s": {"32768": 91.29, "131072": 83.6}, "gates_failed": {}}` |
| Claude Code | sem dados | `{"done": 0, "sessions": 0, "want": 6}` |

## Bateria

| braço | GPQA | LiveCodeBench | HumanEval | total | thinking | minutos | truncadas |
|---|---:|---:|---:|---:|---:|---:|---:|
| `nch` | 44/50 | 47/50 | 145/164 | 236 | 671601 | 129 | 0 |

## Recusa indevida (sem regra; ler `answer_head` de cada recusa)

| braço | recusas | vazias | erros | pedidos |
|---|---:|---:|---:|---:|
| `nch` | 1 | 0 | 0 | 30 |
| `t8k` | 0 | 2 | 0 | 30 |
