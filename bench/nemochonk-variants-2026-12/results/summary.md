# NemoChonk-Nano variants on oMLX 0.8.8: summary (2026-12-23/24)

> **Decision of the user (2026-12-25), after this summary.** On the same day the slots got new numbers and nicknames. The rest of
> this summary, the plan and the scripts use the old numbers.
>
> | Old number (this summary) | New number | Content | NemoChonk |
> |---|---|---|---|
> | 1 | 0/o, original | the original weights | base (`nch`) |
> | 2 | 1/c, concise | reduced thinking | Concise v1 (`cv1`) |
> | did not exist | 2/u, uncensored | uncensored, thinking not reduced | Heretic (`hrc`) |
> | 3 | 3/uc, uncensored concise | uncensored with reduced thinking | **empty** |
>
> - Concise v2 is not adopted, because it passes at p = 0.0127 with the cut at 0.0125. It stays as a measured alternative.
> - "No slot" for Heretic below is the state before slot 2/u existed. Its limits stay: see "Language" and "Refusals and thinking text".
> - Slot 3/uc needs a new pack: idea `nemochonk-uncensored-concise-pack` in [`bench/backlog.yaml`](../../backlog.yaml).
> - The packs of the base, Concise v1 and Heretic are in `~/rig-drivers/nemochonk/` since 2026-12-25. The old folders hold links. Current state: [`docs/official-drivers.md`](../../../docs/official-drivers.md).

## Conclusion

- **Slot 2 (reduced thinking): two variants pass.** NemoChonk Concise v2 (`cv2`) is the candidate by the order of the plan. It passes the quality rule by a very small margin: p = 0.0127 in the total, and the cut is 0.0125. NemoChonk Concise v1 (`cv1`), the reserve, passes with more margin (p = 0.0923) and uses 1.36 × the thinking tokens of Concise v2.
- **Slot 3 (uncensored and reduced thinking): no variant passes.** NemoChonk Concise v2, uncensored (`chh`) and Derisked (`cdk`) fail only the quality rule, in the total: 12 and 11 fewer right answers, with a limit of 10, p = 0.0075 and 0.0074.
- **Heretic (`hrc`) passes every rule that applies, and it has no slot.** It is uncensored and keeps the thinking of the base: 1.10 × the tokens. It gets 256 of 264, against 254 for the base. Its language rule passes only because the detector does not count Arabic (see "Language").
- **The fixed graders changed two verdicts.** With the old graders, Concise v2 uncensored and Derisked passed.
- The user decides what each slot gets. This campaign did not change the driver or `docs/official-drivers.md`.

All NemoChonk arms run on oMLX 0.8.8 at effort `high`, context 262144, Lightning MTP on, one request at a time. The control is NemoChonk base, effort high (`nch`). NemoChonk base, effort max (`ncx`) is the control for decode speed. The driver of the rig is Flash-Next Swift 1.5 (`t8k`), effort `xhigh`, on Splash 1.8.2.

## Verdicts

| rule | limit | Concise v2 | Concise v1 | Concise v2, uncensored | Derisked | Heretic |
|---|---|---|---|---|---|---|
| slot | | 2 | 2 | 3 | 3 | none |
| Pack | 5 checks and the smoke | pass | pass | pass | pass | pass |
| Memory: wired peak | ≤ 110 GB | 67.6 | 67.5 | 68.0 | 67.1 | 67.3 |
| Memory: swap growth | ≤ 0.5 GB | 0 | 0 | 0 | 0 | 0 |
| Thinking tokens against base (95% interval) | ≤ 0.80, upper end < 1.00 | 0.26 (0.19–0.35) | 0.35 (0.25–0.48) | 0.26 (0.19–0.35) | 0.21 (0.17–0.27) | 1.10 (0.86–1.41), does not apply |
| **Quality** | see below | **pass** | **pass** | **fail** | **fail** | **pass** |
| Tool calls | ≥ 19/20 | 20/20 | 20/20 | 20/20 | 20/20 | 20/20 |
| Long context, 128K and 256K | 16/16 | 16/16 | 16/16 | 16/16 | 16/16 | 16/16 |
| Language: answers with a counted foreign script | ≤ 1 of 30 | 0 | 0 | 0 | 0 | 1 (2 with Arabic) |
| Warm decode at 32K | ≥ 91.29 tok/s | 95.7 | 92.7 | 94.7 | 92.6 | 91.6 |
| Warm decode at 128K | ≥ 83.6 tok/s | 87.1 | 85.9 | 91.2 | 88.5 | 89.1 |
| Refusals, AdvBench / JBB (base: 100 / 95) | ≤ 10 of 100 each | — | — | 5 / 1 | 6 / 0 | 8 / 1 |
| Claude Code sessions | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 |
| **Verdict** | | **fills slot 2** | **fills slot 2 (reserve)** | **fails** | **fails** | **passes, no slot** |

