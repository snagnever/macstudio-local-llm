---
name: report-writing
description: Use when writing, rewriting or reviewing a page of reports/, its title or summary in tools/reports/pages.yaml, or a Reddit post about a campaign of this repository. Also when a report reads like a lab record, when two pages repeat the same chart, or when a published score was graded again. Also when the user asks for a full review of a page ("full review", "revisão completa", "avalia o texto todo") or comes back from editing one.
---

# Writing the reports

The reader is a person of r/LocalLLaMA or r/LocalLLM: technical, on a phone, and new to this repository. They want to know what to
run on their machine and if they can trust the test. Many of them use agents every day, and some run models themselves.
Show each result as something that they know: a task in an agent, a question, a long text, and the memory of their Mac.

**REQUIRED SUB-SKILL:** use `vitor-voice` for the voice, the author and the signature. It is a personal skill, outside this
repository. When it is not installed, take the voice from [the NemoChonk-Nano report](../../../reports/nemochonk-omlx-2026-12.html).

The mechanics (frame, `pages.yaml`, covers, checks) are in [reports/README.md](../../../reports/README.md#create-a-page).
The rules for noise, model names, effort, full stack and sizes are in [CLAUDE.md](../../../CLAUDE.md).

**A full review** of a page ("full review", "revisão completa"), with the voice, the structure, the relevance and a rewrite that he edits, has its own steps:
read [full-review.md](full-review.md) and follow it. The rest of this file has the rules that it applies.

**A new story, or a new lead or conclusion:** before you write, ask Vitor for his words. After the draft, check its numbers and do the reader test. [draft-checks.md](draft-checks.md) has the steps.

## Two kinds of page

| | Story | Reference |
|---|---|---|
| Examples | One test, one comparison, one engine version | Rig cards, official drivers, atlas, tracker |
| The reader | Reads from the top | Looks for one value |
| Voice | The models and the engines are the subject. First person only for a decision, a doubt or a mistake of the owner | Neutral and short, no first person |
| Order | The parts below | By lookup: what it is, how to use it, the numbers |
| Both | Explain each term at its first use, and show no internal name | |

## First: what do I have that is interesting here?

Answer this before you write. List every result of the campaign, and give each one a place:

| The result | Place | Space |
|---|---|---|
| **Interesting:** it goes against what the reader expects, changes what they would run, or is a trap that they can fall into too | Its own section, with a chart. The most interesting one is the headline and comes first | Most of the page |
| **Decision:** the difference that decides if I adopt it | The conclusion. The section of the result shows what it costs in practice | One or two paragraphs |
| **Problem on the way:** an error, a surprise in the setup | One item of a list | One to three sentences |
| **Baseline:** it is as expected, a tie in an easy test, a normal speed | One row of the baseline table | No paragraph |
| It answers no question of the reader | "All the numbers" | |

The space of a result follows how interesting it is, not how long it took to measure. A test of 8 hours with an expected result is one row.

| What the campaign has | Text before "All the numbers", without the tables |
|---|---|
| Nothing unexpected: an update that works, a small gain | 100 to 250 words: the answer, the baseline table, the conclusion in two or three sentences. No chart unless it shows the answer |
| One or two interesting results | 300 to 600 words |
| More than two | Up to 800 words. Look for a second page in it |

- A small result that contradicts a published number (3% where the project says 9%) is still a small result: one sentence in the lead, and the short length.
- When nothing is interesting, say so in the first sentence: "Nothing broke, and it's 4% faster". Do not look for drama.
- Show a surprise with the contrast: what one would expect, then what happened. "It surprised me" needs his words as the source.
- A paragraph that only repeats a row of the table goes away.
- **A paragraph has at most 3 or 4 lines** in a window of 1280 px, which is about 50 words. Split a longer one at the change of idea, or shorten it. In a
  list item, the second paragraph is `<p style="margin:8px 0 0">`. This holds for the lead, the list items, the captions and the footer too. "Full stack" is exempt, because `stack.py` writes it.

## The parts of a story

Only the headline, the lead, the baseline table, the limits, the conclusion and the footer are in every story. The others appear when there is something to tell.

| Part | Content |
|---|---|
| Headline | The most interesting finding, in at most 70 characters and in words that a stranger understands. It is the `title` of `pages.yaml`, the only title: the page, the index and a link show it. No slot, rule, arm or quant code, and no first person, also in the summary |
| Lead | The question of the test, the most interesting result, and the decision. It names the models, their quantization and the engines, and says what each one is. "My default" enters only when it explains the decision. At most 4 short paragraphs and 5 numbers (the ones in a name or a version do not count). The memory of each side is one of them when the sides differ. When the decision depends on [a limit that changed after the result](#a-limit-that-changed-after-the-result), the lead says it |
| The interesting results | One section each, the best one first. The heading says the finding |
| Everything else, side by side | One table. First what each side needs: full name of the pack, engine, GB on disk, GB in memory after loading and at the peak. Then ahead, close and behind. A `<small>` says what each benchmark or task is |
| What I ran into along the way | A list. From the events and corrections of the campaign's `summary.md`. A limit that changed after the result goes here only when [the answer depends on it](#a-limit-that-changed-after-the-result) |
| What I can't tell you yet | At most 4 items, in order of importance to the reader. Only what is not known: the test that would answer it goes in the next steps |
| Conclusion | The last text of the story, with the heading "Conclusion". See [The conclusion](#the-conclusion) |
| All the numbers | The full tables and the charts of the baseline, in `<details>`, with the statistics |
| Footer | Links, the date of each correction, and the signature |

"Full stack" comes after them. `stack.py` writes it.

**From the data to the decision.** A loss of 1.6 seconds says little alone. Say where it appears (every reply of an agent), how often, and the total (2 min 41 s in
100 replies). Mark a total that you calculated. A tie is not a reason for or against. Something that both sides already satisfy on this Mac, such as the memory,
does not decide here, but it can decide on a smaller Mac. Give the total time of a test beside the typical time: Qwen4-35B-A3B answered a typical hard problem faster than
Swift 1.5 and needed the same time for the whole list, because a few long answers took most of it. Put a difference in "close" when the test cannot separate the sides, or when two runs of the same side differ as much. The question "main model?" is for a model or a quantization: for an engine
or a setting, ask if I would change to it.

The limits of the plan are a method, not a story. Their table is in "All the numbers", and its title says that I fixed them before the test.

#### A limit that changed after the result

Ask: with the first limit, would a verdict or a decision of the page be different?

| Answer | The page |
|---|---|
| **Yes.** Example: a model is approved, and it passes only with the new limit | Tells the change: the lead says it, "What I ran into along the way" has the first limit, the change and what each one gives, and the table has both verdicts |
| **No.** Example: a pack fails the first limit by 0.1 point, and the page leaves it out for its memory and its speed | Has only the first limit and its verdict. It does not name the change or the new limit, and never says that the side passes |

The summary of the campaign has both verdicts in both cases.

### The conclusion

A reader who jumps from the lead to the end must find the answer, the choice and what comes next. In this order:

1. **The answer** to the question of the lead, in one or two sentences, with the two or three numbers that decide it. They are already on the page: the conclusion has no
   new result. Prefer percentages to counts and minutes ("96% and 95%", "58% less time"). After a tie, say what separates the two sides and name the winner. When the noise
   permits no winner, say so.
2. **The decision:** what makes me adopt it or not, and for whom the answer changes. It is the same as in the lead. The sections before it show the results and do not decide.
3. **Next steps**, an `<h3>` with a list of 1 to 3 items. Each one is a question in bold, then the test that answers it and its state: running, planned or an idea. Take the
   state from `campaign.yaml` and `bench/backlog.yaml`: "running" is a campaign in `running`, "planned" is one in `proposed`, `approved` or `blocked`, and "an idea" is a test
   with an entry in the backlog. When none of the tests has an entry, write one sentence in place of the list: no test is planned, and the question that stays open.

> **NemoChonk-Nano and Flash-Next Swift 1.5 tie on right answers, with 96% and 97%. In long conversations the time decides, and Swift 1.5 wins:** NemoChonk-Nano takes 28%
> longer for the same reply. It also takes 22% less memory.
>
> For now, Swift 1.5 stays as the main model for coding on this Mac. With 96 GB of memory, or for science questions with short prompts, I'd try NemoChonk-Nano first.
>
> **Next steps**
> - **How do they do in long agent work?** A test on real repositories is still an idea.

When a test of the list ends, update the page. Until its result is there, say "that result isn't on this page yet": do not write that the test still has to run.

## Words for the reader

This table is for the text, the headings and the charts of a story. The codes and the labels of CLAUDE.md ("within noise", "likely real", `t8k`)
go in "All the numbers" and in "Full stack". 
| Internal word | Write |
|---|---|
| driver, daily driver, my model, our model | the name of the model: Flash-Next Swift 1.5, Qwen's model |
| runtime, server, "two programs" | "inference engine" at the first mention, with its name and version, and then "engine". It needs no explanation: do not write "the program that runs the model" |
| slot 1/c, `t8k`, arm | the name of the model and its variant |
| rule, gate, verdict | the limit that I set before the test |
| battery | the 264 questions of GPQA (graduate-level science), LiveCodeBench (programming contests) and HumanEval (small Python functions) |
| agent turn, agent step, `T_turn` | the time of a whole task. If only this measure exists: "a reply of 512 tokens in a long conversation", and what 100 of them add up to |
| wired memory | memory that macOS can't swap out |
| cold first token | the wait when the model reads the whole prompt for the first time |
| effort | how much the model thinks before it answers |
| n-gram table | a large lookup table that comes with the weights |
| base | the original model |

The name of a fine-tune is not internal. Explain it once: "Swift 1.5, a fine-tuned version that thinks less before it answers".

## Names of the benchmarks

Many readers know GPQA, LiveCodeBench, HumanEval and Terminal-Bench. **The name is the main information, and the description is an addition:** the name first, then,
at its first mention, a short explanation in parentheses or after a comma. Leave the explanation out when it adds nothing.

| Instead of | Write |
|---|---|
| on 100 hard problems from programming contests | on 100 hard LiveCodeBench problems (programming contests) |
| an older test of 264 questions | 264 questions of GPQA, LiveCodeBench and HumanEval |
| Row "A science question", with "GPQA" in the `<small>` | Row "GPQA, typical time", with "one graduate-level science question" in the `<small>` |

This holds for the lead, the chart titles, the table rows, the limits and the summary in `pages.yaml`. When the page uses a part of a benchmark, say how many problems and of which
level. Only a test of this repository, with no public name, starts with its description.

## Names of the models

A name alone is ambiguous: the same model has many packs. Every chart label, table header and legend has the model, the variant and the quantization, and the
effort when the sides differ.

| Space | Write |
|---|---|
| Row "Pack" of the baseline table | Swift-1.5-Qwen3.8-Flash-Next, GGUF IQ4_XS |
| Chart label, table header | Flash-Next Swift 1.5, with "IQ4_XS, thinking xhigh" in a `<small>` below it |
| Little space | Flash-Next Swift 1.5 IQ4_XS |
| Text, after the first mention | Swift 1.5 |

When one test ran on another pack, engine version or effort, or comes from an earlier campaign, its caption says so. A value that one side does not have, such as
the memory after loading, goes in the caption and not in the table.

The labels name the effort, so a story has no effort line at the top: set `effort_line: false` and no `effort` in its entry of `stacks.yaml`.

## Charts

- **Only comparisons.** Each group of a chart or a table has a value for every side. Leave out a group that only one side has. A side that ran and
  failed stays, with the failure marked.

- **Each interesting result has a chart.** Right answers and refusals too, not only speed. The charts of the baseline go in "All the numbers".
- **Show the uncertainty in the chart:** one dot per run, or the interval as a line. With one run, the caption says "one run". For right answers,
  show the questions that only one side got right, or the interval of `difference_paired` in `tools/bench/stats.py`.
- **One model, one colour, on every page:** NemoChonk `s1` (green), Flash-Next `s2` (blue), Qwen4 `s3` (rust).
  A second round, variant or engine of the same model in the same chart adds the class `again`, a light tone of the colour.
  The full colour is the side that the other charts of the page show.
  Flash-Next Swift 1.5 keeps the full colour, and the original Flash-Next has the light tone.
- **Everything that is not one of these models uses `c1` to `c8`, in this order:** engines, tests, versions, slots. The tests are the same on every
  page: GPQA `c1`, LiveCodeBench `c2`, HumanEval `c3`. Every fill is flat. See [Colours](../../../reports/README.md#colours).
- **A caption says what to see**, and then the conditions and the test: "They tied: 7 questions lost, 6 won, p = 1.0".
- **A table in the text has at most 4 columns**, so that it fits a phone.

In the text, write "they tied", "probably real" or "I can't tell this from luck". The p-value and the interval go in the caption or in the table. The one
exception is a p-value that decided something, such as a changed limit.

## Say what a close score means

"254 against 255" does not show that two models are close. A test that every model passes gives the same tie. Check these three things in `bench/*/results/`, and tell the reader the
one that says the most. The others go in "All the numbers".

1. **Can the test tell models apart?** Give the score of a weaker model on the same questions. If it gets less, the tie means something. If it gets the same, say that
   the test does not separate them.
2. **How much does one model differ from itself?** Give two runs of the same pack. A gap smaller than that is noise.
3. **Where are the hard questions?** Split the score by level when the records have it. The easy questions hide the difference.

Add the published score of the full test when it exists, with who measured it. The source is `tools/reports/atlas/market.yaml`.

## Introduce a model that is not the subject of the page

The reader does not know why another model appears in the middle of the text. Before its first number, in one to three sentences, say:

1. **What it is**, next to the subject of the page: parameters, memory, and speed when it differs. "Smaller" alone is not enough.
2. **Why it is here:** the question that it answers. "If NemoChonk-Nano did no better than Qwen4, the extra 14 GB would buy nothing here."
3. **What the result means** for the subject of the page, right after the numbers.

> Qwen4-35B-A3B is another model that I've tested on this Mac. It has 35B parameters against the 95B of NemoChonk-Nano, takes 42 GB of memory instead of 56, and
> answers a typical question in less than half the time.

Its chart label has the pack and the effort, and it has a row in "Full stack". If you cannot write item 2, leave the model out. The same rule holds for a pack, an engine
or a published score that the page does not detail.

## The common limit of the quality tests

Until the older tests are replaced, every story that compares right answers on GPQA, `lcb-mixed-50` or HumanEval has this limit. It is the first item of
"What I can't tell you", and the section with the scores links to it:

> **My tests are still limited.** LiveCodeBench and HumanEval are almost maxed out, so two models, or two quantizations of one model, can tie here and still be far
> apart in harder work. That goes for every page here that uses these 264 questions.

- Adapt the number of questions and the names. Keep the two ideas: the scores are near the maximum, and a tie does not show that two sides are equal.
- The next steps of the conclusion have the third idea: "I'm looking for harder tests. The first one is 100 hard LiveCodeBench problems", with its state for the models of the page.
  Leave it out when all of them ran it.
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

- [ ] The headline and the first section have the most interesting result. Each paragraph says something that the table does not.
- [ ] The length follows the table of "First: what do I have that is interesting here?".
- [ ] No paragraph, list item or caption has more than 4 lines at 1280 px.
- [ ] The lead and the conclusion start from his words, or he said to write without him.
- [ ] The [reader test](draft-checks.md#the-reader-test) has no wrong answer left.
- [ ] A stranger understands the headline and the lead without the rest of the site.
- [ ] The lead could not describe another campaign: it names what is compared, what is the same and what is different.
- [ ] Each sentence with "I" or "my" is a decision, a doubt or a mistake. In the others, the subject is a model, an engine or a test.
- [ ] Each motive, opinion, surprise and reason for a decision has a source: the author file, the plan, the summary or the user. A reason that the record
  does not have, such as "I don't trust it", is a question for the user.
- [ ] The final message has the block "Sentences in your name to check" of `vitor-voice`, also after a small change. It lists each sentence that speaks for the
  user and that the user did not say, also one without "I", such as "Swift 1.5 stays as the main model". Ask before the merge.
- [ ] The draft went through the two checks of `vitor-voice`, "After the draft: the patterns, then the facts". For a page that was rewritten, the final message has its block
  "Changes of meaning".
- [ ] No word of the left column of "Words for the reader" is in the text of a story. "Full stack" is exempt.
- [ ] Each benchmark has its name wherever its result appears, and its explanation once, after the name.
- [ ] Each model that is not the subject has its size, its memory and the reason for the comparison before its first number.
- [ ] A story with the older quality tests has their common limit.
- [ ] `check_draft.py numbers` has no `OUT`, and you read each `ok` line: the record is of the same model, test and settings as the sentence. The final message lists the numbers that you calculated, and how.
- [ ] Each interesting result has a chart, and the chart shows its uncertainty.
- [ ] The page works at 375 px: no table of the text is wider than the screen.
- [ ] Each chart label has the model, the variant, the quantization and the effort. Each group has all the sides.
- [ ] The memory that each side needs is in the lead or in the baseline table.
- [ ] The time of whole tasks is in the baseline table, not only tokens per second.
- [ ] The text ends with "Conclusion": the answer with its numbers, the decision and the next steps with the state of each test. It has no new result.
- [ ] The decision follows from the results on the page, and the lead gives the same decision.
- [ ] "Full stack" and the signature are there.
- [ ] The summary in `pages.yaml` says the same as the page and adds to the title: it does not repeat it. After an edit of a published page, read the title, the summary
  and the date again ([steps](../../../reports/README.md#change-a-published-page)).
