---
name: report-writing
description: Use when writing, rewriting or reviewing a page of reports/, its title or summary in tools/reports/pages.yaml, or a Reddit post about a campaign of this repository. Also when a report reads like a lab record, when two pages repeat the same chart, or when a published score was graded again.
---

# Writing the reports

The reader is a person of r/LocalLLaMA or r/LocalLLM: technical, on a phone, and new to this repository. They want to know what to
run on their machine and if they can trust the test.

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
| How I tested | The machine, the two or three sides, what one test measures. Short: the details are in "Full stack" |
| Findings | 2 to 4 sections. The heading says the finding. Each has one chart, then the text |
| What surprised me, or went wrong | From the events and corrections of the campaign's `summary.md`. A rule that changed after the result goes here |
| What I can't tell you | What the test does not cover, in order of importance to the reader |
| Would it run on your machine? | The peak memory, the size on disk, and what a smaller machine needs. Mark an estimate as an estimate |
| What I do now | My decision, and the next test |
| All the numbers | The full tables, in `<details>`, with the statistics |
| Footer | Links, the date of each correction, and the signature |

"Full stack" comes after them. `stack.py` writes it.

The text before "All the numbers" has 700 to 1,000 words. The last three parts before the footer are short: one chart at most, and 2 or 3 paragraphs.

The limits of the plan are a method, not a story. When they did not change, one sentence says that I fixed them before the test. When they changed,
"What went wrong" tells the first limit, the change and what each one gives. The table of limits is in "All the numbers" in both cases.

## Words for the reader

This table is for the text, the headings and the charts of a story. The codes and the labels of CLAUDE.md ("within noise", "likely real", `t8k`)
go in "All the numbers" and in "Full stack". The effort line comes from `stack.py` and keeps its form.

| Internal word | Write |
|---|---|
| driver, daily driver | my daily model |
| slot 1/c, `t8k`, arm | the name of the model and its variant |
| rule, gate, verdict | the limit that I set before the test |
| battery | the 264 questions (GPQA for science, LiveCodeBench and HumanEval for code) |
| agent turn, `T_turn` | one agent step: the wait for the first token plus a 512-token reply, with the conversation already in cache |
| wired memory | memory that macOS can't swap out |
| cold first token | the wait when the model reads the whole prompt for the first time |
| effort | how much the model thinks before it answers |
| n-gram table | a large lookup table that comes with the weights |
| base | the original model |

The name of a fine-tune is not internal. Explain it once: "Swift 1.5, a fine-tuned version that thinks less before it answers".

## Charts

- **Each main finding has a chart.** Right answers and refusals too, not only speed.
- **Show the uncertainty in the chart:** one dot per run, or the interval as a line. With one run, the caption says "one run". For right answers,
  show the questions that only one side got right, or the interval of `difference_paired` in `tools/bench/stats.py`.
- **One model, one colour, on every page:** NemoChonk `s1` (blue), Flash-Next `s2` (orange), Qwen4 `s3` (green).
  Variants of one model have the same colour, and their labels tell them apart.
- **A caption says what to see**, and then the conditions and the test: "They tied: 7 questions lost, 6 won, p = 1.0".
- **A table in the text has at most 4 columns**, so that it fits a phone.

In the text, write "they tied", "probably real" or "I can't tell this from luck". The p-value and the interval go in the caption or in the table. The one
exception is a p-value that decided something, such as a changed limit.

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
- [ ] Every number matches its file in `bench/*/results/`. The final message lists the numbers that you calculated, and how.
- [ ] Each main finding has a chart, and the chart shows its uncertainty.
- [ ] The page works at 375 px: no table of the text is wider than the screen.
- [ ] The effort line, "Full stack" and the signature are there.
- [ ] The title and the summary in `pages.yaml` say the same as the page.
