# Qwen3.8-Flash-Next (125B-A6B MoE)

This card covers two sets of weights. Each section and table row belongs to one of them.

| Weights | What they are | Role on this rig | Where in this card |
|---|---|---|---|
| **Flash-Next base** | `Qwen/Qwen3.8-Flash-Next` with no fine-tune | Daily driver until 2026-10-11: ddalcu mixed-4/8, then iQ-MLX-4.7bpw from 2026-10-07. No official slot file today | "Previous pair", the iQ rows, and the packs named mixed-4/8, iQ, oQ4e, mix6, ggml-org or MTPLX |
| **Flash-Next Swift 1.5** | The UkisAI fine-tune of the base, with fewer thinking tokens | **Daily driver since 2026-10-11**: MLX-4.7bpw, then GGUF `IQ4_XS` on Splash from 2026-11-12 | The two driver configurations, "Concurrent sessions" and every row named Swift 1.5, `w1`, `k2` or `t8k` |

> **Status: 🟢 DAILY DRIVER — Splash since 2026-11-12, a `Q8_0` n-gram table since 2026-12-17, release 1.9.2 since 2026-12-27.** The
> daily driver is the ukisai **Swift 1.5 GGUF `IQ4_XS`** (revision `0142554`) with its n-gram table in `Q8_0` (pack `t8`,
> built on the rig) on **Splash 1.9.2** with PLE `auto`, port 8585. Against 1.8.2 at 128K, 3 starts each, T_turno is 5.5 s
> against 5.8 s (0.945×, likely real), the cold first token 133 s against 158 s (0.840×, likely real) and the decode is
> within noise: [`bench/splash192-quick-2026-12/results/summary.md`](../../bench/splash192-quick-2026-12/results/summary.md).
> The quality battery passes on 1.9.2: 252 against 255 of 264 on 1.8.2, with the same graders (loses 7, wins 4, p = 0.55,
> within noise): [`bench/splash192-quality-2026-12/results/summary.md`](../../bench/splash192-quality-2026-12/results/summary.md).
> **512K, 1M and a long agent load are not measured on 1.9.2.**
> The previous release was 1.8.2 (2026-12-17 to 2026-12-27). On 1.8.2 at 256K the driver takes 5.6 s per T_turno against
> 5.9 s with the `IQ4_NL` table, and the quality battery is 255 against 250 of 264 (fixed graders, p = 0.27, no gain proven):
> [`bench/flashnext-ngram-q8-2026-12/results/summary.md`](../../bench/flashnext-ngram-q8-2026-12/results/summary.md).
> Check of the running driver against 1.7.8:
> [`driver-swap.md`](../../bench/flashnext-ngram-q8-2026-12/results/driver-swap.md).
> The release before it was 1.7.8 (2026-12-09 to 2026-12-17). Against 1.7.7 on the same day,
> 1.7.8 takes 0.98× the worst synthetic turn at 128K (5.9 s), 1.03× the worst stream of two 256K sessions
> (16.5 s), 0.81× the wall of a pair of Claude Code sessions and 1.09× the wall of a pair with subagents, with
> zero HTTP errors. Summary:
> [`bench/splash178-parallel-2026-12/results/summary.md`](../../bench/splash178-parallel-2026-12/results/summary.md).
> On 1.7.7, T_turno (one tool turn with a 512-token reply) was **5.9 s at 32K, 6.1 s at 128K and 6.1 s at 256K**,
> decode 112–114 tok/s, wired peak 77–83 GB
> ([`bench/stack-updates-2026-12/results/summary.md`](../../bench/stack-updates-2026-12/results/summary.md)).
> T_turno, 512K and 1M were not measured on 1.7.8.
> The quality battery (300/336) and the 4-hour agent load were measured on 1.6.1, not on 1.7.7 or 1.7.8:
> [`bench/splash161-2026-11/results/summary.md`](../../bench/splash161-2026-11/results/summary.md).
> Agent quality (Terminal-Bench 2.1) is **not measured** on this stack; the last measure is 57/89 for the same
> weights on Splash 1.4.0 (`k2a`). License: Swift Open License v1.0 on top of the Qwen Community License.
> **Rollback driver:** Swift 1.5 MLX-4.7bpw on mlx-serve 26.10.1, port 11234
> (`tools/scripts/serve-flashnext-daily-driver.sh`), the daily driver from 2026-10-11 to 2026-11-12. The
> configuration below the Splash section documents it.
> Last updated: 2026-12-27 (launcher moved to Splash 1.9.2)

Campaign that kept the drivers and tested 26.10.2, 512K, the agent battery, oMLX packs, GGUF and `--ple-gpu`: [`bench/flashnext-next-steps-2026-10/results/summary.md`](../../bench/flashnext-next-steps-2026-10/results/summary.md) (2026-10-16).
Campaign that selected these weights: [`bench/swift15-flashnext-2026-10/results/summary.md`](../../bench/swift15-flashnext-2026-10/results/summary.md) (2026-10-11: iQ-MLX-4.7bpw → Swift 1.5 MLX-4.7bpw, same runtime and flags).
Campaign that selected the runtime: [`bench/qwen38-flashnext-updates-2026-10/results/summary.md`](../../bench/qwen38-flashnext-updates-2026-10/results/summary.md) (2026-10-07: runtime 26.9.2 → 26.10.1).
Campaign that selected the stack: [`bench/qwen38-flashnext-daily-driver-2026-09/results/summary.md`](../../bench/qwen38-flashnext-daily-driver-2026-09/results/summary.md).
Model research, builds and older measurements: [`bench/qwen38-flash-next/references.md`](../../bench/qwen38-flash-next/references.md).
Dashboard: [`reports/qwen38-flashnext-driver.html`](../../reports/qwen38-flashnext-driver.html).
Official slots (numbers of 2026-12-25): Swift 1.5 is slot 1/c (concise) of Flash-Next. Slot 3/uc (uncensored concise) is Swift 1.5 with the Heretic v2 adapter: [`swift-1.5-flash-next-heretic-v2.md`](swift-1.5-flash-next-heretic-v2.md). Slots 0/o (original) and 2/u (uncensored) have no file. The weights of the driver are in `~/rig-drivers/flashnext/` on the rig: [`docs/official-drivers.md`](../official-drivers.md).

## Daily driver configuration (Splash 1.9.2)

