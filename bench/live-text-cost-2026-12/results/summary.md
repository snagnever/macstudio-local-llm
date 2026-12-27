# Cost of the live text of the answers: results

2026-12-27. Each comparison has the same model at the same thinking effort on its sides:

- **Splash 1.9.2:** Flash-Next Swift 1.5 (slot 1/c), effort `xhigh`.
- **oMLX 0.8.8:** NemoChonk Concise v1 (slot 1/c), effort `high`.

**The test found no loss of speed on the two engines: each difference is within noise. By the rule of the plan, the live text can be the default of quality tests on
oMLX, and it stays off by default on Splash.** The rule asks for an upper limit below 1.02 in the time for each token. It is 1.012 on oMLX and 1.022 on Splash.
It stays off in campaigns that measure speed.

## Numbers

24 blocks and 72 requests for each engine, no error. Each ratio has its 95% interval. A ratio above 1 is slower.

| Engine and measure | Whole answer | Live text | Live text, page open | Live text over whole | Page open over live text |
|---|---|---|---|---|---|
| **Splash 1.9.2:** time for each token (the rule) | 7.513 ms | 7.492 ms | 7.595 ms | 0.997 (0.970 to 1.022), within noise | 1.014 (0.988 to 1.037), within noise |
| Splash: time of one decode cycle | 30.462 ms | 30.550 ms | 30.500 ms | 1.003 (0.998 to 1.008), within noise | 0.998 (0.993 to 1.004), within noise |
| Splash: time outside the decode, for each token | 0.049 ms | 0.047 ms | 0.056 ms | 0.966 (0.887 to 1.045), within noise | 1.182 (1.079 to 1.311), likely real |
| **oMLX 0.8.8:** time for each token (the rule) | 10.554 ms | 10.523 ms | 10.600 ms | 0.997 (0.983 to 1.012), within noise | 1.007 (0.991 to 1.023), within noise |
| oMLX: time of one decode cycle | 22.626 ms | 22.825 ms | 22.779 ms | 1.009 (0.995 to 1.022), within noise | 0.998 (0.991 to 1.006), within noise |
| oMLX: time outside the decode, for each token | 0.334 ms | 0.336 ms | 0.335 ms | 1.006 (0.932 to 1.091), within noise | 0.995 (0.922 to 1.067), within noise |

- **The noise is near the limit of 2%.** Two equal requests give different texts at temperature 0, and the text changes how many drafted tokens the engine
  accepts. The same prompt in the same way, 12 blocks later, changed by 3.3% (median) on the two engines, and by 20.5% (Splash) and 9.3% (oMLX) at most.
- **The two verdicts differ because of the noise, not because of a measured difference between the engines.** The ratio is 0.997 on both.
- **The decode cycle is a second measure, and it does not change the verdicts.** Its interval permits a loss of 0.8% at most on Splash and 2.2% on oMLX.
- **An open page adds 0.009 ms for each token outside the decode on Splash,** which is about 14 ms in a request of 11 s. The test made 18 comparisons, 12 of them in
  the table, so one low interval can be chance.
- The numbers are for one request at a time and answers of 1,536 tokens at most. Long answers and parallel requests were not measured.

## First run

`splash-first.jsonl` has the 9 requests of the run that was stopped to add the counters of the engine ([plan](../plan.md#change-after-the-first-records)).
The table does not use them.

## Full stack

**[Qwen3.8-Flash-Next](https://huggingface.co/Qwen/Qwen3.8-Flash-Next)** (Qwen): 125B parameters, 6B active, plus 51B of n-gram table and 4B of MTP · MoE,
512 experts, 10 + 1 shared active for each token · 48 layers · native context of 262K · Qwen Community 1.0

- **Swift 1.5 fine-tune (slot 1/c):** `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF` @ `0142554` · GGUF `IQ4_XS`, n-gram table `Q8_0` (local pack) · draft
  DFlash2, `incoai/Qwen3.8-Flash-Next-DFlash2` @ `a22a174` · 123.3 GB on disk, 54.4 GB of them the n-gram table · 71.1 GB in memory after the load
  (Splash 1.9.2, record of splash192-quick-2026-12)
  - This test: Splash 1.9.2, effort `xhigh`.

**[NemoChonk-Nano-95B-A7B-Preview](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview)** (Mistral): 95.2B parameters, 6.7B active · MoE, 512 experts,
10 + 1 shared active for each token · 40 layers · native context of 1M · Mistral 5 Ecosystem Open-Weight

- **Concise v1 fine-tune (slot 1/c):** `detectivevoke/Mistral-5-Nano-Concise` @ `e243730` · MLX oQ4e: MXFP4 experts, 8-bit trunk (local pack) · Lightning MTP, the head
  of the pack · 58.4 GB on disk · 55.9 GB in memory after the load (oMLX 0.8.8, record of nemochonk-variants-2026-12)
  - This test: oMLX 0.8.8, effort `high`.

**Sampling:** temperature 0, at most 1,536 output tokens. The rest is the default of each server: top_p 0.95, top_k 20, min_p 0 (Splash); top_p 1.0, top_k 0, min_p 0.005 (oMLX).
**Servers:** started by the panel, context 262144. Splash had the vision projector. **Tools:** `bench2.py` and `tools/bench/` at commit `95c39ced`. **Machine:** Mac Studio M4 Max, 40
GPU cores, 128 GB, macOS 26.7.5. The page was open from the MacBook.
