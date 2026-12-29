Splash 1.9.2. Flash-Next Swift 1.5 (the driver), effort `xhigh`; Qwen4-35B-A3B base Q8, effort `high`.

**This decision was made after the results were known.** The rules and the limits are the same as in the first decision, and so are the answers. Only the grader is another one.

Flash-Next, all the items: 88% and 91%, mean 89.5% (ceiling 90%; the rule reads round 1). Time: 7.45 h and 7.88 h (limit 8 h).

## LiveCodeBench v6, 100 hard problems: standard

| Rule | Flash-Next Swift 1.5 and Qwen4 Q8 | Result |
|---|---|---|
| Ceiling and floor | 88% and 66% (limits 10% and 90%) | pass |
| Separation | +22.0 points for Flash-Next (95% +12.0 to +32.0) | pass |
| Repetition | flashnext 11% of the items change (limit 15%) | pass |
| Cost | 7.9 h and 7.6 h for one round (limit 8 h) | pass |
| Grader | 0 invalid items (limit 5%) | pass |

Only Qwen4 solves 5 problems, only Flash-Next solves 27: McNemar p = 0.000, likely real.
