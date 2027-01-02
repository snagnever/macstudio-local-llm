# Brief for the session on the rig

The session has none of your context. Replace each `<...>`, delete what does not apply, and leave no question open. Write numbers and
paths, not "see above".

```text
You run the campaign bench/<id> on this Mac Studio, in this worktree, on the branch <branch>.

READ FIRST: AGENTS.md ("Share the rig", "Official drivers"), bench/<id>/plan.md, tools/bench/README.md,
docs/standard-benchmarks.md, docs/rig-tests.md.

APPROVED BY THE USER on <date>: "<words of the user>". This covers <arms, downloads in GB, installs, hours without the driver>.
NOT APPROVED: <push, a new slot, a second round, sudo, ...>. For these, stop and ask.

STATE, checked at <time>: <commit; the model and port that run; free disk; engine versions on the rig; weights present or missing;
what was tested without the rig, and what was never tested>.

ORDER
1. rig status. If a campaign, a hold or another model than <slot> runs, stop and report.
2. <downloads and installs, with revision and SHA-256>
3. Compare each test and limit of the plan and the queues with docs/standard-benchmarks.md and docs/rig-tests.md. If one differs with no
   reason in the plan, stop and report: do not correct it alone. Then campaign.py ready <id>, and campaign.py status <id> running.
4. rig hold <id>. <If speed is measured: ~/rig-drivers/embed-service.sh stop>
5. Smoke: <command>. Go on only if <checks>.
6. <each queue: command, content, expected time>
7. <compare or decide command>. Apply the rule of the plan. Do not change a limit.
8. Give the rig back, with any result: rig release <id>, <~/rig-drivers/embed-service.sh>, rig load flashnext-concise. Check that it
   answers, and note the new process number.
9. results/summary.md, then the verdict in a note: rig note --campaign <id> "<text>". Then campaign.py close, rig save <id>. Commit in this
   branch.

DECIDE ALONE: <a script error of the campaign, one repeat of a line that failed for an external cause, ...>. Write it in the summary.

STOP, give the rig back and report when: the smoke fails for a cause that a campaign script cannot correct; the same line fails twice;
swap grows by more than 2 GB; wired memory goes over 118 GB; free disk goes below 150 GB; the driver does not come back.

A PAUSE IS NOT A FAILURE: after rig pause, leave the queue, the hold and the model of the person as they are, and wait. Only the user
asks for rig resume. Send one note with the results so far, from the files that exist: run no model and no test for it.

NOTES FOR THE LIVE PAGE: rig note "<text>", after the first queue starts, after each failure or decision, in a pause for a person, at the
end of each queue, and with the verdict before campaign.py close. In a pause, give the results so far with the number of answers or tests
behind them, and name no winner. At most 280 characters, in English, for a person who does not know the project. Name the model or the
engine, and write no "I", no path and no name of a person. A note that fails does not stop the campaign.

POINT AT THE PAGE: give a note a place with --at, before the text, each time that there is one. rig note --targets lists what the page
shows now, with the target of each element. Use part:track at the start, part:timer in a long pause between two tests, phase:<id> for a
failure, a decision, the end of a queue or the verdict, part:test in a pause of a quality test. During a test of more than 30 minutes,
send 1 to 3 notes about something that a person can see: question:12 for an empty, cut or surprising answer, chart:writing@23 for a
change of speed or memory (the minute of the test). At least 10 minutes between two, and none when nothing is worth a look. Read only
files for it. Say a cause only when a file shows it. The text must be clear without the cursor. Rules: docs/rig-operations.md, "The notes
of the agent".

LIMITS: only this worktree. No push and no pull request. Change nothing in ~/rig-drivers/. Raw logs stay in logs/. The repository is
public: no key, no password, no e-mail address and no tailnet name.

DONE: <results committed, verdict, campaign closed, driver ready>.

FINAL REPORT, in <language>: the verdict and its numbers with the statistic; what failed or ran again; what was not checked; the commit;
the state of the rig.
```
