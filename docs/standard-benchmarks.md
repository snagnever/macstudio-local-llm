# Standard benchmarks

> Last updated: 2026-12-29. Decided by the campaign [benchmark-standard-2026-12](../bench/benchmark-standard-2026-12/plan.md),
> which has the rules, the records and the limits. Results: [summary](../bench/benchmark-standard-2026-12/results/summary.md).

| Benchmark | Place | Run it for | Time of one round |
|---|---|---|---|
| **LiveCodeBench v6 hard**, 100 problems (`lcb-hard`) | Standard | Each new model and each new quantization | 7.5 to 7.9 h for each of the two models |
| tool-eval-bench, 112 scenarios | Regression test | A change that can break tool calls: engine, template, pack | 8 to 15 min |
| HumanEval, 164 questions | Regression test | A change that can break the answers | 40 min for the driver on Splash 1.9.2 |
| DeepSWE v1.1 | Not decided | [The pilot](#deepswe-v11-the-pilot) of 3 tasks works on the rig | 38 min for one task of the driver |

A regression test finds a break. It does not rank good models, because they are near its maximum score.

The older battery of 264 questions (GPQA 50, mixed LiveCodeBench 50, HumanEval 164) is near the maximum in the last two parts. Use
it only to compare with the records that exist. The campaign did not examine GPQA.

## Baseline

Splash 1.9.2 on the Mac Studio M4 Max with 128 GB. One request at a time.

| | Flash-Next Swift 1.5 (slot 1/c, the driver), effort `xhigh` | Qwen4-35B-A3B base Q8 (slot 0/o), effort `high` |
|---|---:|---:|
| LiveCodeBench v6 hard, corrected grader, without `abc355_e` | 87 and 91 of 99 (87.9% and 91.9%), mean 89.9% | 66 of 99 (66.7%) |
| tool-eval-bench, seeds 42 and 43 | 200 and 203 of 224 points | 203 and 204 of 224 points |

- **LiveCodeBench v6 hard:** the difference is likely real. In round 1, only the driver solves 26 problems and only Qwen4 solves 5
  (exact McNemar p = 0.0002).
- **tool-eval-bench:** the difference is within noise.
- The full stack of both models is in the [summary](../bench/benchmark-standard-2026-12/results/summary.md#stack-completa).

## Limits of LiveCodeBench v6 hard

- **The driver is at the ceiling.** The rule allows 90% in round 1, and the driver has 87.9%. Its mean of two rounds is 89.9%, and round 2
  alone (91.9%) is above the limit. The benchmark shows that a model is worse than the driver. It has 8 to 12 points of space to show
  that a model is better.
- **Weak tests:** the tests of `abc386_f` are small, so a slow program passes
  ([public audit](https://simoneresearch.com/evidence/livecodebench-audit-2026.json)). The campaign searched only for tests that reject a
  right answer. It did not search for tests that accept a wrong one.
- **The time is near the limit of 8 h.** Round 2 of the driver took 7.88 h.
- **Repetition:** 10 of the 99 results change between the two rounds of the driver, and the total changes by 4.
- **Small differences:** with 30 different results between two models, the test needs a difference of 12 points.
- **Contamination:** the problems end in April 2025, so a newer model can know them. Compare models. Do not read the score as an
  absolute level.
- **The decision came after the results.** The first grader compared the exact text, and by the same rules the benchmark was not
  used. The user approved the correction, and the same answers were graded again.

## An idea for strong candidates, not a standard benchmark

A candidate near the driver has little space above it on `lcb-hard`. The backlog idea `lcb-hard-extension`
([backlog](../bench/backlog.yaml)) adds 24 very hard problems for such a candidate only. It gives a second score, on 40 problems: the 24 and
16 that `lcb-hard` already has. The two scores stay separate. The 24 problems are not chosen, and nothing ran. Before a first
run, each one needs the checks that `lcb-hard` got after its run: read the statement, check every input against the constraints, and confirm
the expected outputs with an independent solution. The public list of defects is not enough: it does not have 6 of the 8 problems of `lcb-hard`
with inputs that break a constraint.

## The LiveCodeBench grader

The grader is `grade_livecodebench` in [`bench2.py`](../tools/local-llm-bench-m4-32gb/scripts/bench2.py). It compares the exact text of
each test, with these exceptions since 2026-12-29:

- **Seven problems accept more than one right output:** `abc315_e`, `abc324_f`, `abc396_e`, `arc181_c`, `arc185_c`, `arc190_a` and
  `arc191_c`. `LCB_RULES` has a rule from the statement of each one. The rule checks the format too.
- **31 more tests are skipped, in ten problems:** `3025`, `3344`, `3364`, `3376`, `3402`, `3482`, `abc392_f`, `abc396_e`, `arc190_a` and
  `arc192_b`. Each test has a proof beside it in `LCB_INVALID_TESTS`: the input breaks a constraint, or the expected output is wrong. Two
  older tests are in the list too. `arc192_b` is not in the list of 100.

**Leave `abc355_e` out of the score.** It is interactive, and the grader has no judge
([ERRATA of LiveCodeBench](https://github.com/LiveCodeBench/LiveCodeBench/blob/main/ERRATA.md)). A run still has 100 problems, so
`bench2.py` counts 100: remove this one by hand, for all models.

**Do not compare a score of this grader with an older score when the sample has one of these problems.** Grade the stored
answers again:

```bash
HF_HUB_OFFLINE=1 <Python of the runner> tools/local-llm-bench-m4-32gb/scripts/lcb_regrade.py --out <new folder> <answers>.jsonl
```

The 50 mixed problems of the older campaigns have one of them, `3025`. One stored answer changes: NemoChonk Concise Derisked (`cdk`) of
[nemochonk-variants-2026-12](../bench/nemochonk-variants-2026-12/plan.md) goes from 243 to 244 of 264. That is 10 fewer than the base, the
limit of its quality rule, so the arm would pass the rule that it failed. The closed campaign keeps its numbers.

## DeepSWE v1.1: the pilot

The pilot ran 3 tasks with Flash-Next Swift 1.5 (slot 1/c, the driver), effort `xhigh`, on 2026-12-29. It measures if the benchmark works and how
long it takes. It gives no place to DeepSWE.

- **It works.** The `amd64` images run in emulation, and the 3 reference solutions pass all their tests.
- **Time:** 1.9 h for 3 tasks, from 31 to 46 min each. 30 to 40 tasks need about 19 to 25 h for one model, above the limit of 8 h for a
  standard benchmark. The estimate comes from 3 tasks only.
- **Score:** 1 of 3. This is not enough data to compare a model.
- **Memory:** start Splash with `--max-memory 88G`. The driver without a limit reaches 115.4 GB, and the virtual machine of Docker needs up to
  35.8 GB. With the limit, the sum was 128.1 GB of 137.4 GB at most, with no swap.
- **Limit of the setup:** the agent has 30 s for one command, and 11 of 604 commands passed it. The effect of the emulation on the score is not
  measured.

The records, the settings and the commands are in the [plan](../bench/benchmark-standard-2026-12/plan.md#resultado-da-fila-6-deepswe-o-driver).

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
