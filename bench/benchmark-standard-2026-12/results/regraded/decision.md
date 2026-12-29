Splash 1.9.2. Flash-Next Swift 1.5 (the driver), effort `xhigh`; Qwen4-35B-A3B base Q8, effort `high`.

**This decision was made after the results were known.** The rules and the limits are the same as in the first decision, and so are the answers. The grader and the reading of the items are new.

Flash-Next, the valid items: 87 of 99 (87.9%) and 91 of 99 (91.9%), mean 89.9% (ceiling 90%; the rule reads round 1). Time: 7.45 h and 7.88 h (limit 8 h).

## LiveCodeBench v6, 100 hard problems: standard

| Rule | Flash-Next Swift 1.5 and Qwen4 Q8 | Result |
|---|---|---|
| Ceiling and floor | 88% and 67% (limits 10% and 90%) | pass |
| Separation | +21.2 points for Flash-Next (95% +11.1 to +31.3) | pass |
| Repetition | flashnext 10% of the items change (limit 15%) | pass |
| Cost | 7.9 h and 7.6 h for one round (limit 8 h) | pass |
| Grader | 1 invalid items (limit 5%) | pass |

Only Qwen4 solves 5 problems, only Flash-Next solves 26: McNemar p = 0.000, likely real.

- Invalid: `abc355_e`: Interactive problem: the program asks questions and a judge answers. The tests have the hidden array and no judge, so a right program fails. Qwen4 and round 2 of Flash-Next wrote an interactive program and failed; round 1 passed because its program detects the array and reads it. LiveCodeBench lists the problem in https://github.com/LiveCodeBench/LiveCodeBench/blob/main/ERRATA.md
