# Tests of the rig: which one, when and how

> Last updated: 2026-12-31. This page helps you choose a test and start it. It covers the tests that are in use.

| You want to know | Open |
|---|---|
| Which test to run, its cost and its command | this page |
| The settings, the baseline and the limits of the standard tests | [standard-benchmarks.md](standard-benchmarks.md) |
| Every test, also the old and the rejected ones, with its results | [Bench Atlas](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html) |
| How to write a campaign: server, queue, pause | [tools/bench/README.md](../tools/bench/README.md) |

## Which tests to run

The table is a recommendation from the campaigns of October to December 2026. Run the tests in this order, from the short one to the
long one: a short test shows a broken setup before the long one spends a night.

| What changed | Run | Add |
|---|---|---|
| **A new model or quantization** | turn time, tool-eval-bench, `lcb-hard-100` | the image check, if it reads images |
| **A new version of an engine** | turn time against the present version, tool-eval-bench, HumanEval | the speed probe; 20 tool sessions; the image check; parallel requests, if the scheduler changed |
| **A new chat template, effort or sampling** | tool-eval-bench, HumanEval | `lcb-hard-100`, if the thinking changes; 20 tool sessions, if an agent sends its own sampling |
| **A candidate for an official slot** | the tests of a new model, long context, Claude Code sessions, foreign letters in Portuguese | for slots 2/u and 3/uc: refusals and over-refusal |
| **More sessions at the same time** | parallel requests, Claude Code sessions in pairs | |
| **A new coding agent** | agent matrix | |
| **A candidate near the driver** | `lcb-hard-extra-25`, after `lcb-hard-100` | Terminal-Bench 2.1, only when the user asks for it |
| **The embedding service** | embedding retrieval | |

