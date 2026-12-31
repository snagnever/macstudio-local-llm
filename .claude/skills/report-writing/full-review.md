# Full review of a page

One private artifact has the review, a proposed rewrite that Vitor edits on the page, and the text of today. You adjust the rewrite together, in rounds, until he
says that it is ready.

**The rule of the whole flow: the page in `reports/` changes only after he says that the text is ready.** Until then, the rewrite is only in the artifact.

**REQUIRED SUB-SKILLS:** `vitor-voice` (the voice and the relevance opinion), `editable-artifacts` (the edits) and `confirm-statements` (the last step). They are personal
skills. Without the first two, stop and say which one is missing.

When he only wants to edit a text on the page, with no review of it, use `confirm-statements` with `points: []` instead.

`<skill>` is the folder of this file. The review is in the language of the chat. The rewrite is in the language of the page.
[draft-checks.md](draft-checks.md) has the four checks that steps 3 to 6 name.

## 1. Start from the current version

1. `git fetch origin`, then `git log --oneline HEAD..origin/main -- .claude/skills/report-writing reports/<page>.html`. If it lists a commit, start from a worktree of `origin/main`, and
   read `SKILL.md` again from there: the Skill tool can load an older copy.
2. Look for the same page in other work: `git log --oneline --all --not origin/main -- reports/<page>.html`, and `git status` of each path in `git worktree list`. If another
   work changes the content of the page, ask him which version to review, and end your turn. If it changes only the format, go on, and name it in the message of step 5. Name also a
   worktree that you could not read. Change nothing there.
3. Work in `.superpowers/review/<page>/`, which git ignores. It stays until the text is published.

## 2. Ask for the opinion first

Before you write a finding, because your findings must not reach the reader:

1. `uv run <skill>/scripts/full_review.py text reports/<page>.html > text.md`. It leaves out the names of the authors, and shows a closed section as one line.
2. Send it as the command `parecer` of `vitor-voice` says: the exact prompt of `relevance-review.md`, one new `general-purpose` subagent, no fork. For a page of `reports/`, the reader is
   always "a public web page, for people who run language models at home and read r/LocalLLaMA", so that two opinions can be compared. Let it run while you do step 3.
3. Save the answer in `opinion.md`, word for word.

## 3. Review the page

