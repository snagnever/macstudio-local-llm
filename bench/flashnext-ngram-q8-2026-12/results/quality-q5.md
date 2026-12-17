| arm | GPQA | LiveCodeBench | HumanEval | output tokens | minutes | cut | tool calls |
|---|---:|---:|---:|---:|---:|---:|---:|
| `t8k` | 43/50 | 48/50 | 145/164 | 997613 | 160 | 0 | 20/20 |
| `t5k` | 46/50 | 46/50 | 147/164 | 829102 | 137 | 1 | 20/20 |

Pairs: 264. t5k lost 11 and won 14 (McNemar p = 0.69). Output tokens t5k/t8k: 0.83 (0.59-1.26).

VERDICT: quality pass, toolcall pass
