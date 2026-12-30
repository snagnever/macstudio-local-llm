---
name: report-writing
description: Use when writing, rewriting or reviewing a page of reports/, its title or summary in tools/reports/pages.yaml, or a Reddit post about a campaign of this repository. Also when a report reads like a lab record, when two pages repeat the same chart, or when a published score was graded again.
---

# Writing the reports

The reader is a person of r/LocalLLaMA or r/LocalLLM: technical, on a phone, and new to this repository. They want to know what to
run on their machine and if they can trust the test. Many of them use agents every day, and some run models themselves.
Show each result as something that they know: a task in an agent, a question, a long text, and the memory of their Mac.

**REQUIRED SUB-SKILL:** use `vitor-voice` for the voice, the author and the signature. It is a personal skill, outside this
repository. When it is not installed, take the voice from [the NemoChonk-Nano report](../../../reports/nemochonk-omlx-2026-12.html).

The mechanics (frame, `pages.yaml`, covers, checks) are in [reports/README.md](../../../reports/README.md#create-a-page).
The rules for noise, model names, effort, full stack and sizes are in [CLAUDE.md](../../../CLAUDE.md).

## Two kinds of page

| | Story | Reference |
|---|---|---|
| Examples | One test, one comparison, one engine version | Rig cards, official drivers, atlas, tracker |
| The reader | Reads from the top | Looks for one value |
| Voice | First person | Neutral and short |
| Order | The parts below | By lookup: what it is, how to use it, the numbers |
| Both | Explain each term at its first use, and show no internal name | |

## The parts of a story

| Part | Content |
|---|---|
| Headline | The finding in words that a stranger understands. No slot, rule, arm or quant code |
| Lead | What I wanted to know and why, then the short answer. At most 3 paragraphs and 5 numbers ("254 of 264" is one, a name such as v1 is none). When a limit changed after the result, the lead says it |
| What each one needs | A table with one column per side: full name of the pack, size, engine, GB on disk, GB in memory after loading and at the peak. Then what a smaller machine can run, marked as an estimate |
| What I ran | A list of the benchmarks and tasks, with the number of questions and what each one asks |
| Time per task | The time of a whole task, before any speed in tokens: an agent task, one question of each benchmark, questions about a long text |
| Quality | One table with a row per benchmark: what it asks, the right answers of each side, and how many questions only one side got. Then the benchmark that says the most, with its chart |
| Other findings | 1 to 3 sections. The heading says the finding. Each has one chart, then the text |
| Side by side | One table with every main result in three groups: ahead, close, behind. Each row has the values of both sides and, in a `<small>`, what the difference means in practice ("1.6 seconds more, at every reply") |
| Would I make it my main model? | The decision, from the table: which differences weigh, how often the reader meets them, and what they add up to. Then for whom the answer changes, and what would make me switch |
| What surprised me, or went wrong | From the events and corrections of the campaign's `summary.md`. A rule that changed after the result goes here |
| What I can't tell you | What the test does not cover, in order of importance to the reader |
| What I'll test next | The tests that could change the decision |
| All the numbers | The full tables, in `<details>`, with the statistics |
| Footer | Links, the date of each correction, and the signature |

"Full stack" comes after them. `stack.py` writes it.

The text before "All the numbers" has 900 to 1,300 words. "What I can't tell you" and "What I'll test next" are short, with no chart.

**From the data to the decision.** A loss of 1.6 seconds says little alone. Say where it appears (every reply of an agent), how often, and the total (2 min 41 s in
100 replies). Mark a total that you calculated. A tie is not a reason for or against. Something that both sides already satisfy on this Mac, such as the memory,
does not decide here, but it can decide on a smaller Mac. Put a difference in "close" when the test cannot separate the sides. The question "main model?" is for a model or a quantization: for an engine
or a setting, ask if I would change to it.

The limits of the plan are a method, not a story. When they did not change, the title of their table says that I fixed them before the test. When they changed,
"What went wrong" tells the first limit, the change and what each one gives. The table of limits is in "All the numbers" in both cases.

## Words for the reader

This table is for the text, the headings and the charts of a story. The codes and the labels of CLAUDE.md ("within noise", "likely real", `t8k`)
go in "All the numbers" and in "Full stack". 
| Internal word | Write |
|---|---|
| driver, daily driver, my model | the name of the model: Flash-Next Swift 1.5, Qwen's model |
| slot 1/c, `t8k`, arm | the name of the model and its variant |
| rule, gate, verdict | the limit that I set before the test |
| battery | the 264 questions (GPQA for science, LiveCodeBench and HumanEval for code) |
| agent turn, agent step, `T_turn` | the time of a whole task. If only this measure exists: "a reply of 512 tokens in a long conversation", and what 100 of them add up to |
| wired memory | memory that macOS can't swap out |
| cold first token | the wait when the model reads the whole prompt for the first time |
| effort | how much the model thinks before it answers |
| n-gram table | a large lookup table that comes with the weights |
| base | the original model |

The name of a fine-tune is not internal. Explain it once: "Swift 1.5, a fine-tuned version that thinks less before it answers".

## Names of the models

A name alone is ambiguous: the same model has many packs. Every chart label, table header and legend has the model, the variant and the quantization, and the
effort when the sides differ.

| Space | Write |
|---|---|
| Table "What each one needs" | Swift-1.5-Qwen3.8-Flash-Next, GGUF IQ4_XS |
| Chart label, table header | Flash-Next Swift 1.5, with "IQ4_XS, thinking xhigh" in a `<small>` below it |
| Little space | Flash-Next Swift 1.5 IQ4_XS |
| Text, after the first mention | Swift 1.5 |

When one test ran on another pack or engine version, its caption says so.

The labels name the effort, so a story has no effort line at the top: set `effort_line: false` and no `effort` in its entry of `stacks.yaml`.

## Charts

- **Only comparisons.** Each group of a chart or a table has a value for every side. Leave out a group that only one side has. A side that ran and
  failed stays, with the failure marked.

- **Each main finding has a chart.** Right answers and refusals too, not only speed.
- **Show the uncertainty in the chart:** one dot per run, or the interval as a line. With one run, the caption says "one run". For right answers,
  show the questions that only one side got right, or the interval of `difference_paired` in `tools/bench/stats.py`.
- **One model, one colour, on every page:** NemoChonk `s1` (blue), Flash-Next `s2` (orange), Qwen4 `s3` (green).
  Variants of one model have the same colour, and their labels tell them apart.
- **A caption says what to see**, and then the conditions and the test: "They tied: 7 questions lost, 6 won, p = 1.0".
- **A table in the text has at most 4 columns**, so that it fits a phone.

In the text, write "they tied", "probably real" or "I can't tell this from luck". The p-value and the interval go in the caption or in the table. The one
exception is a p-value that decided something, such as a changed limit.

## Say what a close score means

"254 against 255" does not show that two models are close. A test that every model passes gives the same tie. Show these three things, from `bench/*/results/`:

1. **Can the test tell models apart?** Give the score of a weaker model on the same questions. If it gets less, the tie means something. If it gets the same, say that
   the test does not separate them.
2. **How much does one model differ from itself?** Give two runs of the same pack. A gap smaller than that is noise.
3. **Where are the hard questions?** Split the score by level when the records have it. The easy questions hide the difference.

Add the published score of the full test when it exists, with who measured it. The source is `tools/reports/atlas/market.yaml`. The weaker model is a reference: name its pack and effort, and give it a row in "Full stack".

## The common limit of the quality tests

Until the older tests are replaced, every story that compares right answers on GPQA, `lcb-mixed-50` or HumanEval has this limit. It is the first item of
"What I can't tell you", and the section with the scores links to it:

> **My tests are still limited.** This goes for every page here that uses these 264 questions. Good models get close to the maximum in the two code
> tests, so two models, or two quantizations of one model, can tie here and still be far apart in harder work. I'm looking for more demanding tests that
> put some distance between them. The first one is a list of 100 hard LiveCodeBench problems, and [model] [got N / hasn't run it yet].

- Adapt the number of questions and the names. Keep the three ideas: the scores are near the maximum, a tie does not show that two sides are equal, and I
  am looking for harder tests.
- A story with scores of `lcb-hard-100` shows them first, and the older questions only as a check that nothing broke.
- [docs/standard-benchmarks.md](../../../docs/standard-benchmarks.md) has the tests in use. When it no longer has the older ones, remove this section.

## One fact, one home

- A page answers one question. When a new test answers the same question, update the page.
- When the question is new and one side is already on another page, repeat only the numbers of the comparison, and link to that page for the rest.
- Links to a source in Portuguese say so. Link the data file when there is one.

## Scores that were graded again

The graders of HumanEval and LiveCodeBench were fixed on 2026-12-23. Before you publish a score:

1. Look for the arm in [regrade-summary.md](../../../bench/battery-regrade-2026-12/results/regrade-summary.md), and use the corrected score. An arm that
   is not there has its corrected score in the summary of its own campaign.
2. Compute the paired test again. The old p-value belongs to the old scores.
3. Run `grep -l "<old score>" reports/*.html`, and correct every page that cites it, or tell the user which ones are left.
4. When a published page had the old score, write the correction in its footer, with the date, the old number, the new number and the cause.

## Before you publish

- [ ] A stranger understands the headline and the lead without the rest of the site.
- [ ] Each motive, opinion, surprise and reason for a decision has a source: the author file, the plan, the summary or the user. A reason that the record
  does not have, such as "I don't trust it", is a question for the user.
- [ ] No word of the left column of "Words for the reader" is in the text of a story. "Full stack" is exempt.
- [ ] A story with the older quality tests has their common limit.
- [ ] Every number matches its file in `bench/*/results/`. The final message lists the numbers that you calculated, and how.
- [ ] Each main finding has a chart, and the chart shows its uncertainty.
- [ ] The page works at 375 px: no table of the text is wider than the screen.
- [ ] Each chart label has the model, the variant, the quantization and the effort. Each group has all the sides.
- [ ] The memory that each side needs is in the first section after the lead.
- [ ] The time of a whole task comes before tokens per second.
- [ ] The decision follows from rows of "Side by side", and the lead gives the same decision.
- [ ] "Full stack" and the signature are there.
- [ ] The title and the summary in `pages.yaml` say the same as the page.
