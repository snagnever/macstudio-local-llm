> Current status: see [campaign.yaml](campaign.yaml).

# Cost of the live text of the answers on the speed

**Question:** Does bench2.py lose speed when it asks for a streamed answer and writes its text to a file for the live page, on Splash 1.9.2 with Flash-Next Swift 1.5 and on oMLX 0.8.8 with NemoChonk Concise?

2026-12-27. The user asked for this test before the live text can be the default of the quality tests.

## Arms

The same `bench2.py` client asks for the same prompts in three ways, one after the other on one server:

| Way | What runs |
|---|---|
| `whole` | A whole answer, as before |
| `live` | A streamed answer, and its text goes to a file each 0.25 s |
| `page` | `live`, and one computer has the live page open. The page service runs on the rig with a low priority |

- Temperature 0, 1,536 output tokens at most, one request at a time.
- 24 blocks: the 12 prompts, two times each. The order of the ways changes in each block, and the six orders come four times each.
- Splash 1.9.2: the server of the daily driver, Flash-Next Swift 1.5 (slot 1/c, `flashnext-concise`), thinking effort xhigh. The test
  sends requests and does not start or stop it.
- oMLX 0.8.8: NemoChonk Concise (slot 1/c, `nemochonk-concise`), thinking effort high. It needs a change of model, so it needs the
  approval of the user.

## Measure and rule, fixed before the run

The measure is the time of the request for each generated token, as the client sees it. `compare.py` gives the ratio of each pair of ways
with its 95% interval (a bootstrap over the blocks).

- **The live text can be the default of quality tests on an engine** when the upper limit of `live` over `whole` is below 1.02.
- **It stays off in campaigns that measure speed**, with any result.
- `page` over `live` is the cost of an open page. It decides nothing here.

## Change after the first records

The first run on Splash was stopped after some blocks (`results/splash-first.jsonl`). With temperature 0, two equal requests gave
different texts, because the engine drafts tokens, and the time for each token moved with the text. The plan had 12 blocks and only the measure
above. The second run has 24 blocks and the counters of the engine (`--status`): the time of one decode cycle, which the text changes less. The rule
did not change, and it still uses the time for each token.

For oMLX, `omlx_cycles.py` adds the same two measures from the log of the server. This was decided after the first 9 requests of that run and before
`compare.py` ran. The rule is the same.

## Run

```bash
bench/live-text-cost-2026-12/scripts/watch.sh                 # on the MacBook, during the whole test
PY=~/LocalProjects/local-llms/tools/local-llm-bench-m4-32gb/.venv/bin/python
$PY bench/live-text-cost-2026-12/scripts/ab.py --engine splash --url http://127.0.0.1:<port>/v1 --model flashnext-concise --status
$PY bench/live-text-cost-2026-12/scripts/ab.py --engine omlx --url http://127.0.0.1:<port>/v1 --model nemochonk-concise --effort high
python3 bench/live-text-cost-2026-12/scripts/omlx_cycles.py ~/.cache/local-llms/nemochonk-omlx/logs/server.log bench/live-text-cost-2026-12/results/omlx.jsonl
python3 bench/live-text-cost-2026-12/scripts/compare.py bench/live-text-cost-2026-12/results/*.jsonl
```