| Area | How |
|---|---|
| `structure` | `uv run <skill>/scripts/full_review.py check reports/<page>.html` measures what a script can. Then read the page against the other items of "Before you publish". The measures are for a story: for a reference page, use only the table "Two kinds of page" |
| `voice` | First, the table of confirmed sentences in `author.md`: the page must have the version that he chose. Then the table "How the sentences sound" and "Before you hand it over" of `vitor-voice`, and its `ai-patterns.md`: several patterns together are one point |
| `relevance` | The opinion. Read each criticism, and decide if you agree |
| `facts` | Send this row to one new subagent, as [draft-checks.md](draft-checks.md#each-number-has-a-record) says. Compute again, from the records in `bench/*/results/`, the numbers of the headline, the lead and the conclusion. Compare the others with the summary of their campaign. A number with no record is a point. For each comparison, the conditions of the two sides: engine version, machine, date, settings. Then the state of each test that the page calls open, in `campaign.yaml` and `bench/backlog.yaml`. A result that is not on `main` yet stays out of the text, and is a point |

**One problem is one point.** When two areas find the same problem, the point has both areas. Keep the points that change what a reader understands, decides or reads: 12 at most in the first round.

## 4. Write the rewrite

**Before the draft:** when a point is about the lead or the conclusion and needs something that only he knows, ask him first ([his words first](draft-checks.md#his-words-first)).
**What changes:** only the parts that a point names. A part with no point stays word for word.

1. Copy the page to `draft.html` and rewrite the content of its `<main>`, with the rules of `SKILL.md`. The charts, the tables and "Full stack" stay in HTML. The title and the summary go in
   `review.yaml` only. A section that stays keeps its `id`. When a section goes away, look for links to its `id` in `reports/`.
2. Do not invent what only he knows, such as the reason for a decision. Leave it out of the draft and make it a question.
3. Run `check` on the draft. The target for the words is the table of "First: what do I have that is interesting here?", and the script has only its highest row. Each `OUT` that stays
   needs a reason in the review. The line `title` is about the old title: `build` measures the new one.
4. Do the two checks of `vitor-voice` for a draft, "After the draft: the patterns, then the facts". The source is the page of today. The rows of its block "Changes of meaning" go in
   `meaning` of `review.yaml`. A part that changed still needs its point ([each change has a point](draft-checks.md#each-change-has-a-point)). A row is for a change of
   meaning that the text of the point does not say.
5. List in `names.md` the sentences in his name that he did not say, as `vitor-voice` tells. `review.py scan draft.html` of
   `confirm-statements` finds the ones with a pronoun, also in a closed section.
6. Write in `todo.md` each change that the rewrite needs outside of the page: `stacks.yaml`, a link or a sentence in another page, the backlog.

## 5. Build the artifact

First run the other three checks of [draft-checks.md](draft-checks.md) on the draft: the numbers, the changes and the reader test. The check of the changes reads `review.yaml`, so run it when the file is ready.

Write `review.yaml` beside the draft:

```yaml
page: ../../../reports/post.html   # the page of today, relative to this file
draft: draft.html
name: Revisão da página Qwen4 e Swift 1.5
lang: pt                           # the language of the review: pt or en
round: 1
title: Qwen4-35B-A3B writes faster, but Swift 1.5 solves more hard problems   # title and summary of pages.yaml
summary: On 100 hard LiveCodeBench problems, both take as long, and Swift 1.5 solves 88 and 92 against 67.
verdict: A descoberta é boa, mas o texto demora a chegar nela e termina sem conclusão.   # one sentence, yours
opinion: opinion.md
my_view: Concordo com o corte do NemoChonk-Nano. Discordo de tirar os limites.           # one to three sentences
meaning:                           # the changes of meaning that the text of no point says. [] when there is none
  - today: It wrote about 1.5 times more before it answered      # leave it out for a fact that is new
    now: It wrote 1.5 times more                                 # leave it out for a fact that left
    why: 4,1 contra 2,7 milhões de tokens, que dá 1,52
points:
  - id: 1
    areas: [structure, relevance]
    weight: high                   # high: changes what the reader understands or decides. medium: gets in the way. low: finish
    where: conclusion              # an id of the draft, or title, summary, lead, footer
    quote: "So Swift 1.5 stays as the main model on this Mac."   # from the page of today, as the reader sees it
    problem: Quem usa agentes vê um empate com menos memória no Qwen4, e não sabe por que o Swift 1.5 fica.
    ask: O motivo são os problemas difíceis, 88 e 92 contra 67?
  - id: 2
    areas: [facts]
    weight: medium
    where: agent
    problem: Os dois testes de agente rodaram em versões diferentes do Splash, e o texto só diz isso na legenda.
    change: A diferença vai para o texto, antes do empate.
```

- `problem`: what the reader thinks, misses or does wrong because of it. `change`: what the rewrite does about it. `ask`: a question that only he can answer, 3 at most.
- Give the first ids to the points with `ask`: they come first on the page. An id keeps its meaning in all rounds. Each point has an answer box, so he can also reject a `change`.

1. `uv run <skill>/scripts/full_review.py build review.yaml out`. It marks the editable parts, and stops when a quote is not on the page or a place is not in the draft.
   It prints the measures of the new text that are `OUT`, and writes `confirm-page.html` for step 7.
2. Open `out/index.html` with a local server, at 1280 px and at 375 px. Look at the three parts, the charts and one link of a point.
3. Publish the whole folder as a **private** artifact, and declare the database and the comments, as `editable-artifacts` says (section 1, steps 6 and 7).
4. The message in the chat has five things, and the points stay in the artifact:
   - the link;
   - your verdict and the verdict of the opinion, one sentence each;
   - the numbers of the points that wait for his answer, each with its question in a few words;
   - how to answer: **Editar** on a text or on an answer box, then **Concluir edição**;
   - how many sentences of `names.md` wait, and that they come after his edits, because a sentence that he writes is already his. This takes the place of the block of `vitor-voice` until step 7.

   Then end your turn. The table of the changes of meaning is in the artifact, so it is not in this message.

## 6. Adjust it together

Start when the message of **Concluir edição** arrives, or when he says that he finished. Read the edits as `editable-artifacts` says (section 2). Each id tells you what to do:

| Edit | Do |
|---|---|
| `reply-<id>` | His answer to that point. Follow it as a request about this text, write it in `reply` of the point, and change the draft. When his answer keeps the old text, put the old text back and say so in `change` |
| `title`, `summary` | Change them in `review.yaml` |
| `{{…}}` in any text | A request to you about that place. Do it and take the marks out. What you wrote is not his: add it to `names.md` when it speaks for him, or to `meaning` when it is a fact that the page of today does not have |
| Any other id | His words. Take each change to `draft.html`, with the classes and the links that are there |

1. Copy `review.yaml`, `draft.html` and the file of the edits to `round-<n>/` first. Then make the changes and add 1 to `round`.
2. A point that he answered stays, with its `reply` and what you did in `change`. Remove its `ask`. It goes to the group of the answered points. A new doubt is a new point.
3. An answer that accepts something outside of the text, such as a new idea in the backlog, goes to `todo.md`. Say in the message that you do it in step 7.
4. When two edits do not agree, the words that he changed win over the words that he left. Example: he answers "take this model out" and edits another sentence of a part that still has
   the model. The model goes out.
5. His answer in Portuguese enters an English page as an exact translation, and is his. Show him the English sentence in the message.
6. When his words do not agree with the data, his words go in, and a new point with `ask` says what the data shows.
7. Read the draft again around each change: the conclusion, the lead, the title, the summary and "Full stack" must say the same thing. When a model or a test leaves, search the whole draft for its
   name. Update `names.md`, `meaning` and `todo.md`. A confirmed sentence that you had to change waits for him again.
8. Write in `changes` of `review.yaml` a list of what changed in this round, with what you changed beyond his edits. When the new text no longer has the fault that `verdict` names, write a new `verdict`.
9. `build`, then `edits.py verify <edits> out/index.html` of `editable-artifacts`. It must find each of his edits. Use `--allow <id>` only for a difference that another edit of him
   explains, or for a `{{…}}` that you did. Look at the page again. Then update the same artifact and clear the edits.
10. Tell him what changed beyond his edits, and which points still wait, each with its question. End your turn.

Before each `build`, run `check_draft.py numbers` and `check_draft.py changes` again. Do not ask for a new opinion or a new reader test in each round. When the headline, the lead or the conclusion changed a lot, offer one: it comes from another new subagent, with the text of the draft.

## 7. Finish

When he says that the text is ready. A point with an `ask` that he did not answer does not stop this: its sentence goes in the first step as a point that waits, or its question goes in the message.

1. **The sentences in his name.** Update `names.md`: the ones of the final text that he did not write, edit or confirm. With more than 3, use `confirm-statements` with `page: confirm-page.html` and
   `base_url: https://snagnever.github.io/macstudio-local-llm/`. Run `build` again after each change of the draft, because it writes that page. A sentence that was in front of him in the
   artifact with no edit is not confirmed. He can also edit the text on that page. Take his answers and his edits to the draft, as its section 4 says, and repeat until no point waits.
2. **The page.** `git fetch origin`: when `main` has a newer version of the page, bring its changes to the draft first, and show him the ones that change the text.
   Put the `<main>` of the draft in `reports/<page>.html`, and the title, the summary and the date in `tools/reports/pages.yaml`. When the page has a pack or a test that it did not have, or lost one, change `stacks.yaml` too. Do each item of `todo.md`. Go on with
   [Change a published page](../../../reports/README.md#change-a-published-page) and the checks of the repository.
3. **The final message** has the blocks "Changes of meaning" and "Sentences in your name to check" of `vitor-voice`, for the final text next to the page that was published,
   and the numbers that you calculated. Commit, push and merge only when he asks.

## What can go wrong

| Sign | Cause and action |
|---|---|
| The page draws its charts with JavaScript | The new text keeps the scripts of the draft. "Texto de hoje" shows no charts: link the public page |
| A text has no **Editar** | It is a table, a label of a chart or "Full stack". He asks for the change in the answer box of a point, or in the note |
| No tool to publish an artifact | Give him `out/`. **Copiar edições** copies his edits, and he pastes them in the chat |
