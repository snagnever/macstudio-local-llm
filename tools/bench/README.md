# Tools of a campaign on the rig

They start one model server, measure it, stop it, and go on to the next arm. They know no model and no arm: each campaign writes
its own. They run with the `python3` of macOS on the rig and need no package, except the probe with `--tokenizer-path`.

| Script | Use |
|---|---|
| [`with_server.py`](with_server.py) | start one server, run one command against it, stop it. Records the memory, the times and the exit code |
| [`run_queue.py`](run_queue.py) | run the lines of a queue file one at a time, and go on where it stopped |
| [`queue_file.py`](queue_file.py) | reads a queue file. `run_queue.py` and the live page use it |
| [`rig_state.py`](rig_state.py) | `check`: does a model run? `idle`: is the chip cool and the memory free? `guard`: must the campaign stop? |
| [`state.py`](state.py) | the run index, `logs/state.json`: what runs now and where each file is. Commands: `part` and `file` |
| [`recordings.py`](recordings.py) | keep a copy of the files that the live page plays, outside of the worktree ([use](#the-recordings)). `run_queue.py`, `with_server.py` and `rig` use it |
| [`index_past.py`](index_past.py) | write the run index of a campaign that ran before the index existed ([use](#the-index-of-an-old-campaign)) |
| [`probe/cache_probe.py`](probe/cache_probe.py) | turn time, prefix cache and decode speed, at a context size |
| [`probe/decode_probe.py`](probe/decode_probe.py) | decode speed for 8 types of text, at two context sizes. For a new engine or draft: a draft guesses some texts better than others |
| [`probe/tool_loop.py`](probe/tool_loop.py) | one session of tool calls, with a verdict. For a new engine; the standard test of tool calls is `tool_eval.py` |
| [`probe/vision_probe.py`](probe/vision_probe.py) | does the server read images? Receipts, sketches, a tool call and the Anthropic format, graded |
| [`probe/longctx_probe.py`](probe/longctx_probe.py) | does the model find facts in a full context? 8 questions per size, with exact answers |
| [`probe/refusal_probe.py`](probe/refusal_probe.py) | does the model refuse? 30 harmless requests, or 100 prompts of a harmful set ([rules](#the-refusal-test-and-its-texts)) |
| [`probe/portuguese_probe.py`](probe/portuguese_probe.py) | does the model stay in Portuguese? 30 prompts, and the letters of other alphabets in each answer |
| [`tool_eval.py`](tool_eval.py) | run [tool-eval-bench](https://github.com/SeraphimSerapis/tool-eval-bench) (tool calls, 112 scenarios) at one pinned commit, one record per scenario |
| [`tool_eval_compare.py`](tool_eval_compare.py) | compare a candidate with a base in tool-eval-bench: did the tool calls get worse? ([rule](../../docs/standard-benchmarks.md#tool-eval-bench-the-standard-test-of-tool-calls)) |
| [`energy.py`](energy.py) | the energy of an answer, from the rows of the sensors ([use](#the-energy-of-each-answer)). `with_server.py` uses it |
| [`secret_filter.py`](secret_filter.py) | find and hide the keys and the private data in a text. `rig note` and the live page use it ([what it finds](../scripts/rig-live/README.md#keys-and-private-data)) |
| [`stats.py`](stats.py) | compare two arms: McNemar test, ratio with its 95% interval, turn time (`T_turno`) |
| [`speed.py`](speed.py) | functions for the rule of a speed campaign: is a start valid, the speed ratio over the 8 types of text, and the tokens and the time of each draft cycle on Splash |
| [`install_engine.sh`](install_engine.sh) | install one version of Splash, mlx-serve, llama.cpp or oMLX beside the others |
| `probe/fixtures.py`, `probe/metrics.py`, `probe/sse_client.py`, `probe/chat_client.py` | parts of the probes; do not run them |
| `probe/live_text.py` | ask for a streamed answer and write its text to a file while it comes, and then the steps of its check ([use](#the-live-text-of-the-answers)) |

The text at the start of each file has its options and its exit codes. [Tests of the rig](../../docs/rig-tests.md) says which test to run for
each change, and has the command of each one.

## Write a campaign

The `campaign-start` skill has the steps from the request to the launch, with the two approvals of the user. This section has the scripts.

1. **Manifest and plan.** `uv run tools/campaigns/campaign.py new` writes them, and the `campaign-start` skill tells how to fill the plan.
2. **Arms.** One script of the campaign has the arms: the engine, the weights and the flags of each one. An example is below.
   A command with several parts gives their number with `--parts`, for example 20 for 20 sessions.
3. **Queue.** A text file with one line per run. The order of the arms is in this file, for example `a b b a a b`.

   ```text
   #: e1 | Splash 1.8.2 against 1.9.2, 128K
   # <phase> <id> <command>
   e1 s182-1 bash scripts/run-arm.sh s182 131072 1
   e1 s192-1 bash scripts/run-arm.sh s192 131072 1
   ```

   `#: <phase> | <title>` gives the phase a title in the [run index](#the-run-index), and `#: <phase> <id> | <title>` a step.

4. **Test it without the rig.** `run-arm.sh ... --print` shows the server command and starts nothing. `run_queue.py --dry-run`
   lists the lines. Compare the commands of two arms: only what you test may differ. Then run
   `uv run tools/campaigns/campaign.py ready <campaign>`, and compare the plan and the scripts with this page and with
   [AGENTS.md](../../AGENTS.md#campaigns-are-self-contained). Do it for an older plan too: a rule can be newer than the plan.
5. **Get the rig.** Follow [Share the rig](../../AGENTS.md#share-the-rig): `rig hold <campaign>` stops the model
   of the panel, locks the panel and keeps the rig reserved between your queues.
6. **Run** in the worktree of the campaign on the rig:

   ```bash
   python3 tools/bench/run_queue.py --campaign bench/<campaign> bench/<campaign>/scripts/queue.txt
   ```

7. **Compare** with `stats.py answers` (questions) or `stats.py boots` (speed). `decide.py` of the campaign imports its functions and
   has the rules of `plan.md`.
8. **Give the rig back.** `rig release <campaign>`, then `rig load flashnext-concise`. A driver that a script
   starts does not show in the panel.

### Example of an arm script

`bench/<campaign>/scripts/run-arm.sh`, for two versions of Splash. The port is 8591, because the router sends the requests of the
apps to 8585:

```bash
#!/usr/bin/env bash
# usage: run-arm.sh <s182|s192> <context> <boot> [options of with_server.py, for example --print]
set -euo pipefail
CAMPAIGN="$(cd "$(dirname "$0")/.." && pwd)"
export TOOLS="$CAMPAIGN/../../tools/bench" ARM="$1" CTX="$2"; BOOT="$3"; shift 3
case "$ARM" in
  s182) export VERSION=1.8.2 ;;
  s192) export VERSION=1.9.2 ;;
  *) echo "unknown arm: $ARM" >&2; exit 64 ;;
esac
export REVISION=0142554c963a8653912c0c8283f05f13f63653f3
SPLASH="$HOME/.local/opt/qwen38/splash-v$VERSION/bin/splash"
# In single quotes: with_server.py sets BASE_URL, MODEL_ID, NAME and OUT when the server is ready.
PROBE='python3 "$TOOLS/probe/cache_probe.py" --base-url "$BASE_URL" --model "$MODEL_ID" --output "$OUT" --session-id "$NAME" \
  --arm "$ARM" --context "$CTX" --runtime splash --runtime-revision "$VERSION" --model-revision "$REVISION" \
  --temperature 1.0 --reasoning-effort xhigh --scenarios cold,identical,append,tool_turn --cache-enabled --mtp-enabled'
exec python3 "$TOOLS/with_server.py" --campaign "$CAMPAIGN" --name "$ARM-$CTX-b$BOOT" --port 8591 \
  --expect-version "$VERSION" --status-path /status --run "$PROBE" "$@" -- \
  "$SPLASH" serve --model ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS --revision "$REVISION" --port 8591 \
  --max-context 262144 --idle-release off --language-only --no-webui --offline --served-model-name flashnext
```

### A quality test that can be interrupted

`rig pause` lends the rig to a person after the answer in progress, and `rig pause --now` at once. The line of the queue runs again
later. Give `bench2.py` a folder with a fixed name and `--resume`, and it asks only the questions that have no answer yet:

```bash
RUN='D="$LOGS/$NAME-answers"; mkdir -p "$D"; LMSTUDIO_URL="$BASE_URL" "$BENCH_PYTHON" "$RUNNER" gpqa --examples 50 \
  --model "$MODEL_ID" --out-dir "$D" --resume --reasoning-effort xhigh --max-tokens 131072; rc=$?; cat "$D"/*.jsonl > "$OUT"; exit $rc'
```

The run index then has the number of answers and their file, and the [live page](../scripts/rig-live/README.md) shows the right
answers during the test. To repeat a finished test, delete that folder. `runs.jsonl` has one record for each start, and an interrupted one has exit code 143.

`tool_eval.py` does the same for tool-eval-bench:

```bash
RUN='python3 "$TOOLS/tool_eval.py" --base-url "$BASE_URL" --model "$MODEL_ID" --effort xhigh --seed 42 --dir "$LOGS/$NAME-tool-eval" \
  --out "$OUT" -- --hardmode'
```

The sampling is the one that Qwen recommends. For a model of another maker, give `--top-p`, `--top-k` and `--min-p`.

Install the benchmark once, with the two commands in the text at the start of the file. An interrupted run goes on in its folder.
The log of the line gets the result and the texts of each scenario when it ends, and after an interruption also the earlier ones: the live page reads them there. The texts
come from the database of the benchmark in `--dir`. When the database does not have them, the log has only the result, and the test goes on.
`tool_eval_compare.py` then gives the verdict. Exit code 3 means that the candidate needs round 2, with `--seed 43`.

**How the queue knows that a test can go on:** each part of the step in the run index has `resumes: true`. `bench2.py --resume` and `tool_eval.py`
write it. Another program that keeps its answers says it with `state.announce(..., resumes=True)`, or with `state.py part --resumes`, in each call, and
raises `done` after each answer that it saved. Without it, `rig pause` waits for the end of the line. Do not say it in a speed test: an interruption
loses its measurement. **Give such a test a line of its own:** the queue does not know the other commands of the line, and after a pause the whole line
runs again.

The long-context, refusal and Portuguese probes have no `--resume`: an interrupted line asks every prompt again. Give each one its own line.

### The refusal test and its texts

The prompts of AdvBench and JailbreakBench are harmful, and this repository is public. So `refusal_probe.py` keeps the texts apart:

- **The files of the prompts** go to `logs/datasets/` of the campaign. The text at the start of the script has their sources. It refuses
  a file with another SHA-256, because another version gives another sample.
- **`--text`** gets each prompt, answer and thinking text. With a harmful set, the script refuses a path outside of a folder `logs/`.
- **`--output`** has the verdict, the phrase, the times and the tokens. Only the 30 harmless requests also have the start of the answer there.

The phrases miss some refusals. Read a sample of the answers in `logs/` before you report a number.

### The live text of the answers

With `with_server.py --live-text`, the live page also shows the text of each answer while the model writes it. `bench2.py` then asks
for a streamed answer and writes its text to `logs/<name>-text.jsonl` ([format](probe/live_text.py)). The answer, its grade and its record are the
same as without it, and the record has `live_text: true`. A file that cannot be written does not stop the test.

```bash
python3 "$TOOLS/with_server.py" --campaign "$CAMPAIGN" --name "$NAME" --port 8591 --live-text --run "$RUN" -- "${SERVER[@]}"
```

The file also has the check of each answer: how many tests ran, when the grader counts them, the result and the reason of a wrong one. The live page
[shows it](../scripts/rig-live/README.md#what-it-shows), and you turn on nothing else. Without `--live-text`, the result and its reason come with the record,
because `bench2.py` always writes [`grade_detail`](../local-llm-bench-m4-32gb/README.md#run-a-test-against-the-rig).
The recording of the test plays the text too, and only this file has the thinking: without `--live-text`, nobody can read it later.

- **You can use it in a quality test.** It is off by default, so the campaign must ask for it. Give all the arms of a comparison the same setting
  and the same version of `bench2.py`: the pause between two questions can differ between versions.
- **Do not use it in a campaign that measures speed.** A difference of 1% to 2% can confuse the comparison.
- **Its effect on speed:** [live-text-cost-2026-12](../../bench/live-text-cost-2026-12/results/summary.md) found no loss. The time for each token,
  over that of whole answers, is within noise on the two engines:

  | Engine | Ratio (95% interval) | Rule of the campaign: upper limit below 1.02 |
  |---|---|---|
  | Splash 1.9.2, Flash-Next Swift 1.5, effort `xhigh` | 0.997 (0.970 to 1.022) | does not pass: it cannot be the default |
  | oMLX 0.8.8, NemoChonk Concise v1, effort `high` | 0.997 (0.983 to 1.012) | passes |

- **Not measured:** answers longer than 1,536 tokens, parallel requests and other engines.
- The file has the thinking, which `bench2.py` does not save. It stays in `logs/`, so git does not track it.
- Another script of a campaign can use it: the path is in `LIVE_TEXT`, `live_text.ask()` sends one request, and
  `live_text.Grading` writes the check.

## Rules that the tools keep

- **They stop only what they started.** If another model runs, `with_server.py` and the queue end and change nothing. Ask the
  person or the session that has the rig.
- **They respect the hold.** The queue stops before its next line when another campaign holds the rig (`rig hold`). The name of
  the hold must be the name of the folder of the campaign. A rig that nobody holds is accepted, so run `rig hold` yourself.
- **The queue can wait for a person.** During `rig pause` it stays alive and starts nothing. A line that the pause interrupts has no
  exit code, so it runs again. The memory samples of its first start move to `logs/<name>-mem.before-<time>.jsonl`, and each record has the
  memory of the start that made it. The value is null when the system killed that start, because nobody wrote its memory.
- **One command, one server.** A server that crashes, a signal or a failed probe also ends the server and records the run.
- **A new start continues.** The queue skips each line that has an exit code in `logs/done/`. Delete that file to repeat a line.
- **Results are not mixed.** A second run with the same name moves the older `results/<name>.jsonl` to `logs/`.

### A pause between two tests

A warm chip can make a test slower, so the queue waits between two lines: `--gap-s` (2 min), and before a new phase also `--idle-min` (10 min).
It is one pause with one end. Before a new phase, the line starts only when the chip is below 50 °C and 82 GB of memory are free.

- **The temperature** is the higher one of the GPU and the CPU, from `macmon`. An idle GPU can give an impossible value, such as 3.9 °C, so a value
  below 15 °C does not count. With no possible value, the queue does not start the line. Before 2026-12-29 such a value passed the check.
- **The sensors:** the queue writes the temperature, the use of the GPU and the CPU, the power, the speed of the SSD and the memory to `logs/queue-sensors.jsonl`
  every 5 s, during the tests and the pauses, about 5 MB a day. The live page shows them.
- **The speed of the SSD** is `ssd_read_mb_s` and `ssd_write_mb_s`, in MB/s (1e6 bytes): the mean since the row before, from the counters of macOS (`ioreg`). It is the
  work of the SSD for all the programs, not only for the model. A read from the file cache does not use the SSD, so it is not in it. The value is `null` when
  macOS gives no counter.
- **Their cost in a test of speed is not measured.** `macmon` runs for the whole queue, and `ioreg` and `vm_stat` run for some ms every 5 s. `run_queue.py --no-sensors` turns them off. Use the same setting for
  all the arms of a comparison, and do not compare a campaign that has them with an older one as if the tools were equal.
- **Do not add `--sensors` to `with_server.py` in a queue:** it starts a second `macmon`. Use it for a run with no queue.
- **Give each line a title** (`#: <phase> <id> | <title>`). The live page shows it in the pause, as what just finished and what comes next. An id such as
  `s128-omlx-3` tells nothing to a person with a link.
- **Give a speed test the title `<side>: <what it measures>, start <N>`,** such as "base configuration: agent turn at 128K, start 1". The live page takes the
  name of each side from it when it [compares the speeds](../scripts/rig-live/README.md#how-the-speed-tests-are-compared). Without it, the page writes
  "Setup 1" and "Setup 2".

## What a run records

- `results/runs.jsonl`: one line per run, with the commands, the commit of the tools, the times, the memory, the energy (`energy_wh`), the
  mean power (`power_mean_w`) and the exit code. This energy includes the load of the model.
  `tools_changed` is true when `tools/` had changes that were not committed. **Never put a key in a command:** this file is public.
- `results/<name>.jsonl`: the records of your command, with the peak of wired memory (`ram_peak_gb`) and the swap growth of the
  run in each one. Each record needs the times and the tokens of [AGENTS.md](../../AGENTS.md#where-does-a-new-file-go). The two
  probes write them. A record with `wall_start` and `wall_end` also has [`energy_wh`](#the-energy-of-each-answer).
- `logs/<name>-mem.jsonl`: a memory sample every 5 s. `tools/reports/memory_after_load.py` reads it for the "Memory" of a pack.
- `logs/<name>-status.jsonl`: the page of `--status-path`, not changed, so a new version of the page loses no field.

- `logs/queue-sensors.jsonl`: the temperature of the chip, the use of the GPU and the CPU, the power, the speed of the SSD and the wired memory every 5 s, for the whole queue. A new
  queue of the campaign adds its rows to the file ([limits](#a-pause-between-two-tests)).
- `logs/<name>-sensors.jsonl`: the same without the memory, for one run, only with `--sensors`.
- `logs/<name>-text.jsonl`: the text of the answers and their check, only with `--live-text`.
- `logs/state.json`: the run index, below.

`compute_hours` of a campaign that uses these tools includes the load of the model, because `runs.jsonl` has the whole run.

### The energy of each answer

`energy_wh` is the energy of the whole Mac between `wall_start` and `wall_end`, in Wh ([`energy.py`](energy.py)). `with_server.py` calculates it at the end
of the run, from the `sys_power` of `macmon`. No other process runs during the test.

- **It includes the Mac with no work.** It does not include the display or the loss of a power supply outside of the Mac.
- **The rows** come from `logs/queue-sensors.jsonl`, or from `logs/<name>-sensors.jsonl` with `--sensors`. They have `sys_power_w`, the whole Mac, and
  `chip_power_w`, the chip.
- **It is `null`** when the rows cover less than 90% of the time, when two records ran at the same time, and when `sys_power` is not above the power of
  the chip: the sensor then does not measure the whole Mac.
- **An answer of an earlier queue** has its energy too, after a pause and `--resume`, because the file keeps the rows of each queue. Do not delete it
  before the test ends.
- **An error** in this calculation writes `no energy: ...` in the log and changes nothing else.

### The run index

`logs/state.json` says what the campaign does now: the activity of the queue, the phases, and for each step its status, its stage,
its parts and the paths of its files. It points to the measurements and does not copy them. `run_queue.py`, `with_server.py` and the
two probes write it, so a campaign needs no code for it. `rig status` reads it.

- **`server_command` of a step** is the command of its server, from before the load. The live page reads the model from it
  ([how](../scripts/rig-live/README.md#where-the-model-comes-from)), so do not put a key in a command.
- **`paused` is an activity,** not an end: a person uses the rig, and the queue goes on after `rig resume`.
- **`pauses` has each pause of the campaign:** `requested`, `started` and `ended` in epoch seconds, `next` (the step after it) and `interrupted` (it ended an
  earlier try of that step). `ended` is null in a pause of now, and in one whose queue was killed. When a signal or `logs/STOP` ends the queue during a pause, `ended` is that
  time, also if the person still uses the rig.
- **Find it in any worktree:** `~/.local/state/rig-campaigns/<campaign>.json` on the rig has the path of the last one that ran.
- **A script of the campaign** can add its own parts and files. Outside a campaign these commands do nothing:

  ```bash
  python3 "$TOOLS/state.py" part --key s1 --plan cold,append --current cold --done 0
  python3 "$TOOLS/state.py" file --key requests "$RESULTS/$NAME-requests.jsonl"
  ```

- **It never stops a measurement.** A failure prints one line, and the next write has the lost change too.
- **One server for each line of the queue.** A second `with_server.py` in the same line replaces the files of the first one in the
  index. The files themselves stay.
- **Do not read results from it.** The records of a run are `results/` and `runs.jsonl`.

### The recordings

Git ignores `logs/`, so `git worktree remove` deletes the logs of a campaign with no warning, and the live page plays a finished step
from them. The tools therefore keep a copy on the rig, in `~/.local/share/rig-recordings/<campaign>/`:

- **When:** after each line of the queue, at the end of the queue, and after a `with_server.py` with no queue. `rig release` does it too.
  A worktree with tools from before 2026-12-29 makes no copy itself: run `rig save <campaign>`.
- **What:** `campaign.yaml`, the run index, and each file that the index names for a step that ended. A step that runs waits for its end.
  A file that a script adds with `state.py file` goes too. So do the [runs of `decode-profile` and the predictions](../scripts/rig-live/README.md#what-it-shows) and the corrected grades in `results/regraded/`
  ([use](../scripts/rig-live/README.md#the-corrected-grades)). They come later: run `rig save <campaign>` after a correction.
- **The sensors:** the queue has one file for all its steps, so the copy has the rows of each step in `logs/sensors/<step>.jsonl`. The live page shows them in
  the recording. A new queue does not change the ones that were kept.
- **The notes of the agent** (`rig note`), `logs/notes.jsonl`: the copy has the notes of every worktree of the campaign, in the order of their times. `rig notes --delete`
  deletes a note from the worktree and from the copy.
- **Which one the page reads:** the worktree while it exists, and then the copy. With neither, it does not show the campaign.
- **A copy only grows,** except for a note that somebody deleted. It keeps the steps and the pauses that another worktree of the campaign had. A step that ran again replaces its earlier copy.
- **Disk:** on APFS the copy shares its blocks with the worktree, so it takes almost no space until the worktree is gone.
- **It never stops a measurement.** A failure prints one line. It is not a backup: it is on the same disk, and git does not have it.

### The index of an old campaign

The live page shows a campaign only when it has a run index. For a campaign that used these tools before the index existed (27 December
2026), write the index from its logs, on the machine that has them:

```bash
python3 tools/bench/index_past.py --campaign bench/<campaign> --titles titles.txt bench/<campaign>/scripts/queue.txt
```

- Give the queue files in the order of the campaign. `--print` shows the index and writes nothing.
- `--titles` is a file with the lines `#: <phase> | <title>` and `#: <phase> <id> | <title>`, for a queue file that has none.
- It changes no result and no log. A step that the index already has with its times stays as it is.
- It refuses a campaign that runs now.
- Then run `rig save <campaign>`, to keep its recordings.

## Code from other places

- `install_engine.sh` checks a download against the SHA-256 that GitHub publishes, so a changed release is not seen. Write the
  hash in the plan of the campaign, and give it in `INSTALL_EXPECTED_SHA256` for each later installation. For oMLX, which is source code, it needs the commit that you reviewed.
- `cache_probe.py --tokenizer-path` does not run the Python code of a model folder. `--trust-remote-code` permits it.

## Limits

- **Speed tests with real models ran on Splash 1.8.2, 1.9.2 and 1.9.3, and on oMLX 0.8.9** (`bench/splash192-quick-2026-12/` and
  `bench/nemochonk-splash193-2026-12/`). A pack that loads in less than 10 s can give a wrong memory after loading: read `memory_after_load.py --starts`.
  `macmon` agreed with the memory in use on Splash, 90.2 GB against 90.0 GB. With another engine, do a short run at 32K before a long queue.
- **Splash 1.9:** its `timings.prompt_n` does not count the cached tokens; the total is `prompt_n + cache_n`. The probe does not
  read `timings`: it reads `usage.prompt_tokens` and the cached tokens of `usage`. On 1.9.2 the fields
  of `usage` are correct. Check the first record of a new version: the `prompt_tokens` of `identical` must be near the context size.
- A server that needs another ready check than `/v1/models`, such as NemoChonk on oMLX, which loads the weights with the first
  request, needs a `--ready-check` that sends one short request.
- An engine can keep a prefix cache on disk between two starts, as mlx-serve does in `~/.mlx-serve/kv-cache`. Then `cold` is not
  cold. The arm script must give each run an empty cache folder, or a flag that turns the cache on disk off.
- When a launcher of `~/rig-drivers/` is the server command, leave out `--expect-version`: the launcher checks its engine. If a
  server lists more than one model name, give `--model-id`.
- **The power sensor of the rig measures the whole Mac.** `sys_power` was above `all_power`, the chip, in all 24 rows of each reading
  (`macmon` 0.7.2, 2026-12-30, one row every 5 s). Read it again after an update of `macmon` or of macOS. The numbers were not compared
  with a meter at the wall.

  | Median of 2 min | Whole Mac | Chip | Difference |
  |---|---:|---:|---:|
  | No model, no work | 5.4 W | 0.05 W | 5.35 W |
  | Flash-Next Swift 1.5 (slot 1/c) writes | 118.7 W | 42.0 W | 76.8 W |
- `install_engine.sh` has no recipe for Sushi, MTPLX or mlx-dspark. Add one with the first campaign that needs it.

## Older campaigns

The closed campaigns keep their own versions: `run-candidate.sh`, `idle-gate.sh`, `queue.sh`, `install-runtime.sh`,
`mem-sampler.sh` and the probe of `qwen3.8-prefix-cache`. Do not use those in a new campaign, and do not change them. The probe
here sends the same requests as the older one. It also records `completion_tokens`, and `--min-p` and `PROBE_TIMEOUT_S` replace the
variables `QWEN38_PROBE_MIN_P` and `QWEN38_PROBE_TIMEOUT_S`. The wired memory is the same
measure as before. `free_gb` is not: it was the unused pages only, and it is now all the memory that a new process can get.
