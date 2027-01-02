# DeepSeek-V4.1-Flash-1214 on Sushi 2.0.0: one of six changes passes

Runs of 2027-01-02, on the Mac Studio (M4 Max, 128 GB). The plan and the rule are in [plan.md](../plan.md).

**DeepSeek-V4.1-Flash-1214 writes at the same speed, about 52 tokens/s, with every change that was tested.** One change passes its limit: a restore point at every
16K tokens of the prompt, not every 32K. After a change near the end of a 128K prompt, the wait falls from 44.4 s to 19.8 s. The first read of the prompt
takes 1.7% more time.

Every number below is from the same model, DeepSeek-V4.1-Flash-1214 base, STQ 1.75bpw, with thinking effort `high` and cache bias 0.35.

## Verdicts

| Change (code) | Measure | Ratio to the reference | 95% between starts | Limit | Reading | Verdict |
|---|---|---|---|---|---|---|
| Restore point every 16K (`cp16`) | wait after a change near the end | 0.447x | 0.416 to 0.480 | ≤ 0.5x | likely real | **passes** |
| | first read of the prompt | 1.017x | 1.014 to 1.020 | ≤ 1.03x | likely real | |
| Restore point every 8K (`cp8`) | wait after a change near the end | 0.175x | 0.163 to 0.188 | ≤ 0.5x | likely real | fails, on the first read |
| | first read of the prompt | 1.051x | 1.047 to 1.056 | ≤ 1.03x | likely real | |
| Experts read ahead (`ahead`) | wait after a tool result | 0.958x | 0.948 to 0.969 | ≤ 0.95x | likely real, but too small | fails |
| Index kernel on the matrix units (`index`) | writing speed | 1.004x | 0.990 to 1.018 | ≥ 1.03x | within noise | fails |
| Matrix units from 2 rows (`rows`) | writing speed | 0.979x | 0.964 to 0.994 | ≥ 1.03x | likely real, slower | fails |
| Draft verified as a block (`block`) | writing speed | 0.997x | 0.982 to 1.011 | ≥ 1.03x | within noise | fails |
| 8-token draft (`draft8`) | writing speed | 0.991x | 0.976 to 1.006 | ≥ 1.03x | within noise | fails |
| 100 GiB memory budget (`mem100`) | swap in the smoke test | +0.53 GB | one start | ≤ 0.5 GB | not enough data on speed | left after the smoke |

- `index` and `rows` are compared with the official Sushi 2.0.0 (`base`), and so are the restore points. `ahead`, `block` and `draft8` are compared with our build of
  2.0.0 with the changes off (`built`).
