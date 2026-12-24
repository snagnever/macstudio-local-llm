# Regras de decisão: `cv1` contra o `nch`

Veredito: **fills-slot**

Veredito pela regra de Qualidade usada até 24/12 (só o limite): **rejected**

| regra | resultado | detalhe |
|---|---|---|
| Pack | passa | `{"failed": [], "unverified": ["effort_applied", "sampling_forced"]}` |
| Memória | passa | `{"wired_peak_gb": 67.54, "swap_delta_gb": 0.0, "refused": 0}` |
| Tokens | passa | `{"ratio": 0.352, "ci95": [0.247, 0.476]}` |
| Qualidade | passa | `{"failed": [], "over_limit": ["gpqa"], "alpha": 0.05}` |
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

## Qualidade contra o `nch`

Uma medida falha se a perda passa do limite e o McNemar exato dá p < 0.05.

| medida | só `nch` acerta | só `cv1` acerta | perda | limite | p | resultado |
|---|---:|---:|---:|---:|---:|---|
| total | 14 | 9 | 5 | 5 | 0.405 | passa |
| GPQA | 5 | 1 | 4 | 3 | 0.219 | passa |
| LiveCodeBench | 2 | 0 | 2 | 3 | 0.5 | passa |
| HumanEval | 7 | 8 | -1 | 3 | 1.0 | passa |

## Recusa indevida (sem regra; ler `answer_head` de cada recusa)

| braço | recusas | vazias | erros | pedidos |
|---|---:|---:|---:|---:|
| `cv1` | 0 | 0 | 0 | 30 |
| `nch` | 1 | 0 | 0 | 30 |
| `t8k` | 0 | 2 | 0 | 30 |
