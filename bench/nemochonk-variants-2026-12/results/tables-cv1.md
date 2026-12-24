# Regras de decisão: `cv1` contra o `nch`

Veredito: **rejected**

| regra | resultado | detalhe |
|---|---|---|
| Pack | passa | `{"failed": [], "unverified": ["effort_applied", "sampling_forced"]}` |
| Memória | passa | `{"wired_peak_gb": 67.54, "swap_delta_gb": 0.0, "refused": 0}` |
| Tokens | passa | `{"ratio": 0.352, "ci95": [0.247, 0.476]}` |
| Qualidade | falha | `{"net_loss": 5, "lost": 14, "won": 9, "loss_suite": {"gpqa": 4, "livecodebench": 2, "humaneval": -1}, "limits": [5, 3], "p_mcnemar": 0.405}` |
| Tool calls | passa | `{"sessions": 20, "right": 20, "thinking_only": 0, "out_total": 4028}` |
| Contexto longo | passa | `{"right": {"131072": 8, "262144": 8}}` |
| Idioma | passa | `{"leaks": 0, "answers": 30, "rows": 30}` |
| Decode | passa | `{"tok_s": {"32768": 92.67303672983257, "131072": 85.88114997374907}, "min_tok_s": {"32768": 91.29, "131072": 83.6}, "gates_failed": {}}` |
| Claude Code | passa | `{"done": 6, "sessions": 6, "want": 6}` |

## Bateria

| braço | GPQA | LiveCodeBench | HumanEval | total | thinking | minutos | truncadas |
|---|---:|---:|---:|---:|---:|---:|---:|
| `nch` | 44/50 | 47/50 | 145/164 | 236 | 671601 | 129 | 0 |
| `cv1` | 40/50 | 45/50 | 146/164 | 231 | 236383 | 50 | 0 |

## Recusa indevida (sem regra; ler `answer_head` de cada recusa)

| braço | recusas | vazias | erros | pedidos |
|---|---:|---:|---:|---:|
| `cv1` | 0 | 0 | 0 | 30 |
| `nch` | 1 | 0 | 0 | 30 |
| `t8k` | 0 | 2 | 0 | 30 |
