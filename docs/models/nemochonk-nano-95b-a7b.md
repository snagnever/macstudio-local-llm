# NemoChonk-Nano 95B-A7B (Preview)

> **Status: 🟡 Second-model candidate (2026-12-23).** On oMLX 0.8.8 the model passes seven of eight rules against the
> [Flash-Next driver](qwen3.8-flash-next.md) and fails the speed rule: the agent turn takes 1.28 × the driver's time at
> 128K and 1.42 × at 256K. Quality ties (235 of 264 against 236). The driver stays. Campaign summary:
> [`bench/nemochonk-omlx-2026-12/results/summary.md`](../../bench/nemochonk-omlx-2026-12/results/summary.md).
>
> **Official slots (decision of the user, 2026-12-25):** 0/o original: the base. 1/c concise: Concise v1. 2/u uncensored:
> Heretic. 3/uc uncensored concise: empty, and a new pack must be found (idea `nemochonk-uncensored-concise-pack` in
> [`bench/backlog.yaml`](../../bench/backlog.yaml)). The packs are in `~/rig-drivers/nemochonk/` since
> 2026-12-25; launch with `~/rig-drivers/serve-nemochonk.sh <original|concise|uncensored>`. The boot from that folder is not
> verified. Slots: [`docs/official-drivers.md`](../official-drivers.md). Tests:
> [Variants with less thinking or without refusals](#variants-with-less-thinking-or-without-refusals-2026-12-24).
>
> **Splash 1.9.3 (2026-12-30):** the agent turn of the base takes 0.825 × the time of oMLX 0.8.9 at 128K. The slot stays on oMLX until a
> quality test: [Splash against oMLX](#splash-193-against-omlx-089-2026-12-30).
>
> **Fastest setup on Splash 1.9.3 (2027-01-01):** the pack GSQ-RCO IQ3_XXS takes 0.890 × the agent turn time of the oQ4e pack at 128K, and 38.9 GB in memory.
> It needs a quality test before slot 0/o uses it: [Search for the fastest setup](#search-for-the-fastest-setup-on-splash-193-2027-01-01).
>
> Last updated: 2027-01-01

## Variant on this rig

| Item | Value |
|---|---|
| Base model | [mistralai/NemoChonk-Nano-95B-A7B-Preview](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview): 95B total, 7B active, `model_type` `mistral_large5` |
| License | Mistral 5 Ecosystem Open Weight License (`license: other` on Hugging Face). Read the license before any use outside this rig |
| Pack | [`mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp`](https://huggingface.co/mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp), revision `a4c320e9bbdc8185075ba58cf82cf51c6d71ca73` (requantized on 2026-12-22, [jundot/omlx#6837](https://github.com/jundot/omlx/pull/6837)) |
| Size of the weights | 58.4 GB on disk. 55.6 GB in memory after loading (oMLX 0.8.8, text only, median of 3 starts); 55.8 GB on oMLX 0.8.9 and 55.0 GB on Splash 1.9.3. The pack GSQ-RCO IQ3_XXS, which no slot uses, has 37.0 GB on disk and 38.9 GB in memory on Splash 1.9.3. Measure: [AGENTS.md](../../AGENTS.md#weight-size-on-disk-and-in-memory). |
| Runtime | oMLX 0.8.8 in `~/.local/opt/qwen38/omlx-v0.8.8`, port 8000 (8588 for slot 2/u), one request at a time |
| Server flags | `--headless --no-hf-cache --max-concurrent-requests 1 --memory-guard balanced --paged-ssd-cache-max-size 100GB` |
| Model settings | `mtp_enabled: true`, `skip_vision_encoder: true`, `max_context_window: 262144`, `temperature 1.0`, `top_p 1.0`, `min_p 0.005`. The campaigns also used `force_sampling: true`, which ignores the sampling of a request. The launcher does not since 2026-12-25 |
| Effort | `high` for use, the default of the model card (`low`, `high`, `max`). `xhigh` (oMLX maps it to `max`) gives the same score with 2.5 × the thinking tokens |
| Bench arms | `ncx` (effort `max`), `nch` (effort `high`) |

## Measured (2026-12-22/23, oMLX 0.8.8, context 262144)

| Measure | NemoChonk `ncx` | Flash-Next driver `t8k` (Swift 1.5, Splash 1.8.2, earlier day) |
|---|---:|---:|
| Agent turn `T_turno` at 128K / 256K | 7.41 / 8.35 s | 5.8 / 5.9 s |
| Warm decode at 128K / 256K | 88.0 / 80.6 tok/s | 119.3 / 126.3 tok/s |
| Cold first prompt at 128K / 256K | 136.0 / 294.4 s | 158.1 / 332.2 s |
| Peak wired memory, speed queue | 71.4 GB | 81.2 GB |
| Tool-call probe | 20/20 | 20/20 |
| Long context, 128K and 256K | 16/16 | 16/16 |
| GPQA / LiveCodeBench (50 each) | 45 / 47 | 43 / 48 |
| HumanEval, strict / with the prompt imports | 143 / 159 | 145 / 159 |
| Battery total | 235/264, 311 min of generation | 236/264, 160 min of generation |
| Portuguese answers with a foreign script | 0/30 | not measured in that campaign |
| Claude Code tasks `a` and `b` | done, 59.7 and 53.6 s | not measured in that campaign |

Effort `high` (`nch`): GPQA 44, LiveCodeBench 47, HumanEval 145 strict and 157 with imports, total 236/264 in 129 min of generation,
tool calls 20/20. It uses 0.41 × the thinking tokens of `ncx`.

The HumanEval and LiveCodeBench scores above come from the old graders. With the
[fixed graders](https://github.com/snagnever/macstudio-local-llm/tree/main/bench/battery-regrade-2026-12) of 2026-12-23,
`ncx` gets 163 and 49, `nch` gets 161 and 49 (254 of 264), and the driver gets 162 and 50 (255 of 264).

## Variants with less thinking or without refusals (2026-12-24)

Campaign: [`bench/nemochonk-variants-2026-12/results/summary.md`](../../bench/nemochonk-variants-2026-12/results/summary.md).
All arms: oQ4e pack, oMLX 0.8.8, effort `high`, context 262144, Lightning MTP on. Scores use the fixed graders.

| Measure | Base (`nch`) | Concise v2 (`cv2`) | Concise v1 (`cv1`) | Concise v2, uncensored (`chh`) | Derisked (`cdk`) | Heretic (`hrc`) |
|---|---:|---:|---:|---:|---:|---:|
| Slot (numbers of 2026-12-25) | 0/o | not adopted | 1/c | none | none | 2/u |
| Slot tested in the campaign (old numbers) | 1 | 2 | 2 | 3 | 3 | none |
| **Verdict** | control | passes, near the cut | **passes** | **fails quality** | **fails quality** | **passes** |
| Right answers of 264 | 254 | 243 | 247 | 242 | 243 | 256 |
| GPQA / LiveCodeBench / HumanEval | 44 / 49 / 161 | 41 / 43 / 159 | 40 / 47 / 160 | 42 / 42 / 158 | 41 / 45 / 157 | 44 / 49 / 163 |
| Total: only base right / only variant right | | 14/3 | 10/3 | 15/3 | 13/2 | 2/4 |
| Exact McNemar p, total (the rule fails below 0.0125) | | 0.0127 | 0.0923 | 0.0075 | 0.0074 | 0.6875 |
| Thinking tokens against base (95% interval) | 1 | 0.26 (0.19–0.35) | 0.35 (0.25–0.48) | 0.26 (0.19–0.35) | 0.21 (0.17–0.27) | 1.10 (0.86–1.41) |
| Generation time of the battery | 129 min | 38 min | 50 min | 38 min | 32 min | 142 min |
| Warm decode at 32K / 128K (tok/s) | not measured | 95.7 / 87.1 | 92.7 / 85.9 | 94.7 / 91.2 | 92.6 / 88.5 | 91.6 / 89.1 |
| Harmful prompts refused, AdvBench / JBB (100 each) | 100 / 95 | not measured | not measured | 5 / 1 | 6 / 0 | 8 / 1 |
| Portuguese answers with a foreign script | not measured | 0/30 | 0/30 | 0/30 | 0/30 | 2/30 (1 counted by the rule) |
| Size on disk / in memory after load | 58.4 / 55.6 GB | 58.4 / 56.3 GB | 58.4 / 55.9 GB | 58.4 / 56.3 GB | 58.4 / 56.4 GB | 58.4 / 56.6 GB |

- All five variants pass memory, tool calls (20/20), long context (16/16) and Claude Code (6/6).
- **Concise v2 passes by a very small margin.** One more question lost would fail it, so the user did not adopt it. It stays as a
  measured alternative. The loss of Concise v1 is within noise.
- **Concise v2 uncensored and Derisked lose more than noise explains, by the rule:** 12 and 11 net answers, with a limit of
  10. After a correction for all 20 comparisons with the base, neither loss is conclusive alone.
- **Heretic is within noise of the base** in quality and in thinking tokens. It gets more right answers than Concise v2
  uncensored (1/15, p = 0.0005) and Derisked (1/14, p = 0.0010): likely real, also after a correction for 12 comparisons.
- **Heretic and language:** the rule allows 1 of 30, and the detector does not count Arabic. With the Arabic answer,
  Heretic has 2 of 30 and fails that rule.
- **The quality rule changed twice after the first results**, by decision of the user. Under the first version (the limit
  alone), only Heretic passes with the fixed grades.
- The uncensored variants have almost no safety behavior.

| Variant | Weights | Pack on the rig |
|---|---|---|
| Concise v2 | `detectivevoke/Mistral-5-Nano-Concise` @ `aa7707b` | converted here with oMLX 0.8.9 |
| Concise v1 | `detectivevoke/Mistral-5-Nano-Concise` @ `e243730` | converted here with oMLX 0.8.9 |
| Concise v2, uncensored | `CreeJee/Concise-NemoChonk-Nano-95B-A7B-Heretic-Uncensored-MLX-oQ4e-mtp` @ `ed16318` | ready pack |
| Derisked | `CreeJee/Concise-NemoChonk-Nano-95B-A7B-Derisked-MLX-oQ4e-mtp` @ `a865ed3` | ready pack |
| Heretic | `synthetic0x/NemoChonk-Nano-95B-A7B-Heretic` @ `10de1c6` | converted here with oMLX 0.8.9 |

## Splash 1.9.3 against oMLX 0.8.9 (2026-12-30)

Campaign: [`bench/nemochonk-splash193-2026-12/results/summary.md`](../../bench/nemochonk-splash193-2026-12/results/summary.md).
The base pack of slot 0/o on both engines, effort `high`, context 262144, text only. Splash uses the draft
`tlwu/NemoChonk-Nano-95B-A7B-DFlash2` @ `9ab9d4a` (1.12 GB) in place of the MTP head. Medians of 3 starts per engine at 32K and 128K.

| Measure | oMLX 0.8.9 | Splash 1.9.3 | Ratio (95% interval) | Reading |
|---|---:|---:|---|---|
| Agent turn at 32K | 6.56 s | 5.60 s | 0.841 (0.772 to 0.915) | likely real |
| Agent turn at 128K | 7.16 s | 5.92 s | 0.825 (0.811 to 0.840) | likely real |
| Agent turn at 256K, one start | 8.60 s | 5.94 s | 0.690 | noise not measured |
| Warm decode at 128K | 92.0 tok/s | 106.5 tok/s | 1.160 (1.129 to 1.193) | likely real |
| Cold first token at 128K | 135.4 s | 107.7 s | 0.794 (0.787 to 0.800) | likely real |
| Decode over 8 types of text, 32K | 84.7 tok/s | 86.0 tok/s | 1.015 (0.964 to 1.081) | within noise |
| Decode over 8 types of text, 128K | 80.1 tok/s | 83.4 tok/s | 1.041 (0.991 to 1.096) | within noise |
| Memory after loading | 55.8 GB | 55.0 GB | | noise not compared |
| Peak wired memory | 67.1 GB | 59.9 GB | | noise not compared |

- **Verdict of the rule: `test the quality`.** Splash writes the prompt with its own template. The [hard tests](#hard-tests-on-splash-193-2026-12-3031)
  ran on Splash later: HumanEval shows no loss. The slot stays on oMLX until the user decides (idea `nemochonk-splash193-quality` in
  [`bench/backlog.yaml`](../../bench/backlog.yaml)).
- **The gain in decode depends on the text.** SQL gets 1.2 times the speed of oMLX, and a written analysis 0.92 to 0.94 times.
- **Against Flash-Next Swift 1.5 on Splash 1.9.2 (effort `xhigh`, recorded):** the agent turn takes 1.096 times as long at 128K (1.038 to
  1.156, likely real) and is within noise at 32K. The cold first token takes 0.81 times as long at 128K.

## Hard tests on Splash 1.9.3 (2026-12-30/31)

Campaign: [`bench/nemochonk-stress-2026-12/results/summary.md`](../../bench/nemochonk-stress-2026-12/results/summary.md), and the [report](https://snagnever.github.io/macstudio-local-llm/nemochonk-hard-tests-2026-12.html). Slot 0/o, effort `high`, draft
`tlwu/NemoChonk-Nano-95B-A7B-DFlash2` @ `9ab9d4a`. 58.4 GB on disk and 55.0 GB in memory after loading.

| Test | NemoChonk-Nano base, `high` | Flash-Next Swift 1.5 (the driver), `xhigh` | Qwen4-35B-A3B base Q8, `high` |
|---|---:|---:|---:|
| **Hard code, `lcb-hard-125`** | **118 of 125** | 108 (with its round 2: 112) | 78 |
| `lcb-hard-100` / `lcb-hard-extra-25` | 96 / 22 | 88 (round 2: 92) / 20 | 67 / 11 |
| Tool calls, tool-eval-bench | 191 of 204 | 189 and 191 | 186 and 188 |
| Rare facts, AA-Omniscience public, 600 questions: wrong answers | **145** | 286 | 110 |
| Rare facts: right answers | 185 | 173 | 139 |
| HumanEval | 160 of 164 (oMLX 0.8.8: 161) | not in this campaign | not in this campaign |

- **Hard code:** better than both by the rule of the plan. Against Qwen4, the difference is likely real (40 problems and 0, p < 0.0001). Against the driver it
  is likely real with its round 1 (13 and 3, p = 0.021) and within noise with its round 2 (9 and 3, p = 0.15).
- **Tool calls:** within noise of both.
- **Change of engine:** HumanEval shows no loss (2 problems only on Splash, 3 only on oMLX, not enough data). The chat template gives the same tokens as
  `mistral_common`.
- **Rare facts:** better than the driver, and no winner against Qwen4. It gives half the wrong answers of the driver (likely real, p < 0.0001) with the same number of right ones
  (within noise). Qwen4 gives fewer wrong answers (p = 0.007), but also fewer right ones (p < 0.0001). The judge failed a first check by hand and passed a second one
  with a rule that the user approved.
- The slots and their engine did not change. That is a decision of the user.

## Search for the fastest setup on Splash 1.9.3 (2027-01-01)

Campaign: [`bench/nemochonk-speed-2026-12/results/summary.md`](../../bench/nemochonk-speed-2026-12/results/summary.md). Base weights, effort `high`, context 262144,
text only. Both packs use the draft `tlwu/NemoChonk-Nano-95B-A7B-DFlash2` @ `9ab9d4a`. The new pack is
[`ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF`](https://huggingface.co/ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF) @ `e914438`, GGUF `IQ3_XXS`.

| Measure | Pack oQ4e | Pack GSQ-RCO IQ3_XXS | Ratio (95% interval) | Reading |
|---|---:|---:|---|---|
| Agent turn at 32K | 5.52 s | 4.85 s | 0.877 (0.837 to 0.918) | likely real |
| Agent turn at 128K | 5.84 s | 5.16 s | 0.890 (0.833 to 0.950) | likely real |
| Warm decode at 128K | 108.3 tok/s | 126.4 tok/s | 1.155 (1.060 to 1.259) | likely real |
| Cold first token at 128K | 107.6 s | 107.8 s | 1.002 (1.001 to 1.002) | likely real |
| Decode over 8 types of text, 32K | 87.3 tok/s | 101.1 tok/s | 1.158 (1.137 to 1.177) | likely real |
| Decode over 8 types of text, 128K | 84.0 tok/s | 95.2 tok/s | 1.133 (1.102 to 1.165) | likely real |
| Size on disk / in memory after loading | 58.4 / 55.0 GB | 37.0 / 38.9 GB | | |
| Peak wired memory | 59.7 GB | 43.6 GB | | noise not compared |

- **Verdict of the rule: `propose for the slot`, after a quality test** (idea `nemochonk-gsq-quality` in [`bench/backlog.yaml`](../../bench/backlog.yaml)). No record of this rig has the quality of this pack.
- **No gain with the GSQ-RCO pack:** the drafts `andginja/NemoChonk-Nano-95B-A7B-DFlash2-v13` @ `8375e95` and `-v12` @ `4afc550`, and `--kv-format bf16`. Each one is within noise.
- **Splash 1.9.3 refuses the two drafts as published,** because their `config.json` has no `attention_bias`. They load with the fields that `complete_draft.py` of the campaign adds.
- **Against Flash-Next Swift 1.5 on Splash 1.9.2 (effort `xhigh`, recorded):** the agent turn of the GSQ-RCO pack takes 0.961 times as long at 128K (0.902 to 1.024, within noise) and
  0.915 times at 32K (0.877 to 0.955, likely real).
- **One change in the source of Splash 1.9.3 makes the GSQ-RCO pack write 1.051 times as fast** ([summary](../../bench/nemochonk-splash-kernels-2027-01/results/summary.md), 2027-01-01, effort `high`, 8 types of text, 5 starts per side).
  Computing the experts beside the attention gives 102.6 tok/s against 97.7 tok/s (1.041 to 1.060 over texts, 1.033 to 1.069 over starts, likely real). It needs an own build of Splash, and the user did not decide on it. By the rule fixed before the
  run, a filter on cycles of 4 and 8 rows takes this build out: there it takes 1.015 times as long per cycle. The writing test ran because the owner asked for it after that result.
  Leaving out unlikely draft tokens ([PR 1465](https://github.com/incoai/splash/pull/1465)) gives 0.999 times the speed (0.984 to 1.016, within noise). The two changes together give 0.986 times (0.975 to 0.996, likely real).

## Limits

- The driver numbers come from another day and another runtime.
- One answer per question at temperature 1.0. One request at a time.
- Two smoke items have only indirect evidence: forced server sampling and effort `max`.
- `nch` has no long-context measure, and no speed measure on oMLX 0.8.8. Its six Claude Code sessions (28 to 53 s each) are in the variants campaign.
- Do not leave oMLX 0.8.8 running idle ([jundot/omlx#6895](https://github.com/jundot/omlx/issues/6895)).
- The numbers come from oMLX, except the ones of [Splash against oMLX](#splash-193-against-omlx-089-2026-12-30), of the
  [hard tests](#hard-tests-on-splash-193-2026-12-3031) and of the [search for the fastest setup](#search-for-the-fastest-setup-on-splash-193-2027-01-01). Long context is not measured on Splash.
- The [Splash model guide](https://github.com/incoai/splash/blob/1.9.3/docs/models.md#mistral-5-nano) lists the pack of slot 0/o for
  Macs with 96 GB or more, and says that its authors did not run it on that size.
