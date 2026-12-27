**PASS**: Splash 1.9.2 against the recorded battery on 1.8.2 (2026-12-17), Flash-Next Swift 1.5 `IQ4_XS` (slot 1/c), effort `xhigh`.

| Suite | Recorded, Splash 1.8.2 | Splash 1.9.2 | Lost | Won | p (McNemar) | Reading |
|---|---:|---:|---:|---:|---:|---|
| HumanEval | 162 of 164 | 163 of 164 | 1 | 2 | 1.00 | not enough data |
| GPQA Diamond | 43 of 50 | 40 of 50 | 5 | 2 | 0.45 | within noise |
| LiveCodeBench v6 | 50 of 50 | 49 of 50 | 1 | 0 | 1.00 | not enough data |
| **Total** | 255 of 264 | 252 of 264 | 7 | 4 | 0.55 | within noise |

| Rule | Result |
|---|---|
| Right answers | PASS |
| Cut answers | PASS |
| Output tokens | PASS |

Output tokens: 997613 to 898516, ratio 0.90 (95% 0.70 to 1.13), within noise. Answers cut at the token limit: 0 and 0.

Questions lost: gpqa 114, gpqa 129, gpqa 143, gpqa 71, gpqa 97, humaneval 145, livecodebench abc301_b.
Questions won: gpqa 107, gpqa 40, humaneval 102, humaneval 32.
