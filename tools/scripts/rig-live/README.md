# Live page of the campaigns

A web page that shows the campaign that runs on the rig: <http://mac-studio:4003/>. It shows the steps, the
requests in the engine, the speeds, the memory and the results of the step. It also plays the recording of a finished step.

The page needs no key on the local network and on the tailnet. People outside of them open it with [a link of their own](#share-the-page).
It only reads: it starts nothing and stops nothing.

**Do not open the page on the Mac Studio during a measurement.** A browser uses the GPU that the campaign measures. A page that is
opened there shows a warning and does not animate, but the browser still draws it.

## What it shows

- **Now:** the page opens the campaign that runs. Between two steps, the lines below the title name the next step.
- **For a person who got a link,** the top of the page says what it is. The title is the question of the campaign in plain words. The
  line below it says the state (it runs, it waits for its next test, or it is finished) and what the campaign does. The button **"?"**
  opens a help with the words of the page. A word with a dotted line, such as LiveCodeBench, explains itself with a click. The words of the
  campaign come from its `campaign.yaml`. See [The words of a campaign](#the-words-of-a-campaign).
- **The title of the test and the two lines below it** say what the model does now, the phase, and the time and the number of answers. They have a reserved
  height, so the page below does not move when their words change. Between two requests, the title keeps the model: "... has no large request now".
  A quality test with live text can take some seconds to send its first question. Until then, the title is "... is ready. The test prepares its first
  question", or "its next question" when the test goes on and has answers.
- **The band at the top** says "Live" or "Recording of <date>", the short name of the campaign, and the phase of now with a small part for
  each phase. A click on the phase goes to the list of the phases. The band is blue when the campaign runs, dark for a recording and plain when
  nothing runs or the data stops. It goes away with the scroll. "Go to live" shows only in a recording or on another campaign. When nothing runs,
  "All Benchmark Campaigns" is there and opens the list.
- **Above the question** the page says "Current Campaign", or "Finished Campaign" after its end.
- **The contents** are at the left on a screen of 1,100 px or more. On a smaller one, the button "Contents" in the corner opens them. Each line
  has its value of now, such as "Question 61 of 100", and the part on the screen is marked. A click also opens a closed part.
- **The order of the page:** what the model does now, the charts, the phases, the result, the questions, the measurements, the recordings, the
  notes of the agent, the pauses for a person, the technical details and the other campaigns. The last five are closed until a click opens them. The phases come after the charts because the band
  already has the phase of now. When the campaign ends, the phases and then the result are first. A recording keeps the order of a live test. `arrange()`
  in `index.html` has these rules.
- **A pause between two tests** has a part of its own, in place of the test that ended: what just finished, a countdown, and what comes next. The queue
  waits 2 min between two tests, and 12 min before a new phase, so that the chip is cool. A campaign can set other times, and the page says that
  a pause is longer only when it has more than 2 min. When the time is over and the chip is still too warm, the
  page shows its temperature in place of the countdown. The names are the titles of the lines of the queue, so [give each line one](../../bench/README.md#a-pause-between-two-tests).
  - **Above the bars** of the test that ended and of the pause, the gray area is the power of the whole Mac, and the wine line is the temperature of the chip. The
    line gets paler when the chip cools. They have no scale: the value is beside the end of each one, and the heights of the two do not compare. The
    dashed line is the temperature below which the next test starts. A value older than 15 s is not shown.
  - **"with 17 Wh"** is the energy of the whole Mac during the test. It is not there when the sensors cover less than 90% of the test.
  - **With no sensors,** the pause has only its bars.
- **When a person uses the rig** (`rig pause`), the page says it at each step. A request that still waits is a sentence below the title, with what it waits for:
  the answer or the test. During the pause the band says "Paused", the phase has the sign of a pause, and the test that waits is not a failed test.
  "Pauses for a Person" lists all of them, with the time of the request, the start and how long each one took. It is in the recordings too. A queue with tools from
  before 2026-12-31 shows the request and the pause, and has no list.
- **The agent that runs the campaign** has a face in the right corner of the screen: a Mac Studio, the same one for every agent. It shows the notes that the
  agent writes with [`rig note`](../../../docs/rig-operations.md#the-notes-of-the-agent). With no note, there is no face. On a screen below 1,100 px the face is in the left
  corner, because the button "Contents" is at the right.
  - **A new note** opens a balloon beside the face: three dots, and then the words one by one. It closes after 20 s, and it stays open while the pointer or the
    keyboard is on it. When two notes come together, it shows only the last one. A note older than 10 minutes opens no balloon.
  - **A note with a place** (`rig note --at`) points at it. The face calls, and the cursor of the agent leaves it and goes to the question, the point of a chart, the
    phase or the part. There it draws a line by hand around the place, and the balloon opens beside it. After 20 s, with the cross or with Escape, the cursor goes back.
    - **The page does not scroll by itself.** When the place is outside of the screen, the cursor waits at the edge on its side, and the balloon has the button
      "Show me". It waits at the title of the part when a filter, a closed list or the view of the phases hides the place. "Show me" opens only what hides it.
    - **When the page does not have the place,** the note opens beside the face. This happens with a test that ended or started again, with a point of a chart that
      has no value, and in the pause between two tests. A new note with another place moves the cursor from place to place.
    - **"Show on the page"** in the conversation points again at the place of the last note, when the page still has it.
    - **With less motion,** and on the Mac Studio itself, the mark, the cursor and the balloon are there at once.
    - A recording does not point.
  - **A number on the face** counts the notes that came since the page opened and that the person did not open.
  - **A click on the face** opens all the notes: the last one in large letters, and the older ones in balloons below it. The same button, the cross and Escape
    close them. On a phone they are a sheet over the page. "Notes from Claude", a closed part of the page, has the same notes with the phase of each one.
  - **A quote above the words of each note,** with a bar at its side, has the test that ran when the agent wrote it, or the last one before it. When the last test of
    a phase had finished, the quote has the whole phase. "failed" or "stopped" comes after the name of a test that did not finish well.
  - **The result of that test** is below its name, in the words of the phases: the right answers, the speeds with their verdict, or the number of measurements,
    with the time. It is the final result, also when the test ended after the note. A test that still runs says how far it is now.
  - **Indigo and "Live"** say that the note is less than 60 s old. An older balloon has only a tint.
  - **The page knows the agent only by its notes.** It does not say that the agent works now: the time is the time of the last note. The green light is a part of
    the drawing of the Mac Studio, and it pulses only while a note comes in.
  - **After the end of the campaign and in a recording** there is no face. The list stays on the page, with all the notes of the campaign.
  - **The label is the program that the agent runs in,** not its model. Claude, Codex, Qwen and OpenCode have a logo. Another name is only text. To add an agent, add
    its variable to `AGENTS` in `rig.py`, and its logo and its name to `agent.js`. The logos are trademarks of their companies, only to say who writes.
  - **A visitor with a link reads the notes too.**
- **The three charts** are what matters most for a model: the reading speed, the writing speed and the memory in use. They do not depend on the sensors.
  - **Sushi reads a prompt in blocks** of up to 16,384 tokens, and tells nothing until a block ends. At about 680 tokens/s, the progress moves every 24 s, and it
    is 0 until the end of the first block. The reading speed has one value for each block, with the time that the engine measured. The line goes from one
    value to the next, and between them the page says "last".
  - **The last block of Sushi** has its speed at the first sample of the answer: the age of the request without its time of writing. When another request wrote
    since the sample before, that time is not known. The speed is then the mean of the whole prompt, and it shows at the end of the answer.
- **"The Mac now"** is a row of low gray charts below them, with the [sensors of the queue](../../bench/README.md#a-pause-between-two-tests) for the last
  10 minutes: the temperature of the chip, the power of the GPU, the use of the GPU, and the read and write speeds of the SSD. They have no scale: the value is
  beside the name. A time of more than 20 s with no value is a gap in the line.
  - **The button at its right** chooses the sensors. The use of the CPU is off at first. The browser keeps the choice.
  - **The chart of the SSD has two lines,** gray for the reads (R) and brown for the writes (W). Its top is the highest of the two speeds in the 10 minutes, and at least
    100 MB/s. A model that loads can read 100 times as fast as a test, so a fixed top would hide one of them. After a load, the line of a test is low until the load leaves the 10 minutes. What the speeds count is in
    [the sensors of the queue](../../bench/README.md#a-pause-between-two-tests). A queue that started with older tools has no SSD on the page.
  - **It has few words.** A note comes below a chart only when something is not normal: a value older than 15 s is gray, with its age.
  - **In a pause** it stays on the page, between two tests and also when a person uses the rig. Between two tests, the charts of the pause above it
    show the power of the whole Mac, and this part shows the power of the GPU.
  - **In a recording** its title is "The Mac", and the 10 minutes end at the time of the player. A test from before 2026-12-31 has no sensors in its recording,
    unless their file is still in the worktree.
  - **A sensor with no data is not on the page.** With no sensor (`--no-sensors` or older tools), the part is not there. To add a sensor, add its value at the
    end of `sensors_of()` in `reader.py` and a line in `SENSORS` of `pause.js`. With `lines`, a sensor has two values on one chart.
- **The pointer on a chart** shows the same time on all of them, the three charts and the sensors: a column of small dots and a dot on the value. What
  comes after that time is pale. The chart below the pointer has the time in the test. The value beside each title is the one of that time, or "–" when there
  was nothing to measure.
  - **From one of the three charts,** the sensors show the 10 minutes around that time, and a line on the axis of the three charts marks them. A live page has only
    the last minutes of the sensors, so it asks for the others at the first use (`/api/sensors`).
  - **From a sensor,** its 10 minutes do not move.
  - **The title and the value of a chart keep their height** with any value. A chart of 270 px or less has the value below the title. If the height
    changed, the chart would move away from the pointer and back, and flicker.
  - **After 30 s with no movement** of the pointer, the charts show what happens now again.
- **An engine with no live progress,** such as oMLX, shows the parts of the test: the ones that ended with their speeds, the one of now with its time, and the next ones.
  A test with types of text (`decode_probe.py`) has too many parts for that. Its charts then come from the records: a line for the time
  of each new prompt, and the writing speed at the end of each answer. An answer shows only after its end.
- **A step with no model server,** such as a program of an engine that compares predictions, has no speeds. The page shows one chart, the memory of the Mac from
  the [sensors of the queue](../../bench/README.md#a-pause-between-two-tests), and says that there is no result that it can read. Only
  [`with_server.py`](../../bench/with_server.py) gives the speeds and the records to the page.
  - **The runs of `decode-profile` are one exception.** The service finds them in `results/*.jsonl` of the campaign: the records with `record_type` `profile`
    whose `wall_end` is in the time of the step. The script writes each one when its run ends, and then the page shows it.
  - **"Time of one writing step"** has a dot for each writing step of a run, a black line for the mean, and the numbers: the mean time, the change against
    the reference, and the same result in tokens/s. The dots are the GPU time of each step. The mean is the time by the clock, `wall_ms`, which a campaign uses to decide.
    Above the dots, the page says what a step is and what each mark is. Below them, it says what the numbers do not say: the number of runs, the fixed number of
    tokens, and a scale that does not start at zero. Buttons choose the number of tokens in each step.
  - **The fields of a record** that the page reads:

    | Field | Content | Without it |
    |---|---|---|
    | `rows`, `wall_ms`, `wall_end`, `error` | the tokens that the model checks in a step, the mean time of a step, the end of the run, and its failure or `null` | the run has no number |
    | `steps_ms` | the GPU time of each step, in the order of the output of `decode-profile` (`fused gpu ms in order`), at most 512 | only the table of "Measurements", with the means |
    | `name` | the name of the side. A code means nothing to a reader | `pack` and `arm` |
    | `group` | what the sides of one comparison share, such as the quantized pack | one list with no title |
    | `reference` | `true` in the runs of the side that the others are compared with, in each `group` | no change in % |
    | `tokens_per_cycle`, `context` | the tokens that a step kept on average, and the length of the prompt | no speed, or no length |

  - **The run in progress** comes from `state.py part` with one `--key`: the `plan` has the name of each run, `current` the one that runs and `done` how many ended.
  - **Each step has its own table.** The page does not compare the rounds of a phase.
  - **A step that compares predictions is the other exception.** It answers how far each change of an engine moves the predictions of the model. The service finds
    its records in the same way, with `record_type` `predictions`. "How far each change moves the predictions" has a bar for each run: the mean distance (KL divergence)
    as a multiple of the noise, which is the distance of the engine with no change. A line shows the limit of the campaign, and a sentence says which changes are in it.
    It is not a test of quality, and the page says so. The fields of a record:

    | Field | Content | Without it |
    |---|---|---|
    | `kl`, `wall_end`, `error` | the mean distance from the engine with no change, the end of the run, and its failure or `null` | the run has no number |
    | `noise` | `true` in the run of the engine with no change that gives the noise, one for each `group` | only the table of "Measurements", with the distances |
    | `limit` | the limit of the campaign, as a multiple of the noise, such as `2.0` | no line, and no sentence about the limit |
    | `same_first_choice`, `positions` | the share of the places where the most probable token is the same, from 0 to 1, and the number of places | no "Same first choice" |
    | `name`, `group` | as for `decode-profile` | `pack` and `arm`, or one list with no title |

    Before the first record, the script announces its runs with `state.py part --key predictions`. The `plan` has at most 24 names, equal to the `name` of the records, and
    the page shows a row for each one. A `current` that is not in the `plan` is the run that the others are compared with. A run of an earlier try of the step does not show.
- **"Result so far"** is a table that compares the models that answered the same questions, while the campaign runs. The tests that did not start are below it.
  The speed tests are there too: a bar for each side, a dot for each start of the engine, and what the numbers say ([how](#how-the-speed-tests-are-compared)).
- **"Final Result"** is the last phase of a campaign. It waits while the campaign runs. When the campaign is finished, the page opens on it: the result comes
  right after the phases, on a green strip, in place of the last test. A click on another phase plays its recording, and a click on "Final Result" comes back.
  A finished campaign with no result has no such phase. The phase has these parts:

  | Part | Content |
  |---|---|
  | "Conclusion" | what the campaign found, in the words of its `plain_result`. A campaign without one starts with the summary |
  | The summary | for each test, the better model in quality (right answers), speed (tokens each second), time (for each answer) and cost (the energy for 100 right answers, or the API price when the energy was not measured), how much better it is, and a bar for each model. The page names a better model only when the difference is likely real. When the `plain_result` has numbers (`tests`), they take this place |
  | "All the numbers" | each measure of each test: the first model at the left, the other one at the right, and a bar that grows to the side of the better one. The last column says how many times better it is. With three models or more, there is a table for each one against the first model |
  | "This Mac or the API" | for each model, the electricity of 100 right answers on this Mac beside the price of the same tokens from a provider. The field below it changes the [price of the energy](#the-price-of-the-energy) |
  | "A closer look" | for the test that the buttons choose: what 100 right answers cost, with the part of the wrong answers, which questions each model gets right, how many answers are right with a time limit or for a budget, and the tokens of each answer |
  | "Technical Analysis" | closed until a click opens it: each ratio with its 95% interval, the same question in the two models, the speed against the length, the McNemar tests, the spread, the totals and the method |

  See [How the result is calculated](#how-the-result-is-calculated), [How the tokens and the speed are calculated](#how-the-tokens-and-the-speed-are-calculated)
  and [How the cost is calculated](#how-the-cost-is-calculated).
- **"Technical Details"** has the computer, the engine and how it works, and a table with the weights of each model.
  See [Where the technical details come from](#where-the-technical-details-come-from).
- **"Other Benchmark Campaigns"** has the 5 latest campaigns that finished. A campaign with recordings opens here, and another one opens in the
  campaign tracker.
- **"All Benchmark Campaigns"**, at the end of that part, opens a list with three groups. "Now" has the campaign that runs and the ones that wait
  for their next test. "Next" has the campaigns that did not start: the number is the order of the list `next` in
  [`bench/backlog.yaml`](../../../bench/backlog.yaml), and a campaign with a gray circle is not in that list. At the right, "Ready to start" marks an approved campaign with nothing missing in its files.
  The other rows say what the campaign needs ([how it is calculated](../../../.claude/skills/campaign-manifest/SKILL.md#readiness)). "Finished" has all the finished ones.
  "Watch 3 recordings" marks a campaign that has recordings, and a click opens it. When there is only one recording, the click plays it.
- **The colors of the models** in the result are blue, pink, olive, violet and ochre, in the order of the queue. A model
  has the same color in the whole page, and its name is always beside it. After the fifth model, the bars are gray. When the sides of a `plain_result`
  are not models, such as two versions of an engine, they have these colors in their own order.
- **The other colors:** steel blue is the live step and a right answer. Graphite (almost white in the dark theme) is a wrong answer in the bar of a phase.
  Green is a phase that ended with no error, and a right answer in the check of the answer. Red is a phase or a step that failed, and a wrong answer in
  the list of the questions and in the check. The stages of a question have their own mark and color:

  | Stage | Mark | Color | Also in this color |
  |---|---|---|---|
  | Read | square | blue | the mark on the question, and the chart "Reading speed" |
  | Thinking | open dot | teal | the new words of the thinking |
  | Answer | full dot | orange | the new words of the answer, and the chart "Writing speed", which measures the thinking and the answer together |
  | Check | upright bar | steel blue | the bar of the tests that ran |

  The shape is different too, because some people do not see the difference between blue and teal. When the page does not know the thinking of a
  request, all of its dots are full, and the legend says "Written" in place of "Answer".
- **The model that runs** is in the title of the live part, with its LoRA, also while it loads. "Model details", at the right of the line below,
  opens the rest: the original model, the weights, the draft model, the files, the engine, the thinking effort and the memory.
  When nothing runs, the button says "Last model: details". See [Where the model comes from](#where-the-model-comes-from).
- **The sides of the campaign** are a line of small text below its question, with the colors of the result, also before they run. The side that
  has the model and the engine of now has a bold name and "running now". When the phase tests another model, a line says it.
  "Compare" shows the values that are different, and below them the equal ones. They come from [`compares`](#the-words-of-a-campaign).
- **The phases** are in the order of the queue, with their number: the title says how many are done. A phase has a sign, its name, a bar and its
  results in words, and each view shows a part of them. The bar is the same with one step or with more: it is the sum of the steps. A step with no
  phase is an item of its own, and the title says "Steps" when the campaign has no phases. The title of an item has its state and its numbers in
  words.

  | Sign of the phase | Meaning |
  |---|---|
  | green disc with a check | the phase ended with no error |
  | red disc with a cross | its last step failed or was interrupted |
  | blue light | the phase that runs |
  | black disc with an eye, and a gray area | the recording on the page |
  | empty circle and a gray name | the phase did not start. The title says "In the queue", or "Planned" for a queue file that did not start: it can change, or never run |

- **The bar of a quality test** has the right answers in blue, the wrong ones in graphite and the questions with no answer with stripes. A question
  has no answer when its request failed, or when the model reached the token limit before the first text of the answer. When the test ended, the
  questions that it did not reach count there too. A gray part has no grade, or no result yet.
  tool-eval-bench writes its records only at its end, so the page reads the result and the texts of each scenario in the log of the line until then.
  A scenario that the server failed is wrong there, and the records of the end correct it.
  A slow light goes over the empty part of the live bar. The bar grows one time, and then the light is its only movement.
- **"62% done"**, above the bar of the live phase, is always visible, but not in the view "Cards". It counts the questions of all the steps of the
  phase, also of the steps that did not start. A phase with no quality test counts its steps. When the live step does not say how far it is, the label has its time.
- **A phase with measurements** has their number, and says how many failed. "1 step failed" is about the steps of a phase.
- **A phase that compares speeds** has the speed of each side in place of that number, such as "103 → 126 tokens/s" and below it "Agent turn so far, not
  clear yet". The title and the words for a screen reader have the same numbers with the names of the sides
  ([how](#the-speeds-in-the-phases)).
- **Six views of the phases.** The list "View" at the right of the title changes the view, and the browser keeps the choice. The numbers and the
  clicks are the same in all of them. The signs are the same too, but "Cards" draws them thin and without green or red.

  | View | What it shows |
  | --- | --- |
  | Scroll (the default) | all the phases with everything, in a row that moves to the side. It starts at the live phase, and two buttons say how many phases are at each side |
  | Groups | **Done:** a list with the name and the results of each phase that ended. With more than five, the earlier ones are one line with the sum of their results, and a click opens them. **Now:** the live phase, with its bar, and the recording on the page. **Next:** a list with the names of the phases that wait. With more than six, it shows five and a button |
  | Small groups | the same three groups, but **Done** has only a small bar and a number for each phase, with one green check for all of them. If a phase failed, that phase has its red sign, and the group has no check |
  | Cards | the earlier look of the page: a grid of names with no number for the phase. The thin bar is between the right answers and all the others, so "no answer" counts as wrong there. The last place of the row opens the phases that wait |
  | One row | all the phases in one row. The live phase and its neighbors are wide, and the others are narrow, with no name. The nearest ones are wide too when there is a place |
  | List | a line for each phase, with the bars one below the other. The earlier phases are one line with the sum of their results, and a click opens them. The later ones open in the same way |

  A narrow phase shows its name, its results and its time in a box, with the pointer or the keyboard focus. A touch screen has no pointer: use the
  list there to read the names. On a phone, the groups are one below the other, with "Now" first, and "One row" uses more than one row.
- **A click** on a phase plays its recordings. The pointer or the keyboard focus shows the play sign and the time of all of them. A touch screen
  always shows the play sign, with no time. A click on the live phase goes back to live. The live phase keeps its live numbers, also
  while the page shows an older recording of it.
- **The recordings of a phase** play one after the other. The player has a part for each one, as wide as its time, and a click on a part starts
  there. At the end of the last one, "Play" starts the phase again. "Back" of the browser leaves the phase.
- **"Recordings of this Campaign"** is a list of links with the model, the test, the date and the time, the newest first. In a recording, it also
  has the way back to the live step. The page leaves out the words that only the people of the campaign know: "(slot 1/c)" and "the other arm".
- **A recording that opens** says "Opening the recording", with its phase and its time. The campaign stays on the page, the parts of the step are
  empty, and the player waits. When the rig does not answer, the page says it and has "Try again". The next recording of a phase opens 15 s before
  the end of the one that plays, so the phase goes on with no wait.
- **The connection.** Until the first data comes, the page has only a drawing of the Mac Studio and the screen, with "Connecting to the Mac Studio".
  A connection that opens in less than about 0.3 s does not show it. When the page has no data after 5 s, or when the connection fails, it gives
  "Try again" and other places to look: the campaign tracker, the reports and, on the network of the owner, the model panel. A visitor with a link
  does not get the link to the panel.
  - The page tries again by itself after 3, 5, 10 and 20 s, and then each 30 s. It shows the time to the next try. It also tries at once when the
    network of the device comes back. An attempt with no answer fails after 15 s, because a Mac that is off gives no error.
  - The title says what is wrong: the Mac Studio does not answer, this device is offline, too many pages are open, or the link of a visitor does
    not work any more. For the last one the page does not try again.
  - When the page already has data, it keeps them, gray, below "Reconnecting". The button and the links come at the second failure, so a short cut does
    not move the page.
  - The rig serves the page. When the rig is off, a new visit gets the error of the browser and not this screen.
- **Recording:** it plays at the real speed, or at 10, 30 or 120 times it. During a recording, the page asks for the state of the campaign each
  15 s, so the phases show when the live step ends or another one starts.
- **Animation:** the page is 1.4 samples behind the engine (7 s with Splash), so it moves between two real samples. It does not guess: when the
  samples stop, the movement stops, and the page says for how long.
  The live text is the one exception. It comes earlier than the samples, and the squares, the dots and the numbers of its question go with the text.
- **The tokens of the live text:** the text has characters, and the engine tells the tokens only at each sample. At a sample, the page has the right
  number for the text until there. After it, the page estimates: the new characters, times the tokens for each character of this question (0.27 before the
  first sample). A `≈` before a number says that it is an estimate. It goes away when the record of the question brings the exact number. An estimate that
  is too high stops the dots until the model gets there, so no dot goes out before that. In 56 questions of LiveCodeBench, with a sample
  each 5 s, the estimate was wrong by 55 tokens (median) and 184 tokens (95th percentile) when the next sample came.
- **What is new comes from below,** fast at first, and stops slowly (0.56 s, the curve of the digits of OpenCode). `motion.js` has the curve and the times:
  - A square of the prompt turns blue when the model has read all of it: four frames of a film go through it, and the last one is blue. A light goes
    around the square that it reads now.
  - The front of an answer is like a comet: each dot grows when it comes, the last 16 columns are thick and have a stronger color, and they get thin toward
    the older dots. When the model stops, all the dots go to the same size. The number of tokens of a dot does not change this.
  - The digits of the token numbers roll like a counter, with a new value each half second. The text in the page always has the exact value. The word of the
    state rolls too, for example from "Reading" to "Writing".
  - The live text rolls up to a new line. A way that is longer than the box is a jump.
  - Nothing rolls when the system of the reader asks for less motion, nor on the Mac Studio.
- **What a person opens or reaches moves too** (`enter.js`, with the styles in `index.html`):
  - A bar of the phases, of the result or of the costs grows from its start, in 0.85 s, when a person sees it. Its number rolls from zero at the same time.
    Each bar does it one time on a screen: new data does not repeat it, and another screen starts again.
  - The speeds, the memory and the sensors roll from the old value to the new one. A value that changes again in less than 0.56 s, or that follows the
    pointer, is there at once.
  - The help, the small boxes, the drawers, the player and another screen come with a short movement. A new screen starts at its top. The contents have one
    mark that goes to the part on the screen.
  - Only `transform` and `opacity` change, so the browser calculates no new layout. `test_no_movement_changes_the_layout` checks the styles.
  - Nothing of this moves with less motion, nor on the Mac Studio.
- **Questions:** a quality test has a list of its questions: the one that the model answers now, the next one, and each answer with
  its result, tokens and time. For a coding problem the list has the name and the level of the problem. Open a question to read it,
  the answer and the grade. When the test ran with the live text, the question also has its thinking, closed until a click opens it.
- **Live text:** when the campaign asks for it (`with_server.py --live-text`), the page shows the question of now, the thinking and
  the answer while the model writes them, about 2 s late. One line has four stages: Read, Thinking and Answer with their tokens, and Check. In
  LiveCodeBench, Check has the tests that ran, such as "12 of 44". In the other tests it has no count. Each stage has the mark that it draws, so this
  line is the legend too. A ring beats around the mark of the stage of now, and a pale mark is a stage that did not start. An engine with no progress for
  each request gives characters in place of tokens. At first, only the last lines of the text show: three on a low screen, and more on a high one.
  - A click on the line of the question expands it: the question is beside the text, and "Show all of the question" opens a long one.
  - "Pause to read" stops the text and the drawing, and opens all of the text. It works with the text expanded or not. "Follow again" goes back
    to now. The button shows with the pointer or the keyboard focus, and always on a touch screen.
  - The part of the question that the model has read gets a blue mark. New words come in one after the other: they appear slowly in the color of
    their stage and then get the color of the text.
  - A page that opens in the middle of a question gets the last 20,000 characters.
  - **In a recording** the text, its stages and its drawing come back as they were at the time of the player, when the test ran with the live text. The
    stage Check is not there: the list of the questions has the results. At 1× the text comes as the model wrote it. Faster, it has no slow entry, because all
    the text on the screen is new. "Pause to read" stops the player too, and "Follow again" or "Play" continues.
- **The check of the answer:** a program grades each answer, and one line below the live text shows the last result. It says whose result it is, "Right" in
  green or "Wrong" in red, the name of the question, and the reason in one sentence. For example: "Previous ✕ Wrong 97. Replace Test 33 of 44 gave another output."
  - "Current" is the question that the live text shows, and "Previous" is one before it. The line says "Last" without the live text, and for a
    newer question than the one that a person reads after "Pause to read".
  - During the check, the line says "Checking". In LiveCodeBench it also says "Test 12 of 44". In the other tests the grader does not count tests, and the
    line says "The result comes when the check ends." The result stays until the next check.
  - With the live text, the title at the top of the page says "Checking the answer to question 97", and then if it is right or wrong. It says no other
    result, and it changes when the next question starts.
  - A small arrow at the end of the line opens the details of a wrong answer: the input, the expected output, and what the program gave or its error. A program that took too long
    has no output and no error. A HumanEval program has only its error. A wrong value, in MATH or DROP, has the expected answer and the given one. A
    wrong option, a missing answer and an answer at the token limit have only the sentence.
  - The details show at most eight lines of each text. The browser keeps the choice to open them. A click on the name of the question opens it in the
    list, with more lines.
  - The line never gets a second row while the details are closed: a sentence that is too long ends with "…", and the arrow shows all of it. On a screen of less
    than 600 px, a right or wrong result has only its sign and the number of the question.
- **"Answers so far"** is below that line: the count of the right and the wrong answers, and a map with a mark for each question. Red is wrong, gray is right or
  not graded, an outline has no answer, black (almost white in the dark theme) is the question of now, and a pale one did not start. The pointer shows the name,
  and a click opens the question. The map is one row, as wide as the drawing of the tokens, and a screen of less than 900 px has 50 marks in a row. A test
  with more than 200 questions has only the count.
  - The counts, the map and the list wait until the tests came in on the page. They need the record of the question, so the line can show the result
    a little before them.
  - Only a live test with a grader has the line and the map. A probe, a tool loop and a test with no grades do not have it. tool-eval-bench has
    [its own drawing](#the-scenarios-of-tool-eval-bench).

  The page shows what it knows and does not guess a reason:

  | Data of the test | What the page shows |
  |---|---|
  | The live text and its check | the check while it runs, then the result with its reason |
  | No live text | the result with its reason, when the record of the question comes. The stages do not show |
  | The live text of an older `bench2.py`, with no check | "Checking" with no number, then the result when the record comes |
  | An older record, with no `grade_detail` | right or wrong, with the reason that the record has. It can have the number of the test, but not the input and the outputs |

  A recording has none of them. There, an open question in the list shows the result and the reason.
- <a id="the-scenarios-of-tool-eval-bench"></a>**The scenarios of tool-eval-bench** show in live and in a recording. The data of a scenario comes when it ends: the page does not
  show the turns of the scenario of now.
  - The first line is the scenario of now. Below it is the last one that ended, with its result and its cost.
  - **The path** has one box for each step: what the person asks, each tool with its input and its result in one line, the answer and the result. Tools that the
    model called in one turn are in one column. The length of a green line is the time of the model in that turn.
  - **The panel below the path** has what the test wants, what the model did and the goals. A click on a box shows its input, all that the tool gave and the thinking there. A
    second click brings the result back.
  - "Show the conversation" has the same steps as texts, in the place of the path and the panel. The browser keeps the choice.
  - A click on a box, on a mark of the map or on "Pause to read" holds that scenario. "Follow again" goes to the last one.
  - **The page keeps its height.** The path, the panel and the conversation have a fixed height with scroll inside, and a dim edge says that there is more text. The heights are
    `--path` and `--more` of `#scene` in `index.html`: with the 112 scenarios of a real test, about 80% of them need no scroll on a wide screen.
  - **"Scenarios so far"** has a mark for each scenario, by skill. Red is wrong, half red is right in part, an outline has no answer, black is the one of now and a pale one did not
    start. A scenario that is right in part counts as wrong in the counts, and gives 1 of its 2 points.
  - The list "Scenarios of this test" has the same texts for each scenario.
  - Two scenarios have a grader that can reject a right answer. The page says it beside their result. The list is `GRADER` in `scenarios.py`, and a test compares it with
    `INVALID` of `tool_eval_compare.py`.
  - The record of an older `tool_eval.py` has no times of the turns and does not say what the test wants. During the test, its log has only the results, and the texts come at the end.
- **The squares and the dots** are the tokens of a request. A blue square is a part of the prompt that the model has read, a pale one came from
  the cache, and a gray one is not read yet. A dot is what the model writes: open for the thinking, full for the answer. Below the drawing,
  the legend says how many tokens one square and one dot are: 64 to 1,024 for a square and 1 to 5,000 for a dot. The largest prompt of the step gives the size of a square. The
  thinking has its own dots when the record of the question has `reasoning_tokens`, also in a recording, or when the page had the live text of the
  request. A probe, a tool loop and a scenario of tool-eval-bench do not have it. With the live text, the drawing is above the text and only of the question of now, and
  the pointer on it shows how many tokens a square and a dot are.
  The dots fill a strip of a fixed height from the left. In a recording, it has room for the longest answer of the
  step. Live, it has room for the median answer, so an answer of the usual length fills most of it. When the live answer is longer, a
  dot becomes more tokens and the strip gets narrower slowly. After three answers, a black line marks the median answer of the test so far. In
  a step with no test, it is the median of the drawn requests that ended. The page says when the answer of now has two times the median or more.
- **The length of an answer that ended between two samples** comes from the counter of the engine. When two requests or more ended between the two samples,
  the counter does not tell the part of each one. The page then says "at least N tokens written", or "answer not measured" when the last sample had
  no token, until a record gives the exact number. These answers are not in the median of the step.
- **The light beside "Live":** a blue ring leaves it while the campaign runs and new data comes. It is gray and does not move when the
  connection is lost or the samples stop. The light and the bars do not move when the system of the reader asks for less motion, nor on the Mac Studio.
- **State of a question:** a blue check is a right answer, a red cross is a wrong one, and a light that blinks is the question that the
  model answers now. The other states have a word at the right of the row. The light does not blink when the system of the reader
  asks for less motion, nor on the Mac Studio. "Wrong" above the list shows only the wrong answers and the questions with no answer.
  "No answer" is a question that reached the token limit before the first text of its answer.
- **Format of a question:** the page draws the formulas, the markdown and the colors of Python code, and marks the option that the
  model chose and the right one. "Raw text" shows the text that the test has: look at it when a formula looks wrong. A formula that
  the page cannot draw stays as text.
- **Small requests:** the page draws a request when its prompt has 2,000 tokens or its answer has 200. It only counts the others.

It shows the steps only of the campaigns that write the [run index](../../bench/README.md#the-run-index), `logs/state.json`. For a campaign that ran
before the index existed, [`index_past.py`](../../bench/README.md#the-index-of-an-old-campaign) writes it from the logs. Splash and Sushi give the
progress of each request, when the campaign starts `with_server.py` with their status page: `--status-path /status` for Splash, and
`--status-path /metrics.json` for Sushi (2.0.0 was tested). For another engine, the page shows the steps, the memory and the results, and says that there is no live
progress. The live text works with oMLX too. To add an engine, write a function beside `sushi_of()` in `reader.py` that gives the same fields as `sample_of()`.

It shows the texts of a quality test, whose questions are public, and with the live text also the thinking of the model. Every person
who can open the page can read them. It does not show the texts of other prompts and answers, or a campaign without a run index. It takes the
folders out of an error and of a grade. The input, the expected output and the output of the program keep a path, because it is data of the question.

### The words of a campaign

| Field of `campaign.yaml` | On the page | Without it |
|---|---|---|
| `plain_question`, at most 140 characters | the title, and the line of the campaign in the lists | the long title |
| `about`, at most 300 characters | the text below the title | only the state shows |
| `short_title`, at most 40 characters | the name in the band and in the lists | the long title |
| `compares` | the sides at the top: "Competing models", or "Competing engines" when all of them have the same model | the models that ran, with no title, when there are two or more |
| `plain_result` | the "Conclusion" at the start of the "Final Result" (`answer`, at most 240 characters) and a small text below it (`conditions`). With `tests`, also the numbers of each side, in place of the summary | no conclusion: the page only compares the models by itself, or has no "Final Result" |

A campaign of the rig cannot close as `done` without `plain_question` and `plain_result.answer`. Write them for a person who does not know the project:

- **Name what you compare:** each model by its name, the quantization, and each engine with its version. Never write "our model", "the driver" or
  "two programs". A text that could describe another campaign is too general.
- **Say what is the same, what is different and what the test looks at.**
- **Write about the models and the engines as the objects of a study.** They are the subjects of the sentences: "The same model runs on two engines".
  Do not write "I", "my default" or "I want to see" ([the rule for all texts](../../../AGENTS.md#text-for-readers-models-and-engines-are-the-objects-of-study)).
- **Write "engine"** for the program that runs a model, as the page does. Do not change to "runtime" in the same text.
- **Leave out** the slots, the arms and the names of the repositories.
- **Do not repeat the first sentence of the page.** It writes "We are running a Benchmark Campaign on a Mac Studio" before `about`.

The first three are on one line of the file, because the
service has no YAML library. The service reads the worktree that ran the campaign first, and then the published list. So the words can
come after the start of the campaign, with a merge.

`plain_result` comes from the published list. Before the merge, it comes from `reports/campaigns.json` in the worktree, when the manifest there is closed.
`campaign.py close` writes that file. After an edit of `plain_result` by hand, run `uv run tools/campaigns/build.py` in the worktree, or the page
does not show the edit before the merge.

A campaign is finished when its worktree or the published list says `done`, `abandoned` or `superseded`. A campaign with no process and another status
waits for its next test.

A side of `compares` is the name of a slot in the catalog, such as `flashnext-concise`, or the served name of another model. Add the engine
when the sides run different ones: `compares: [flashnext-concise on splash-1.8.2, flashnext-concise on splash-1.9.2]`.

### Where the model comes from

`with_server.py` writes the command of the server in the run index before the server starts. The page takes from it the served name, the
engine with its version, the thinking effort, the LoRA and the draft model. The rest comes from the slot of that name in the catalog, when the
revision of the weights is the same. Other weights with the name of a slot do not get the data of the slot. No path of the command goes to the page.

A campaign with older tools has no command in its index. The page then uses the slot, and it does not know the version of the engine when the
campaign has two. It marks no side in a comparison of engines.

### How the result is calculated

The service finds the steps of two models that answered the same questions of the same test. It needs no setting.

- A round is one step of each model, in the order of the queue. It counts only the questions that both answered, so a round that runs is partial.
- The difference has the exact McNemar test of [`tools/bench/stats.py`](../../bench/stats.py): "Likely a real difference" is p < 0.05,
  "Not enough data" is fewer than 6 questions that only one side gets right, and "Statistical tie" is the rest.
- With two rounds or more, each round has its own p. The page says "The rounds do not agree" when their words are different.
- A round that only one model did shows how much a result changes by chance. A step that stopped, or a short trial, is not a round.
- A step with no model in the run index is not in the result. A step that starts again has no model until its engine is ready.
- The name of a model and its quantization come from its official slot. A model that is not in a slot has the title of its step, with no quantization.
- The thinking effort comes from the records, or from the official slot when they do not state it.
- A quality test does not compare two versions of one engine, because it finds the sides by their model. Write a `plain_result` with `tests` for them when
  the campaign ends. The [speed tests](#how-the-speed-tests-are-compared) have their own comparison.

### How the speed tests are compared

The service reads the records of `cache_probe.py` and `decode_probe.py` in each phase (`reader.speeds`). It needs no code and no setting of the campaign. The
statistics come from [`tools/bench/stats.py`](../../bench/stats.py).

| Measure | Value of one start of the engine | 95% interval |
|---|---|---|
| "Writing speed in an agent turn" | the median speed of the requests with a warm cache | `ratio_runs`: Welch, over the starts |
| "Time of an agent turn" | the median time to the first token of `tool_turn`, plus 512 tokens at that speed | the same |
| "Time to read a new prompt" | the median time to the first token of `cold` | the same |
| "Writing speed in N types of text" | the geometric mean of the speed of each type of text | `difference_paired`: a bootstrap of the types of text, on the logarithms |

- **A bar** is the geometric mean of the starts, so the bars and the ratio agree. The first side is the first one of the queue, and each other side is
  compared with it. When the campaign has a `plain_result`, the sides have the order of its `tests`, because the phases stay beside it.
- **What the page says of a difference:**

  | Words | When |
  |---|---|
  | "N% faster" | the interval does not have 1, and the means are 3% or more apart |
  | "No difference that matters" | the whole interval is below 3%, or the difference is likely real and smaller than 3% |
  | "Not clear yet" | the rest. In an earlier phase and in a campaign that ended, the words are "Not clear: can be chance" |
  | "One side measured" | the other sides have no start yet |

- **The page does not know the decision rule of the campaign,** so it does not say which side goes on.
- **Two starts make a measurement.** The agent turn of a phase is on the page only when one side has two starts of it at the same context, done or in the
  queue. One start alone does not tell its noise, so a smoke, with one start of each side, is not in the result. The types of text need only one start, because
  the interval comes from the texts. It needs 6 types.
- **A start counts when its step ended with no error.** A step that failed does not count, and its repetition does. A request with an error, an answer of less
  than 256 tokens in the types of text, and a record from before the start of the step are left out.
- **The names of the sides come from the titles of the queue:** `<side>: <what it measures>, start <N>`, such as
  "base configuration: agent turn at 128K, start 1", or `<side>, start <N>`. A context such as ", 32K" and a slot such as "(slot 1/c)" are not a part of the name. An
  arm with no title takes the name that it has in another phase. Without one, a side has the name of its model when each side has another model. If not, it is
  "Setup 1" or "Setup 2", in the order of the queue, and the page says that the campaign gave no names. The code of an arm is never on the page.
- **A step that waits or runs** shows its state beside the name of its side. This needs its title, with the start.
- **The last phase with a speed is open.** The phases before it have one line each, with the two writing speeds. "The numbers of each start" has all the values.
- **With a `plain_result`, the speeds are not in the result.** The words and the `tests` of the campaign take their place. A campaign that ended without one shows
  the speeds on the green strip.

#### The speeds in the phases

The phases show the same means as the result, from the same data and with the same rounding (`speed.inPhase`).

- **Which number:** the writing speed in an agent turn. A phase without it shows the writing speed in the types of text ("8 text types"). With more than one
  context, it is the largest one, and the title says it: the place has only one line for the note.
- **"so far"** says that the phase has steps left.
- **The note says how clear the difference is,** and never which side is faster, because the place has no names. It has no color.

  | Words of the phase | Words of the result |
  |---|---|
  | "clear difference" | "N% faster" |
  | "no real difference" | "No difference that matters" |
  | "not clear yet" | "Not clear yet" |
  | "not clear" | "Not clear: can be chance" |
  | "not all clear" | three or four sides whose words are different |

- **Three or four sides** have a list, such as "103, 126, 124 tokens/s". More than four do not fit.
- **The phase keeps its number of measurements** when a side has no speed yet, when no side has two starts (a smoke), and with more than four sides. A phase with
  a quality test keeps its right and wrong answers.
- **The speeds stay in the phases after the end,** also with a `plain_result`. A recording shows the speeds of the whole phase, not only the ones until its time.

### The corrected grades

When a grader had an error, grade the stored answers again and write them to `results/regraded/`, with the file name of the records in `results/`
([how for LiveCodeBench](../../../docs/standard-benchmarks.md)). The page then uses the corrected grade of each answer in the result, in the bar of the phase
and in the recording, and the last line of the result says so. A corrected grade that is older than the answer does not count, because the test ran again.

The details of a wrong answer stay only when the corrected grade has the same result, the same test and the same kind of error. If not, they can be false,
so the page shows only the reason of the corrected grade.

After the correction, run `rig save <campaign>` on the rig. The copy of the recordings then has the corrected grades too.

### How the tokens and the speed are calculated

The numbers come from the records of the quality tests: `completion_tokens`, `reasoning_tokens`, `prompt_tokens` and `elapsed_s`. The groups of steps are
the ones of the result, so a short trial does not count. A model that did a test alone has its numbers too, with no comparison.

- **The averages** count only the questions that every model of the test answered. A question that a model did in two rounds counts once, with its mean. A
  request that failed does not count.
- **The right answers** are the mean of the rounds. Each round is below the mean, such as "88 and 91 of 100".
- **"Tokens for each right answer"** and **"Time for each right answer"** divide all the tokens, or all the time, by the right answers. The wrong answers
  cost too, so these two measures join the quality and the cost.
- **The average speed** is the tokens written divided by `elapsed_s`, the time of the whole answer with the reading of the prompt. It is lower than the chart
  "Writing speed".
- **The ratio** of two models has a 95% interval, from `ratios_paired` in [`tools/bench/stats.py`](../../bench/stats.py): a bootstrap of the questions. It
  needs 6 questions. "Statistical tie" is an interval that has 1. For the right answers, the exact McNemar test decides, and the interval is only in
  "Technical Analysis".
- **The charts of single answers** show the first round of each model.
- **The totals** count every answer of these steps, so a model with two rounds has a larger total. The tokens read count each request, also the part that
  came from the cache.
- **What the records do not have:** `tool_eval.py` and DeepSWE do not separate the thinking, so their tests have no line for it. The time of a DeepSWE task
  also has the commands that the agent ran, so the page gives the time and no speed.
- A speed probe has no questions. Its numbers are in ["Result so far"](#how-the-speed-tests-are-compared), in "Measured in this step" and in the `plain_result`.

### How the cost is calculated

Both costs are for 100 right answers: the mean of the questions, multiplied by the questions and divided by the right answers. It is a rate, so it is valid for
a test with fewer questions. The wrong answers cost too.

"Energy for 100 right answers" is the energy of the whole Mac while it answered, in Wh, with its cost in US$ below it.

- **The energy of an answer** is `energy_wh` of its record ([how](../../bench/README.md#the-energy-of-each-answer)). It comes at the end of the test, so a test
  that runs has "At the end of the test". For `bench2.py`, the service takes it from `results/<name>.jsonl`, by the question and `wall_end`.
- **"Not measured"**: a common question of that model has no energy. This is so for each campaign that ran with tools older than 2026-12-30.
- **The sensors** of the Mac give the power, and nobody compared them with a meter at the wall socket. The energy includes what the Mac uses when it is idle.
- **It is valid for the engine and its version** that ran, not only for the model.

"API price for 100 right answers" says what the same tokens cost from a provider, in US$. It is a reference: it changes with the provider and the date, and it
does not measure this Mac.

- **The price of an answer** is `((read − cached) × read price + cached × cache price + written × write price) ÷ 1,000,000`. The thinking has the write price.
- **The prices** are in `api` of `catalog.models` in [`tools/reports/stacks.yaml`](../../reports/stacks.yaml), each one with its date. The page uses the last
  price until the last step of the campaign, or the first one when all are newer. So a new price does not change a campaign that ended after the first price.
- **"≈"** marks the price of other weights: a similar model (`similar: true`), or the base model of a fine-tune. **"at most"** marks a test with several
  requests for each question and no `cached_tokens` in its records, such as tool-eval-bench: the provider reads a part of the prompt from its cache.
- **"Reference price only"**: when one of two prices is of a similar model or "at most", the page does not say which model costs less.
- **"No price"**: the model is not an official slot, or its model has no `api`. **"No right answers"**: there is nothing to divide by.
- **"What 100 right answers cost"** has the total of the table, divided by the grade of each answer. **"Right answers for a budget"** adds up the first round of each
  model, in the order of the questions. Its two buttons choose the cost. A price "at most" is in neither chart, and a question with no energy or no price
  removes that cost from the second one.
- **"This Mac or the API"** divides the larger cost by the smaller one, and says which one is above. "About" and "At most" come from the marks of the price. It has no
  interval and names no winner: it is an account with two prices. It has only the electricity, and the price of the provider also pays for its computers. So it
  does not say when this Mac pays for itself. The provider can use another quantization, so the quality can be different too.

#### The price of the energy

The page changes Wh into US$. The records and the service have only Wh, so a new price changes all the campaigns at once, and no difference between two models.

- **For one browser:** write the price in the field "Energy price", in US$ for each kWh, and press Enter or leave the field. A comma is valid too. The browser keeps it
  (`usd-per-kwh`), and it goes to no other place. "Use the default" removes it.
- **For all:** change `usd_per_kwh` in `catalog.energy` of [`tools/reports/stacks.yaml`](../../reports/stacks.yaml), with its note. The page has it after the merge.
  It comes with each campaign, also with one that has no technical details.
  The words "without taxes" show when the note has them. The page does not follow the exchange rate.
- **With no price**, the page gives the energy in Wh only, and compares nothing with the API. With a price of zero, the budget is in Wh.
- The field shows only when a test on the page has its energy.

### Where the technical details come from

All of them come from [`tools/reports/stacks.yaml`](../../reports/stacks.yaml): the blocks `catalog.computer` and `catalog.engines`, and the pack of each
official slot. [`tools/campaigns/technical.py`](../../campaigns/technical.py) puts them in the published `campaigns.json`. The service joins them with the
engines in `runtimes` of the campaign and with the names that the server reported, such as `flashnext-concise`. A model that is not an official slot has no
column. The packs are the ones of today, and the page says so on a finished campaign.

### Where the recordings come from

The page reads a campaign in the worktree that ran it. The checkout of the service does not matter: `~/.local/state/rig-campaigns/<campaign>.json`
has the path of the worktree, and each start of a queue writes it. When two worktrees ran the same campaign, the page shows the last one.

When the worktree is gone, the page reads the copy in `~/.local/share/rig-recordings/<campaign>/`
([what it has](../../bench/README.md#the-recordings)). With neither, it does not show the campaign. A copy never counts as a campaign that runs.

### The recordings that were read before

The files of a step of 8 hours have 120 MB, and the service needs about 5 s on the rig to read them. It does this one time: then the data of the
recording is in `~/.cache/rig-live/`, about 140 KB for such a step. Only the user of the rig can read this folder, and you can delete it: the
service makes each file again.

- A file is used only when the size and the time of each file of the step, the start and the end of the step, `reader.py` and `scenarios.py` are the same as at
  the reading. A copy of the campaign has the same sizes and times, so its recordings do not need another reading.
- The names, the state and the results of the campaign are not in it. They are read each time.
- The file of the live text is not in it, and the service does not read it when a recording opens: it was half of the time. The page asks for the text
  in parts of about 200,000 characters (`/api/texts`), the part of now and the next one. The service finds a part in less than 0.1 s, also in a file of 9 MB.
- The service reads one recording at a time. A recording waits 30 s for the ones before it, and then the page says that the rig is busy. When the
  browser leaves, its reading ends. A stored recording does not wait.

### Where the other campaigns come from

The checkouts on the rig can be old, so the service reads the published list,
<https://snagnever.github.io/macstudio-local-llm/campaigns.json>. A change of a manifest shows on the page after its merge and the
publication of the site. The service reads the list only while a page is open, at most each 10 minutes, and sends nothing. When the
read fails, the last list stays, and the log has the error. A campaign that already ran on the rig leaves the list when the manifest of its
worktree says so, before the merge.

The planned steps come from the files `scripts/queue*.txt` of the worktree of the campaign, in the order of their names. The page shows them while the
campaign runs, or while its manifest there says `running`.

`server.py --catalog <address>` reads another list, and `--catalog ""` reads none.

## Install

On the rig, from a checkout, without `sudo`:

1. `bash tools/scripts/rig-live/install.sh --print` shows each action and changes nothing.
2. `bash tools/scripts/rig-live/install.sh`

It copies the program to `~/.local/opt/rig-live/` and starts the service `local.rig-live` of the user. The service starts at login. Run
the installer again to update: a merge does not change the page on the rig. `install.sh stop` stops the service and removes it from
the login; it keeps the files.

An update prepares the new files beside the installed ones, and only then stops the page. What the installer does after a failure:

| Failure | Result | Exit code |
|---|---|---|
| Before the stop of the page | the page continues, and its files do not change | 1, or 66 for a missing file |
| After the stop, or the installer is interrupted | the earlier files and the earlier service are back | 1 |
| The new version does not answer in 30 s | the same | 69 |
| After the stop, with no earlier version | the new files and the service are removed | 1 or 69 |

The last line of the output says if the earlier page runs again. A page that `install.sh stop` stopped before stays stopped.

- **Log:** `~/Library/Logs/rig-live.log`. It has the start, the end and the errors, and no line for each request.
- **Names:** the page answers to an IP address, `mac-studio`, `macstudio.local`, `localhost` and the names in
  `~/.config/rig-live/hosts`, one on each line. Another name gets "unknown host name". This stops a web page of another site that points
  its name at the rig. The installer writes the tailnet name in this file. A change of the file needs no restart.
- **Firewall:** the installer shows the state of the firewall of macOS and does not change it. When it is on, allow the program that
  `ps -o comm= -p $(pgrep -f rig-live/server.py)` shows: `/usr/bin/python3` only starts it.

## Share the page

A person outside of the tailnet opens the page with a link that has a key. The person needs no Tailscale and no account. Run the
commands on the rig, from a checkout:

| Command | Use |
|---|---|
| `python3 tools/scripts/rig-live/share.py add <name>` | make the link of one person, or show it again |
| `python3 tools/scripts/rig-live/share.py remove <name>` | cut the access of one person. The open pages of this person end in some seconds |
| `python3 tools/scripts/rig-live/share.py on` | open the page to the internet with [Tailscale Funnel](https://tailscale.com/kb/1223/funnel). It stays on after a restart |
| `python3 tools/scripts/rig-live/share.py off` | close it. The links stay for the next time |
| `python3 tools/scripts/rig-live/share.py status` | say if it is on, and the names that have a link |

- **What a visitor sees:** the same as you, with every campaign, the replays, and the questions, the thinking and the answers of the
  quality tests. That includes when a person used the rig, and for how long.
- **A link is a key.** A person who gets the link from another person can open the page too. To know who enters, a login is necessary, and
  this page has none.
- **The link has the name of the tailnet,** which is private. Do not write a link in the repository.
- **The door is separate.** The visitors use port 4004, which listens on `127.0.0.1` only, and each request there needs a key. Port 4003
  does not go to the internet. `on` refuses to start when port 4004 answers without a key.
- **Places:** the visitors use 8 of the 16 places at most, so you always have a place.
- **Before a campaign that measures speed,** run `off`. The cost of many open pages is not measured. `on` gives a warning when a
  campaign holds the rig.
- `install.sh stop` stops the page and does not turn the Funnel off. Run `off` too.

The first link stores the key in a cookie and takes it out of the address. The keys are in `~/.config/rig-live/keys`, one on each line.
You can also remove a line by hand. The service reads the file again for each request.

## Cost

The service has a low priority. It reads no file and does not use the network when no page is open, and it serves 16 pages at a time.

On the MacBook, with one page open, samples of 20 KB and one sample each 5 s, the service used 0.08 s of processor time in 60 s (0.13%
of one core) and 16 MB. This measure is from before the list of the next campaigns, a download of about 230 KB each 10 minutes. The first read of a step of 2 hours (29 MB of samples) took 0.2 s.

The cost on the rig and its effect on a measurement are not measured. Until that test, stop the service for a campaign that measures
speed.

## Files

| File | Use |
|---|---|
| `server.py` | the web service: the page, the live data and the replay |
| `reader.py` | reads the run index and the files of a step, and makes the data of the page |
| `scenarios.py` | reads the texts of a scenario of tool-eval-bench, and has its skills and the scenarios with a wrong grader |
| `catalog.py` | reads the published list of the campaigns, for the words and the result of each campaign, the next campaigns, the finished ones and the technical details |
| `note_targets.py` | the names of the elements that a note can point at, and the ones that the page shows now. `rig.py` uses it too: `rig note --targets` reads the first message of `/api/events`. To add an element, add a line here and one in `ELEMENTS` of `guide.js` |
| `index.html` | the page. No build, and nothing from another server |
| `format.js` | makes the nodes of the questions and the answers: formulas, markdown, colors and options |
| `motion.js` | moves what is new: the squares, the digits, the words of the state and the lines of the live text |
| `enter.js` | moves what a person opens or reaches: another screen, a drawer, the bars with their numbers, and the live values |
| `talk.js` | shows the live text: the question, the thinking and the answer while they come |
| `replay.js` | gets the live text of a recording in parts, and gives `talk.js` the text of each time |
| `pause.js` | shows the pause between two tests, the pauses for a person, the parts of a test on an engine with no live progress, and "The Mac now" |
| `check.js` | shows the check of the answer: the line of the last result, its details, the map, the stage Check and the reason in an open question |
| `scene.js` | shows a scenario of tool-eval-bench: the path, the result, the conversation and the map by skill |
| `cost.js` | the words and the marks of a cost, and its two charts. `result.js` puts them in their places |
| `speed.js` | shows the speed tests in the result: the bars, the numbers of each start and the earlier phases. `result.js` puts them in their place |
| `profile.js` | shows the runs of `decode-profile`: what a writing step is, a dot for each one, and what the numbers do not say |
| `predictions.js` | shows how far each change of an engine moves the predictions: a bar for each run against the noise, the limit, and what the numbers do not say |
| `result.js` | shows the result: the summary, the table, the charts and the technical analysis |
| `guide.js` | finds the place on the page that a note of the agent points at (`rig note --at`), and moves the cursor, its mark and the balloon there |
| `agent.js` | shows the agent that runs the campaign: the face, the note that comes in and all its notes |
| `temml.min.js` | [Temml](https://temml.org) 0.14.1, from the npm package, with no change: LaTeX to MathML. SHA-256 `1e43ebf42cc38da23ce77bc31fad7bce034998af75ca5123ecf60eeeaa0189af`. The browser asks for it (169 KB) at the first formula |
| `temml.LICENSE` | the MIT license of Temml |
| `atkinson-next.woff2` | Atkinson Hyperlegible Next, all weights: the words of the page. 48 KB. SHA-256 `6462d06f6f73d6fa7cef0e0a1cfef88c4028bdb67676723bf475c3465581ba76` |
| `atkinson-mono.woff2` | Atkinson Hyperlegible Mono, all weights: the thinking of the model and code. 26 KB. SHA-256 `e86e7d6d0115ed67a0d33bb44e8d365c138e571787c63409595fc0d967643f49` |
| `atkinson-next.LICENSE`, `atkinson-mono.LICENSE` | the SIL Open Font License of each font |
| `run-live.sh` | starts the service; `launchd` runs it |
| `share.py` | makes and removes the links of the visitors, and turns the Funnel on and off |
| `install.sh` | installs, updates and stops the service |

The service also needs `state.py`, `queue_file.py`, `stats.py`, `energy.py` and `secret_filter.py` of `tools/bench/`. The installer copies them.

## Keys and private data

The service hides keys and private data in all the data that it sends, on both ports: the page shows `[hidden]`. This holds for the live text, the recordings, the questions,
the errors, the titles and the notes. [`tools/bench/secret_filter.py`](../../bench/secret_filter.py) finds three kinds:

- **A key with a fixed start,** such as `sk-`, `ghp_`, `hf_` or a private key. The list is from the rules of gitleaks, for the services that this project can use.
- **The keys of this Mac, by their value:** the links of the visitors, the key of the model panel, the key of the router for the apps and the token of Hugging Face.
- **The private data of this Mac, by its value:** the name of the tailnet (from `~/.config/rig-live/hosts`), the addresses on the tailnet and on the local network, the
  e-mail address of git and the home folder. A question of a test can have an invented address or path, so the page shows every other one.

A note is checked more: the page also hides each internal address, e-mail address, home folder, name of a tailnet and long hexadecimal value, by its form.
`rig note` refuses them, so this is for the notes from before the check.

The live text comes in parts, so an end that can be the start of one of them waits for the next part. The files in `logs/` do not change.

It does **not** find a password or a key with no fixed start that is in no file of that list, such as the password of the router panel: the service cannot read its
file. It does not find the name of a person or a place, or the address of another device. So do not start a server or a test with a key in its arguments or its environment. In 74 million characters of the recordings of 2 January 2027, the
filter hid nothing. It takes about 35 ms for each MB on the MacBook.

A new kind of key needs a line in `RULES` or `KEY_FILES` of that file, and a test. Then run `install.sh`.

## Security of the texts

A question or an answer can have any text, so the page never puts it in as HTML. `format.js`, `talk.js` and `check.js` make each node themselves and give
it the text as text. Temml makes its nodes in the same way, and it refuses links, pictures and styles. The page runs only its own scripts (`Content-Security-Policy`).

To update Temml, copy `dist/temml.min.js` and `LICENSE` from the npm package, and write the version and the SHA-256 in the table above. A test compares it.

## Fonts

The page has two fonts, and the service gives them: the page takes nothing from another server. Each number has the same width
(`tabular-nums`), so a count that changes does not move the words after it. With this setting the zero of Atkinson Hyperlegible Next has
a slash, and the page asks the Mono for the same zero.

The files come from [google/fonts](https://github.com/google/fonts), `ofl/atkinsonhyperlegiblenext/AtkinsonHyperlegibleNext[wght].ttf`
(commit `afbb27a87bc4`) and `ofl/atkinsonhyperlegiblemono/AtkinsonHyperlegibleMono[wght].ttf` (commit `3a0be2fdd325`). fontTools 4.69.1
wrote each one as WOFF2 (`TTFont(source)`, `flavor = "woff2"`, `save`), with no change of the glyphs. The fonts have Latin letters only:
the browser draws a Greek letter or an arrow with a font of the system.

To update a font, write the new file in the same way, copy its `OFL.txt` to the `.LICENSE` file, and write the SHA-256 in the table
above. A test compares it.

## Format of the data

| Address | Answer |
|---|---|
| `/` | the page |
| `/format.js`, `/motion.js`, `/enter.js`, `/talk.js`, `/replay.js`, `/pause.js`, `/check.js`, `/scene.js`, `/cost.js`, `/speed.js`, `/profile.js`, `/predictions.js`, `/result.js`, `/guide.js`, `/agent.js`, `/temml.min.js` | its other scripts |
| `/atkinson-next.woff2`, `/atkinson-mono.woff2` | its fonts. The browser keeps them for a day |
| `/health` | `ok` |
| `/api/events?campaign=<id>` | server-sent events: one `snapshot`, then an `update` for each change, and an `alive` with the time when nothing changes. With no `campaign`, the one that runs |
| `/api/steps` | the campaigns, and their steps that have data |
| `/api/state?campaign=<id>` | `{now, campaigns, campaign, notes}`: the state of the campaign now, for a page that shows a recording |
| `/api/replay?campaign=<id>&step=<id>` | a `snapshot` of one step. 503: other recordings are being read |
| `/api/question?campaign=<id>&step=<id>&question=<n>` | `{question, text, answer, expected, extracted, reason, error, thinking, check}`: the texts of one question of a quality test. The page asks for them when a person opens the question. `check` is null when the record has no `grade_detail`, and `thinking` when the test has no live text or the question has no answer. For a scenario of tool-eval-bench: `{question, scenario}` |
| `/api/texts?campaign=<id>&step=<id>&t=<time>` | `{from, next, tries: [{question, text, started, until, ended, read: [[s, done, total, cached]], rows: [[s, 0 or 1, text]]}]}`: the live text of a recording, from the answer of the time `t`. `s` is the seconds from `started`, and 0 is the thinking. The part is good from `from` until `next`, and null is no limit. `ended` is false when the answer did not come. 404: the step has no text |
| `/api/sensors?campaign=<id>&step=<id>` | the rows of `mac` from the start of the step, also while it runs. 404: the step has none |

On port 4004, a request without a good key gets 403. `/?key=<key>` with a good key gives the cookie `rig_live` and goes to `/`.

Every time is in epoch seconds.

```text
snapshot  = {now, local, campaigns, next, campaign, notes, situation, mac, step}
campaigns = [{id, title, name, live, running, updated}]   the newest first. name: the short one, or null
next      = null | [{id, title, name, place, waiting_for, after: [names], next_step, readiness: null | "approval" | "preparing" | "ready"}]   null: the list was never read
campaign  = {id, title, name, live, running, closed, regraded, energy_price: null | {usd_per_kwh, without_taxes}, pauses, phases, steps: [{id, phase, title, status, stage, started, ended, parts_total, parts_done, answers}], current}
notes     = [{t, agent: null | name, text, phase: null | id, at: null | target}]   what the agent wrote with `rig note`, the oldest first. The last 200, at most 280 characters each. `rig notes --delete` takes one away
  target  = {kind: question, id: number, step, started} | {kind: chart, id: reading | writing | memory, t, step, started} | {kind: phase, id}
          | {kind: part, id: a name of note_targets.py}   the place that the note points at. `step` and `started` are one try of a test.
            A target with another form becomes null, and the note stays
usage     = [{test, unit: "question"|"task", common, all, models: [{model, step, effort, answers, cut, total_written, total_read, written, thinking, time_s,
             tps, right, of, rounds: [{right, of}], again: null | {only: [first, second], of, p, reads}, points: [[tokens, seconds, right, Wh, US$]],
             api, total_api, price: null | {provider, as_of, name, mark: null|"similar"|"base", at_most}, split: {api, energy: null | [right, wrong]},
             energy, total_energy, waits,
             spread: {written, time_s, tps: null | [mean, 5%, median, 95%, highest]},
             ratios?: {right, written, thinking, time_s, tps, written_right, time_right, energy_right, api_right: null | {ratio, low, high, reads}}}]}]
             in campaign. common: the questions that every model answered. cut: the answers at the token limit. again: the first round against the second.
             api: US$ for each question. total_api: of all the answers. split: the same US$ of the common questions, in right and in wrong answers.
             energy, total_energy: the same in Wh. waits: a step of the model did not end, so its energy is still to come
speeds    = [{phase, sides: [{name: null | words, model}], more: [{name, states}],
              measures: [{key: "turn_tps"|"turn_s"|"read_s"|"text_tps", context, prompt, texts, sides: [{starts: [value], mean, state}], ratios: [null | {ratio, low, high, reads}]}]}]
             in campaign: the phases with a speed test. ratios: each side divided by the first one, so the first is null. low, high: null with too few values.
             state, states: null | "runs"|"waits"|"failed". more: the tests of the phase with no start that ended. name: null when the queue has no title
answers   = null | {right, wrong, none, open, of}          the records of the step: `none` has no answer, `open` has no grade, `of` is the number of questions
situation = {key, title, detail, since, until, pause?, asked}
asked     = null | {since, waits: "answer"|"step"|"unknown"|"soon"}   a person asked for the rig, and the queue did not pause yet. unknown: the answer or the step
pauses    = [{requested, started, ended, next, interrupted, after: null | "goes_on"|"again"|"starts"}]   in campaign: the times that a person used the rig
pause     = {since, until, late, limit_c, before, next, next_s, used}   only in a pause between two tests. before, next: the id of a step, or null
used      = null | {wh, watts, rows: [[t, chip in C, whole Mac in W]]}   the step `before`: its energy, its mean power and at most 120 points. A value can be null
mac       = null | [[t, chip in C, GPU %, CPU %, wired GB, GPU in W, whole Mac in W, SSD read in MB/s, SSD write in MB/s]]   the last 15 minutes, or the whole test in a recording. A row every 5 s. A value can be null
step      = {id, title, model_id, started, ended, estimate_s, interval_s, server, engine, more_requests, short_requests, other_records,
             plan: null | {names, done}, progress: null | {of, done, now, names?}, questions: [{question, name, detail}], scenario: null | {question, name, skill}, skills: [[name, [question]]], live_text, live, check, speed: [[t, read, write]], memory: [[t, gb]], records, requests}
live_text = true | false   the step writes its live text. live is null until its first question
texts     = true | false   in step, only in a recording: /api/texts has its live text
live      = null | {question, started, read: null | [done, total, cached], thinking, answer, chars: [thinking, answer], answer_at, ended,
             tokens: [[characters, tokens]]}
check     = null | {question, of, done, state: "checking"|"right"|"wrong"|"open"|"none"|"failed", reason, code}
reason    = null | {kind: "output", test, input, expected, got, many} | {kind: "error", test, input, expected, error} | {kind: "timeout", test, input, expected}
          | {kind: "choice"|"value", expected, got} | {kind: "missing", what: "code"|"result"} | {kind: "cut"}
request   = {id, lane, prompt, cached, thinking, at_least, start, end, points: [[t, done, generated]], phases: [[t, "wait"|"read"|"write"]]}
record    = {kind: "probe", t, session, scenario, prompt, cached, ttft_ms, output, write_tps, failed}
          | {kind: "text", t, session, task: "cold"|name, context, prompt, cached, ttft_ms, output, write_tps, failed}   decode_probe.py. "cold" is the new prompt
          | {kind: "profile", t, group, side, reference, rows, wall_ms, kept, context, steps: null | [ms], failed}   decode-profile of Splash: the time of one writing step that checks `rows` tokens. kept: the tokens that a step kept on average
          | {kind: "predictions", t, group, side, noise, limit, kl, same, places, failed}   how far a change moves the predictions. same: the share of the places with the same first choice
          | {kind: "tool", t, session, turn, tool, prompt, cached, output, correct, failed}
          | {kind: "question", t, session, test, question, of, prompt, cached, output, thinking, time_s, write_tps, correct, cut, empty, failed}
          | {kind: "case", t, session, test, case, of, prompt, cached, output, time_s, turns, correct, partial, failed, question?, name?, skill?, calls?}     a task of a test. Only a
             scenario of tool-eval-bench has the last four: `question` is its number, and `calls` is null without its texts
scenario  = {name, skill, state: "right"|"half"|"wrong"|"failed", ask, tools: [name], want, did, goals: [[done, words]], time_s, read, written, grader: null | words, steps}   of /api/question
  steps   = [{by: "model", time_s, think, say, calls: [{tool, input, gave, brief, error}]} | {by: "person", say}]   empty when the log has no texts. brief: the result of the tool in one line
update    = {now, campaigns?, next?, campaign?, notes?, situation?, mac?, mac_add?: [new rows], step?: {changed fields, add: {speed, memory, records}, requests: [[at, request]], text?}}
```

- `answers` of a step that ended is counted once, and the service keeps it. For the step that runs, it is counted again when the file changes.
- `running` is true also between two queues, when no process runs. `status` of a step of a queue that did not start is `planned`.
- `local` is true when the browser runs on the same Mac as the service. It is always false on port 4004: the proxy of the Funnel runs on this
  Mac, but the browser does not.
- `late` is true when the time of the pause is over and the test did not start: the chip is warm, or the memory is not free. `limit_c` is null in a pause
  that does not wait for the chip. `before` is null when the last test ended more than 3 minutes before the pause. `used` is null when the test has no sensors:
  the service looks for them again every 30 s.
- `after` is only in the pause of now, and says what comes next: the interrupted test goes on with its answers, it runs again from its start, or a test that did not run
  starts. `next` is the id of that step. `requested` can be null. `ended` is null in the pause of now and in one whose queue died.
- `mac` is null when the queue writes no sensors or does not run. The service reads only the file that `runner.sensors` of the run index names.
  For a recording, it reads `logs/sensors/<step>.jsonl` of the copy, and then the time of the step in `logs/queue-sensors.jsonl`.
- `scenario` is the scenario of tool-eval-bench that runs now. `skills` has all the scenarios of its test, also the ones that did not start, and is empty for other tests.
- `plan` has the parts of a step with one session and at most 6 parts.
- `server` is false when the step has no sign of `with_server.py` in the run index. Its `memory` then comes from the sensors of the queue.
- `engine` is false when the engine gives no progress of its requests.
- `speed` has no row for a sample of Sushi between the ends of two blocks, so the line of the chart does not break. `points` of the request has all the samples.
- `cached` of a request is exact with Sushi. With Splash it is an estimate until the record comes.
- `at_least` of a request is true when it ended and nobody knows its last tokens: the answer has at least the tokens of the last of its `points`.
- `thinking` is the number of tokens of the thinking, or null when no record tells it. `bench2.py` writes 0 also when the engine does not tell it, so a 0
  counts only when `reasoning_chars` is 0 too.
- `at` is the position in `step.requests` of a new or changed request.
- `live` is the text of the question of now. `text` has what is new in it: more characters for `thinking` and `answer`, and a new
  value for the other fields. `chars` counts all the characters, also those that the snapshot left out. `answer_at` is the time of the first text of the answer.
  `tokens` has a pair for each sample of the engine: all the characters until that time, and the tokens that the engine had written. The record of
  the question gives the last pair, with the exact number.
  `ended` is false when the answer did not come. The file is `text` of the run index ([format](../../bench/probe/live_text.py)).
- `check` is the check of now, or the last one. It comes from the file of the live text. A record that came later replaces a check with no result, the
  check of another question, and a wrong result with no `reason` when the record has a `reason` or a `code`. Without that file,
  or when the step ended, it comes from the last record.
- In `check`, `of` is the number of tests that the grader runs, or null when the grade does not come from tests with a number. `done` is how many ran.
  `open` has no grade, `none` reached the token limit with no text, and `failed` is a request that failed. `code` is the `grade_reason`, with no folders,
  of a wrong answer whose record has no `reason`: an older record, or a test that has a fault (`no_tests`, `no_fn_name`).
- In `reason`, a field that is not known is not there. `test` starts at 1 and does not count the tests that the grader skips. `many` is true when the
  problem accepts more than one right output. `cut` is an answer at the token limit. Each text has at most 300 characters.
- A new step, or a new file of engine samples, sends a full `snapshot`.
- The service leaves out the rows from before the start of the step: the files can still have the rows of an earlier try. The
  answers of a quality test are the exception, because a test that was interrupted goes on with the answers that it has.
- The answers of a quality test come from the file `answers` of the index, which `bench2.py` names. Without it, they come from
  the newest file of `logs/<run>-answers/` ([example](../../bench/README.md#a-quality-test-that-can-be-interrupted)). In a
  record, `cut` says that the answer reached the token limit, `empty` that it also has no text, and `correct` is null when no grade exists.
- A measurement that failed is in `wrong` of `answers`. A question or a scenario that failed is in `none`.
- `questions` comes from `<name of the answers file>_questions.json`, which `bench2.py` writes beside the answers. Without it, the
  list has the numbers and the results, but no names and no question texts.

The addresses of the page are `#campaigns`, `#campaign=<id>` and `#replay=<id>/<step>`.

The tests are `tools/tests/test_rig_live_*.py`. `test_rig_live_page.py` runs the code of the page in node.
