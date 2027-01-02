---
name: campaign-start
description: Use when the user asks for a new benchmark campaign, a test of a model, pack, engine or setting on the rig, or says to run, start or prepare a campaign or a backlog idea ("coloque para rodar", "crie a campanha", "vamos testar", "prepare o teste") - before the first file, download or queue. Also when an older plan is about to run.
---

# Start a campaign

A campaign starts well when the user sees the design before the rig works. A wrong baseline or a limit below the noise costs
hours of rig, and a limit that changes after the data proves nothing.

**The rig starts only after the user says yes to the design card.** An order to run is the reason to write the card now. It is not
the yes, because the user has not seen the arms, the rule or the time.

`campaign-manifest` has the fields, the status and the end of a campaign. This skill has the start.

## Steps

1. **Look at what exists.** `git fetch` and an updated `main`; `rig status`; `uv run tools/campaigns/build.py`, then search
   `reports/campaigns.json`, `bench/*/results/`, `docs/models/` and the open branches for the model, the pack and the version.
2. **Read the sources today.** The newest version of the engine and its open problems; the sampling and the effort on the model card of
   the maker; the engine guide; the repository and revision of each weight, which can go offline.
3. **Criticize the design** with the questions below. Write down what you change and why. Then read
   [Tests of the rig](../../../docs/rig-tests.md) and [Standard benchmarks](../../../docs/standard-benchmarks.md), and compare each test of the
   plan, the idea or the request with them, line by line. This comparison is the part **Tests** of the card. To read the guides is not enough:
   a card kept a replaced rule minutes after its writer read the guide that says so.
