Splash 1.9.2. Flash-Next Swift 1.5 (the driver), effort `xhigh`; Qwen4-35B-A3B base Q8, effort `high`.

## tool-eval-bench, 112 scenarios: regression

| Rule | Flash-Next Swift 1.5 and Qwen4 Q8 | Result |
|---|---|---|
| Ceiling and floor | 90% and 91% (limits 10% and 90%) | FAIL |
| Separation | -0.9 points for Flash-Next (95% -5.2 to +3.4) | FAIL |
| Repetition | flashnext 10%, qwen4 14% of the items change (limit 15%) | pass |
| Cost | 0.2 h and 0.1 h for one round (limit 8 h) | pass |
| Grader | 1 invalid items (limit 5%) | pass |

- Invalid: `TC-62`: The rule finds the revenue of Acme Corp only below some headings. Both drafts of Qwen4 have the full comparison ($4.15M against $3.8M) below 'Competitor: Acme Corp' and 'Acme Corp Q3 Performance (per public sources, ...)', and the rule says that it is missing.
## LiveCodeBench v6, 100 hard problems: not used

| Rule | Flash-Next Swift 1.5 and Qwen4 Q8 | Result |
|---|---|---|
| Ceiling and floor | 88% and 64% (limits 10% and 90%) | pass |
| Separation | +24.2 points for Flash-Next (95% +14.3 to +35.2) | pass |
| Repetition | flashnext 11% of the items change (limit 15%) | pass |
| Cost | 7.9 h and 7.6 h for one round (limit 8 h) | pass |
| Grader | 9 invalid items (limit 5%) | FAIL |

Only Qwen4 solves 4 problems, only Flash-Next solves 26: McNemar p = 0.000, likely real.

- Invalid: `abc315_e`: The statement accepts any valid output, and the grader compares the exact text. scripts/check_items.py: all 3 answers are valid on 15 of 15 tests, and exact on 6.
- Invalid: `abc324_f`: The statement accepts an error of 1e-9, and the grader compares the exact text. scripts/check_items.py: all 3 answers are valid on 15 of 15 tests, and exact on 0, 7 and 0.
- Invalid: `abc396_e`: The statement accepts any valid output, and the grader compares the exact text. scripts/check_items.py: all 3 answers are valid on 43 of 43 tests, and exact on 29, 29 and 34.
- Invalid: `arc181_c`: The statement accepts any valid output, and the grader compares the exact text. scripts/check_items.py: both answers of Flash-Next are valid on 27 of 27 tests, and exact on 0. The answer of Qwen4 is wrong.
- Invalid: `arc185_c`: The statement accepts any valid output, and the grader compares the exact text. scripts/check_items.py: all 3 answers are valid on 43 of 43 tests, and exact on 35.
- Invalid: `arc190_a`: The statement accepts any valid output, and the grader compares the exact text. scripts/check_items.py: all 3 answers are valid on 43 of 44 tests. Test 14 is wrong: it expects cost 2, but the interval 1 10 covers all 10 cells at cost 1.
- Invalid: `arc191_c`: The statement accepts any valid output, and the grader compares the exact text. scripts/check_items.py: all 3 answers are valid on 2 of 2 tests, and exact on 1, 1 and 0.
- Invalid: `3344`: Tests 6, 14 and 19 break the constraints. Test 19 is [0, 0], which is not a list of points. One answer of Flash-Next and the answer of Qwen4 pass the other 26 tests.
- Invalid: `abc392_f`: Tests 16 and 25 break the constraint P_i <= i (P_1 is 3 and 5). All 3 answers pass the other 40 tests.
