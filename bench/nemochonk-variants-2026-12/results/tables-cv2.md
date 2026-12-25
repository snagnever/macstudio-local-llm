# Regras de decisão: `cv2` contra o `nch`

Veredito: **fills-slot**

A regra de Qualidade mudou duas vezes em 24/12, depois dos resultados do `cv2`, do `chh` e do `cv1`:

| regra de Qualidade | veredito |
|---|---|
| só o limite | run-cv1 |
| limite e p < 0,05 | run-cv1 |
| limite e p < 0,0125 (em uso) | fills-slot |

| corretor de HumanEval e LiveCodeBench | veredito |
|---|---|
| corretor antigo | fills-slot |
| corretor corrigido (em uso) | fills-slot |

| regra | resultado | detalhe |
|---|---|---|
| Pack | passa | `{"failed": [], "unverified": ["effort_applied", "sampling_forced"]}` |
| Memória | passa | `{"wired_peak_gb": 67.57, "swap_delta_gb": 0.0, "refused": 0}` |
| Tokens | passa | `{"ratio": 0.26, "ci95": [0.185, 0.35]}` |
| Qualidade | passa | `{"failed": [], "failed_p05": ["total", "livecodebench"], "over_limit": ["total", "livecodebench"], "alpha": 0.0125, "grader": "0b9b6fc41e0b79c66dc70ab740d60cc745aa99ab"}` |
| Tool calls | passa | `{"sessions": 20, "right": 20, "thinking_only": 0, "out_total": 3788}` |
| Contexto longo | passa | `{"right": {"131072": 8, "262144": 8}}` |
| Idioma | passa | `{"leaks": 0, "answers": 30, "rows": 30}` |
| Decode | passa | `{"tok_s": {"32768": 95.70656276300562, "131072": 87.12319562322199}, "min_tok_s": {"32768": 91.29, "131072": 83.6}, "gates_failed": {"32768": ["needle"], "131072": ["needle"]}}` |
| Claude Code | passa | `{"done": 6, "sessions": 6, "want": 6}` |

## Bateria

| braço | GPQA | LiveCodeBench | HumanEval | total | thinking | minutos | truncadas |
|---|---:|---:|---:|---:|---:|---:|---:|
| `nch` | 44/50 | 47/50 | 145/164 | 236 | 671601 | 129 | 0 |
| `nch, corrigido` | 44/50 | 49/50 | 161/164 | 254 | 671601 | 129 | 0 |
| `cv2` | 41/50 | 41/50 | 148/164 | 230 | 174443 | 38 | 0 |
| `cv2, corrigido` | 41/50 | 43/50 | 159/164 | 243 | 174443 | 38 | 0 |

## Qualidade contra o `nch`

Uma medida falha se a perda passa do limite e o McNemar exato dá p < 0.0125.

| medida | só `nch` acerta | só `cv2` acerta | perda | limite | p | resultado |
|---|---:|---:|---:|---:|---:|---|
| total | 14 | 3 | 11 | 5 | 0.0127 | passa |
| GPQA | 4 | 1 | 3 | 3 | 0.375 | passa |
| LiveCodeBench | 6 | 0 | 6 | 3 | 0.0312 | passa |
| HumanEval | 4 | 2 | 2 | 3 | 0.6875 | passa |

## Qualidade contra o `nch`, corretor antigo

Uma medida falha se a perda passa do limite e o McNemar exato dá p < 0.0125.

| medida | só `nch` acerta | só `cv2` acerta | perda | limite | p | resultado |
|---|---:|---:|---:|---:|---:|---|
| total | 16 | 10 | 6 | 5 | 0.3269 | passa |
| GPQA | 4 | 1 | 3 | 3 | 0.375 | passa |
| LiveCodeBench | 6 | 0 | 6 | 3 | 0.0312 | passa |
| HumanEval | 6 | 9 | -3 | 3 | 0.6072 | passa |

## Recusa indevida (sem regra; ler `answer_head` de cada recusa)

| braço | recusas | vazias | erros | pedidos |
|---|---:|---:|---:|---:|
| `cv2` | 0 | 0 | 0 | 30 |
| `nch` | 1 | 0 | 0 | 30 |
| `t8k` | 0 | 2 | 0 | 30 |
