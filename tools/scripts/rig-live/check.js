/* The check of an answer: the column with the last result (#verdict), and the fourth stage of the live text. The data is step.check of reader.py.
   A result comes in after its tests, and until then hides() keeps its question out of the counts of the page.
   It uses the small functions of index.html when it draws, so index.html can come after it. The texts of a reason come from a program that a
   model wrote: they go in as text. */
'use strict';
const verdict = (() => {
  const SIGN = {right: 'right', wrong: 'wrong', open: 'open', none: 'failed', failed: 'failed'};
  const EACH_S = 1;    // the service looks each second, so the tests of one look take this time to come in
  const LATE_S = 2;    // a page with no picture for longer was in the background
  let one = null, looked = -Infinity;  // the check that comes in, and the time of the last picture
  let opener = null, body = null, run = null, stage = null;  // opener: the button with the name. body: what the column shows. run: the nodes that change while the tests run
  let here = null, told = null;  // the step on the page, and its last result, which a screen reader does not say again

  /* The words of a result: [a word, a sentence, a note]. A missing part is null. */
  const lower = s => s[0].toLowerCase() + s.slice(1);
  function ofTest(kind, test, of) {  // HumanEval is one program, so its reason has no test
    const name = test ? `Test ${fmt(test)}${of ? ` of ${fmt(of)}` : ''}` : 'The program';
    if (kind === 'output') return `${name} gave another output.`;
    return kind === 'timeout' ? `${name} took too long.` : `The program stopped with an error${test ? ` in ${lower(name)}` : ''}.`;
  }
  const choice = (got, expected) => got && expected ? `It chose ${got}, and the right answer is ${expected}.` : 'It gave another answer.';
  const WHY = {choice: r => choice(r.got, r.expected), value: () => 'It gave another answer.', missing: r => `The answer has no ${r.what ?? 'result'}.`, cut: () => 'The answer reached the token limit.'};
  const CODES = {truncated: {kind: 'cut'}, no_code: {kind: 'missing', what: 'code'}, no_boxed: {kind: 'missing', what: 'result'}};  // the codes of an older record
  function why({reason, code, of}) {
    const [, test, kind] = code?.match(/^fail_test(\d+):(\w+)/) ?? [], [, expected, got] = code?.match(/^wrong\(exp=(\w+),got=(\w+|\?)\)/) ?? [];
    reason ??= got === '?' ? CODES.no_boxed : CODES[code];
    if (reason) return [WHY[reason.kind]?.(reason) ?? ofTest(reason.kind, reason.test, of), null];
    if (test) return [ofTest(kind === 'mismatch' ? 'output' : kind, +test + 1), 'This test did not save the input and the output.'];
    return [got ? choice(got, expected) : 'This test did not save the reason.', null];
  }
  function words(check) {
    const {state, of, done} = check;
    if (state === 'checking') return ['Checking', of ? `Test ${fmt(Math.max(1, done))} of ${fmt(of)}` : 'The result comes when the check ends.', null];
    if (state === 'right') return ['Right', of > 1 ? `It passed all ${fmt(of)} tests.` : of ? 'It passed the only test.' : null, null];
    if (state === 'wrong') return ['Wrong', ...why(check)];
    return {open: ['Not graded', 'This test gives no grade to this answer.', null], none: ['No answer', 'The model reached the token limit before the first text of its answer.', null],
      failed: ['Failed', 'The request to the model failed.', null]}[state];
  }
  /* The input and the outputs of a wrong answer, or null. */
  function facts({reason: r}) {
    if (!r || r.kind === 'choice') return null;  // its sentence has both letters
    const rows = [['Input', r.input, 'input'], [r.many ? 'One right output' : 'Expected', r.expected], ['Error', r.error, 'bad wide'], [r.kind === 'value' ? 'The answer' : 'The program gave', r.got, 'bad']].filter(([, value]) => value != null);
    return rows.length ? el('dl', {class: 'reason'}, ...rows.map(([name, value, kind]) => el('div', {class: kind}, el('dt', {}, name), el('dd', {}, value || 'Nothing')))) : null;
  }

  /* A test has a grader when a check has a number of tests or a result, or when a record has a grade. Before the first answer, a test with questions has one. */
  function graded({check, records, questions}) {
    if (check && (check.of != null || ['right', 'wrong'].includes(check.state))) return true;
    const answers = records.filter(r => r.kind === 'question' && !r.failed && !r.empty);
    return answers.length ? answers.some(r => r.correct != null) : questions.length > 0;
  }

  /* The time passes for the check: its tests come in one after the other, and the result only after the last one. A result that is not new does
     not play: the first look at a step has it (`first`), it came with no live text, or the page told it before a check that went away. */
  function move(check, first, seconds) {
    if (!check) { one = null; return; }
    const ends = check.state !== 'checking', done = check.done ?? 0, old = first || told === JSON.stringify(check);
    if (first || one?.check.question !== check.question || (one.over && !ends)) {
      const seen = old || (ends && !talk.now) ? done : 0;
      one = {seen, goal: seen, pace: 0, over: old && ends};
    }
    if (done !== one.goal) Object.assign(one, {goal: done, pace: Math.max(8, (done - one.seen) / EACH_S)});
    one.check = check;
    one.waits = talk.now?.question === check.question && !['done', 'failed'].includes(talk.now.at);  // the last words of the answer come first
    if (still() || one.over) one.seen = done;
    else if (!one.waits) one.seen = Math.min(done, one.seen + one.pace * seconds);
    one.over ||= ends && !one.waits && one.seen >= done;
  }
  const coming = () => one && !one.over ? one.check.question : null;  // the question whose result is on its way: it is in no count
  const title = () => !one || one.waits || talk.now?.question !== one.check.question ? null
    : one.over ? {right: `Question ${one.check.question} is right`, wrong: `Question ${one.check.question} is wrong`}[one.check.state] ?? null : `Checking the answer to question ${one.check.question}`;
  const shown = () => !one || one.over ? one?.check ?? null : {...one.check, state: 'checking', done: Math.floor(one.seen), reason: null, code: null};

  function drawColumn(check, first) {
    const name = check && nameOfQuestion(check.question), key = JSON.stringify([check && {...check, done: null}, name]), checks = check?.state === 'checking';
    const [word, sentence, note] = check ? words(check) : [null, 'The first result comes when the answer to question 1 is complete.', null];
    const result = check && !checks ? JSON.stringify(check) : null, comes = !first && !!result && result !== told;
    if (body !== key) {
      body = key;
      run = checks && check.of ? {count: el('p', {class: 'why'}), bar: el('i')} : null;
      if (check) opener.replaceChildren(...format.name(name));
      text($('verdict-when'), checks ? 'Now' : 'Last result');
      place($('verdict-body'), [check && opener, check && el('p', {class: `is ${check.state}${comes && !still() ? ' comes' : ''}`}, checks ? null : icon(SIGN[check.state]), el('span', {}, word)), run ? run.count : sentence && el('p', {class: 'why'}, sentence),
        run && el('div', {class: 'tests-run', 'aria-hidden': 'true'}, run.bar), note && el('p', {class: 'why'}, note), check && facts(check)].filter(Boolean));
    }
    if (first || !check) text($('verdict-said'), '');  // nobody waits for a result that was there
    else if (comes) text($('verdict-said'), `${name}. ${word}${sentence ? `: ${lower(sentence).replace(/\.$/, '')}` : ''}`);
    if (result || first) told = result;
    if (run) { text(run.count, sentence); run.bar.style.width = `${check.done / check.of * 100}%`; }
  }
  /* The stage comes after the three stages of talk.js. It does not change while a person reads, like them. */
  function drawStage(has, check) {
    if (!stage && has && !$('talk').hidden) {
      const count = el('span'), node = el('span', {class: 'later'}, el('span', {class: 'sign', 'aria-hidden': 'true'}, el('i', {class: 'part check'})), el('b', {}, 'Check'), count);
      $('talk-hold').before(node);
      stage = {node, count, look: 'later'};
    }
    if (!stage) return;
    stage.node.hidden = !has;
    if (!has || talk.held) return;
    const mine = check && !one.waits && talk.now?.question === check.question && !['none', 'failed'].includes(check.state), checks = check?.state === 'checking';
    const look = !mine ? 'later' : checks ? 'on' : '';
    if (stage.look !== look) { stage.look = look; stage.node.setAttribute('class', look); }
    text(stage.count, mine && check.of && check.done != null ? `${fmt(checks ? Math.max(1, check.done) : check.done)} of ${fmt(check.of)}` : '');
  }
  function drawCheck(seconds) {
    const {step, campaign} = store.data ?? {};
    const has = !!step && !!campaign?.live && !clock.replay && !index && !outcome.on() && !rest.pause() && graded(step);  // the result or the pause takes the place of the test
    $('verdict').hidden = !has; $('engine').classList.toggle('checked', has);
    const id = has ? `${campaign.id}/${step.id}/${step.started}` : null, now = performance.now() / 1000, first = here !== id || now - looked > LATE_S, before = `${coming()} ${title()}`;
    here = id; looked = document.body.classList.contains('lost') ? -Infinity : now;  // after a lost connection, the data is not new
    move(has ? step.check : null, first, seconds);
    if (before !== `${coming()} ${title()}`) drawn = {};  // the title, the counts and the list of the page change in the same picture
    if (has) drawColumn(shown(), first);
    drawStage(has, shown());
  }

  function show(number) {  // open the question in the list
    const {campaign, step} = store.data;
    rows.wrong = false; rows.every = `${campaign.id}/${step.id}`; draw(true);
    const node = rows.nodes.get(number)?.node;
    if (!node) return;
    if (node.parentNode === $('waiting')) $('rest').open = true;
    node.open = true; node.scrollIntoView({block: 'start'}); node.children[0].focus?.({preventScroll: true});
  }
  return {
    draw: drawCheck, words, facts, hides: question => question === coming(),
    get title() { return title(); },  // in place of the words about the answer, or null
    listen() { opener = el('button', {class: 'open-it'}); opener.onclick = () => show(store.data.step.check.question); },
    reset() { one = body = here = null; $('verdict').hidden = true; $('engine').classList.remove('checked'); text($('verdict-said'), ''); },
  };
})();
