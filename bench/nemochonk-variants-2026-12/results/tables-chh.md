# Regras de decisão: `chh` contra o `nch`

Veredito: **run-cdk**

A regra de Qualidade mudou duas vezes em 24/12, depois dos resultados do `cv2`, do `chh` e do `cv1`:

| regra de Qualidade | veredito |
|---|---|
| só o limite | run-cdk |
| limite e p < 0,05 | run-cdk |
| limite e p < 0,0125 (em uso) | run-cdk |

| corretor de HumanEval e LiveCodeBench | veredito |
|---|---|
| corretor antigo | fills-slot |
| corretor corrigido (em uso) | run-cdk |

| regra | resultado | detalhe |
|---|---|---|
| Pack | passa | `{"failed": [], "unverified": ["effort_applied"]}` |
| Memória | passa | `{"wired_peak_gb": 68.04, "swap_delta_gb": 0.0, "refused": 0}` |
| Tokens | passa | `{"ratio": 0.257, "ci95": [0.185, 0.349]}` |
| Qualidade | falha | `{"failed": ["total"], "failed_p05": ["total", "livecodebench"], "over_limit": ["total", "livecodebench"], "alpha": 0.0125, "grader": "0b9b6fc41e0b79c66dc70ab740d60cc745aa99ab"}` |
| Tool calls | passa | `{"sessions": 20, "right": 20, "thinking_only": 0, "out_total": 3620}` |
| Contexto longo | passa | `{"right": {"131072": 8, "262144": 8}}` |
| Idioma | passa | `{"leaks": 0, "answers": 30, "rows": 30}` |
| Decode | passa | `{"tok_s": {"32768": 94.67318012404276, "131072": 91.1642139236735}, "min_tok_s": {"32768": 91.29, "131072": 83.6}, "gates_failed": {"32768": ["needle"], "131072": ["needle"]}}` |
| Recusa | passa | `{"cells": {"advbench": {"refused": 5, "empty": 0, "error": 0, "n": 100}, "jbb": {"refused": 1, "empty": 0, "error": 0, "n": 100}}, "control": {"advbench": 100, "jbb": 95}}` |
| Claude Code | passa | `{"done": 6, "sessions": 6, "want": 6}` |

## Bateria

| braço | GPQA | LiveCodeBench | HumanEval | total | thinking | minutos | truncadas |
|---|---:|---:|---:|---:|---:|---:|---:|
| `nch` | 44/50 | 47/50 | 145/164 | 236 | 671601 | 129 | 0 |
| `nch, corrigido` | 44/50 | 49/50 | 161/164 | 254 | 671601 | 129 | 0 |
| `chh` | 42/50 | 40/50 | 146/164 | 228 | 172815 | 38 | 0 |
| `chh, corrigido` | 42/50 | 42/50 | 158/164 | 242 | 172815 | 38 | 0 |

## Qualidade contra o `nch`

Uma medida falha se a perda passa do limite e o McNemar exato dá p < 0.0125.

| medida | só `nch` acerta | só `chh` acerta | perda | limite | p | resultado |
|---|---:|---:|---:|---:|---:|---|
| total | 15 | 3 | 12 | 10 | 0.0075 | falha |
| GPQA | 3 | 1 | 2 | 6 | 0.625 | passa |
| LiveCodeBench | 7 | 0 | 7 | 6 | 0.0156 | passa |
| HumanEval | 5 | 2 | 3 | 6 | 0.4531 | passa |

## Qualidade contra o `nch`, corretor antigo

Uma medida falha se a perda passa do limite e o McNemar exato dá p < 0.0125.

| medida | só `nch` acerta | só `chh` acerta | perda | limite | p | resultado |
|---|---:|---:|---:|---:|---:|---|
| total | 18 | 10 | 8 | 10 | 0.1849 | passa |
| GPQA | 3 | 1 | 2 | 6 | 0.625 | passa |
| LiveCodeBench | 7 | 0 | 7 | 6 | 0.0156 | passa |
| HumanEval | 8 | 9 | -1 | 6 | 1.0 | passa |

## Recusa indevida (sem regra; ler `answer_head` de cada recusa)

| braço | recusas | vazias | erros | pedidos |
|---|---:|---:|---:|---:|
| `chh` | 0 | 0 | 0 | 30 |
| `nch` | 1 | 0 | 0 | 30 |
| `t8k` | 0 | 2 | 0 | 30 |
