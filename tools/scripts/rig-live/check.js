/* The check of an answer: the line with the last result and the map of the questions (#verdict), its words in an open question, and the fourth
   stage of the live text. The data is step.check of reader.py. A person can open the details of the result below its line.
   A result comes in after its tests, and until then hides() keeps its question out of the counts of the page.
   It uses the small functions of index.html when it draws, so index.html can come after it. The texts of a reason come from a program that a
   model wrote: they go in as text. */
'use strict';
const verdict = (() => {
  const SIGN = {right: 'right', wrong: 'wrong', open: 'open', none: 'failed', failed: 'failed'};
  const EACH_S = 1;    // the service looks each second, so the tests of one look take this time to come in
  const LATE_S = 2;    // a page with no picture for longer was in the background
  const FEW = 50, MOST = 200;  // the marks in a row of the map on a small screen, and the most questions that it shows
  let one = null, looked = -Infinity;  // the check that comes in, and the time of the last picture
  let opener = null, whose = null, body = null, says = null, run = null, stage = null;  // opener: the button with the name. whose: the question of now or the one before. body: what the line shows. says: the node of its sentence. run: the nodes that change while the tests run
  let here = null, told = null;  // the step on the page, and its last result, which a screen reader does not say again
  let was = null;  // the question and the state of the last picture. The record can bring the reason later: then only the words change
  const map = {key: null, marks: []};  // a mark: its question, its node, its state and the word for it
  let open = false, width = 0;  // open: the details show. width: the one of the page at the last measure of the sentence
  try { open = localStorage.getItem('check') === 'open'; } catch { /* this browser keeps nothing: the choice holds until the page closes */ }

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
  const FAULTS = {no_tests: 'This question has no tests.', no_fn_name: 'The test does not name the function to call.'};  // the answer is not the problem
  function why({reason, code, of}) {
    const [, test, kind] = code?.match(/^fail_test(\d+):(\w+)/) ?? [], [, expected, got] = code?.match(/^wrong\(exp=(\w+),got=(\w+|\?)\)/) ?? [];
    reason ??= got === '?' ? CODES.no_boxed : CODES[code];
    if (reason) return [WHY[reason.kind]?.(reason) ?? ofTest(reason.kind, reason.test, of), null];
    if (test) return [ofTest(kind === 'mismatch' ? 'output' : kind, +test + 1), 'This test did not save the input and the output.'];
    return [got ? choice(got, expected) : FAULTS[code] ?? 'This test did not save the reason.', null];
  }
  function words(check) {
    const {state, of, done} = check;
    if (state === 'checking') return ['Checking', of ? `Test ${fmt(Math.max(1, done))} of ${fmt(of)}` : 'The result comes when the check ends.', null];
    if (state === 'right') return ['Right', of > 1 ? `It passed all ${fmt(of)} tests.` : of ? 'It passed the only test.' : null, null];
    if (state === 'wrong') return ['Wrong', ...why(check)];
    return {open: ['Not graded', 'This test gives no grade to this answer.', null], none: ['No answer', 'The model reached the token limit before the first text of its answer.', null],
      failed: ['Failed', 'The request to the model failed.', null]}[state];
  }
  const joined = (word, sentence) => sentence ? `${word}: ${lower(sentence).replace(/\.$/, '')}` : word;
  /* The input and the outputs of a wrong answer, or null. */
  function facts({reason: r}) {
    if (!r || r.kind === 'choice') return null;  // its sentence has both letters
    const rows = [['Input', r.input, 'input'], [r.many ? 'One right output' : 'Expected', r.expected], ['Error', r.error, 'bad wide'], [r.kind === 'value' ? 'The answer' : 'The program gave', r.got, 'bad']].filter(([, value]) => value != null);
    return rows.length ? el('dl', {class: 'reason'}, ...rows.map(([name, value, kind]) => el('div', {class: kind}, el('dt', {}, name), el('dd', {}, value || 'Nothing')))) : null;
  }

  const head = (state, words, more = '') => el('p', {class: `is ${state}${more}`}, state === 'checking' ? null : icon(SIGN[state]), el('span', {}, words));
  function block(check) {  // the same words in an open question of the list
    const [word, sentence, note] = words(check);
    return el('div', {class: 'checked-as'}, head(check.state, joined(word, sentence)), note && el('p', {class: 'facts'}, note), facts(check));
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

  function drawLine(check, first) {
    const name = check && nameOfQuestion(check.question), key = JSON.stringify([check && {...check, done: null}, name]), checks = check?.state === 'checking';
    const [word, sentence, note] = check ? words(check) : [null, 'The first result comes when the answer to question 1 is complete.', null];
    const result = check && !checks ? JSON.stringify(check) : null, is = `${check?.question} ${check?.state}`, comes = !first && !!result && result !== told && is !== was;
    was = is;
    if (body !== key) {
      body = key; width = 0;
      run = checks && check.of ? {count: el('p', {class: 'why'}), bar: el('i')} : null;
      if (check) {
        const [, number, rest] = name.match(/^((?:Question )?\d+)(.*)$/s);  // a narrow screen has only the number
        opener.replaceChildren(number, el('span', {}, ...format.name(rest)));
        opener.setAttribute('title', name);
      }
      says = sentence && !run ? el('p', {class: 'why', title: sentence}, sentence) : null;
      const more = [note && el('p', {class: 'why'}, note), check && facts(check)].filter(Boolean);
      $('verdict-more').replaceChildren(...more);
      place($('verdict-body'), [check && whose, check && head(check.state, word, comes && !still() ? ' comes' : ''), check && opener, run && el('div', {class: 'tests-run', 'aria-hidden': 'true'}, run.bar),
        run?.count ?? says, $('fold')].filter(Boolean));
    }
    if (check) {
      const seen = talk.seen, one = seen == null || check.question > seen ? 'Last' : check.question === seen ? 'Current' : 'Previous';  // a person can read an older question than the one of the result
      if (whose.textContent !== one) { text(whose, one); whose.title = `${one} question`; width = 0; }
    }
    if (first || !check) text($('verdict-said'), '');  // nobody waits for a result that was there
    else if (comes) text($('verdict-said'), `${name}. ${joined(word, sentence)}`);
    if (result || first) told = result;
    if (run) { text(run.count, sentence); run.bar.style.width = `${check.done / check.of * 100}%`; }
    if (width !== innerWidth && $('verdict-body').clientWidth) { width = innerWidth; fit(); }  // a line that is not on the page yet has no width
  }
  /* The button is there when it has something to show: the details, or the end of a sentence that is longer than its place. */
  function fit() {
    const some = $('verdict-more').children.length > 0, button = $('fold'), mine = document.activeElement === button;
    button.hidden = !some && !mine; $('verdict').classList.remove('open');  // the measure is of the closed line. To hide the button takes the focus away
    button.hidden = !some && !(says?.scrollWidth > says?.clientWidth + 1);
    $('verdict').classList.toggle('open', open); $('verdict-more').hidden = !open || !some;
    if (mine && button.hidden) opener.focus({preventScroll: true});  // a person with a keyboard stays in the line
  }
  /* The map has the same answers as the counts and the list, so the mark of a result on its way is the one of now. */
  function drawMap() {
    const {step, campaign, situation} = store.data, last = one?.over ? one.check.question : null, key = `${store.revision} ${coming()} ${last}`;
    if (map.key === key) return;
    map.key = key;
    const test = testAt(clock.t), numbers = step.questions.length ? step.questions.map(q => q.question) : Array.from({length: test?.of ?? 0}, (_, i) => i + 1);
    $('line').hidden = numbers.length < 2; $('marks').hidden = numbers.length > MOST;
    text($('line-score'), test?.done ? countsOf(test) : '');
    if ($('line').hidden || $('marks').hidden) return;
    $('marks').style.setProperty('--n', numbers.length); $('marks').style.setProperty('--few', Math.min(FEW, numbers.length));
    const done = new Map(test.rows.map(r => [r.question, r])), goes = campaign.current === step.id && step.ended == null && ['measure', 'no_engine'].includes(situation?.key);
    const now = coming() ?? (goes ? numbers.find(n => !done.has(n)) : null);
    if (map.marks.map(m => m.number).join() !== numbers.join()) {
      map.marks = numbers.map(number => ({number, node: el('i'), state: null}));
      $('marks').replaceChildren(...map.marks.map(m => m.node));
    }
    for (const mark of map.marks) {
      const r = done.get(mark.number), [state, says] = mark.number === now ? ['now'] : !r ? ['wait', 'waiting'] : r.failed ? ['none', 'failed'] : r.empty ? ['none', 'no answer']
        : r.correct == null ? ['open', 'not graded'] : r.correct ? ['right', 'right'] : ['wrong', 'wrong'], look = `${state}${r && mark.number === last ? ' last' : ''}`;
      mark.says = says;
      if (mark.state !== look) { mark.state = look; mark.node.setAttribute('class', look); }
    }
    $('marks').setAttribute('aria-label', `${fmt(test.right)} right, ${fmt(test.wrong)} wrong, of ${fmt(numbers.length)} questions`);
  }
  function near({clientX: x, clientY: y}) {  // the mark below the pointer, or the nearest one
    const far = ({node}) => { const {left, right, top, bottom} = node.getBoundingClientRect(); return Math.hypot(Math.max(left - x, x - right, 0), Math.max(top - y, y - bottom, 0)); };
    return map.marks.map(mark => [far(mark), mark]).reduce((a, b) => b[0] < a[0] ? b : a)[1];
  }
  function point(e) {
    const {number, says} = near(e), tip = $('tip');
    tip.hidden = false;
    text(tip, `${nameOfQuestion(number)}: ${says ?? (one?.check.question === number && !one.waits ? 'checking' : 'answering now')}`);
    tip.style.left = `${Math.max(8, Math.min(e.clientX + 10, innerWidth - tip.offsetWidth - 8))}px`; tip.style.top = `${e.clientY + 18}px`;
  }
  function drawFold() {
    const label = open ? 'Hide the details' : 'Show the details';
    for (const [k, v] of Object.entries({title: label, 'aria-label': label, 'aria-expanded': open})) $('fold').setAttribute(k, v);
  }
  function fold() {
    open = !open;
    try { localStorage.setItem('check', open ? 'open' : 'shut'); } catch { /* as above */ }
    drawFold(); fit();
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
    if (has) { drawLine(shown(), first); drawMap(); }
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
    draw: drawCheck, words, facts, block, hides: question => question === coming(),
    get title() { return title(); },  // in place of the words about the answer, or null
    get counts() { return !$('verdict').hidden && !$('line').hidden; },  // the page has the right and the wrong answers beside the map
    listen() {
      opener = el('button', {class: 'open-it'}); opener.onclick = () => show(store.data.step.check.question);
      whose = el('span', {class: 'whose'});
      $('fold').onclick = fold;
      $('marks').onclick = e => { hideTip(); show(near(e).number); }; $('marks').onpointermove = point; $('marks').onpointerleave = hideTip;
      drawFold(); document.fonts?.ready.then(() => { width = 0; });  // the sentence has another width in the font of the page
    },
    reset() { one = body = here = map.key = null; $('verdict').hidden = true; $('engine').classList.remove('checked'); text($('verdict-said'), ''); },
  };
})();
