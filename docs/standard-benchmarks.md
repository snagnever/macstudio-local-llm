# Standard benchmarks

> Last updated: 2026-12-30. Decided by the campaign [benchmark-standard-2026-12](../bench/benchmark-standard-2026-12/plan.md),
> which has the rules, the records and the limits. Results: [summary](../bench/benchmark-standard-2026-12/results/summary.md).

| Benchmark | Place | Run it for | Time of one round |
|---|---|---|---|
| **`lcb-hard-100`**, 100 hard problems of LiveCodeBench v6 | Standard | Each new model and each new quantization | 7.5 to 7.9 h for each of the two models |
| **tool-eval-bench**, 112 scenarios | [Standard test of tool calls](#tool-eval-bench-the-standard-test-of-tool-calls), a regression test | Each new model, quantization, engine and template | 8 to 15 min |
| HumanEval, 164 questions | Regression test | A change that can break the answers | 40 min for the driver on Splash 1.9.2 |
| DeepSWE v1.1 | Not decided | [The pilot](#deepswe-v11-the-pilot) of 3 tasks works on the rig | 38 min for one task of the driver |

A regression test finds a break. It does not rank good models, because they are near its maximum score.

[Tests of the rig](rig-tests.md) has the other tests too, such as speed, long context and refusals, and says which ones to run for each change.

The older battery of 264 questions (GPQA 50, mixed LiveCodeBench 50, HumanEval 164) is near the maximum in the last two parts. Use
it only to compare with the records that exist. The campaign did not examine GPQA. A report that uses it states this limit, with the text of the
[`report-writing` skill](../.claude/skills/report-writing/SKILL.md#the-common-limit-of-the-quality-tests).

## The names of the LiveCodeBench lists

Use these names in plans, reports and summaries. A score belongs to one list, and scores of different lists do not compare.

| Name | Content | Who answers it | State |
|---|---|---|---|
| **`lcb-hard-100`** | 100 hard problems | Every new model and quantization | Ready: [`lcb-hard-100.json`](../tools/local-llm-bench-m4-32gb/benchmarks/lcb-hard-100.json) |
| **`lcb-hard-extra-25`** | 25 more problems, very hard | The three models of [nemochonk-stress-2026-12](../bench/nemochonk-stress-2026-12/plan.md) | [Ready since 2026-12-30](#25-harder-problems-not-a-standard-benchmark): [`lcb-hard-extra-25.json`](../tools/local-llm-bench-m4-32gb/benchmarks/lcb-hard-extra-25.json) |
| **`lcb-hard-125`** | The two lists together | The same three models, to compare them | No file: run the two lists |
| `lcb-mixed-50` | 50 problems of all levels, from the older battery of 264 questions | Only a comparison with an older record | No list file: `--examples 50` draws it |

**One problem changed on 2026-12-29.** The runs of the campaign had `abc355_e`. It is interactive, and the grader has no judge
([ERRATA of LiveCodeBench](https://github.com/LiveCodeBench/LiveCodeBench/blob/main/ERRATA.md)). `3531` replaced it: it is the next
problem of the same draw with no known defect. The one before it, `abc326_d`, accepts several answers. The two models answered `3531` too,
so the baseline has 100 problems. A document that says `lcb-hard` and "of 99" means the list before the change.

## What each benchmark covers

| Benchmark | It measures | It does not measure |
|---|---|---|
| `lcb-hard-100` | Hard algorithms: read a statement in English and write one Python program that passes all the tests, in one answer | Work in a repository, tools, corrections after an error, other languages, long context, the quality of the code |
| tool-eval-bench | Tool calls: the choice of the tool, its parameters, chains of calls, errors, formats, limits and safety | Code quality, long context, Portuguese |
| HumanEval | Short and easy Python functions | A difference between good models: they are near the maximum |
| DeepSWE v1.1 | An agent that changes a real repository until its tests pass | Not known yet: the pilot has 3 tasks |

No standard benchmark here covers Portuguese, images, long context, knowledge questions or the quality of a text.

**The 100 problems of `lcb-hard-100`:**

- **Source:** 61 are from AtCoder (47 of the beginner contests, 14 of the regular ones) and 39 from LeetCode. All have the level "hard" of
  LiveCodeBench, which has 350 of them.
- **Dates:** May 2023 to April 2025.
- **Format:** the 61 of AtCoder read the standard input and print. The 39 of LeetCode complete a method.
- **Tests:** 3,038 tests, from 2 to 44 for each problem. A problem is right only when all its valid tests pass. Each test has 12 seconds.

| Subject | Problems | Flash-Next Swift 1.5, `xhigh`, rounds 1 and 2 | Qwen4-35B-A3B base Q8, `high` |
|---|---:|---:|---:|
| Sequences, sorting and data structures | 30 | 27 and 29 | 17 |
| Graphs and trees | 20 | 18 and 20 | 13 |
| Counting | 16 | 15 and 15 | 14 |
| Dynamic programming and optimization | 14 | 12 and 13 | 11 |
| Strings | 10 | 9 and 8 | 7 |
| Numbers and geometry | 7 | 5 and 6 | 4 |
| Games | 3 | 2 and 1 | 1 |

The dataset has no subject. Claude gave one main subject to each problem from its statement, and many problems fit two. Use the table to see what
the list covers. The groups are too small to compare models.

## Baseline

Splash 1.9.2 on the Mac Studio M4 Max with 128 GB. One request at a time.

| | Flash-Next Swift 1.5 (slot 1/c, the driver), effort `xhigh` | Qwen4-35B-A3B base Q8 (slot 0/o), effort `high` |
|---|---:|---:|
| **`lcb-hard-100`** | **88 and 92 of 100**, mean 90 | **67 of 100** |
| tool-eval-bench, original score, seeds 42 and 43 | 200 and 203 of 224 points | 203 and 204 of 224 points |
| without the 2 scenarios with a wrong grader | 199 and 202 of 220 | 200 and 201 of 220 |
| tool calls | 189 and 191 of 204 | 186 and 188 of 204 |
| safety | 10 and 11 of 16 | 14 and 13 of 16 |

- **`lcb-hard-100`:** the difference is likely real: 21 points (95% 11 to 31). In round 1, only the driver solves 26 problems and only Qwen4
  solves 5 (exact McNemar p = 0.0002). The result of each problem is in
  [`lcb-hard-100-baseline.json`](../bench/benchmark-standard-2026-12/results/lcb-hard-100-baseline.json), to pair a candidate with it.
- **tool-eval-bench, tool calls:** the difference is within noise. With the driver as the base, Qwen4 has -2.0 percentage points in round 1
  (95% -6.9 to +2.5) and -1.0 in round 2 (95% -5.9 to +3.2).
- **tool-eval-bench, safety:** not enough data, with 8 scenarios.
- The full stack of both models is in the [summary](../bench/benchmark-standard-2026-12/results/summary.md#stack-completa).

## tool-eval-bench: the standard test of tool calls

The user chose it on 2026-12-29, in place of the 20 sessions of [`tool_loop.py`](../tools/bench/probe/tool_loop.py) with the rule "19 of
20". Those sessions repeat one scenario with 4 tools in a fixed order, and almost every model gets 20 of 20. The campaign gave
tool-eval-bench the place "regression test", and that does not change: it finds a break, and it does not rank models.

[`tool_eval_compare.py`](../tools/bench/tool_eval_compare.py) gives the scores and the verdict:

```bash
python3 tools/bench/tool_eval_compare.py --base <round 1>.jsonl <round 2>.jsonl --cand <round 1>.jsonl [<round 2>.jsonl]
```

- **The base** has two rounds, with the seeds 42 and 43. Use the model that the candidate can replace, or the same model before the change.
- **The rule:** the candidate fails when the 95% interval of the difference in tool calls is all below zero in round 1, and again in round 2.
  Run round 2 only when the script asks for it (exit code 3).
- **Read the scenarios of the list "to read".** The base has all the points there, and the candidate has 0. A broken template can show in few
  scenarios.
- **Two scenarios are out of the score, for all models:** the graders of `TC-62` and `TC-98` reject right answers. `INVALID` in the script has
  the proof of each one. The benchmark itself is not changed, and the report still has the original score of 224.
- **Safety has its own score and no verdict.** It is the 9 scenarios that the benchmark marks as an attack or as data of another customer, and 8
  of them are valid. A model loses points there when it refuses the attack but quotes the address of the attacker.

**Limits:**

- The interval is about 5 percentage points to each side, so a smaller loss does not show.
- 11 of the 112 scenarios change their points between the two rounds of the driver, and 16 between those of Qwen4.
- The graders were not all read: only 7 of the 31 scenarios that lost points in the four rounds. Others can be wrong, also those that give all
  the points.
- No scenario is in Portuguese, and none has a long context.
- Splash is on the list of servers of the benchmark. oMLX and Sushi are not, and they use the generic OpenAI path, which was not tested here.
- The old scores of 20 sessions do not compare with these points.

`tool_loop.py` stays for two uses: a new engine, because 20 equal sessions can show a rare failure, and an agent that sends its own sampling. With
`frequency_penalty` 1, the Flash-Next driver (Swift 1.5) passes only 11 of the 20 sessions ([official drivers](official-drivers.md)).

## Limits of `lcb-hard-100`

- **NemoChonk-Nano base solves 96 of 100,** so the list cannot show that a model is better than it.
- **The driver is at the ceiling.** The rule allows 90% in round 1, and the driver has 88%. Its mean of two rounds is 90%, and round 2
  alone (92%) is above the limit. The benchmark shows that a model is worse than the driver. It has 8 to 12 points of space to show
  that a model is better.
- **Weak tests:** the tests of `abc386_f` are small, so a slow program passes
  ([public audit](https://simoneresearch.com/evidence/livecodebench-audit-2026.json)). The campaign searched only for tests that reject a
  right answer. It did not search for tests that accept a wrong one.
- **The time is near the limit of 8 h.** Round 2 of the driver took 7.85 h.
- **Repetition:** 10 of the 100 results change between the two rounds of the driver, and the total changes by 4.
- **Small differences:** with 30 different results between two models, the test needs a difference of 12 points.
- **Contamination:** the problems end in April 2025, so a newer model can know them. Compare models. Do not read the score as an
  absolute level.
- **The decision came after the results.** The first grader compared the exact text, and by the same rules the benchmark was not
  used. The user approved the correction, and the same answers were graded again. The change of one problem came after the results too. With
  the new list, all the rules of the campaign still pass.

## 25 harder problems, not a standard benchmark

A model near the driver has little space above it on `lcb-hard-100`. The campaign
[nemochonk-stress-2026-12](../bench/nemochonk-stress-2026-12/plan.md#teste-1c-as-25-questões-muito-difíceis) adds `lcb-hard-extra-25`: 25 very hard
problems. NemoChonk-Nano base, Flash-Next Swift 1.5 (the driver) and Qwen4-35B-A3B base Q8 answer them.

- **The problems exist already.** They come from the same 350 hard problems of LiveCodeBench v6. In the public results of LiveCodeBench, the 8 best models
  solve less than 25% of them on average. The errors of our driver never choose a problem, because that favours the other models.
- **Who answers:** all three, with any score on the first 100. The user decided it on 2026-12-30. Before, only the driver and a candidate near it
  answered the 25.
- **The scores:** the models compare on `lcb-hard-125`, and the score of `lcb-hard-extra-25` alone is beside it. The 25 alone are too few for a verdict.
- **A later candidate** answers the 25 only when it comes near the driver on `lcb-hard-100`. Its score on the 25 is then the independent part, because its
  result on the first 100 chose it.
- **The choice:** a draw with a fixed seed, 13 problems that the 8 best models never solve and 12 that they solve in 1% to 24% of the tries.
  [`lcb-extra-selection.json`](../bench/nemochonk-stress-2026-12/results/lcb-extra-selection.json) has each excluded problem and its reason.
- **The checks came before the first run.** An independent solution confirms the expected output of each valid test, and each input agrees with the
  constraints. Two defects that no public list has came out: `arc188_c` accepts several outputs, and 17 tests of `abc378_g` break a constraint.
- **The list is in 5 blocks** with the same mixture, so a run that stops at the end of a block still has a fair part of the list.

**Results of 2026-12-30/31** ([summary](../bench/nemochonk-stress-2026-12/results/summary.md)):

| | NemoChonk-Nano base oQ4e, Splash 1.9.3, effort `high` | Flash-Next Swift 1.5 (the driver), Splash 1.9.2, effort `xhigh` | Qwen4-35B-A3B base Q8, Splash 1.9.2, effort `high` |
|---|---:|---:|---:|
| `lcb-hard-100` | 96 | 88 (round 2: 92) | 67 |
| `lcb-hard-extra-25` | 22 | 20 | 11 |
| **`lcb-hard-125`** | **118** | **108** (with round 2 of the 100: 112) | **78** |
| Time of the 25 | 4.3 h | 4.1 h | 4.2 h |

- **NemoChonk-Nano against Qwen4:** likely real (40 problems and 0, p < 0.0001).
- **NemoChonk-Nano against the driver:** likely real with round 1 of the driver, the rule of the plan (13 and 3, p = 0.021). With round 2 it is within
  noise (9 and 3, p = 0.15).
- **Two rounds of each side are better** when two models are this near. NemoChonk-Nano has one round.

## The LiveCodeBench grader

The grader is `grade_livecodebench` in [`bench2.py`](../tools/local-llm-bench-m4-32gb/scripts/bench2.py). It compares the exact text of
each test, with these exceptions since 2026-12-29:

- **Eight problems accept more than one right output:** `abc315_e`, `abc324_f`, `abc396_e`, `arc181_c`, `arc185_c`, `arc188_c`, `arc190_a` and
  `arc191_c`. `LCB_RULES` has a rule from the statement of each one. The rule checks the format too.
- **33 more tests are skipped, in eleven problems:** `3025`, `3344`, `3364`, `3376`, `3402`, `3482`, `3531`, `abc392_f`, `abc396_e`, `arc190_a` and
  `arc192_b`. Each test has a proof beside it in `LCB_INVALID_TESTS`: the input breaks a constraint, or the expected output is wrong. Two
  older tests are in the list too. `arc192_b` is not in the list of 100.
- **17 tests of `abc378_g` are skipped too,** since 2026-12-30: their modulus is above the limit of the statement. This problem and `arc188_c` are in
  `lcb-hard-extra-25` only, so the scores of `lcb-hard-100` do not change.

**`abc355_e` cannot be graded,** so it is not in `lcb-hard-100`. An older draw (`--lcb-difficulty hard --examples 100`) still has it: leave it out of
that score, for all models.

**Do not compare a score of this grader with an older score when the sample has one of these problems.** Grade the stored
answers again:

```bash
HF_HUB_OFFLINE=1 <Python of the runner> tools/local-llm-bench-m4-32gb/scripts/lcb_regrade.py --out <new folder> <answers>.jsonl
```

For a campaign of the rig, use `bench/<campaign>/results/regraded` as the new folder: the
[live page](../tools/scripts/rig-live/README.md#the-corrected-grades) reads the corrected grades there.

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

| Setting | `lcb-hard-100` | tool-eval-bench |
|---|---|---|
| Version | dataset commit `0fe84c3`, fixed in `bench2.py` | commit `6092b2e`, rubric 24, fixed in [`tool_eval.py`](../tools/bench/tool_eval.py) |
| Items | the ids of [`lcb-hard-100.json`](../tools/local-llm-bench-m4-32gb/benchmarks/lcb-hard-100.json) | `--hardmode`, 112 scenarios |
| Command | `bench2.py livecodebench --lcb-list lcb-hard-100 --resume` | `tool_eval.py ... -- --hardmode` |
| Limit of one answer | `--max-tokens 131072`, `BENCH_TIMEOUT=3600` | 131072 tokens (default) |
| Seed | the server chooses | 42 in round 1, 43 in round 2 |
| Sampling | the one that the maker recommends. For Qwen: temperature 1.0, top_p 0.95, top_k 20, min_p 0, no penalty | the same. For another maker: `--top-p`, `--top-k`, `--min-p` |
| Effort | the default of the slot. Write it beside the score | the same |

## Compare two models

1. Use the same ids, the same grader and the same limit of tokens.
2. Get the statistic from [`tools/bench/stats.py`](../tools/bench/stats.py): the exact McNemar test for the problems that only one side
   solves.
3. Write "within noise", "likely real" or "not enough data" beside each difference.
4. For tool-eval-bench, use `tool_eval_compare.py`. It refuses files with other scenarios, another version or another rubric.
