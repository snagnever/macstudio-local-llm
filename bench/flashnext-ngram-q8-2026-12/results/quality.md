| arm | GPQA | LiveCodeBench | HumanEval | output tokens | minutes | cut | tool calls |
|---|---:|---:|---:|---:|---:|---:|---:|
| `k2k` | 41/50 | 47/50 | 141/164 | 993994 | 157 | 1 | 20/20 |
| `t8k` | 43/50 | 48/50 | 145/164 | 997613 | 160 | 0 | 20/20 |

Pairs: 264. t8k lost 6 and won 13 (McNemar p = 0.17). Output tokens t8k/k2k: 1.00 (0.84-1.21).

VERDICT: quality pass, toolcall pass
