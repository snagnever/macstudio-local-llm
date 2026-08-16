# 2026-08-15 — Qwen3.8-27B evaluation

Qwen3.8-27B landed 2026-08-14 (Apache 2.0, dense 27.8B, same hybrid Gated DeltaNet
+ Gated Attention family as [Qwen3.6-27B](../../docs/models/qwen3.6-27b.md), now
with a native vision encoder and 262k context). It is a drop-in candidate for the
**Planning** slot the 3.6 currently holds.

## Why this campaign

The 3.6-27B is the rig's knowledge king (85.8 % knowledge avg) but lost the agent
slot on one number: **67 s prefill @ 8.5k**, re-paid every agent turn. The vendor
claims 3.8 fixes exactly the agentic axis — Terminal-Bench 2.1 73.0 (vs 63.4),
OSWorld 84.3 (vs 63.9), SWE-bench Pro 61.7 (vs 53.5). Vendor numbers have run hot
on this rig before (3.6 claimed T-Bench 59.3, measured 31.5 %), so the question is
whether any of it survives local measurement.

## Variant under test

`qwen3.8-27b-mlx@6bit` (lmstudio-community, 22.80 GB, 21.24 GiB resident) — chosen
because it is the **exact format/quant/runtime match** for the 3.6 daily driver
(`mlx-community/Qwen3.6-27B-6bit`, also 22.80 GB). Same everything, so the only
variable is the model generation. The 8-bit build (29.53 GB) is on disk as a
second axis if 6-bit shows quant-attributable damage.

Standing config: LM Studio MLX, ctx 65,536, `--parallel 1`, MTP off, temp 0 /
seed 42 for benches.

## Tasks

| # | Task | Status |
|---|---|---|
| 1 | Preflight + speed probe (+ 3.6 control) | ✅ 2026-08-15 |
| 2 | Context-vs-speed sweep (depth 0.5k → 60k) | ✅ 2026-08-15 |
| 3 | MTP A/B (`qwen3.8-27b-mtp` head, draft depth 2) | ✅ 2026-08-16 — 1.7-2.2× via mlx-vlm; **unreachable in LM Studio** (batched MLX) |
| 4 | Cheap quality signals — jdhodges, Veerman, HumanEval | ⬜ |
| 5 | LiveCodeBench v6 (n=50) vs 3.6's 62 % | ⬜ |
| 6 | Terminal-Bench 2.x vs 3.6's 31.5 % — the slot-deciding bench | ⬜ |
| 7 | Vision signals (new capability, no 3.6 baseline) | ⬜ |

Gate after Task 4: if the cheap signals don't clear the 3.6, don't spend the
~35 h that Tasks 5+6 cost.

Results: [results/q38-campaign-log.md](results/q38-campaign-log.md)