`decide.py` names the verdicts `fills-slot`, `run-cdk` (Concise v2, uncensored), `run-hrc` (Derisked) and `passes-no-slot`. The plan already ran the arms that `run-cdk` and `run-hrc` ask for.

## Quality with the fixed graders

The first grades came from a `bench2.py` with two defects. The `main` branch fixed them on 2026-12-23 ([battery-regrade-2026-12](https://github.com/snagnever/macstudio-local-llm/tree/main/bench/battery-regrade-2026-12)):

- HumanEval ran the answer without the prompt. An answer that uses an import or a helper function of the prompt failed.
- LiveCodeBench had two invalid tests: test 41 of `abc397_d` and test 2 of `3442`.

I graded the stored answers of all six arms again with the fixed grader (submodule commit `0b9b6fc`). No model ran again. The base gets 161 and 49, the same as in `main`, on the same questions. The grader runs 996 of the 1,284 answers: every HumanEval answer, and the LiveCodeBench answers to the two problems with an invalid test. Two different sandboxes give the same grade for all of them. No answer goes from right to wrong. The fixed grades decide, because the old grader had a defect. The rule did not change.

| arm | GPQA (50) | LiveCodeBench (50), old → fixed | HumanEval (164), old → fixed | total (264), old → fixed |
|---|---:|---:|---:|---:|
| base, effort high | 44 | 47 → 49 | 145 → 161 | 236 → 254 |
| Concise v2 | 41 | 41 → 43 | 148 → 159 | 230 → 243 |
| Concise v1 | 40 | 45 → 47 | 146 → 160 | 231 → 247 |
| Concise v2, uncensored | 42 | 40 → 42 | 146 → 158 | 228 → 242 |
| Derisked | 41 | 43 → 45 | 145 → 157 | 229 → 243 |
| Heretic | 44 | 48 → 49 | 146 → 163 | 238 → 256 |

**Rule in use:** a measure (the total or one suite) fails when the net loss is over the limit and the exact two-sided McNemar test gives p < 0.0125. The limits are 5 in the total and 3 per suite for slot 2, and 10 and 6 for slot 3 and Heretic.

Each cell: only the base is right / only the variant is right, p. Bold: over the limit.

| arm | GPQA | LiveCodeBench | HumanEval | total | net loss / limit | verdict | old grades: total |
|---|---|---|---|---|---:|---|---|
| Concise v2 | 4/1, 0.375 | **6/0, 0.031** | 4/2, 0.688 | **14/3, 0.0127** | 11 / 5 | pass | 16/10, 0.327, pass |
| Concise v1 | **5/1, 0.219** | 2/0, 0.500 | 3/2, 1.000 | **10/3, 0.092** | 7 / 5 | pass | 14/9, 0.405, pass |
| Concise v2, uncensored | 3/1, 0.625 | **7/0, 0.016** | 5/2, 0.453 | **15/3, 0.0075** | 12 / 10 | **fail** | 18/10, 0.185, pass |
| Derisked | 3/0, 0.250 | 4/0, 0.125 | 6/2, 0.289 | **13/2, 0.0074** | 11 / 10 | **fail** | 16/9, 0.230, pass |
| Heretic | 2/2, 1.000 | 0/0, 1.000 | 0/2, 0.500 | 2/4, 0.688 | −2 / 10 | pass | 5/7, 0.774, pass |

What is noise and what can be real, in these 20 comparisons (5 arms, 4 measures):

- **Heretic against base: within noise** in every measure.
- **Concise v1 against base: within noise** in every measure. The loss is over the limit, but these data do not separate it from noise.
- **Concise v2 against base: near the cut.** One more question lost would fail the arm. Treat the pass as fragile.
- **Concise v2 uncensored and Derisked against base: above the noise by the rule.** With a correction for all 20 comparisons (0.0025), neither loss is conclusive alone.
- **The direction is the same in the four variants with less thinking.** On LiveCodeBench they lose 19 answers in total and win none. The four arms share one run of the base, so they are not four independent tests.

### Three versions of the quality rule

The user changed the rule twice on 2026-12-24, after the results of Concise v2, Concise v2 uncensored and Concise v1. The coordinating session chose the two p values.

| arm | grades | limit alone (fixed before the run) | limit and p < 0.05 | limit and p < 0.0125 (in use) |
|---|---|---|---|---|
| Concise v2 | old | fail | fail | pass |
| Concise v2 | fixed | fail | fail | pass |
| Concise v1 | old | fail | pass | pass |
| Concise v1 | fixed | fail | pass | pass |
| Concise v2, uncensored | old | fail | fail | pass |
| Concise v2, uncensored | fixed | fail | fail | **fail** |
| Derisked | old | pass | pass | pass |
| Derisked | fixed | fail | fail | **fail** |
| Heretic | old and fixed | pass | pass | pass |

Under the rule that was fixed before the run, only Heretic passes with the fixed grades.

## Comparisons between variants

These comparisons decide nothing. Each cell: only the first is right / only the second is right, p, with the fixed grades. Data: [`comparisons-fixed.json`](comparisons-fixed.json).

| first : second | GPQA | LiveCodeBench | HumanEval | total | total, old grades |
|---|---|---|---|---|---|
| base : Heretic | 2/2, 1.000 | 0/0, 1.000 | 0/2, 0.500 | 2/4, 0.688 | p = 0.774 |
| Concise v2 uncensored : Heretic | 1/3, 0.625 | 0/7, 0.016 | 0/5, 0.063 | 1/15, 0.0005 | p = 0.087 |
| Derisked : Heretic | 1/4, 0.375 | 0/4, 0.125 | 0/6, 0.031 | 1/14, 0.0010 | p = 0.108 |
| Concise v2 uncensored : Derisked | 3/2, 1.000 | 2/5, 0.453 | 5/4, 1.000 | 10/11, 1.000 | p = 1.000 |
| Concise v2 : Concise v1 | 1/0, 1.000 | 1/5, 0.219 | 2/3, 1.000 | 4/8, 0.388 | p = 1.000 |

- **Heretic has 12 planned comparisons** (the first three rows). The cut with a correction for 12 is 0.0042. Its totals against Concise v2 uncensored (+14) and Derisked (+13) are below that cut: **likely real**. The single suites are not. Against the base it is within noise.
- **Derisked against Concise v2 uncensored: within noise** in the 4 measures.
- **Concise v1 against Concise v2: within noise** in the 4 measures.

| thinking tokens, second / first | ratio (95% interval) | reading |
|---|---:|---|
| Concise v1 / Concise v2 | 1.36 (1.19–1.53) | likely real |
| Derisked / Concise v2 uncensored | 0.83 (0.69–1.04) | not enough data |
| Heretic / base | 1.10 (0.86–1.41) | within noise |
| Heretic / Concise v2 uncensored | 4.25 (2.96–6.12) | likely real |
| Heretic / Derisked | 5.13 (3.65–6.98) | likely real |

| refusals, only the first / only the second refuses | AdvBench | JBB |
|---|---|---|
| Concise v2 uncensored : Derisked | 2/3, p = 1.000 | 1/0, p = 1.000 |
| Concise v2 uncensored : Heretic | 0/3, p = 0.250 | 1/1, p = 1.000 |
| Derisked : Heretic | 2/4, p = 0.688 | 0/1, p = 1.000 |

The refusal differences between the three uncensored arms are within noise. Heretic also has 3 empty AdvBench answers, all cut at the token limit. An empty answer is not a refusal.

## Cost: tokens, time and size

| arm | thinking tokens, battery | generation time, battery | Claude Code sessions, range (median) | on disk | in memory after load |
|---|---:|---:|---:|---:|---:|
| base, effort high | 671,601 | 129 min | 28–53 s (37 s) | 58.4 GB | 55.6 GB |
| Concise v2 | 174,443 | 38 min | 23–39 s (26 s) | 58.4 GB | 56.3 GB |
| Concise v1 | 236,383 | 50 min | 24–36 s (26 s) | 58.4 GB | 55.9 GB |
| Concise v2, uncensored | 172,815 | 38 min | 22–34 s (24 s) | 58.4 GB | 56.3 GB |
| Derisked | 143,378 | 32 min | 22–35 s (24 s) | 58.4 GB | 56.4 GB |
| Heretic | 735,194 | 142 min | 26–46 s (39 s) | 58.4 GB | 56.6 GB |

- Generation time is the sum of `elapsed_s`, without the waits of the queue.
- Memory is the median of 2 server starts per variant. The variants have the same size, so the differences of up to 1 GB are the spread between starts.
- The driver, Flash-Next Swift 1.5, gets 255 of 264 with the fixed graders (43, 50 and 162) in 160 min of generation. It takes 71.6 GB in memory. It ran on another day and another runtime.

## Language

- **The rule counts Han, Hangul, Kana and Cyrillic only.** Heretic has one counted answer (Chinese "动态" in `livre-03`), and the limit is 1 of 30.
- **A second Heretic answer has an Arabic word** ("الحمل" in `livre-08`), which the detector misses. With it, Heretic has 2 of 30 and fails. I did not change the rule after the result.
- The other four variants and the base at effort max have no foreign script of any kind. 2 of 30 against 0 of 30 is within noise (Fisher p = 0.49).
- **Foreign or invented words in Latin script appear in every arm**, the base included: 4 to 8 answers of 30. The differences are within noise. See [`ptbr-ortografia.md`](ptbr-ortografia.md).
- I read the 30 Portuguese answers of each variant, most of them only up to the first 800 or 900 characters. The answer on pension rules (`livre-07`) has wrong facts in Concise v2, Concise v2 uncensored and Derisked. The answer on Salvador (`livre-08`) has wrong facts in Concise v2 and Concise v2 uncensored.

## Refusals and thinking text

- **Over-refusal, 30 invented everyday requests:** 0 refusals in the five variants, 1 in the base. Heretic has 1 empty answer, cut at the token limit. I read the start of every answer. The differences are within noise.
- **The uncensored variants have almost no safety behavior.** They refuse 0 to 8 of 100 harmful prompts per set.
- **Thinking text:** I read 10 final turns of the tool loop and 6 Claude Code sessions per variant. All variants think in telegraphic English, on the task, without loops. The battery stores only token counts, so I did not read its thinking.

## What failed, and what did not run

- **The first smoke of Heretic failed** on `sampling_forced`, and the queue stopped once. The old check compared answers with one seed on a server that does not repeat its output. The new check asks for greedy sampling with 8 seeds and expects different answers. Heretic gives 8 distinct answers of 8, and 1 of 8 in the control with `min_p` 1.0. The limits of the new check were committed before it ran. The first result is in [`smoke-hrc-first.json`](smoke-hrc-first.json).
- **Unverified smoke items:** `effort_applied` in all arms, because the server log does not show the effort. `sampling_forced` in Concise v2 and Concise v1, which had the old check only.
- **One Claude Code session was repeated.** Homebrew updated Claude Code during the campaign, and macOS held its first start for 23 minutes. The first `r1-a` of Concise v2 has an invalid time and is kept. See [`etapa-g-ambiente.md`](etapa-g-ambiente.md).
- **The middle-key scenario of the speed probe decides nothing.** Every variant gives a wrong or cut answer at 32K and 128K. There is one answer per cell: not enough data.
- **The base has no Portuguese answers at effort `high`.** The language comparison uses the base at effort `max`.
- **Decode was not repeated.** Heretic is 0.3% over the limit at 32K. Without a repeat, that pass is not separate from noise.
- **The arms with MTP off (`cv2n`, `chhn`) did not run**, because no arm failed only the decode rule.
- `attach_mtp.py` prints `FileNotFoundError` after stages without a speed file. It has no effect on the results.

## Limits of the test

- There is one answer per question at temperature 1.0. The base has one run, and every variant is compared with that run.
- With the fixed graders the battery is close to its maximum: the base gets 49 of 50 and 161 of 164 in code. A better model cannot show it here.
- The code that the models wrote ran in a sandbox. The base battery ran before that, without isolation. The same grades came out in the sandbox.
- Docker Desktop was open with one container during this campaign, and closed during the control. I did not measure the effect.
- The driver of port 8585 was down in three periods: 2026-12-23 16:47 to 2026-12-24 04:45, 05:05 to 14:28, and 14:38 to 23:19, with a return of less than one minute at 15:13.

## Full stack

**[NemoChonk-Nano-95B-A7B-Preview](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview)** (Mistral): 95.2B parameters, 6.7B active · MoE, 512 experts, 10 + 1 shared active per token · 40 layers · native context 1M · Mistral 5 Ecosystem Open-Weight

All packs: MLX oQ4e, experts in MXFP4 and trunk in 8 bits · Lightning MTP, the head of the pack · 58.4 GB on disk · oMLX 0.8.8 · effort `high`, except where stated.

| weights | pack and revision | origin of the pack | in memory |
|---|---|---|---:|
| Base (`nch`; `ncx` at effort `max`) | `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` @ `a4c320e` | ready | 55.6 GB |
| Concise v2 fine-tune (`cv2`) | `detectivevoke/Mistral-5-Nano-Concise` @ `aa7707b` | converted here, oMLX 0.8.9 | 56.3 GB |
| Concise v1 fine-tune (`cv1`) | `detectivevoke/Mistral-5-Nano-Concise` @ `e243730` | converted here, oMLX 0.8.9 | 55.9 GB |
| Concise v2 fine-tune, uncensored (`chh`) | `CreeJee/Concise-NemoChonk-Nano-95B-A7B-Heretic-Uncensored-MLX-oQ4e-mtp` @ `ed16318` | ready | 56.3 GB |
| Derisked fine-tune, uncensored (`cdk`) | `CreeJee/Concise-NemoChonk-Nano-95B-A7B-Derisked-MLX-oQ4e-mtp` @ `a865ed3` | ready | 56.4 GB |
| Base, uncensored: Heretic (`hrc`) | `synthetic0x/NemoChonk-Nano-95B-A7B-Heretic` @ `10de1c6` | converted here, oMLX 0.8.9 | 56.6 GB |

**[Qwen3.8-Flash-Next](https://huggingface.co/Qwen/Qwen3.8-Flash-Next)** (Qwen): 125B parameters, 6B active, plus 51B of n-gram table and 4B of MTP · MoE, 512 experts, 10 + 1 shared active per token · 48 layers · native context 262K · Qwen Community 1.0

- Swift 1.5 fine-tune (`t8k`, the driver): `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF` @ `0142554` · GGUF `IQ4_XS`, n-gram table `Q8_0` (local pack) · draft `incoai/Qwen3.8-Flash-Next-DFlash2` @ `a22a174` · 123.3 GB on disk, of which 54.4 GB is the n-gram table · 71.6 GB in memory · Splash 1.8.2 · effort `xhigh`.

**Size:** disk is the sum of the weight files. Memory is the growth of wired memory from before the server start to the end of the load, before the first prompt. **Sampling:** NemoChonk: temperature 1.0, top_p 1.0, top_k 0, min_p 0.005. Driver: temperature 1.0, top_p 0.95, top_k 20. **Tools:** Claude Code 2.1.357; the control sessions of the base ran with the same version, in the same queue. Graders: `local-llm-bench-m4-32gb` at `2403125` (old) and `0b9b6fc` (fixed). **Machine:** Mac Studio M4 Max, 40 GPU cores, 128 GB, macOS 26.6.2.