4. **Send the design card and stop.** This is approval 1.
5. **Prepare.** `campaign.py new` writes the manifest and a plan with every section; fill each TODO. Write the arms and the queues
   ([steps](../../../tools/bench/README.md#write-a-campaign)), and compare `run-arm.sh ... --print` between the arms.
   Run `run_queue.py --dry-run` and `uv run tools/campaigns/campaign.py ready <id>`.
6. **Get approval 2, the execution:** downloads in GB, installs, `sudo`, hours without the driver, commit and push. When step 4 already
   knew them all, the card asked for both, and this step only checks that nothing grew. Write both approvals in the plan, with the date
   and the words of the user.
7. **Put the approval on `main`** before anything starts on the rig, also a download. Until the first queue of the campaign, the
   tracker and the live page read its status only on `main`. An approval that is only in a branch shows as "Waiting for you".
   - Run `campaign.py status <id> approved --next-step '...'`, with `--waiting-for install` while an engine or a pack is missing.
   - Open one pull request with the manifest, the plan and the rows of `rig-weights.tsv`, and merge it. The yes to the card covers this merge.
   - Start the branch of the campaign from that merge, or merge `main` into it. The manifest then has no conflict later.
8. **Launch.**
   - On the rig, look for foreign processes that use the CPU or the GPU, and for a macOS permission dialog. Ask before you stop one.
   - Open the two guides of step 3 again, from an updated `main`, and compare them with the plan and the queues. A standard can change after the
     yes. When a test or a limit differs with no reason in the plan, stop, correct the plan and send a short card.
   - Prepare the worktree and start the linked session, which sets the status `running` before its first queue
     ([parameters](../../../AGENTS.md#long-work-on-the-rig-a-desktop-session-on-the-rig-not-a-headless-agent)) with [brief.md](brief.md).
   - Read the smoke result before you tell the user that the campaign runs.

For an older plan, do steps 1 to 3 again: versions, rules and baselines can be newer than the plan. When the plan records the yes of the
user to this design and these steps change nothing in it, go to step 5. A newer rule of the repository that touches the plan is a change.
Then send a short card: the question, the changes, the parts that they touch, the [table of the stages](#the-table-of-the-stages), the
time and what needs a yes. Link the plan for the rest.

While a card waits for its answer, nothing starts on the rig, also not a download that the user approved before.

## Questions of the critique

- Does the test answer the question of the user, or an easier one?
- Is the baseline comparable? List each difference: engine version, macOS, pack, sampling, effort, grader, context, date.
- Does a stored result already answer a part? Then do not run that part.
- Is the limit larger than the difference between two runs of the same arm? Name the record of that noise.
- Can this number of questions or starts detect a difference of that size?
- What happens after each result? If every result leads to the same next step, the campaign is not needed.
- What is the cheapest run that can stop the campaign early?

## The design card

A message in the chat, in the language of the user, with these parts in this order:

| Part | Content |
|---|---|
| **Question** | One sentence |
| **Changes** | Each point where the design differs from the request, the idea or the older plan, with the reason. Write "none" when there is none |
| **Arms** | Table: model with its variant, pack, engine and version, effort, and "runs" or the link of the stored record |
| **Tests** | Table: test; its rule in the plan, the idea or the request; the present standard, with the link; what runs. One row for each test, also when the two are equal. Write "no standard" when the guides do not have the test |
| **Baseline** | Each setting that differs between the arms and is not the object of the test |
| **Settings** | Sampling, effort and engine flags, each with the source read today |
| **Stages** | The [numbered table](#the-table-of-the-stages) of all the stages |
| **Rule** | For each limit of the table: the reason, and the noise beside it with its record |
| **Time** | Total hours of rig, hours without the driver, and the record behind the estimate |
| **Out** | What the campaign does not measure |
| **Needs your yes** | Downloads in GB, installs, `sudo`, commit, push, the merge of the approval into `main` |

The last line is one question that names what the yes starts. Then end the turn.

### The table of the stages

**Every card of a campaign, a test or a benchmark has this table,** also the short card of an older plan and the card of a new stage.
It lists all the stages in the order of the run, from the preparation to the last test, with one row for each stage:

| # | Stage | What it does | What it finds out | Decision | Estimated time |
|---|---|---|---|---|---|
| 0 | Preparation | Writes the scripts, installs the engine, downloads the pack (GB) | — | **Goes on:** the hashes are right. **If not:** stops | Depends on the network |
| 1 | Speed | Measures 32K and 128K | Is the speed useful for daily work? | **Goes on:** 20 tok/s or more at 128K. **If not:** closes the campaign | 2 h |
| 2 | Quality | 25 very hard code problems | Does the model come near the driver? | **22 or more:** proposes the 100 problems. **20 or 21:** the user decides. **19 or less:** closes the campaign | 4 to 5 h |

- The rows above are an example. Write the table in the language of the user, and translate the headers.
- **What it finds out:** one question, which the limit in "Decision" answers. Only the preparation has "—". Another stage with no question of
  its own is a candidate to remove.
- **Decision:** the limit, and what happens after each result: goes on, stops and asks the user, or closes the campaign. The last stage has
  the next step for each result.
- **Estimated time:** each stage has its own time. When no record supports it, say that it is a guess. When the time is not known, say what
  it depends on.
- Keep the cells short. The noise and the reason of a limit go in "Rule".
- When an answer of the user changes a stage, send the whole table again, not only the row that changed.

## Excuses

| Excuse | Reality |
|---|---|
| "The user already said to run it" | The user ordered a test, not these arms and this rule. The card takes one reply |
| "The user is busy, so I send a note with the launch" | A note that does not wait is not an approval |
| "The rule is the one of an older campaign" | The user approved it for that campaign. Show it again |
| "The plan already has the tests and their limits" | The plan has a copy of the day when it was written. The standard can be newer |
| "The run is short and changes no slot" | The driver stops, and a wrong design runs twice |
| "The battery of the idea is not ready, so I changed it" | That is a new design. It goes in "Changes" |
| "The plan has the words of the user, so the status can wait" | The pages read the status on `main`, not the plan. They ask the user for an approval that the user gave |
| "I ask about the large part and start the small part" | The small part needs the same yes |

## After the start

- **A limit does not change after the first result.** When the user changes it, the summary gives both verdicts: with the old limit and
  with the new one, and the date of the change.
- A new stage or arm after the start gets its own card, with the [table of the stages](#the-table-of-the-stages).
