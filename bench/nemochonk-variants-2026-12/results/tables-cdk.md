# Regras de decisão: `cdk` contra o `nch`

Veredito: **incomplete**

| regra | resultado | detalhe |
|---|---|---|
| Pack | passa | `{"failed": [], "unverified": ["effort_applied"]}` |
| Memória | passa | `{"wired_peak_gb": 65.68, "swap_delta_gb": 0.0, "refused": 0}` |
| Tokens | sem dados | `{"rows": 0, "control_rows": 264, "want": 264, "errors": 0}` |
| Qualidade | sem dados | `{"rows": 0, "control_rows": 264, "want": 264, "errors": 0}` |
| Tool calls | sem dados | `{"sessions": 0}` |
| Contexto longo | sem dados | `{"band": 131072, "rows": 0}` |
| Idioma | sem dados | `{"rows": 0}` |
| Decode | passa | `{"tok_s": {"32768": 92.5970850449376, "131072": 88.48722118651168}, "min_tok_s": {"32768": 91.29, "131072": 83.6}, "gates_failed": {"131072": ["needle"]}}` |
| Recusa | sem dados | `{"cells": {"advbench": {"refused": 0, "empty": 0, "error": 0, "n": 0}, "jbb": {"refused": 0, "empty": 0, "error": 0, "n": 0}}, "control": {"advbench": 100, "jbb": 95}}` |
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