| Item | Value |
|---|---|
| Runtime | Splash **1.9.2** — `~/.local/opt/qwen38/splash-v1.9.2/bin/splash`. Rollback: 1.8.2 with the same pack, see below |
| Weights | Pack `t8`: `rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8`, built by [`build-pack.sh`](../../bench/flashnext-ngram-q8-2026-12/scripts/build-pack.sh) in the Hugging Face cache (123 GB with the `Q8_0` table; two of the three shards are APFS clones). Source: [`ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF`](https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF) `IQ4_XS`, revision `0142554c963a8653912c0c8283f05f13f63653f3` with the `Q8_0` table of the same repo's `Q5_K_L` pack. DFlash2 draft that Splash selects |
| Size of the weights | 123.3 GB on disk, of which 54.4 GB is the n-gram table. 71.1 GB in memory after loading (Splash 1.9.2, without the vision projector). [Other packs](#size-of-the-weights-by-pack) |
| Endpoint | `http://<rig>:8585/v1` (OpenAI-compatible) and `http://<rig>:8585/v1/messages` (Anthropic) |
| API model id | `rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS`. The server also accepts the previous id, `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS` (`--served-model-name`) and the stable name `flashnext-concise`; responses carry the new id |
| Launcher | [`serve-flashnext.sh`](../../tools/scripts/rig-drivers/serve-flashnext.sh) (`--context 256k` default, `512k`, `1m`; `--print` shows the command). [`serve-flashnext-splash.sh`](../../tools/scripts/serve-flashnext-splash.sh) starts it without the vision projector, the command of the measurements |

```bash
~/rig-drivers/serve-flashnext.sh          # slot 1/c, 262144 tokens, the native window
```

Rollback to Splash 1.8.2, with the same weights. Stop the running server first:

```bash
FLASHNEXT_BIN=$HOME/.local/opt/qwen38/splash-v1.8.2/bin/splash FLASHNEXT_VERSION=1.8.2 ~/rig-drivers/serve-flashnext.sh
```

Older rollback, to the driver of 2026-12-09 (Splash 1.7.8, `IQ4_NL` table). Stop the running server first. Set both variables:
the 1.7.8 release was never tested with the new pack.

```bash
FLASHNEXT_SPLASH_BIN=$HOME/.local/opt/qwen38/splash-v1.7.8/bin/splash \
FLASHNEXT_SPLASH_MODEL=ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS \
tools/scripts/serve-flashnext-splash.sh
```

Server flags and why:

| Flag | Value | Reason |
|---|---|---|
| `--max-context` | 262144 | The native window, and the context of the model card benchmarks. 512K and 1M turn YaRN on, which changes answers at every length. At 1M, T_turno is 7.1 s on 1.7.7 and 7.2 s on 1.6.1, and a cold prompt takes about 25 min ([etapa9](../../bench/stack-updates-2026-12/results/etapa9-1m.md)). |
| `--ple-memory` | not set (`auto`) | The default since 1.6.1: the PLE table (51880 MiB in `Q8_0`) stays on the SSD with a 410 MiB row cache. With the `IQ4_NL` table on 1.6.1, `auto` freed 22–29 GB of RAM against `off`, with the same speed and quality ([splash161 Task 3](../../bench/splash161-2026-11/results/etapa3-concorrencia.md)). |
| `--max-memory` | not set (automatic) | `64G` frees 9 GB at 256K (81.1 → 72.1 GB wired) but keeps 10% of the experts on the SSD, and a turn takes 1.16× the time (7.2 s against 6.2 s) ([memcap](../../bench/flashnext-memcap-2026-12/results/summary.md)). |
| `--verify-rows` | `auto` | The measured setting since Splash 1.4.0 (`k2a`). |
| `--idle-release` | `off` | Keeps the weights wired between sessions; a reload costs minutes. |
| `--language-only --no-webui --offline` | on | Text only, no chat page, no Hub contact at start. |
| KV format | `int8` (default) | The measured setting. |
| `--served-model-name` | the previous id | Clients configured before 2026-12-17 send `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS`. Splash answers 404 to an id it does not serve. |

**Weights choice.** The model card names `IQ4_XS` for everyday use on 128 GB of unified memory. It names `Q6_K`
or higher for long agentic runs with strict tool-call formatting, but `Q6_K` is 168 GB and `Q5_K_M` 135 GB, more
than the machine holds. With `IQ4_XS`, the tool-call probe passes 20/20 sessions at `frequency_penalty` 0 on
1.6.1. No other GGUF pack beat it: the others spend 1.09–7.75× its median tokens with the same quality
([weights campaign](../../bench/flashnext-weights-2026-11/results/summary.md)).

**N-gram table precision.** The ukisai `IQ4_XS` pack stores the n-gram (PLE) table in `IQ4_NL` (4.5 bits per weight,
27466 MiB); `IQ4_XS` names the rest of the pack. The table is the base model's table, byte for byte. Third-party
measurements against the full BF16 model say a `Q8_0` table cuts the KLD by 5.6% with a Q4 body and 10% with a Q5 body,
at the same speed; on the rig it costs ~26 GB of SSD and no extra RAM. Splash 1.8.2 and 1.9.2 have no flag to load a separate table.
Findings: [`research/flashnext-ngram-precision-20261209.md`](../../research/flashnext-ngram-precision-20261209.md).
Measured on the rig on 2026-12-16/17, Splash 1.8.2 at 256K: the same pack with a `Q8_0` table (`t8k`) passes every rule
against `IQ4_NL`: T_turno 5.6 vs 5.9 s, wired peak 81.2 vs 81.4 GB, tool calls 20/20 both, battery 255 vs 250 of 264
(fixed graders, p = 0.27, so no quality gain is proven). It is the daily driver since 2026-12-17.
The ukisai `Q5_K_L` pack (Q5 experts, same table, `t5k`) was an option, not the recommendation. It left the rig on
2026-12-25. It needs
`iogpu.wired_limit_mb=124518`. Against `t8k`, its decode is 0.899× at 128K and 0.911× at 256K. That fails the original
0.90× rule and passes the 0.85× rule the user set after the result. Battery 254 vs 255 of 264 (fixed graders, p = 1.0, no
gain), tool calls 20/20, long context 16/16. The wired peak in the battery is 120.2 GB, with no swap growth and 12.9 GB
left outside wired and compressed memory, with Docker Desktop closed. Summary:
[`bench/flashnext-ngram-q8-2026-12/results/summary.md`](../../bench/flashnext-ngram-q8-2026-12/results/summary.md).

**Sampling.** The model card benchmarks use `temperature=1.0`, `top_p=0.95`, `top_k=20`, `min_p=0`,
`presence_penalty=0`, `repetition_penalty=1` and thinking effort `xhigh`. Splash uses the same values when a
request omits them, and `/v1/models` reports the efforts `low`, `medium` and `xhigh` with `xhigh` as the default.
Clients do not need to send sampling. For agent tasks the Qwen3.8 card recommends output of up to 131,072 tokens
for the final response and 262,144 for reasoning (checked 2026-12-09). Rules for clients:

- Send `frequency_penalty` 0 or omit it. Splash applies it, and at 1 the tool-call probe completes 12/20
  sessions on 1.7.7 (16/20 on 1.6.1) instead of 20/20.
- Pin the effort per session: switching it rewrites the start of the system prompt and drops the prefix cache.
- OpenAI clients (opencode): `reasoningEffort` `xhigh`. The launcher uses `xhigh` when a request sets none. `high` and
  `max` also run as `xhigh`.
- Claude Code (Anthropic Messages): a request thinks only when the client sends `thinking`, at
  `output_config.effort`. The measured sessions used:

```bash
ANTHROPIC_BASE_URL=http://<rig>:8585 ANTHROPIC_AUTH_TOKEN=local \
ANTHROPIC_MODEL=rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS \
ANTHROPIC_DEFAULT_HAIKU_MODEL=rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS \
CLAUDE_CODE_EFFORT_LEVEL=xhigh claude
```

- Terminal-Bench 2.1 in the model card uses `temperature=1` and `top_p=1`. That is a benchmark setting, not the
  daily one.

## Size of the weights by pack

| Pack | On disk | In memory after loading |
|---|---:|---:|
| Swift 1.5 `IQ4_XS`, `Q8_0` n-gram table (the driver) | 123.3 GB | 71.1 GB (Splash 1.9.2), 71.6 GB (1.8.2) |
| Swift 1.5 `IQ4_XS`, `IQ4_NL` n-gram table | 97.7 GB | 71.9 GB (Splash 1.8.2), 71.7 GB (1.7.8), 72.5 GB (1.6.1), 100.9 GB (1.4.0) |
| Swift 1.5 MLX 4.7 bpw | 106.7 GB | 77.4 GB (mlx-serve 26.10.3) |
| Swift 1.5 GSQ-RCO `Q2_0` | 66.6 GB | not recorded |
| Heretic v2 `z4`, `IQ4_XS-plus` (not on the rig since 2026-12-25) | 94.7 GB | 74.7 GB (Splash 1.6.1) |
| Heretic v2 `z8`, `Q8_0` n-gram table (not on the rig since 2026-12-25) | 120.3 GB | 74.3 GB (Splash 1.8.2) |
| Huihui abliterated v2 `IQ3_S` | 83.7 GB | 59.1 GB (Splash 1.6.1) |
| SC117 abliterated `IQ3_S` | 83.6 GB | 58.9 GB (Splash 1.6.1) |
| Base `UD-IQ4_XS` | 93.7 GB | 103.2 GB (Splash 1.4.0) |
| Base iQ-MLX 4.7 bpw | 107.3 GB | 76.1 GB (mlx-serve 26.10.3) |
| Base mixed 4/8-bit | 107.3 GB | not recorded |
| Base MTPLX Optimized-Speed | 115.0 GB | not recorded |
| Base `qwen38-q4k` (ds4) | 177.3 GB | not recorded |

Splash 1.4.0 keeps the n-gram table in memory. Splash 1.6.1 and later read it from the SSD. Measure: [AGENTS.md](../../AGENTS.md#weight-size-on-disk-and-in-memory).

## Rollback driver configuration (mlx-serve 26.10.1)

| Item | Value |
|---|---|
| Runtime | mlx-serve **26.10.1** (MLX 0.32.3) — `~/.local/opt/qwen38/mlx-serve-v26.10.1/mlx-serve` (also `~/.local/bin/mlx-serve`). Rollback: 26.9.2 in `~/.local/opt/qwen38/mlx-serve-v26.9.2/`. 26.10.2 (stable) was tested on 2026-10-14 and not adopted: T_turno 1.038× at 32K and 1.000× at 128K, and it refused a 256K tool turn ([`etapa1-runtime.md`](../../bench/flashnext-next-steps-2026-10/results/etapa1-runtime.md)) |
| Weights | [`Dankpaws/Swift1.5-Qwen3.8-Flash-Next-MLX-4.7bpw`](https://huggingface.co/Dankpaws/Swift1.5-Qwen3.8-Flash-Next-MLX-4.7bpw) rev `13839b7` — port of [ukisai/Swift1.5-Qwen3.8-Flash-Next](https://huggingface.co/ukisai/Swift1.5-Qwen3.8-Flash-Next) |
| Local path | `~/rig-drivers/flashnext/weights/Dankpaws-Swift1.5-Qwen3.8-Flash-Next-MLX-4.7bpw-13839b7191e0973ff9fea58232267c395b76c6c0` since 2026-12-23 ([protected](../official-drivers.md#protection-these-files-are-not-part-of-a-disk-cleanup)). The old folder in `~/.cache/local-llms/qwen3.8-prefix-cache/` holds links to it |
| Former secondary driver | [`ddalcu/Qwen3.8-Flash-Next-MLX-Serve-iQ-MLX-4.7bpw`](https://huggingface.co/ddalcu/Qwen3.8-Flash-Next-MLX-Serve-iQ-MLX-4.7bpw) rev `dafff5c` (HEAD on HF as of 2026-10-12). Deleted from the rig on 2026-12-23 by decision of the user. To use it, download it again and start the launcher with `FLASHNEXT_MODEL=<its path>`. Reference arm for runtime A/B tests |
| License | Swift Open License v1.0 (free up to US$ 1M annual revenue; above that, a Swift Enterprise License) on top of the Qwen Community License 1.0 |
| Quant | Swift 1.5: calibrated 4-bit experts + 8-bit spine, same layout as the iQ pack; its n-gram table differs from the iQ pack (different LFS hash), so it is a separate 107 GB download. iQ pack (rollback): same layout as mixed-4/8 (experts 4-bit, non-expert weights 8-bit), experts calibrated with an importance matrix (`imatrix-weighted affine`); n-gram table identical to mixed-4/8, memory-mapped from SSD. The mixed-4-8bit pack is deprecated upstream since 2026-10-06 |
| Size of the weights | Swift 1.5: 106.7 GB on disk, 77.4 GB in memory after loading. iQ pack: 107.3 GB on disk, 76.1 GB in memory. The n-gram table is 32.0 GB of each. Both memory values are from mlx-serve 26.10.3 |
| Endpoint | `http://<rig>:11234/v1` (OpenAI-compatible); `/metrics` (Prometheus) |
| API model id | the weights directory name above (read it from `/v1/models`) |
| Launcher | [`tools/scripts/serve-flashnext-daily-driver.sh`](../../tools/scripts/serve-flashnext-daily-driver.sh) |

### Launch command (daily profile, 256K context)

```bash
~/.local/opt/qwen38/mlx-serve-v26.10.1/mlx-serve \
  --model ~/rig-drivers/flashnext/weights/Dankpaws-Swift1.5-Qwen3.8-Flash-Next-MLX-4.7bpw-13839b7191e0973ff9fea58232267c395b76c6c0 \
  --serve --host 0.0.0.0 --port 11234 \
  --ctx-size 262144 \
  --mtp \
  --ssm-checkpoint-max 16 \
  --prefix-cache-mem 16GB --prefix-cache-disk 100GB --prefix-cache-entries 64 \
  --metrics
```

These are the flags the 2026-10-11 campaign measured (arm w1): the flags of arm n2 (2026-10-07) and of the 2026-09 candidate c1, with the Swift 1.5 weights. The campaign served 131072 tokens. The daily profile serves 262144 tokens since 2026-10-18. The w1 arm at 256K was measured in Task 2 and Task 13 of the 2026-10 next-steps campaign (see the 256K/512K table and the open risks).

### Why each parameter

| Parameter | Value | Reason |
|---|---|---|
| `--ctx-size` | 262144 | The native maximum. Chosen on 2026-10-18 so that long sessions do not hit the context limit. T_turno grows only 12% from 32K to 128K and is 11.1 s at 256K. At 256K with unquantized KV, free memory reaches 0.01 GB; close heavy apps before long sessions. |
| `--mtp` | on | MTP is forced on for MoE targets; the runtime picks depth 6 and keeps PLD on (`draft_len=5`). MTP stays active at long context (`--max-mtp-ctx` default 0 = no ceiling). Measured acceptance 0.50–0.67. |
| `--prefix-cache-mem` | 16GB | The binary default (2 GB) cannot hold a 128K prefix (~3.7 GB) and re-prefills every turn (~184 s). 16 GB keeps identical/append/tool_turn at ~2 s. Decode cost: none. |
| `--prefix-cache-disk` | 100GB | Spill tier in `~/.mlx-serve/kv-cache`. Long KV goes to SSD by design, so RAM stays bounded and 256K/512K fit without swap. |
| `--prefix-cache-entries` | 64 | ~4 hot 128K sessions in RAM; dozens at typical 20–40K agent contexts. |
| `--ssm-checkpoint-max` | 16 | Gated DeltaNet state checkpoints for prefix reuse; the value the campaign measured. |
| KV quantization | off | `--kv-quant 8` costs ~38% decode at 256K and `turbo4` ~66%. The 512K profile uses 4-bit KV. |
| `--metrics` | on | Prometheus counters (prefill, cache, TTFT). MTP acceptance is **not** in `/metrics`; it is in the server log line `[spec-stats]`. |

### Client sampling (vendor thinking profile — what the campaign measured)

`temperature=1.0`, `top_p=0.95`, `top_k=20`, `min_p=0`, reasoning effort `xhigh`, thinking preserved.
The chat template default for `reasoning_effort` is `xhigh` in the three packs checked (Swift `13839b7`, iQ `dafff5c`, Jundot oQ4e `2615fc0`); accepted values are `xhigh`, `medium` and `low` ([`etapa0-preflight.md`](../../bench/flashnext-next-steps-2026-10/results/etapa0-preflight.md)).
Keep `xhigh` as the harness default. In the 2026-10 agent battery, `medium` and `low` scored 40–42 of 50 on the regraded LiveCodeBench against 47 for `xhigh`. That is outside the G1 margin of 3. `medium` stayed within margin on GPQA; `low` did not in one of two rounds. `medium` takes ~27% of the `xhigh` time and `low` ~16% ([`etapa3-agent.md`](../../bench/flashnext-next-steps-2026-10/results/etapa3-agent.md)).
Pin the effort per session. Switching effort mid-session gives cache hit 0.00 and ~167 s TTFT at 128K, because the official template writes the effort instruction at the start of the system prompt.
`medium` is fine outside code: on short chat and tool-calling it stayed within the G1 margin of `xhigh` on jdhodges, Veerman, IF and GPQA (2 rounds) and took 23–28% less time. In long agent sessions it had 2 empty tool-call turns against 0 for `xhigh`. Use `medium` for short chat and tool-calling, and `xhigh` for code and long sessions ([`etapa12-medium.md`](../../bench/flashnext-next-steps-2026-10/results/etapa12-medium.md)).
At `temperature=0` the MTP accepts more drafts, so decode reads optimistic; do not tune against temp-0 numbers.
Cap `max_tokens` above 4096 for hard prompts: with `xhigh` the reasoning can pass 4096 tokens and truncate.

### Machine settings

- **No `sudo` needed** for the daily profile, 256K multi-turn, or 512K: `iogpu.wired_limit_mb` stayed at the default (0).
- Wired memory of **97–108 GB is normal** for this stack (KV and the 16 GB prefix cache are pinned). Watch swap, not wired: swap stayed flat in every run.
- **Memory decomposition (measured 2026-09-16):** weights **75,3 GB**; attention KV (only the 12
  full-attention layers carry a context-growing cache; the 36 Gated-DeltaNet layers hold a fixed
  state) is **0,8 / 3,2 / 6,4 / 12,9 GB** at 32K/128K/256K/512K fp16 (halve for KV 8-bit); the
  remaining **~21–36 GB** of wired is fixed overhead (16 GB prefix cache, DeltaNet state, MLX
  pools). The context KV is the *smallest* term — a second small model (~2 GB) fits beside the
  driver at every context up to 512K. Source: [bench/minicpm5-2b-support-2026-09](../../bench/minicpm5-2b-support-2026-09/results/etapa2-maior.md).
- One model at a time. Parallel requests to the driver batch their decode (see "Concurrent sessions" below).
- Keep ≥ 100 GB free on the boot volume for the prefix-cache disk tier.

### Concurrent sessions (measured 2026-10-17 to 2026-10-30; Splash 1.7.8 on 2026-12-09)

With the `Q8_0` table, one test ran on 2026-12-27: two sessions at 128K on Splash 1.8.2 and 1.9.2, one start each
([results](../../bench/splash192-quick-2026-12/results/summary.md)). On 1.9.2 with the default `--decode-gap` of 500 ms, the
second session waits 2.07 s for its first token (1.8.2: 2.05 s) and the first session pauses at most 0.68 s (1.8.2: 0.92 s).
With 5000 ms the wait is 1.28 s and the pause 1.32 s. The driver keeps the default. The numbers below are from 1.7.8 with the `IQ4_NL` table.

One Claude Code session works on both servers. In October (Claude Code 2.1.292), a second session cost little on
Splash 1.5.0 and halved the generation speed on mlx-serve 26.10.3, where the pair no longer finished sooner than
the tasks in sequence. The December numbers for Splash 1.7.8 are in the paragraph after the table. Three or more sessions, or two sessions with parallel subagents, are not
advised. The table is in seconds a person waits, per server: Splash 1.5.0 with the ukisai Swift 1.5 GGUF `IQ4_XS`
pack, and mlx-serve 26.10.3 with the Dankpaws Swift 1.5 MLX 4.7bpw pack, both at 131072 tokens. Claude Code
values come from real `claude -p` sessions measured at a proxy (campaign of 2026-10-30, 62 sessions); the values
marked (26.10.1) come from the older build.

| what you wait for | Splash 1.5.0 | mlx-serve 26.10.3 |
|---|---:|---:|
| Reply starts, one session (warm turn, prompt cached) | 0.9 s | 0.4 s |
| Reply starts, two sessions (median / p90) | 1.4 s / 4.3 s | 0.4 s / 1.1 s |
| Generation, one session (slowest–fastest turn) | 79–179 tok/s | 67–154 tok/s |
| Generation, two sessions (median / slowest turn) | 89 / 39 tok/s | 40 / 20 tok/s |
| First prompt of a session (~20K tokens) | 24 s | 25 s |
| Resume a 128K session (cold read) | 168 s | 165 s |
| Realistic task C (60–70K, 27 turns), alone → in a pair | 163 → 316 s | 162 → 422 s |
| Realistic task D (45–75K, 29 turns), alone → in a pair | 253 → 391 s | 303 → 446 s |
| Time saved by the pair over the two tasks in sequence (realistic) | 6% | −3% (the pair finishes later) |
| Two sessions with two Explore subagents each (measured streams) | 6 streams; reply starts 2.5 s / p90 8.4 s; slowest turn 20 tok/s; pair 861 s | 5 streams; reply starts 0.5 s / p90 4.5 s; slowest turn 6.7 tok/s; pair 1125 s |
| `--decode-share 1.0` on the real pair | reply starts 2.2 s / p90 5.1 s; pair 7% later than in sequence | — |
| Side call p95 while the other session reads a big prompt (128K, synthetic) | 5 s | 183 s, 7 calls over 60 s |
| Worst turn, two sessions, synthetic 128K (alone → pair) | 6.1 → 15.4 s | 9.0 → 15.6 s |
| Worst turn, 3 / 4 sessions, synthetic 128K | 14.6 / 28.0 s | 20.3 / 33.1 s (26.10.1) |
| Two 256K sessions, worst turn | 12.1 s, no memory setting | 18.6 s with a 4 GB prompt cache (26.10.1) |
| Agent quality (Terminal-Bench) | not measured | not measured |

What explains it: the two servers pay for the second session in different places. Both batch decode; Splash
reads one prompt at a time, so a session waits while the other reads a big prompt (a session start of ~20K tokens,
a large file, a compaction) and the reply starts later (p90 4.3 s in a pair). mlx-serve keeps the reply start at
0.4 s and splits the generation between the two sessions (40 tok/s each). Claude Code sends almost everything from
the cache, so on Splash the pair finishes a little sooner than the two tasks in sequence (6%); on mlx-serve it
finishes 3% later. The gain is small because the sessions share one GPU. Task times count only sessions that
finished the task; two sessions that did not (one per server) are reported in the campaign summary. Two sessions that each spawn two Explore subagents run as
5–6 streams: the pair takes 2–3× longer and the slowest turns fall to 20 tok/s (Splash) and 6.7 tok/s (mlx-serve).
`--decode-share 1.0` did not help the real pair on Splash. With big prompts every turn (the synthetic battery)
each turn runs about 2× slower with two sessions on both servers, and 2.4–4.5× slower with three or four.

Splash 1.7.8 (2026-12-08/09, Claude Code 2.1.337, 68 sessions, zero HTTP errors): the pair finishes in 258.3 s
against 331.9 s for the two tasks in sequence (22% saved), and generation keeps 107.9 of 129.1 tok/s. On the same
days Splash 1.5.0 lost 27% with the pair and mlx-serve 26.10.3 saved 14%. Subagents (575.4 s against 331.9 s) and
3 or 4 sessions (worst turn 2.3–2.8× the solo turn) still do not pay off, and `--max-concurrent-requests 8` did not
help (584.9 s against 575.4 s with 4). 1.7.8 passes every launcher criterion against 1.7.7, whose same-day pair took
317.9 s. The launcher ran 1.7.8 from 2026-12-09 to 2026-12-17. Summary:
[`bench/splash178-parallel-2026-12/results/summary.md`](../../bench/splash178-parallel-2026-12/results/summary.md).

Experience bands used on the public page: reply starts ≤ 2 s good, 2–5 s acceptable, > 5 s poor; generation
≥ 60 tok/s good, 30–60 acceptable, < 30 poor; first prompt ≤ 30 s good; side call ≤ 5 s good. The campaign gate
(worst slowdown ≤ 1.5× passes, ≤ 2.0× warns) stays in the page's appendix.

Splash 1.6.1 (2026-11-12) removed the 1.6.0 memory wait of two long sessions
([splash161](../../bench/splash161-2026-11/results/summary.md)). Splash 1.7.7 (2026-12-07) keeps it at zero and cuts
the worst stream of two 256K sessions to 0.86×
([stack-updates-2026-12](../../bench/stack-updates-2026-12/results/etapa2-splash.md)). The numbers above are from Splash 1.5.0. Public page:
[`reports/qwen38-flashnext-concurrency.html`](../../reports/qwen38-flashnext-concurrency.html). Sources:
[`bench/claude-code-concurrency-2026-11/results/summary.md`](../../bench/claude-code-concurrency-2026-11/results/summary.md)
(real Claude Code sessions on both servers, 2026-10-30),
[`bench/splash-concurrency-2026-10/results/summary.md`](../../bench/splash-concurrency-2026-10/results/summary.md)
(synthetic battery on Splash 1.5.0 and the mlx-serve 26.10.3 control, 2026-10-29) and
[`bench/flashnext-concurrency-2026-10/results/summary.md`](../../bench/flashnext-concurrency-2026-10/results/summary.md)
(mlx-serve 26.10.1, 2026-10-18).

```bash
tools/scripts/serve-flashnext-daily-driver.sh 256k   # two long sessions: 262144 tokens, 4 GB RAM prefix cache
```

#### Splash 1.6.1, the daily driver from 2026-11-12 to 2026-12-07

The 2026-11-12 campaign measured real Claude Code pairs (tasks C and D, 131072 tokens, Claude Code 2.1.292) on
Splash 1.6.1 with PLE `auto`, with a Splash 1.5.0 control in the same queue. 1.5.0 ran 2 reps per profile and
1.6.1 ran 3 ([`etapa4-claude-code.md`](../../bench/splash161-2026-11/results/etapa4-claude-code.md)).

| what you wait for | Splash 1.5.0 (same day) | Splash 1.6.1 |
|---|---:|---:|
| Reply starts, two sessions (median / p90) | 1.4 s / 4.0 s | 0.9 s / 2.3 s |
| Generation, two sessions (median / slowest turn) | 100.5 / 56.2 tok/s | 92.2 / 39.9 tok/s |
| Pair of realistic tasks, wall | 348 s | 336 s |
| Two sessions with Explore subagents: reply starts (median / p90) | 3.2 s / 10.1 s | 1.6 s / 9.1 s |
| Two sessions with Explore subagents: slowest turn, pair wall | 19.0 tok/s, 848 s | 21.1 tok/s, 568 s |
| Two 256K sessions, worst stream (synthetic, mean of 3 reps) | 16.1 s | 16.6 s, no memory wait |

On 1.6.1 the reply starts sooner. The pair with subagents finishes sooner in every rep (458–652 s against 834–863 s). The
3% on the plain pair is within noise: 308–351 s against 306–389 s. The slowest generation turn of the plain pair is 29%
lower, from a single request. Splash 1.6.0 had made two 256K sessions 65% slower, with requests waiting up to 30 s
for memory; 1.6.1 removes that wait ([`etapa3-concorrencia.md`](../../bench/splash161-2026-11/results/etapa3-concorrencia.md)).
Three and four sessions were not measured on 1.6.1.

## Measured performance of the daily driver, Swift 1.5 (2026-12-27, Splash 1.9.2, `Q8_0` table, effort `xhigh`, temp 1.0)

Text only, one session. Source: [`part-c.md`](../../bench/splash192-quick-2026-12/results/part-c.md) and
[`summary.md`](../../bench/splash192-quick-2026-12/results/summary.md).

| Context | Starts | T_turno | Cold TTFT | Prefill | Warm decode |
|---|---:|---:|---:|---:|---:|
| 32K | 3 | **5.3 s** | 28.0 s | 975 tok/s | 124.0 tok/s |
| 128K | 3 | **5.5 s** | 132.9 s | 945 tok/s | 121.2 tok/s |
| 256K | 1 | **5.4 s** | 276.9 s | 927 tok/s | 123.6 tok/s |

The wired peak of these tests is 77.9 GB, with no swap growth. Tool calls: 20/20. Images: 10 of 10 right with the vision
projector, which the official slot loads. With it, the memory after loading is 73.0 GB (one start).

Quality, one run, text only: battery 252 of 264 (GPQA 40/50, LiveCodeBench 49/50, HumanEval 163/164). The same battery on
1.8.2 has 255 with the same graders (43/50, 50/50, 162/164). Every difference is within noise or has not enough data, and
GPQA is at the limit of 3 fewer that the rules accept. The battery peaks at 87.6 GB wired
([summary](../../bench/splash192-quality-2026-12/results/summary.md)).

### On Splash 1.8.2 (2026-12-16/17)

Arm `t8k`, 3 boots per row. The two 256K rows are two queues on different days; the spread between them is run noise.

| Context | T_turno | Cold TTFT | Warm TTFT | Cache hit append / tool_turn | Warm decode | Wired peak | Swap Δ | Source |
|---|---:|---:|---:|---|---:|---:|---:|---|
| 128K | **5.8 s** | 158.1 s | 1.5 s | 0.99 / 0.99 | 119.3 tok/s | 78.5 GB | 0 | [compare-q5](../../bench/flashnext-ngram-q8-2026-12/results/compare-q5.md) |
| 256K | **5.6 s** | 332.2 s | 1.5 s | 1.00 / 1.00 | 126.3 tok/s | 81.2 GB | 0 | [compare](../../bench/flashnext-ngram-q8-2026-12/results/compare.md) |
| 256K | **5.9 s** | 332.1 s | 1.5 s | 1.00 / 1.00 | 118.5 tok/s | 81.3 GB | 0 | [compare-q5](../../bench/flashnext-ngram-q8-2026-12/results/compare-q5.md) |

Quality of the same arm: battery 255 of 264 with the fixed graders (GPQA 43/50, LiveCodeBench 50/50, HumanEval 162/164; the campaign graders gave 236), tool calls 20/20,
long context 16/16 ([etapa 3](../../bench/flashnext-ngram-q8-2026-12/results/etapa3-qualidade.md)). The battery peaks at
108.5 GB wired. T_turno at 32K, 512K, 1M, parallel sessions and Terminal-Bench were not repeated on 1.8.2. The last
numbers are 5.9 s at 32K and 7.1 s at 1M on 1.7.7, and 6.7 s at 512K on 1.4.0.

## Measured performance of the base weights, iQ-MLX (2026-10-07, M4 Max 128 GB, temp 1.0)

iQ-MLX-4.7bpw @ mlx-serve 26.10.1 (the daily pair until 2026-10-11, now the secondary driver). Swift 1.5 matches or beats these numbers (T_turno 7.9 / 8.6 s at 32K / 128K, same prefill and TTFT); see [`bench/swift15-flashnext-2026-10/results/summary.md`](../../bench/swift15-flashnext-2026-10/results/summary.md). Median of 3 repetitions. Source: [`bench/qwen38-flashnext-updates-2026-10/results/summary.md`](../../bench/qwen38-flashnext-updates-2026-10/results/summary.md).

| Context | T_turno | Cold TTFT (first turn) | Warm TTFT identical / append / tool_turn | Cache hit append / tool_turn | Warm decode | MTP acceptance | Wired peak | Swap |
|---|---:|---:|---|---|---:|---:|---:|---:|
| 32K | **8.3 s** | 34.8 s | 0.2 / 1.8 / 1.9 s | 0.96 / 0.96 | 79.4 tok/s | 0.81 | 97.7 GB | 0 |
| 128K | **8.9 s** | 165.1 s | 0.2 / 1.9 / 1.9 s | 0.99 / 0.99 | 73.9 tok/s | 0.70 | 111.6 GB | 0 |

The gain over 26.9.2 comes from decode: MTP acceptance rises from 0.50 to 0.81 at 32K. The same weights on 26.10.1 give the same T_turno as iQ (±1%). HumanEval 154/164 (iQ) against 151/164 (mixed-4/8); tool-calling 47/52 for both. 256K (T_turno 9.8 s, 1 rep) and 512K (13.0 s, 3 reps, `--kv-quant 4` + YaRN 2.0) were measured with iQ on 26.10.1 on 2026-10-11 ([`bench/engine-updates-2026-10/results/flashnext-summary.md`](../../bench/engine-updates-2026-10/results/flashnext-summary.md)); see the 512K section below.

### Measured 2026-10-14 (next-steps campaign, 3 reps)

| Arm | Runtime | Context | T_turno | Cold TTFT | Warm decode | MTP acceptance | Wired peak | Swap | Needles |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| iQ (n2) | 26.10.1 | 32K | 7.9 s | 34.5 s | 84.3 tok/s | 0.651 | 96.7 GB | 0 | 12/13 (1 truncated) |
| iQ (n2x) | 26.10.2 | 32K | 8.2 s | 34.6 s | 80.0 tok/s | 0.645 | 99.7 GB | 0 | 13/13 |
| iQ (n2) | 26.10.1 | 128K | 8.9 s | 165.4 s | 74.1 tok/s | 0.642 | 110.6 GB | 0 | 13/13 |
| iQ (n2x) | 26.10.2 | 128K | 8.9 s | 165.7 s | 74.0 tok/s | 0.775 | 106.4 GB | 0 | 13/13 |
| Swift 1.5 (w1) | 26.10.1 | 256K | 11.1 s | 350.8 s | 61.7 tok/s | 0.686 | 114.9 GB | 0 | 11/13 |
| Swift 1.5 (w1q4) | 26.10.1 | 512K | 13.3 s | 783.9 s | 53.8 tok/s | 0.698 | 113.5 GB | 0 | 13/13 |

26.10.2 against 26.10.1 on the same iQ weights: ratio 1.038 at 32K and 1.000 at 128K, above the adoption rule of ≤ 0.97. At 256K (1 rep) 26.10.2 refused the tool turn with `PrefillDoesNotFit` (~11.1 GB asked, ~10.0 GB free); 26.10.1 served 256K before. Source: [`etapa1-runtime.md`](../../bench/flashnext-next-steps-2026-10/results/etapa1-runtime.md).
Swift 1.5 at 256K uses unquantized KV and missed needles in 2 of 13 records, all with `finish_reason=stop`. A rerun in Task 13 of the same campaign (3 reps) found 15/15 for Swift and 14/15 for iQ (one truncated turn), so the 2 misses were variance: Swift totals 26/28 at 256K. Both arms reach 0.01 GB free memory ([`etapa13-needles256k.md`](../../bench/flashnext-next-steps-2026-10/results/etapa13-needles256k.md)). The 512K row is the `512k` profile (YaRN 2.0 + 4-bit KV); it passed every gate. Source: [`etapa2-swift-long.md`](../../bench/flashnext-next-steps-2026-10/results/etapa2-swift-long.md).

## Previous pair: base weights, mixed-4/8 @ mlx-serve 26.9.2 (2026-09-13)

T_turno = TTFT of the `tool_turn` scenario + 512 / median warm decode (identical, append, tool_turn). Median of 3 repetitions at 32K and 128K; 1 repetition at 256K.

| Context | T_turno | Cold TTFT (first turn) | Warm TTFT identical / append / tool_turn | Cache hit append / tool_turn | Warm decode | Wired peak | Swap |
|---|---:|---:|---|---|---:|---:|---:|
| 32K | **11.03 s** | 37.0 s | 0.1 / 1.9 / 1.9 s | 0.96 / 0.96 | 55.9 tok/s | 97.3 GB | 0 |
| 128K | **12.35 s** | 178.1 s | 0.2 / 2.0 / 2.1 s | 0.99 / 0.99 | 49.7 tok/s | 108.1 GB | 0 |
| 256K | 14.2 s | 378.6 s | 0.6 / — / 2.6 s | — / 1.00 | 44.2 tok/s | 108.5 GB | 0 |

Prefill is ~700–735 tok/s from 32K to 256K. Needles at 10/50/90% were correct in every served request (a few truncated at 4096 tokens of reasoning).

### Extended profile: 512K

The profile uses **Swift 1.5** since 2026-10-14. Swift was measured on mlx-serve 26.10.1, 3 reps (arm w1q4): T_turno 13.3 s, cold TTFT 784 s, decode 53.8 tok/s, wired 113.5 GB, minimum free 0.01 GB, swap 0, needles 13/13, no refusal and no OOM ([`etapa2-swift-long.md`](../../bench/flashnext-next-steps-2026-10/results/etapa2-swift-long.md)). The iQ pack gives 13.0 s and 0.05 GB minimum free on the same profile. Swift sits at the same memory edge. The plan asked for clean needles at 256K as well; that band missed 2 of 13 needles, but it measures the daily profile beyond its configured context, so the campaign ruled that the 512K band decides the profile. `FLASHNEXT_MODEL=<iQ path>` restores the iQ pack.

iQ-MLX-4.7bpw @ mlx-serve 26.10.1 on 2026-10-11, 3 reps (`bench/engine-updates-2026-10`, arm n2q4):

Serves 524288 tokens with follow-ups, without `sudo`: cold TTFT 784 s, prefill 662 tok/s, tool turn 3.9 s with 0.998 cache hit, decode 56 tok/s, T_turno 13.0 s, wired 113.9 GB, swap 0. **Memory is at the edge** (minimum free 0.05 GB): close heavy apps first. Capacity, not daily use.

The profile uses 4-bit KV. With 8-bit KV, 512K sometimes refused a prefill (`PrefillDoesNotFit`, short by 0.6–3.2 GB): mlx-serve 26.10.1 bills a hot-cache entry shared with a live request in full. A lower `--os-reserve-gib` does not fix it: with 2 GB, a turn failed with a Metal out-of-memory error. Needles were the only quality check of 4-bit KV.

```bash
tools/scripts/serve-flashnext-daily-driver.sh 512k
```

It adds `--ctx-size 524288 --kv-quant 4` and a YaRN override
(`rope_type yarn`, `factor 2.0`, `original_max_position_embeddings 262144`). 1M is out of scope: cold-only one-shot with 8-bit KV, or ~5 tok/s multi-turn with `turbo4` on 26.9.2 (`turbo2/turbo4` were removed in mlx-serve 26.9.3).

## Stacks compared (why this one)

| Stack | T_turno 32K / 128K | Verdict |
|---|---|---|
| **Swift 1.5 MLX-4.7bpw @ mlx-serve 26.10.1** | **7.9 / 8.6 s** | Default since 2026-10-11. Same quality as iQ in an A/B with `reasoning_effort xhigh` (HumanEval 158 vs 158, GPQA 43 vs 45, LCB 47 vs 45 of 50 after the [2026-10-14 regrade](../../bench/lcb-regrade-2026-10/results/regrade-summary.md) (was 42 vs 41; every published number: [`lcb-regrade-published.md`](../../bench/flashnext-next-steps-2026-10/results/lcb-regrade-published.md)), vendor sampling); median time per GPQA question 0.35× and per LCB question 0.49×. |
| ddalcu iQ-MLX-4.7bpw @ mlx-serve 26.10.1 | 8.1 / 8.9 s (re-measured 2026-10-11) | Default 2026-10-07 → 2026-10-11; then a rollback until its files were deleted on 2026-12-23. Same speed as mixed-4/8 on 26.10.1. |
| ddalcu iQ-MLX-4.7bpw @ mlx-serve 26.10.2 (stable) | 8.2 / 8.9 s (2026-10-14) | Not adopted: 1.038× / 1.000× of 26.10.1 on the same weights, rule ≤ 0.97×. Refused a 256K tool turn (`PrefillDoesNotFit`). [`etapa1-runtime.md`](../../bench/flashnext-next-steps-2026-10/results/etapa1-runtime.md) |
| Jundot oQ4e refit `c4ddfb5` @ mlx-serve 26.10.2 (o1rm) | 8.6 / 9.1 s (2026-10-15) | Not a driver: 1.075× / 1.046× of Swift 1.5 (w1 8.0 / 8.7 s in the same run), needles 12/13 at 128K. Lower decode (74.9 vs 82.8 tok/s at 32K). [`etapa5-refit.md`](../../bench/flashnext-next-steps-2026-10/results/etapa5-refit.md) |
| Jundot oQ4e `2615fc0` @ oMLX 0.7.1.dev2 (o1x) | 10.3 / 11.9 s; 14.7 s at 256K (1 rep) | Reference arm for the oMLX packs. Needles 10/13 at 128K (2 truncated, 1 wrong). [`etapa5-refit.md`](../../bench/flashnext-next-steps-2026-10/results/etapa5-refit.md) |
| Jundot oQ4e refit `c4ddfb5` @ oMLX 0.7.1.dev2 (o1r) | 10.3 / 12.3 s; 15.0 s at 256K (1 rep) | The oMLX pack: Veerman 7/12 vs 10/12 for `2615fc0` in round 1 and 9/12 vs 8/12 in round 2 (16/24 vs 18/24, noise); the other five suites within margin. `2615fc0` was deleted from the rig on 2026-10-16. Same speed (the 1.034 ratio at 128K is decode noise). [`etapa5-refit.md`](../../bench/flashnext-next-steps-2026-10/results/etapa5-refit.md) |
| umixer oQ4e-mix6-mtp `73d2cd0` (= v2) @ oMLX 0.7.1.dev2 (x1) | 14.6 s at 256K (1 rep) | Does not replace the refit: G1 passes in every suite, but no suite beats it beyond the margin. Wired 107.2 GB at 256K, +7.6 GB over the refit, swap 0. [`etapa7-mix6.md`](../../bench/flashnext-next-steps-2026-10/results/etapa7-mix6.md) |
| ggml-org GGUF IQ4_NL + MTP Q8_0 @ llama.cpp b11609 (g1) | 12.2 s at 32K (1 rep) | Stopped at the smoke gate: decode 52.1 tok/s < 70 (36.0 without MTP). 0.07 GB minimum free already at 32K. [`etapa8-gguf.md`](../../bench/flashnext-next-steps-2026-10/results/etapa8-gguf.md) |
| ddalcu mixed-4/8 @ mlx-serve 26.10.1 | 8.3 / 8.8 s | Same speed as iQ. The pack is deprecated upstream. |
| ddalcu mixed-4/8 @ mlx-serve 26.9.2 | 11.03 / 12.35 s | Default until 2026-10-07. Fastest stack of the 2026-09 campaign. |
| Jundot oQ4e-mtp @ oMLX 0.7.0.dev2 | 13.48 / 15.03 s | 2nd. Same decode (~50 tok/s at 128K), slower TTFT (warm 4.8 s, cold 259 s). No YaRN: ceiling 262K. Needs `qwen4_ple_ssd_offload: true`. |
| Jundot oQ4e-mtp @ oMLX 0.6.4 | 17.1 / 22.7 s | Dominated by 0.7.0.dev2 on the same weights. |
| Youssofal MTPLX Optimized-Speed @ MTPLX 2.11.2 | 10.6 s (1 rep) / refused | Highest decode at 32K (~70 tok/s), but refuses 128K and 256K with HTTP 507 (memory-plan fit 114,688 tokens). With `MTPLX_MEMORY_LIMIT_BYTES=102G` it admits 128K but fails 2 of 5 scenarios. |

## Uncensored option: Heretic v2 `z4` (removed 2026-12-25)

`z4` and its variant `z8` left the rig in the cleanup of 2026-12-25. Slot 3/uc (`h8k`, below) replaces them. The results
and the steps to rebuild the pack stay here.

The pack was jackjusko Swift 1.5 Heretic v2 `IQ4_XS-plus`, with the 24
`indexer.*_proj` tensors recast from `F16` to `BF16` so that Splash loads it (`z4`). It was an option, not
an approved driver: no quality battery ran on it.

- **Measured:** it refuses 0 of 100 AdvBench and 0 of 100 JBB prompts. The agent turn takes 1.017× / 1.051× /
  1.032× the time of the stock pack at 32K / 128K / 256K, so it misses the 1.05× speed rule by 0.001 at 128K. It
  completes 51 of 56 agent-matrix sessions, against 54 for the stock pack. That passes the "Reserva" rule at the
  edge of its tolerance. Sources: [swift-uncensored-2026-11](../../bench/swift-uncensored-2026-11/plan.md) and
  [harness-delivery-2026-11](../../bench/harness-delivery-2026-11/results/summary.md).
- **Path on the rig before the removal:** `~/.cache/huggingface/hub/models--rig-local--Swift-1.5-Flash-Next-Heretic-V2-IQ4_XS-plus-bf16idx`.
- **Serve, after a rebuild:** `bench/harness-delivery-2026-11/scripts/rig-server.sh start z4`.
- **Rebuild:** download `jackjusko/Swift-1.5-Flash-Next-Heretic-ReverseEngineer` rev `bd3bca0` (folder
  `IQ4_XS/`), then run `bench/swift-uncensored-2026-11/scripts/gguf_recast.py`.
- **Campaign [flashnext-lora-uncensored-2026-12](../../bench/flashnext-lora-uncensored-2026-12/results/summary.md)
  (2026-12-22): `h8k` passes every blocking rule and is the recommended uncensored option, with a memory alert.** The
  daily driver does not change. All arms run on Splash 1.8.2 with the `Q8_0` n-gram table, against the daily driver
  `t8k` at 256K. The user made speed and memory alerts, not blocking rules, after those two results existed.

  | Arm | Refused of 200 (`t8k` 191) | T_turno | Decode | Wired peak | Thinking tokens | Alert |
  |---|---:|---:|---:|---:|---:|---|
  | `h8k`: driver pack + Heretic v2 LoRA (`--lora`) | 0 | 1.00× | 1.00× | +1.11 GB | 1.066× (0.864–1.326) | memory (limit +1.0 GB; one sample of one boot) |
  | `l8k`: driver pack + mrfakename abliteration LoRA | 2 | 1.123× | 0.879× | +0.08 GB | not measured | speed (limits 1.10× and 0.90×) |
  | `z8k`: `z4` with the `Q8_0` table | 0 | 1.03× | 0.97× | +2.43 GB | not measured | memory |

  `h8k` also gets 20/20 tool calls and 16/16 long context. Quality passes with the fixed graders, at the limit of 5: 250
  against 255 of 264 (p = 0.30). With the planned repeat of HumanEval it is 253 against 252. With the campaign graders, the
  first run failed one of its two scores (244 against 250), and the repeat passed.

  `h8k` is slot 3/uc of Flash-Next, installed on 2026-12-22: `~/rig-drivers/serve-flashnext.sh uncensored-concise`, port 8586
  ([`official-drivers.md`](../official-drivers.md)). Its own card:
  [`swift-1.5-flash-next-heretic-v2.md`](swift-1.5-flash-next-heretic-v2.md). Public page:
  [`reports/flashnext-uncensored-lora-2026-12.html`](../../reports/flashnext-uncensored-lora-2026-12.html).

- **Deleted on 2026-12-09 to free disk:** the original jackjusko pack, huihui-ai abliterated v2 and SC117 GSQ-RCO
  abliterated.

## Known issues and cautions

- **Agent quality is unmeasured.** The older conditional promotion stands on quality: run Terminal-Bench before replacing `qwen3-coder-next` in the agent role. The driver for it is ready (`bench/terminal-bench/scripts/run-tbench-flashnext.sh`); the run is on hold because it needs a second machine for the Docker containers.
- **Instruction following (Swift 1.5).** Its card declares −3 on IFBench. The A/B's 20-case IFEval-style probe found one consistent miss (two paragraphs separated by `***`) in both sampling profiles.
- **Swift 1.5 at 256K with unquantized KV: needles 26 of 28 records over two campaigns.** The 2 misses of Task 2 (11/13, all `finish_reason=stop`) did not repeat in Task 13 (15/15). Both arms reach 0.01 GB free memory at 256K. The daily profile serves 262144 since 2026-10-18 with this risk accepted. Sources: [`etapa2-swift-long.md`](../../bench/flashnext-next-steps-2026-10/results/etapa2-swift-long.md), [`etapa13-needles256k.md`](../../bench/flashnext-next-steps-2026-10/results/etapa13-needles256k.md).
- **Long sessions:** no `char_run` degeneration up to ~203K prompt tokens on Swift 1.5 or iQ (3c). iQ had 4 turns that called a tool instead of answering (`finish_reason=tool_calls`, empty content); Swift had none. Source: [`etapa3-agent.md`](../../bench/flashnext-next-steps-2026-10/results/etapa3-agent.md).
- **Switching `reasoning_effort` mid-session drops the prefix cache** (3e): hit 0.00 and TTFT ~167 s at 128K, against 1.3 s with the same effort. The official template writes the effort instruction at the start of the system prompt. Pin the effort per session. Source: [`etapa3-agent.md`](../../bench/flashnext-next-steps-2026-10/results/etapa3-agent.md). A template with the effort instruction at the end of the prompt (`w1t`, [`swift15-effort-tail.jinja`](../../fixes/qwen3.8-flash-next/swift15-effort-tail.jinja)) makes the switch cost 0.8–5.7 s, but it is not the default. On this hybrid model, mlx-serve restores a prefix only at a GDN state checkpoint. The logs suggest that it writes one at the start of the last message, which with `w1t` is the effort block after the user question. Short prompts then lose system-prompt reuse (0/55 against 53/55, +0.9 to +1.4 s on turn 1). The iQ pack with the same template (`n2t`) behaves the same: switch hit 0.97–1.00, reasoning within ×0.95–1.16 of the official template at each effort, accuracy within margin ([`etapa15-iq-effort-tail.md`](../../bench/flashnext-next-steps-2026-10/results/etapa15-iq-effort-tail.md)). Lesson: before you change where a variable text sits in a template, measure prefix reuse on short and long prompts. Diagrams, and five untested ways to keep both the cheap switch and the short-prompt cache (effort block before the last user message, smaller `--ssm-checkpoint-stride`, a template that moves the block by conversation length, a checkpoint at every message boundary, effort outside the prompt): [`etapa11-effort-tail.md`](../../bench/flashnext-next-steps-2026-10/results/etapa11-effort-tail.md). Public page: [`qwen38-flashnext-effort-tail.html`](../../reports/qwen38-flashnext-effort-tail.html).
- **`--ple-gpu` stays off.** With an 8 GB prefix cache, mlx-serve 26.10.1 still keeps the PLE gather on the CPU: weights 68.2 GB + table 29.8 GB + a fixed 16 GB headroom = 114 GB, above the 107.5 GB Metal working set. The headroom does not depend on the prefix cache. Source: [`etapa9-plegpu.md`](../../bench/flashnext-next-steps-2026-10/results/etapa9-plegpu.md).
- **Published LiveCodeBench numbers from earlier campaigns read low.** The submodule grader (`bench2.py` at `a4a95bb`) runs answers without the official LiveCodeBench import prelude and through `python -c`, which fails on large inputs (`E2BIG`). The fix is in the submodule at `2403125`, and the pointer now points there. `scripts/lcb_regrade.py` in the 2026-10 campaign regrades the stored answers: at `xhigh`, the Swift campaign's iQ goes from 41 to 45 and Swift 1.5 from 42 to 47 of 50. No passing answer flipped to failing. Source: [`etapa3-agent.md`](../../bench/flashnext-next-steps-2026-10/results/etapa3-agent.md); every published number, raw and regraded: [`lcb-regrade-published.md`](../../bench/flashnext-next-steps-2026-10/results/lcb-regrade-published.md).
- **The speed probe caps each request at 4096 tokens.** At `xhigh`, some answers of the non-Swift arms hit the cap before answering; they count as "truncated", not as needle failures. The probe now takes an opt-in `--max-tokens` (default 4096 kept for comparability).
- The campaign harness (`bench/qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh`) **wipes `~/.mlx-serve/kv-cache` and kills whatever listens on port 11234**. Stop the daily driver on purpose before running it.
- Reasoning at `xhigh` can exceed 4096 tokens on long mutated prompts; raise `max_tokens` in clients.
- Older numbers in `bench/qwen38-flash-next/references.md` and `bench/qwen38-updates-2026-09/` were measured at `temperature=0`; they read faster than daily use.