- These are 11 comparisons against a limit, in 7 changes, with the two of [queue 4](#queue-4-the-two-kernel-settings-in-the-agent-turn). One result near 5% can be chance.
- For the four changes of the writing speed, the top of both intervals is below 1.03. So the test had enough precision to exclude the gain of 3% that the rule asks for.
- Only one change passes, so the combination (queue 3) did not run. This is the rule of the plan.

**A second limit, asked by the user on 2027-01-02, after these results:** any faster time counts. A gain then needs only a 95% interval on the faster side of 1. The
limits against a loss stay.

| Change (code) | First limit | New limit |
|---|---|---|
| Restore point every 16K (`cp16`) | passes | passes |
| Experts read ahead (`ahead`) | fails, 0.958x against ≤ 0.95x | **passes**, 95% 0.948 to 0.969 |
| Restore point every 8K (`cp8`) | fails | fails: the first read takes 5% more time, and the limit against a loss is 3% |
| The four changes of the writing speed | fail | fail: none is faster with an interval above 1 |

[Queue 5](#queue-5-closer-restore-points-with-the-read-ahead) measured `cp16` and `ahead` together, and they pass.

## Writing speed

Tokens per second, the geometric mean of 16 replies of 1,024 tokens in 8 types of text, at 32K tokens of context. Each configuration has 4 starts of the server.

| Configuration | Start 1 | Start 2 | Start 3 | Start 4 | All | 95% between texts |
|---|---|---|---|---|---|---|
| Sushi 2.0.0, standard (`base`) | 52.12 | 52.07 | 51.32 | 51.59 | 51.75 | reference |
| Index kernel on the matrix units (`index`) | 51.72 | 51.95 | 52.55 | 51.72 | 51.95 | 0.990 to 1.017 |
| Matrix units from 2 rows (`rows`) | 50.98 | 51.21 | 50.37 | 50.25 | 50.64 | 0.963 to 0.994 |
| Our build, changes off (`built`) | 52.00 | 52.21 | 51.49 | 51.14 | 51.69 | reference |
| Draft verified as a block (`block`) | 51.85 | 51.52 | 51.53 | 51.30 | 51.51 | 0.990 to 1.003 |
| 8-token draft (`draft8`) | 51.09 | 51.29 | 51.80 | 50.91 | 51.23 | 0.984 to 0.998 |

**Noise:** our build with the changes off runs the same work as the official one. They differ by 0.1% (51.69 and 51.75), and the starts of one configuration
differ by up to 2%.

The statistics that Sushi prints for each reply give the probable reason. They are means over all rounds of the 4 starts, with no interval:

| Configuration | Tokens drafted per round | Drafted tokens accepted | Tokens written per round | Time to verify a round |
|---|---|---|---|---|
| Our build, changes off (`built`) | 1.87 | 70.4% | 2.31 | 40.6 ms |
| Draft verified as a block (`block`) | 1.82 | 71.0% | 2.29 | 40.3 ms |
| 8-token draft (`draft8`) | 1.84 | 69.9% | 2.29 | 40.5 ms |
| Sushi 2.0.0, standard (`base`) | 1.86 | 70.1% | 2.30 | 40.4 ms |
| Matrix units from 2 rows (`rows`) | 1.67 | 73.6% | 2.23 | 39.9 ms |

- Sushi drafts fewer than 2 tokens in a mean round. With the 8-token draft, only 2.5% of the rounds have more than 5 drafted tokens. With the 5-token draft, this is 1.3%:
  the rounds that copy text from the prompt.
- Block verification can only gain in rounds with two or more drafted tokens, and more with longer drafts. Here it accepts almost the same number of tokens.
- `rows` makes a round a little faster, but Sushi then drafts fewer tokens. The reason of this choice was not examined.

## Agent turn at 128K

Time to the first token, in seconds, for each start. All the keys in the prompts were found, in every test.

| Configuration | First read | Change near the end (`append`) | After a tool result (`tool_turn`) |
|---|---|---|---|
| Sushi 2.0.0, restore point every 32K (`base`) | 185.9 / 185.8 | 44.6 / 44.1 | 4.06 / 4.10 |
| Restore point every 16K (`cp16`) | 189.0 / 189.0 | 19.8 / 19.8 | 4.12 / 4.07 |
| Restore point every 8K (`cp8`) | 195.4 / 195.4 | 7.78 / 7.76 | 3.92 / 3.93 |
| Our build, changes off (`built`) | 186.0 / 185.9 / 185.9 | 44.5 / 44.1 / 44.1 | 4.10 / 4.09 / 4.10 |
| Experts read ahead (`ahead`) | 186.1 / 186.1 / 186.1 | 44.1 / 44.1 / 44.1 | 3.92 / 3.94 / 3.91 |

- In the `append` test, Sushi takes 98,304 of 126,583 tokens from the cache with the standard distance, 114,688 with 16K and 122,880 with 8K.
- The gain of a closer restore point depends on where the prompt changes. This test has one position only.
- After a tool result, the cache already has all the old tokens, so the restore points change nothing there (1.003x with 16K and 0.961x with 8K, both within noise).

## Time of a turn and total time

`decide.py` calculates four times for each change, each with an answer of 512 tokens. They have no limit: the limits of the plan are on the wait and on the writing speed.

| Time | What it has |
|---|---|
| **Turn** | the wait after a tool result, and the answer. This is `T_turn` of the repository |
| First read | the wait for a new prompt of 128K, and the answer |
| Change near the end | the wait after a change near the end of the prompt, and the answer |
| **Session** | 1 first read, 20 turns and 1 change near the end, each with its answer. The numbers 1, 20 and 1 are an assumption, not a measure of real use |

**Changes that ran the test at 128K.** The wait is measured. The answer has the writing speed of the reference on both sides, because these changes act only while the model
reads, and the short answers of this test make the speed noisy. In brackets, the 95% interval between starts.

| Change | Turn | First read | Change near the end | Session |
|---|---|---|---|---|
| Restore point every 16K (`cp16`) | 12.8 → 12.8 s, 1.001x (0.969 to 1.033) | 194.6 → 197.7 s, 1.016x (1.013 to 1.019) | 53.1 → 28.5 s, 0.537x (0.506 to 0.570) | 504 → 482 s, **0.958x** (0.945 to 0.971) |
| Restore point every 8K (`cp8`) | 12.8 → 12.6 s, 0.987x (0.967 to 1.008) | 194.6 → 204.1 s, 1.049x (1.045 to 1.053) | 53.1 → 16.5 s, 0.310x (0.292 to 0.330) | 504 → 473 s, **0.940x** (0.937 to 0.943) |
| Experts read ahead (`ahead`) | 13.1 → 12.9 s, 0.987x (0.984 to 0.990) | 194.9 → 195.1 s, 1.001x (1.000 to 1.002) | 53.2 → 53.1 s, 0.997x (0.986 to 1.009) | 510 → 507 s, **0.993x** (0.992 to 0.995) |

- With the writing speed of each side, the turn of `ahead` is 0.966x (0.955 to 0.978). The part of it that comes from a faster writing is probably chance, because the change
  does not act while the model writes.
- The gain of `cp16` and `cp8` in the session comes only from the change near the end. In a session with no such change, both are slower in the first read and equal in the turns.

**Changes that ran only the writing test.** Calculated: the waits of the reference at 128K, and the writing speed of each side at 32K. They have no interval.

| Change | Turn | Session |
|---|---|---|
| Index kernel (`index`) | 14.0 → 13.9 s, 0.997x | 530 → 529 s, 0.998x |
| Matrix units from 2 rows (`rows`) | 14.0 → 14.2 s, 1.016x | 530 → 534 s, 1.009x |
| Draft verified as a block (`block`) | 14.0 → 14.0 s, 1.002x | 530 → 531 s, 1.001x |
| 8-token draft (`draft8`) | 14.0 → 14.1 s, 1.006x | 530 → 532 s, 1.004x |

The turn of the reference is 12.8 to 13.1 s in the first table and 14.0 s in the second one, because the two tests have different texts and different writing speeds. Compare only
inside one table.

**Correction on 2027-01-02:** an earlier version of this section said that no change had a measured time of a turn, and gave an estimate with the speed at 32K. The records of the
test at 128K have the writing speed of each start, and the first table now uses them.

`block` and `draft8` act only while the model writes, so their wait was not tested. `index` and `rows` change kernels that also read the prompt, and queue 4 measured their wait.

## Queue 4: the two kernel settings in the agent turn

**Neither setting makes the agent turn faster, with the first limit or with the new one.** Two starts of each at 128K, against two new starts of the reference in the same hour
([plan](../plan.md#queue-4-the-agent-turn-of-index-and-rows)). Time to the first token, in seconds:

| Configuration | First read | Change near the end | After a tool result |
|---|---|---|---|
| Sushi 2.0.0, standard (`base`, starts 3 and 4) | 185.88 / 185.86 | 44.39 / 44.11 | 4.07 / 4.07 |
| Index kernel on the matrix units (`index`) | 185.83 / 186.18 | 44.08 / 44.16 | 4.09 / 4.02 |
| Matrix units from 2 rows (`rows`) | 185.86 / 185.86 | 44.11 / 44.10 | 4.09 / 4.07 |

| Change | Wait after a tool result | Turn | Session | First limit (≤ 0.95x) | New limit (interval below 1) |
|---|---|---|---|---|---|
| `index` | 0.996x (0.898 to 1.103) | 0.999x (0.966 to 1.032) | 501.8 → 501.5 s, 0.999x (0.987 to 1.011) | fails | fails, within noise |
| `rows` | 1.002x (0.971 to 1.034) | 1.001x (0.991 to 1.011) | 501.8 → 501.8 s, 1.000x (0.993 to 1.007) | fails | fails, within noise |

- The turn and the session have the writing speed of the reference on both sides. With the writing speed of each side, the turn of `rows` is 0.961x (0.882 to 1.048), also within noise.
- With 2 starts, a small gain in the wait after a tool result can stay hidden: the interval of `index` goes down to 0.898x. The first read of `rows` is more exact, 1.000x (0.999 to 1.001).
- The 6 starts ended with code 0, and swap did not grow. Wired memory reached 100.56 GB, and the lowest free memory was 7.3 GB.

## Queue 5: closer restore points with the read-ahead

**A restore point at every 16K tokens, together with the read-ahead of experts, passes: the calculated session falls from 496.8 s to 472.7 s, 0.951x.** With a restore point at
every 8K tokens, the combination fails: the first read takes 5% more time. The rule was fixed before the run ([plan](../plan.md#queue-5-closer-restore-points-with-the-read-ahead-of-experts)):
the 95% interval of the session is below 1, and the first read is at most 1.03x. Time to the first token, in seconds, two starts each:

| Configuration | First read | Change near the end | After a tool result |
|---|---|---|---|
| Our build, changes off (`built`, starts 4 and 5) | 185.89 / 185.87 | 44.15 / 44.10 | 4.11 / 4.07 |
| Restore point every 16K and read-ahead (`ahead16`) | 189.16 / 189.27 | 19.83 / 19.82 | 3.92 / 3.95 |
| Restore point every 8K and read-ahead (`ahead8`) | 195.58 / 195.42 | 7.80 / 7.76 | 3.90 / 3.84 |

Ratios to the reference, with the 95% interval between starts. The turn and the session have the writing speed of the reference on both sides:

| Measure | 16K and read-ahead | 8K and read-ahead |
|---|---|---|
| First read, the wait | 1.018x (1.014 to 1.022) | 1.052x (1.046 to 1.057) |
| Change near the end, the wait | 0.449x (0.446 to 0.452) | 0.176x (0.171 to 0.182) |
| After a tool result, the wait | 0.961x (0.890 to 1.037), within noise | 0.946x (0.842 to 1.063), within noise |
| Turn | 12.5 → 12.3 s, 0.987x (0.963 to 1.012), within noise | 12.5 → 12.3 s, 0.982x (0.947 to 1.020), within noise |
| **Session** | 496.8 → 472.7 s, **0.951x** (0.938 to 0.965) | 496.8 → 465.7 s, 0.937x (0.917 to 0.958) |
| Verdict | **passes** | fails, on the first read |

- **The gain of the session comes from the one change near the end**, which saves 24.3 s. The 20 turns save about 3 s, and the longer first read takes them back. In a session with no
  such change, the 16K combination has the same time as the reference (444.4 against 444.3 s), and the 8K one is 1.2% slower.
- With the writing speed of each side, the session of the 16K combination is 0.966x (0.840 to 1.112), within noise: the short answers of this test make the speed noisy.
- The wait after a tool result is within noise here, with 2 starts. Its ratio is near the 0.958x of `ahead` alone, which had 3 starts and an interval below 1.
- The test does not show that the combination is faster than `cp16` alone (0.958x in its own queue): the two did not run side by side.
- The 6 starts ended with code 0, and swap did not grow. Wired memory reached 100.51 GB, and the lowest free memory was 7.4 GB.

## The Neural Engine beside the GPU: stages 1 and 2

**The Neural Engine of the M4 Max can do a third of the work of a prompt read, and it makes the GPU only 0.2% slower. All three hypotheses pass stage 2, so their code for Sushi
comes next.** No part of this runs inside Sushi yet: the times of the hypotheses are calculated. The plan and its rule are in [plan-ane.md](../plan-ane.md).

Seconds for 16,384 tokens in the 20 layers that read the whole prompt. The GPU column is the kernel profile of one read of 27,253 tokens (`prof-read-1`). The Neural Engine
column has 16-bit weights (FP16), calls of 4,096 tokens, and Sushi reading a prompt on the GPU at the same time:

| Work with fixed weights | GPU | Neural Engine | Largest error, FP16 | Largest error, INT8 |
|---|---|---|---|---|
| Attention input (`wq_a` and `wq_b`) | 2.29 | 2.12 | 0.06% | 0.89% |
| Attention output (`wo_a` and `wo_b`) | 3.59 | 4.81 | 0.07% | **1.02%** |
| Shared expert | 1.65 | 1.78 | 0.13% | **1.56%** |
| Sum | 7.53 of 23.55 | 8.71 | limit: 1% | limit: 1% |

- **Slowdown of the GPU:** a read of 32K takes 40.44 and 40.42 s without the Neural Engine, and 40.50 and 40.53 s with it at work all the time, 1.002x.
- **INT8 fails the limit of the error** in the shared expert and in `wo_a`. The next stage uses FP16.
- The errors are against the calculation in 32 bits, with the weights of layers 5, 20 and 35 and random inputs. The values of a real prompt can give another error.
- **A second method confirms the GPU times.** In two reads, the GPU did the work of one kernel two times. The read took 10.91 s more with the projections of the attention and of the Engram
  tables (the profile says 10.96 s), and 2.71 s more with the shared expert (2.74 s). The three normal reads differ by 0.03 s.
- **The profile makes the read 3.4% slower** (41.77 against 40.41 s), with one start of each.

The calculated times, with the rule that was written before the results ([ane_calc.py](../scripts/ane_calc.py)):

| Hypothesis | Work on the Neural Engine | Prompt read | First read at 128K | Session |
|---|---|---|---|---|
| Today | none | 1x | 186 s | 497 s |
| 1 (`ane-shared`) | shared expert | 0.931x | 173 s | 481 s |
| 2 (`ane-input`) | and the attention input | 0.835x | 155 s | 459 s |
| 3 (`ane-all`) | and the attention output | 0.735x | 137 s | 436 s |

- They suppose that the two processors always work at the same time. Hypotheses 2 and 3 need another order of the work in Sushi, and the real gain can be smaller.
- The times at 128K apply the ratio to the first read and to the wait after a change near the end. The 20 turns of the session stay equal.

## What ran differently from the plan

- **The 100 GiB budget left after the smoke test.** The swap grew by 0.53 GB, and the limit is 0.5 GB. Wired memory reached 108.67 GB, with 5.0 GB free. Its smoke was not
  repeated, because a second try until it passes would bend the rule. Its speed was not measured. `decide.py settings` ends with code 66 for this reason only.
- No line failed, and no line ran again. All 45 starts ended with code 0. Without `mem100`, swap did not grow in any start, and wired memory stayed at or below 100.12 GB. The lowest free memory was 8.2 GB.
- The rig was used from 01:07 to 08:07 for the queues, 7 h of the 10 h. The servers ran for 4.6 h of them.

## Do the changes act?

An equal speed proves nothing when a variable has no effect. The server logs have these signs (the one of `rows` was corrected after queue 4):

| Change | Sign in the log |
|---|---|
| `index` | "index scan on the matrix units" |
| `rows` | in the smoke test only: it compiles two kernels for 2 rows that the reference does not (`sushi_trellis_fz_pair_g2_2`, `sushi_trellis_fz_down_g2_2`). Later starts load them from a list of their own and do not name them; the variables are in `run_command` of `runs.jsonl` |
| `cp16`, `cp8` | more cached tokens in the `append` test |
| `ahead` | "read-ahead of experts on for wide prompt chunks", and 121 to 174 reads ahead in the first start at 128K |
| `block` | "block verification of sampled drafts on", in all 4 writing starts |
| `draft8` | loads the other draft, and verifies rounds of up to 9 rows |

## Limits

- Quality was not measured. `rows` and `draft8` can change the text.
- The agent turn has 1,081 new tokens. In real use with agents, the median is 188, and the effect of `ahead` there is not measured.
- Writing ran at 32K only. Parallel requests, 256K and images were not tested.
- The writing speed of `cp16` against the standard distance was not measured: every writing test used a restore point at every 8K, so the 16 replies could share the prompt.
  The disk use of closer restore points was not measured either.
- The restore points have 2 starts per configuration.

## Files

- `<arm>-write-<start>.jsonl`, `<arm>-turn-<start>.jsonl`, `<arm>-smoke-<start>.jsonl`: one line per request, with no text of the replies.
- `runs.jsonl`: one line per start, with the full command of the server. The commit of the shared tools is in each line.
- `ane-profile.json`, `ane-alone.jsonl`, `ane-plain-beside-<n>.jsonl`: the GPU time of each part, and the measures of the Neural Engine. `decision-ane.json`: the output of
  [ane_calc.py](../scripts/ane_calc.py).
- `decision-smoke.json`, `decision-settings.json`, `decision-code.json`, `decision-kernels.json`, `decision-combination.json`: the output of [decide.py](../scripts/decide.py).

## Full stack

### DeepSeek-V4.1-Flash-1214

DeepSeek-AI, MIT license. 763B parameters, 16B active for each token: 552B of main weights and 196B of Engram (n-gram) tables. Native context of 1M tokens.

| Pack | Weights | Quantization | On disk | In memory after loading | Draft | Engine |
|---|---|---|---|---|---|---|
| Standard, all arms but `draft8` | Base, `beamster/DeepSeek-V4.1-Flash-1214-Sushi-STQ-1.75bpw` @ `46af6eb` | STQ 1.75bpw | 332.1 GB, of which 203.1 GB are the Engram tables | 95.6 GB, Sushi 2.0.0 with a 96 GiB budget | DSpark of the pack, 5 tokens, 3.85 GB | Sushi 2.0.0; our build for `built`, `ahead` and `block` |
| With the 8-token draft (`draft8`) | The same files, with the draft of `beamster/DeepSeek-V4.1-Flash-1214-Sushi-STQ-2.7bpw` @ `18a9075` | STQ 1.75bpw | 333.0 GB | not recorded apart from the others | DSpark, 8 tokens, 4.77 GB | our build, changes off |

- The memory is the median of the starts, from `memory_after_load.py`. The model is larger than the memory: Sushi keeps part of the experts in memory, and reads the others
  and the Engram tables from the SSD.
- **Engines:** the official Sushi 2.0.0, and our build of 2.0.0 (`v2.0.0-1-ga7696d70`, SHA-256 `0014c252…`) with [the patch](../patches/sushi-2.0.0-speed.patch).
- **Thinking effort:** `high`, in every test.
- **Sampling:** in the writing test, temperature 1.0 and top_p 1.0, with top_k, min_p and the seed off. The agent turn has the same temperature and top_p.
- **Server:** context 262,144, one request at a time, no vision, cache bias 0.35.
- **Tests:** `tools/bench/probe/decode_probe.py` and `tools/bench/probe/cache_probe.py`.
- **Machine:** Mac Studio, M4 Max, 128 GB, macOS 26.7.5. No driver and no embedding service ran.
