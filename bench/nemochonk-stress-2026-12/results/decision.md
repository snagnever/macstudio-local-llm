# Decision

Written by `scripts/decide.py --write`. The rules are in [plan.md](../plan.md).

Comparisons with a verdict rule: 6.

| work | NemoChonk-Nano base against | right or not wrong, NemoChonk-Nano | the other | only NemoChonk-Nano | only the other | p | noise | verdict |
|---|---|---:|---:|---:|---:|---:|---|---|
| tool calls | Flash-Next Swift 1.5 | 191 | 189 and 191 | | | | +0.5 points (95% -3.4 to +4.2) | no difference shown |
| tool calls | Qwen4 base Q8 | 191 | 186 and 188 | | | | +2.0 points (95% -2.7 to +6.6) | no difference shown |
| hard code, lcb-hard-100 | Flash-Next Swift 1.5 | 96 of 100 | 88 | 10 | 2 | 0.0386 | likely real | beside the rule |
| hard code, lcb-hard-extra-25 | Flash-Next Swift 1.5 | 22 of 25 | 20 | 3 | 1 | 0.6250 | not enough data | beside the rule |
| hard code, lcb-hard-125 | Flash-Next Swift 1.5 | 118 of 125 | 108 | 13 | 3 | 0.0213 | likely real | better |
| hard code, lcb-hard-100 | Qwen4 base Q8 | 96 of 100 | 67 | 29 | 0 | 0.0000 | likely real | beside the rule |
| hard code, lcb-hard-extra-25 | Qwen4 base Q8 | 22 of 25 | 11 | 11 | 0 | 0.0010 | likely real | beside the rule |
| hard code, lcb-hard-125 | Qwen4 base Q8 | 118 of 125 | 78 | 40 | 0 | 0.0000 | likely real | better |
| rare facts, 600 questions | Flash-Next Swift 1.5 | 455 of 600 | 314 | 188 | 47 | 0.0000 | likely real | better |
| rare facts, 600 questions | Qwen4 base Q8 | 455 of 600 | 490 | 63 | 98 | 0.0072 | likely real | no difference shown |

**Change of engine, HumanEval:** 160 of 164 on Splash 1.9.3 and 161 on oMLX 0.8.8, 2 only on Splash and 3 only on oMLX, p = 1.0000, not enough data: no difference shown.

**Recommendation:**

- tool calls: the driver stays the recommendation.
- hard code: NemoChonk-Nano is recommended.
- rare facts: NemoChonk-Nano is recommended, and no difference from Qwen4 is shown. Qwen4 is faster and smaller.
