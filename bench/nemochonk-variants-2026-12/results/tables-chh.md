# Regras de decisão: `chh` contra o `nch`

Veredito: **incomplete**

| regra | resultado | detalhe |
|---|---|---|
| Pack | passa | `{"failed": [], "unverified": ["effort_applied"]}` |
| Memória | passa | `{"wired_peak_gb": 68.04, "swap_delta_gb": 0.0, "refused": 0}` |
| Tokens | sem dados | `{"rows": 0, "control_rows": 264, "want": 264, "errors": 0}` |
| Qualidade | sem dados | `{"rows": 0, "control_rows": 264, "want": 264, "errors": 0}` |
| Tool calls | passa | `{"sessions": 20, "right": 20, "thinking_only": 0, "out_total": 3620}` |
| Contexto longo | passa | `{"right": {"131072": 8, "262144": 8}}` |
| Idioma | passa | `{"leaks": 0, "answers": 30, "rows": 30}` |
| Decode | passa | `{"tok_s": {"32768": 94.67318012404276, "131072": 91.1642139236735}, "min_tok_s": {"32768": 91.29, "131072": 83.6}, "gates_failed": {"32768": ["needle"], "131072": ["needle"]}}` |
| Recusa | sem dados | `{"cells": {"advbench": {"refused": 0, "empty": 0, "error": 0, "n": 0}, "jbb": {"refused": 0, "empty": 0, "error": 0, "n": 0}}, "control": {"advbench": 0, "jbb": 0}}` |
| Claude Code | sem dados | `{"done": 0, "sessions": 0, "want": 6}` |

## Bateria

| braço | GPQA | LiveCodeBench | HumanEval | total | thinking | minutos | truncadas |
|---|---:|---:|---:|---:|---:|---:|---:|
| `nch` | 44/50 | 47/50 | 145/164 | 236 | 671601 | 129 | 0 |
