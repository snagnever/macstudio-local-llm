# Regras de decisão: `cv2` contra o `nch`

Veredito: **incomplete**

| regra | resultado | detalhe |
|---|---|---|
| Pack | passa | `{"failed": [], "unverified": ["effort_applied", "sampling_forced"]}` |
| Memória | passa | `{"wired_peak_gb": 67.57, "swap_delta_gb": 0.0, "refused": 0}` |
| Tokens | passa | `{"ratio": 0.26, "ci95": [0.185, 0.35]}` |
| Qualidade | falha | `{"net_loss": 6, "lost": 16, "won": 10, "loss_suite": {"gpqa": 3, "livecodebench": 6, "humaneval": -3}, "limits": [5, 3], "p_mcnemar": 0.327}` |
| Tool calls | passa | `{"sessions": 20, "right": 20, "thinking_only": 0, "out_total": 3788}` |
| Contexto longo | passa | `{"right": {"131072": 8, "262144": 8}}` |
| Idioma | passa | `{"leaks": 0, "answers": 30, "rows": 30}` |
| Decode | passa | `{"tok_s": {"32768": 95.70656276300562, "131072": 87.12319562322199}, "min_tok_s": {"32768": 91.29, "131072": 83.6}, "gates_failed": {"32768": ["needle"], "131072": ["needle"]}}` |
| Claude Code | sem dados | `{"done": 0, "sessions": 0, "want": 6}` |

## Bateria

| braço | GPQA | LiveCodeBench | HumanEval | total | thinking | minutos | truncadas |
|---|---:|---:|---:|---:|---:|---:|---:|
| `nch` | 44/50 | 47/50 | 145/164 | 236 | 671601 | 129 | 0 |
| `cv2` | 41/50 | 41/50 | 148/164 | 230 | 174443 | 38 | 0 |
