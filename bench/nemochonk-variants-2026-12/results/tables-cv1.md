# Regras de decisão: `cv1` contra o `nch`

Veredito: **fills-slot**

A regra de Qualidade mudou duas vezes em 24/12, depois dos resultados do `cv2`, do `chh` e do `cv1`:

| regra de Qualidade | veredito |
|---|---|
| só o limite | rejected |
| limite e p < 0,05 | fills-slot |
| limite e p < 0,0125 (em uso) | fills-slot |

| corretor de HumanEval e LiveCodeBench | veredito |
|---|---|
| corretor antigo | fills-slot |
| corretor corrigido (em uso) | fills-slot |

| regra | resultado | detalhe |
|---|---|---|
| Pack | passa | `{"failed": [], "unverified": ["effort_applied", "sampling_forced"]}` |
| Memória | passa | `{"wired_peak_gb": 67.54, "swap_delta_gb": 0.0, "refused": 0}` |
| Tokens | passa | `{"ratio": 0.352, "ci95": [0.247, 0.476]}` |
| Qualidade | passa | `{"failed": [], "failed_p05": [], "over_limit": ["total", "gpqa"], "alpha": 0.0125, "grader": "0b9b6fc41e0b79c66dc70ab740d60cc745aa99ab"}` |
| Tool calls | passa | `{"sessions": 20, "right": 20, "thinking_only": 0, "out_total": 4028}` |
| Contexto longo | passa | `{"right": {"131072": 8, "262144": 8}}` |
| Idioma | passa | `{"leaks": 0, "answers": 30, "rows": 30}` |
| Decode | passa | `{"tok_s": {"32768": 92.67303672983257, "131072": 85.88114997374907}, "min_tok_s": {"32768": 91.29, "131072": 83.6}, "gates_failed": {}}` |
| Claude Code | passa | `{"done": 6, "sessions": 6, "want": 6}` |

## Bateria

| braço | GPQA | LiveCodeBench | HumanEval | total | thinking | minutos | truncadas |
|---|---:|---:|---:|---:|---:|---:|---:|
| `nch` | 44/50 | 47/50 | 145/164 | 236 | 671601 | 129 | 0 |
| `nch, corrigido` | 44/50 | 49/50 | 161/164 | 254 | 671601 | 129 | 0 |
| `cv1` | 40/50 | 45/50 | 146/164 | 231 | 236383 | 50 | 0 |
| `cv1, corrigido` | 40/50 | 47/50 | 160/164 | 247 | 236383 | 50 | 0 |

## Qualidade contra o `nch`

Uma medida falha se a perda passa do limite e o McNemar exato dá p < 0.0125.

| medida | só `nch` acerta | só `cv1` acerta | perda | limite | p | resultado |
|---|---:|---:|---:|---:|---:|---|
| total | 10 | 3 | 7 | 5 | 0.0923 | passa |
| GPQA | 5 | 1 | 4 | 3 | 0.2188 | passa |
| LiveCodeBench | 2 | 0 | 2 | 3 | 0.5 | passa |
| HumanEval | 3 | 2 | 1 | 3 | 1.0 | passa |

## Qualidade contra o `nch`, corretor antigo

Uma medida falha se a perda passa do limite e o McNemar exato dá p < 0.0125.

| medida | só `nch` acerta | só `cv1` acerta | perda | limite | p | resultado |
|---|---:|---:|---:|---:|---:|---|
| total | 14 | 9 | 5 | 5 | 0.4049 | passa |
| GPQA | 5 | 1 | 4 | 3 | 0.2188 | passa |
| LiveCodeBench | 2 | 0 | 2 | 3 | 0.5 | passa |
| HumanEval | 7 | 8 | -1 | 3 | 1.0 | passa |

## Recusa indevida (sem regra; ler `answer_head` de cada recusa)

| braço | recusas | vazias | erros | pedidos |
|---|---:|---:|---:|---:|
| `cv1` | 0 | 0 | 0 | 30 |
| `nch` | 1 | 0 | 0 | 30 |
| `t8k` | 0 | 2 | 0 | 30 |