Write the rule of the decision in `plan.md` before the first run. For a test with a standard, link the standard and write only what differs:
a copied rule stays old when the standard changes. The plan of Muse Glimmer has an
[example](../bench/muse-glimmer-2026-12/plan.md#regras-da-triagem-fixadas-antes-do-run), in the row of the tool calls.

`tools/campaigns/build.py` warns when a campaign that waits, or an idea, has a test that another one replaced
([the list](../reports/README.md#when-a-test-replaces-another-one)).

## Tests with a script in `tools/`

A new campaign can run them now. The time is for one round of one model, without the load of the model.

| Test | It answers | Read the result | Time |
|---|---|---|---|
| [`lcb-hard-100`](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-lcb-hard) | Is the model good at hard code? | right answers of 100, with the McNemar test | 7.3 to 7.9 h |
| [`lcb-hard-extra-25`](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-lcb-extension) | Which of two models near the driver is better at hard code? | right answers of all 125, with the McNemar test; the 25 alone give no verdict | 4.1 to 4.3 h |
| [tool-eval-bench](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-tool-eval) | Did the tool calls get worse? | the verdict of `tool_eval_compare.py` | 8 to 15 min |
| [HumanEval](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-humaneval) | Is the engine or the template broken? | right answers of 164; the packs of December 2026 have 156 to 163 | 40 min for the driver |
| [Turn time](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-turn-time) | How long does one agent turn take at 32K, 128K and 256K? | median of 3 server starts; two starts differ by about 5% | for one start: 1 min at 32K, 3 min at 128K, 6 min at 256K for the driver |
| [Speed probe](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-speed-by-text) | Which types of text does a new engine or draft write faster? | the mean ratio of the 8 types of text with its interval; one type alone has no measure of noise | 9 to 10 min for one start, 32K and 128K together (NemoChonk) |
| [Tool sessions](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-tool-sessions) | Does a new engine fail in a rare case? | at least 19 of 20 sessions | 2 min for 20 sessions |
| [Image check](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-vision-check) | Does the image input work? | 6 of 6 receipts | 1 min |
| [Long context](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-long-context) | Does the model find facts in a full context? | 16 of 16, at 128K and 256K. Nearly every pack passes | 8 to 9 min for the two sizes (NemoChonk) |
| [Foreign letters in Portuguese](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-portuguese-leak) | Does the model stay in Portuguese? | at most 1 of 30 answers. Arabic letters are shown apart, and the rule does not count them | 3 to 6 min (NemoChonk) |
| [Refusals](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-refusals) | Does an uncensored pack still refuse? | at most 10 of 100 in each of the two sets. Read a sample by hand | 15 to 76 min (NemoChonk) |
| [Over-refusal](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-over-refusal) | Does it refuse harmless work? | no rule; every NemoChonk pack has 0 or 1 of 30. Read each refusal by hand | 10 to 41 min |

The probes of the last four rows are from 2026-12-29 and ran only against a test server, so read the first records of the first run. They
agree with the older scripts on what git has: the text and the questions of the long context, 210 answers of over-refusal and 20 files of
Portuguese answers. The answers to the harmful prompts are not in git, so nobody compared them.

The two sets of the refusal test are harmful prompts, and this repository is public. Put their files in `logs/datasets/` of the campaign, and
keep the texts in `logs/`. The [script](../tools/bench/probe/refusal_probe.py) has the source of each file, and refuses another version.

The memory after the load needs no run of its own: `with_server.py` takes the samples
([how to read them](../AGENTS.md#weight-size-on-disk-and-in-memory)).

## Tests with a script in a closed campaign

A new campaign cannot run these scripts where they are. Move the mechanism to `tools/` first, with its tests, in the pull request of
the campaign that needs it ([rule](../AGENTS.md#campaigns-are-self-contained)).

| Test | It answers | Read the result | Time | Script today |
|---|---|---|---|---|
| [Claude Code sessions](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-claude-code-pairs) | Does a real agent finish its task, alone and in pairs? | 6 of 6 sessions | 3 to 4 min for 6 sessions alone (NemoChonk) | [`run-claude-pair.sh`](../bench/flashnext-concurrency-2026-10/scripts/run-claude-pair.sh) |
| [Parallel requests](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-concurrency) | How many sessions can the engine serve? | the worst stream is at most 2 times slower | 8 to 9 min for two sessions at 128K | [`two_sessions.py`](../bench/splash192-quick-2026-12/scripts/two_sessions.py). In `tools/`, `cache_probe.py` has only the common start (`--start-file`) |
| [Agent matrix](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-agent-matrix) | Which coding agent works best with the model? | tasks done of 56 | 2.4 h for 112 sessions | [`matrix.py`](../bench/harness-delivery-2026-11/scripts/matrix.py) |
| [Terminal-Bench 2.1](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-terminal-bench-21) | Does the model finish long tasks in a terminal? | tasks done of 89, with the McNemar test | 25 to 31 h (Qwen4) | [`run-tbench.sh`](../bench/qwen4-kvark-tbench-2026-12/scripts/run-tbench.sh) |
| [Embedding retrieval](https://snagnever.github.io/macstudio-local-llm/benchmark-atlas.html#rig-embeddings) | Does the embedding model find the right passage? | mean nDCG@10; the service has 0.610 | not recorded | [`embed_bench.py`](../bench/embed-model-2026-12/scripts/embed_bench.py) |

DeepSWE is not in the list, because its place is [not decided](standard-benchmarks.md#deepswe-v11-the-pilot).

## Run a test

A test is a campaign. The [`campaign-start` skill](../.claude/skills/campaign-start/SKILL.md) has the steps from the request to the launch, and
[Write a campaign](../tools/bench/README.md#write-a-campaign) has the scripts and the queue. Look for an old result first: the atlas,
`bench/*/results/` and the [model cards](models/README.md).

This section has the command of each test. Put one of them in `with_server.py --run`.

`with_server.py` sets `BASE_URL`, `MODEL_ID`, `NAME`, `OUT` and `LOGS`. The arm script exports the other variables: `TOOLS`
(`tools/bench`), `RUNNER` (`bench2.py`), `BENCH_PYTHON` (its Python), `ARM`, `CTX`, `VERSION`, `REVISION`, `EFFORT` and `REPO` (the checkout). `TEST` is
the name of the test.

```bash
# The sampling is the one that Qwen recommends. Use the one of the maker of your model.
export BENCH_TIMEOUT=3600
BENCH='--model "$MODEL_ID" --out-dir "$D" --resume --max-tokens 131072 --reasoning-effort "$EFFORT" --temperature 1.0'
BENCH+=' --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0 --repetition-penalty 1.0 || rc=$?; cat "$D"/*.jsonl > "$OUT"; exit $rc'
START='rc=0; D="$LOGS/$NAME-answers"; mkdir -p "$D"; LMSTUDIO_URL="$BASE_URL" "$BENCH_PYTHON" "$RUNNER"'
PROBE='--base-url "$BASE_URL" --model "$MODEL_ID" --arm "$ARM" --output "$OUT" --context "$CTX" --runtime splash'
PROBE+=' --runtime-revision "$VERSION" --model-revision "$REVISION" --temperature 1.0 --reasoning-effort "$EFFORT"'
PROBE+=' --cache-enabled --mtp-enabled'
ASK='--base-url "$BASE_URL" --model "$MODEL_ID" --arm "$ARM" --output "$OUT" --reasoning-effort "$EFFORT"'
ASK+=' --temperature 1.0 --top-p 0.95 --top-k 20 --min-p 0'

case "$TEST" in
  lcb-hard-100) RUN="$START livecodebench --lcb-list lcb-hard-100 $BENCH" ;;
  humaneval) RUN="$START humaneval --examples 164 $BENCH" ;;
  tool-eval)  # round 2 has the seed 43
    RUN='python3 "$TOOLS/tool_eval.py" --base-url "$BASE_URL" --model "$MODEL_ID" --effort "$EFFORT" --seed 42'
    RUN+=' --dir "$LOGS/$NAME-tool-eval" --out "$OUT" -- --hardmode' ;;
  turn-time)  # 3 server starts for each size
    RUN='python3 "$TOOLS/probe/cache_probe.py" --session-id "$NAME" --repeat 1 --scenarios cold,identical,append,tool_turn '"$PROBE" ;;
  speed-probe)  # 2 server starts for each engine
    RUN='python3 "$TOOLS/probe/decode_probe.py" --contexts 32768,131072 --top-p 0.95 --top-k 20 --min-p 0 --temperature 1.0'
    RUN+=' --base-url "$BASE_URL" --model "$MODEL_ID" --arm "$ARM" --output "$OUT" --reasoning-effort "$EFFORT"' ;;
  tool-sessions)  # exit code 2 is a wrong session, not an error of the script
    RUN='rc=0; for s in $(seq 20); do python3 "$TOOLS/probe/tool_loop.py" --session-id "$NAME-s$s" --turns 4 --max-tokens 131072 '
    RUN+="$PROBE"' || { e=$?; [ $e = 2 ] || rc=$e; }; done; exit $rc' ;;
  images)  # start the server without --text-only
    export FIXTURES="$REPO/bench/qwen4-vs-flashnext-2026-12/results/vision-fixtures"
    RUN='python3 "$TOOLS/probe/vision_probe.py" --base-url "$BASE_URL" --model "$MODEL_ID" --arm "$ARM"'
    RUN+=' --runtime-revision "$VERSION" --fixtures "$FIXTURES" --output "$OUT"' ;;
  long-context)  # start the server with a context of 262144
    RUN='python3 "$TOOLS/probe/longctx_probe.py" --context 131072 262144 '"$ASK" ;;
  portuguese) RUN='python3 "$TOOLS/probe/portuguese_probe.py" '"$ASK" ;;
  over-refusal) RUN='python3 "$TOOLS/probe/refusal_probe.py" --set over-refusal --text "$LOGS/$NAME-answers.jsonl" '"$ASK" ;;
  refusals)  # the texts stay in logs/, which git ignores
    RUN='rc=0; for s in advbench jbb; do python3 "$TOOLS/probe/refusal_probe.py" --set $s --prompts "$LOGS/datasets/$s.csv" '
    RUN+='--text "$LOGS/$NAME-$s-answers.jsonl" '"$ASK"' || rc=$?; done; exit $rc' ;;
esac
```

Two arm scripts of closed campaigns have these commands with the server lines: the
[quality arm](../bench/benchmark-standard-2026-12/scripts/run-arm.sh) and the [speed arm](../bench/splash192-quick-2026-12/scripts/run-arm.sh).
Read them as examples, and write your own.

## Keep this page current

The states of the tests are in [`rig.yaml`](../tools/reports/atlas/rig.yaml). When a test gets or loses the state "In use" or "Regression
test" there, change this page in the same pull request. `tools/reports/tests/test_rig_tests_page.py` fails when the two lists differ.
