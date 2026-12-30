/* The check of an answer: the column with the last result (#verdict), and the fourth stage of the live text. The data is step.check of reader.py.
   It uses the small functions of index.html when it draws, so index.html can come after it. The texts of a reason come from a program that a
   model wrote: they go in as text. */
'use strict';
const verdict = (() => {
  const SIGN = {right: 'right', wrong: 'wrong', open: 'open', none: 'failed', failed: 'failed'};
  let opener = null, drawn = null, run = null, stage = null;  // opener: the button with the name. run: the nodes that change while the tests run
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

  function drawColumn(check, first) {
    const name = check && nameOfQuestion(check.question), key = JSON.stringify([check && {...check, done: null}, name]), checks = check?.state === 'checking';
    const [word, sentence, note] = check ? words(check) : [null, 'The first result comes when the answer to question 1 is complete.', null];
    if (drawn !== key) {
      drawn = key;
      run = checks && check.of ? {count: el('p', {class: 'why'}), bar: el('i')} : null;
      if (check) opener.replaceChildren(...format.name(name));
      text($('verdict-when'), checks ? 'Now' : 'Last result');
      place($('verdict-body'), [check && opener, check && el('p', {class: `is ${check.state}`}, checks ? null : icon(SIGN[check.state]), el('span', {}, word)), run ? run.count : sentence && el('p', {class: 'why'}, sentence),
        run && el('div', {class: 'tests-run', 'aria-hidden': 'true'}, run.bar), note && el('p', {class: 'why'}, note), check && facts(check)].filter(Boolean));
    }
    const result = check && !checks ? JSON.stringify(check) : null;
    if (first || !check) text($('verdict-said'), '');  // nobody waits for a result that was there
    else if (result && result !== told) text($('verdict-said'), `${name}. ${word}${sentence ? `: ${lower(sentence).replace(/\.$/, '')}` : ''}`);
    told = result;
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
    const mine = check && talk.now?.question === check.question && !['none', 'failed'].includes(check.state), checks = check?.state === 'checking';
    const look = !mine ? 'later' : checks ? 'on' : '';
    if (stage.look !== look) { stage.look = look; stage.node.setAttribute('class', look); }
    text(stage.count, mine && check.of && check.done != null ? `${fmt(checks ? Math.max(1, check.done) : check.done)} of ${fmt(check.of)}` : '');
  }
  function drawCheck() {
    const {step, campaign} = store.data ?? {};
    const has = !!step && !!campaign?.live && !clock.replay && !index && !outcome.on() && !rest.pause() && graded(step);  // the result or the pause takes the place of the test
    $('verdict').hidden = !has; $('engine').classList.toggle('checked', has);
    const id = has ? `${campaign.id}/${step.id}/${step.started}` : null;
    if (has) drawColumn(step.check, here !== id);
    here = id;
    drawStage(has, step?.check);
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
    draw: drawCheck, words, facts,
    listen() { opener = el('button', {class: 'open-it'}); opener.onclick = () => show(store.data.step.check.question); },
    reset() { drawn = here = null; $('verdict').hidden = true; $('engine').classList.remove('checked'); text($('verdict-said'), ''); },
  };
})();
