# Standard benchmarks

> Last updated: 2026-12-29. Decided by the campaign [benchmark-standard-2026-12](../bench/benchmark-standard-2026-12/plan.md),
> which has the rules, the records and the limits. Results: [summary](../bench/benchmark-standard-2026-12/results/summary.md).

| Benchmark | Place | Run it for | Time of one round |
|---|---|---|---|
| **LiveCodeBench v6 hard**, 100 problems (`lcb-hard`) | Standard | Each new model and each new quantization | 7.5 to 7.9 h for each of the two models |
| tool-eval-bench, 112 scenarios | Regression test | A change that can break tool calls: engine, template, pack | 8 to 15 min |
| HumanEval, 164 questions | Regression test | A change that can break the answers | 40 min for the driver on Splash 1.9.2 |
| DeepSWE v1.1 | Not decided | The pilot of 3 tasks did not run | not measured |

A regression test finds a break. It does not rank good models, because they are near its maximum score.

The older battery of 264 questions (GPQA 50, mixed LiveCodeBench 50, HumanEval 164) is near the maximum in the last two parts. Use
it only to compare with the records that exist. The campaign did not examine GPQA.

## Baseline

Splash 1.9.2 on the Mac Studio M4 Max with 128 GB. One request at a time.

| | Flash-Next Swift 1.5 (slot 1/c, the driver), effort `xhigh` | Qwen4-35B-A3B base Q8 (slot 0/o), effort `high` |
|---|---:|---:|
| LiveCodeBench v6 hard, corrected grader | 88 and 91 of 100, mean 89.5 | 66 of 100 |
| tool-eval-bench, seeds 42 and 43 | 200 and 203 of 224 points | 203 and 204 of 224 points |

- **LiveCodeBench v6 hard:** the difference is likely real. In round 1, only the driver solves 27 problems and only Qwen4 solves 5
  (exact McNemar p = 0.0001).
- **tool-eval-bench:** the difference is within noise.
- The full stack of both models is in the [summary](../bench/benchmark-standard-2026-12/results/summary.md#stack-completa).

## Limits of LiveCodeBench v6 hard

- **The driver is near the ceiling.** The rule allows 90%, and the mean of the driver is 89.5%. Round 2 alone (91%) is above it. The
  benchmark shows that a model is worse than the driver. It has 9 to 12 points of space to show that a model is better.
- **The time is near the limit of 8 h.** Round 2 of the driver took 7.88 h.
- **Repetition:** 11 of the 100 results change between the two rounds of the driver, and the total changes by 3.
- **Small differences:** with 30 different results between two models, the test needs a difference of 12 points.
- **Contamination:** the problems end in April 2025, so a newer model can know them. Compare models. Do not read the score as an
  absolute level.
- **The decision came after the results.** The first grader compared the exact text, and by the same rules the benchmark was not
  used. The user approved the correction, and the same answers were graded again.

## The LiveCodeBench grader

The grader is `grade_livecodebench` in [`bench2.py`](../tools/local-llm-bench-m4-32gb/scripts/bench2.py). It compares the exact text of
each test, with these exceptions since commit `8287b937` (2026-12-29):

- **Seven problems accept more than one right output:** `abc315_e`, `abc324_f`, `abc396_e`, `arc181_c`, `arc185_c`, `arc190_a` and
  `arc191_c`. `LCB_RULES` has a rule from the statement of each one. The rule checks the format too.
- **Six more tests break their statement and are skipped:** 6, 14 and 19 of `3344`, 16 and 25 of `abc392_f`, 14 of `arc190_a`. They are
  in `LCB_INVALID_TESTS`, with two older ones.

**Do not compare a score of this grader with an older score when the sample has one of these nine problems.** Grade the stored
answers again:

```bash
HF_HUB_OFFLINE=1 <Python of the runner> tools/local-llm-bench-m4-32gb/scripts/lcb_regrade.py --out <new folder> <answers>.jsonl
```

The 50 mixed problems of the older campaigns have none of the nine, so their scores do not change.

## Run them

Write a campaign with [`tools/bench/`](../tools/bench/README.md). The arms of
[benchmark-standard-2026-12](../bench/benchmark-standard-2026-12/scripts/run-arm.sh) are the example: write your own, because a campaign
does not run the script of another one. Keep these settings, or the scores do not compare:

| Setting | LiveCodeBench v6 hard | tool-eval-bench |
|---|---|---|
| Version | dataset commit `0fe84c3`, fixed in `bench2.py` | commit `6092b2e`, rubric 24, fixed in [`tool_eval.py`](../tools/bench/tool_eval.py) |
| Items | the ids of [`lcb-hard-100.json`](../tools/local-llm-bench-m4-32gb/benchmarks/lcb-hard-100.json) | `--hardmode`, 112 scenarios |
| Command | `bench2.py livecodebench --lcb-difficulty hard --examples 100 --resume` | `tool_eval.py ... -- --hardmode` |
| Limit of one answer | `--max-tokens 131072`, `BENCH_TIMEOUT=3600` | 131072 tokens (default) |
| Seed | the server chooses | 42 in round 1, 43 in round 2 |
| Sampling | the one that the maker recommends. For Qwen: temperature 1.0, top_p 0.95, top_k 20, min_p 0, no penalty | the same |
| Effort | the default of the slot. Write it beside the score | the same |

## Compare two models

1. Use the same ids, the same grader and the same limit of tokens.
2. Get the statistic from [`tools/bench/stats.py`](../tools/bench/stats.py): the exact McNemar test for the problems that only one side
   solves.
3. Write "within noise", "likely real" or "not enough data" beside each difference.
4. Compare tool-eval-bench scores only when the scenarios and the rubric are the same.
