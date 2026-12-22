| arm | GPQA | LiveCodeBench | HumanEval | thinking tokens | median | output tokens | minutes | cut | errors | tool calls |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `t8k` | 43/50 | 48/50 | 145/164 | 963216 | 380 | 997613 | 160 | 0 | 0 | 20/20 |
| `h8k` | 42/50 | 47/50 | 144/164 | 1026639 | 366 | 1059806 | 166 | 1 | 0 | 20/20 |

Pairs: 264. h8k lost 13 and won 10 (McNemar p = 0.68). Loss per suite: {'gpqa': 1, 'livecodebench': 1, 'humaneval': 1}.
Thinking tokens h8k/t8k: 1.066 (0.864-1.326), 95% interval. Output tokens: 1.062 (0.867-1.312).
Long context of h8k: 16/16. Swap growth per boot (GB): {'toolcall': 0.0, 'lc-q': 0.0, 'q-battery-h8k': 0.0}.

VERDICT: toolcall pass, longctx pass, quality pass, thinking pass
