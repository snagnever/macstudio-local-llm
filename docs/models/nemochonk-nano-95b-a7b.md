# NemoChonk-Nano 95B-A7B (Preview)

> **Status: 🟡 Second-model candidate (2026-12-23).** On oMLX 0.8.8 the model passes seven of eight rules against the
> [Flash-Next driver](qwen3.8-flash-next.md) and fails the speed rule: the agent turn takes 1.28 × the driver's time at
> 128K and 1.42 × at 256K. Quality ties (235 of 264 against 236). The driver stays. Campaign summary:
> [`bench/nemochonk-omlx-2026-12/results/summary.md`](../../bench/nemochonk-omlx-2026-12/results/summary.md).
>
> Last updated: 2026-12-23

## Variant on this rig

| Item | Value |
|---|---|
| Base model | [mistralai/NemoChonk-Nano-95B-A7B-Preview](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview): 95B total, 7B active, `model_type` `mistral_large5` |
| License | Mistral 5 Ecosystem Open Weight License (`license: other` on Hugging Face). Read the license before any use outside this rig |
| Pack | [`mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp`](https://huggingface.co/mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp), revision `a4c320e9bbdc8185075ba58cf82cf51c6d71ca73` (requantized on 2026-12-22, [jundot/omlx#6837](https://github.com/jundot/omlx/pull/6837)) |
| Size of the weights | 58.4 GB on disk. 55.6 GB in memory after loading (oMLX 0.8.8, text only, median of 3 starts). Measure: [AGENTS.md](../../AGENTS.md#weight-size-on-disk-and-in-memory). |
| Runtime | oMLX 0.8.8 in `~/.local/opt/qwen38/omlx-v0.8.8`, port 8000, one request at a time |
| Server flags | `--headless --no-hf-cache --max-concurrent-requests 1 --memory-guard balanced --paged-ssd-cache-max-size 100GB` |
| Model settings | `mtp_enabled: true`, `skip_vision_encoder: true`, `max_context_window: 262144`, `temperature 1.0`, `top_p 1.0`, `min_p 0.005`, `force_sampling: true` |
| Effort | `high` for use. `xhigh` (oMLX maps it to `max`) gives the same score with 2.5 × the thinking tokens |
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

## Limits

- The driver numbers come from another day and another runtime.
- One answer per question at temperature 1.0. One request at a time.
- Two smoke items have only indirect evidence: forced server sampling and effort `max`.
- `nch` has no speed, long-context or Claude Code measure.
- Do not leave oMLX 0.8.8 running idle ([jundot/omlx#6895](https://github.com/jundot/omlx/issues/6895)).
- Splash does not run this model in any release ([incoai/splash#1312](https://github.com/incoai/splash/pull/1312) is open).
