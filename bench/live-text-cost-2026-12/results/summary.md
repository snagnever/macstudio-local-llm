# Cost of the live text of the answers: results

Splash 1.9.2, 2026-12-27. The oMLX part did not run yet: it needs a change of model.
Both sides are the same model at the same thinking effort: Flash-Next Swift 1.5 (slot 1/c), effort `xhigh`.

**By the rule of the plan, the live text stays off by default on Splash.** The upper limit of its time for each token is 1.022 times that of
whole answers, and the rule asks for less than 1.02. The test found no loss of speed: the difference is within noise.

## Numbers

24 blocks, 72 requests, no error. Each ratio has its 95% interval. A ratio above 1 is slower.

| Measure | Whole answer | Live text | Live text, page open | Live text over whole | Page open over live text |
|---|---|---|---|---|---|
| Time for each token, as the client sees it (the rule) | 7.513 ms | 7.492 ms | 7.595 ms | 0.997 (0.970 to 1.022), within noise | 1.014 (0.988 to 1.037), within noise |
| Time of one decode cycle in the engine | 30.462 ms | 30.550 ms | 30.500 ms | 1.003 (0.998 to 1.008), within noise | 0.998 (0.993 to 1.004), within noise |
| Time outside the decode, for each token | 0.049 ms | 0.047 ms | 0.056 ms | 0.966 (0.887 to 1.045), within noise | 1.182 (1.079 to 1.311), likely real |

- **The rule uses the first line, and its noise is larger than the limit of 2%.** Two equal requests give different texts at temperature 0, and the text
  changes how many drafted tokens the engine accepts. The same prompt in the same way, 12 blocks later, changed by 3.3% (median) and by 20.5% at most.
- **The decode cycle has less noise.** Its interval permits a loss of 0.8% at most. The plan did not make it the rule, so it does not change the verdict.
- **An open page adds 0.009 ms for each token outside the decode,** which is about 14 ms in a request of 11 s. The test made nine comparisons, six of them
  in the table, so one low interval can be chance.
- The numbers are for one request at a time and answers of 1,536 tokens. Long answers and parallel requests were not measured.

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

**Sampling:** temperature 0, at most 1,536 output tokens. The rest is the default of the server: top_p 0.95, top_k 20, min_p 0. **Server:** the daily driver, started by the
panel, context 262144, with the vision projector. **Tools:** `bench2.py` and `tools/bench/` at commit `95c39ced`. **Machine:** Mac Studio M4 Max, 40 GPU cores, 128 GB,
macOS 26.7.5. The page was open from the MacBook.
