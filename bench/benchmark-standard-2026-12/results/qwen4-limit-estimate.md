# Qwen4-35B-A3B and Flash-Next Swift 1.5: what the token limit does to the time

Calculated on 2026-12-30 from the stored answers of the 100 problems of `lcb-hard-100`. No model ran again. The scores are the
corrected ones (`regraded/`). Qwen4-35B-A3B base Q8 ran at effort high, and Swift 1.5 IQ4_XS at effort xhigh, both on Splash 1.9.2.

## Without the answers that hit the limit of 131,072 tokens

| | Swift 1.5, run 1 | Swift 1.5, run 2 |
|---|---:|---:|
| Problems where neither model hit the limit | 91 | 90 |
| Time of Qwen4 | 5.36 h | 5.12 h |
| Time of Swift 1.5 | 5.24 h | 5.34 h |
| Qwen4 against Swift 1.5 (95% interval) | 1.02 (0.84 to 1.22) | 0.96 (0.78 to 1.16) |
| Solved, Qwen4 / Swift 1.5 | 67 / 83 | 67 / 86 |

The ratio is `ratio_paired` of `tools/bench/stats.py`. The time is within noise in both runs.

## Estimate with a lower limit

| Limit | Qwen4 | Swift 1.5, run 1 | Swift 1.5, run 2 |
|---|---:|---:|---:|
| 131,072 (measured) | 67 in 7.58 h | 88 in 7.39 h | 92 in 7.85 h |
| 65,536 | 57 in 5.50 h | 85 in 6.42 h | 88 in 6.79 h |
| 32,768 | 45 in 3.48 h | 70 in 5.07 h | 68 in 5.11 h |

An answer longer than the limit counts as wrong. Its time is `elapsed_s` times limit / `completion_tokens`, so the estimate supposes a
constant writing speed in each answer.
