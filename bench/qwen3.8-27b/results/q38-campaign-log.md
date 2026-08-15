# Qwen3.8-27B campaign log

Running record for the Qwen3.8-27B MLX 6-bit evaluation against the incumbent
Qwen3.6-27B MLX 6-bit. Plan: [plan.md](../plan.md). Config: LM Studio MLX,
ctx 65,536, `--parallel 1`, MTP off, thinking at model default.

Baseline to beat (Qwen3.6-27B MLX 6-bit): knowledge avg 85.8 %, LCB v6 62 %,
T-Bench 2.0 31.5 %, jdhodges 95 %, ~20 t/s gen.

---

## Task 1 — preflight + speed probe (2026-08-15)

**Preflight:** 577 GB disk free (≥150 gate ✅); sole-model (no `mlx_lm.server`,
`lms ps` empty) ✅; loaded in 4.58 s, **21.24 GiB resident**, ctx 65,536,
parallel 1, MTP off ✅.

**Thinking is ON by default and it is terse.** LM Studio exposes it in a separate
`reasoning` field, *not* as an inline `<think>` block in `content` — so harnesses
that strip `<think>` from content will silently see clean output while still
paying for the tokens. Reasoning budget scales sanely with difficulty: 32 tokens
on "2+2", 38 on the MMLU item, 102 on the coding item. That is a visible
behavioural change from the 3.6, whose thinking spirals truncated 15/100 GPQA
questions at the 32k cap.

**Speed probe** (`speed_probe.py`, temp 0, warmup 1.83 s) — 3/3 correct:

| Question | tokens (reasoning) | elapsed | tok/s | answer |
|---|---|---|---|---|
| trivial (2+2) | 36 (32) | 2.21 s | 16.3 | `4` ✅ |
| mmlu_atmosphere | 42 (38) | 2.75 s | 15.3 | `A` ✅ |
| code_second_largest | 150 (102) | 7.71 s | 19.5 | correct Python ✅ |

Short gens are dominated by per-request overhead, so Task 1b added the two numbers
that actually decide this model's role.

**Sustained decode + prefill** (`q38_prefill_probe.py`, streaming, TTFT measured
directly):

| Probe | prompt | TTFT | gen | decode t/s | effective t/s |
|---|---|---|---|---|---|
| sustained_decode | 89 | 0.77 s | 1,599 | **20.5** | 20.3 |
| prefill_8k5 | 9,593 | 40.40 s | 91 | 20.6 | 2.0 |

Prefill rate confirmed flat across depth on two further points with distinct
filler text (no prompt-cache reuse): 6,303 tok → 26.54 s (**237.5 t/s**);
15,182 tok → 65.20 s (**232.8 t/s**). Three independent reads land at
**~236 tok/s prefill**.

**Memory:** 21.24 GiB weights; system peak RAM 53.9 GB, swap 0.0 GB, no spill,
GPU 94.8 %, 44.8 W. Enormous headroom on the 128 GB rig.

### The control run — and the finding it overturned

The 3.6 card records **67 s prefill @ 8.5k** (≈127 tok/s), measured 2026-05.
Against that, 3.8's 236 tok/s reads as a **1.9× prefill win** — which would be the
headline result, since prefill is precisely what cost the 3.6 the agent slot.

It is not the model. Re-probing the incumbent **today, same script, same stack**:

| Model (both MLX 6-bit, 22.80 GB) | sustained decode | prefill |
|---|---|---|
| `qwen3.8-27b-mlx@6bit` | 20.5 t/s | 236 tok/s (9,593 tok → 40.4 s) |
| `qwen3.6-27b` (control) | **20.4 t/s** | **239.6 tok/s** (9,551 tok → 39.9 s) |

**Parity on both axes.** The ~1.9× prefill gain is a *runtime* improvement in the
LM Studio / mlx-vlm stack since May — it applies to the incumbent equally, and the
67 s figure on the 3.6 card is stale (today the same model prefills 8.5k in ~36 s).
Attributing it to Qwen3.8 would have been a textbook cross-format inference error.

### Verdict

**Qwen3.8-27B is a zero-cost swap on the speed axis: identical decode, identical
prefill, identical footprint.** Nothing about the generation change makes it
faster or slower than the model it would replace. That is a *good* result for a
swap candidate — no speed regression to argue about — but it means the entire case
for 3.8 rests on quality (Tasks 4–6), and the vendor's agentic claims get no
support from anything measured here.

Two follow-ups this raises:
- `docs/models/qwen3.6-27b.md` needs its prefill line corrected (67 s → ~36 s
  @ 8.5k, ~240 tok/s). The "prefill collapse is why it loses the agent slot"
  rationale is now materially weaker for **both** models and should be re-argued
  against fresh numbers, not the May figure.
- Every other rig baseline taken before this runtime change may carry the same
  stale prefill tax. Worth a spot-check before any of them is cited again.

Raw: [`q38-prefill-probe.json`](q38-prefill-probe.json),
[`q36-control-prefill-probe.json`](q36-control-prefill-probe.json),
`tools/local-llm-bench-m4-32gb/results/speed_probe/qwen3.8-27b-mlx@6bit_20260815_170502_*`.

### Gotcha for later tasks

`lms load` takes LM Studio's **model key** (`qwen3.8-27b-mlx@6bit`, what `lms ls`
prints), not the HF repo path — the path fails with "Model not found". The first
run hit this and the probe still succeeded, because LM Studio **JIT-loaded the
model** on the first API call at its own defaults (ctx 65,000, parallel 4) instead
of the requested 65,536/1. A failed load that silently measures a different
configuration is the worst kind; the driver now aborts on load failure and prints
`lms ps` so the actual resident config is in the log.
