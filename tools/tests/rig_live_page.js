// Run the code of the live page with a false screen, clock and network. usage: node rig_live_page.js PAGE DATA SCENARIO
// DATA is {live, replay}: two snapshots of reader.py. It prints what the page shows, as JSON.
'use strict';
const fs = require('fs');
const path = require('path');
const {Node, Text, html, pen} = require('./rig_live_dom.js');
const [page, dataFile, scenario] = process.argv.slice(2);
const code = ['format.js', 'talk.js'].map(name => fs.readFileSync(path.join(path.dirname(page), name), 'utf8')).join('\n') + fs.readFileSync(page, 'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
const {live, replay} = JSON.parse(fs.readFileSync(dataFile, 'utf8'));
const copy = value => JSON.parse(JSON.stringify(value));

const ids = {}, $ = id => ids[id] ??= new Node();
const document = {body: new Node(), documentElement: new Node(), hidden: false, getElementById: $, createElement: tag => new Node(tag),
  createElementNS: (_, tag) => new Node(tag), createTextNode: data => new Text(data), head: new Node('head'), addEventListener() {},
  querySelectorAll: () => [10, 30, 120].map(x => Object.assign(new Node(), {dataset: {x: String(x)}}))};

let now = 0, frames = [], timers = [];
const wall = live.now, listeners = {}, location = {hash: ''}, sources = [], asked = [], errors = [];
const setTimeout_ = (f, ms) => timers.push({f, at: now + ms}) && timers.at(-1);
const setInterval_ = (f, ms) => { const again = () => { f(); setTimeout_(again, ms); }; return setTimeout_(again, ms); };
const clearTimeout_ = timer => { timers = timers.filter(one => one !== timer); };
class EventSource {
  static OPEN = 1;
  static CLOSED = 2;
  constructor(url) { this.url = url; this.readyState = 1; this.on = {}; sources.push(this); }
  addEventListener(kind, f) { this.on[kind] = f; }
  close() { this.readyState = 2; }
  send(kind, data) { if (this.readyState !== 2) this.on[kind]?.({data: JSON.stringify({now: wall + now / 1000, ...data})}); }
}
const fetch = url => new Promise(answer => asked.push({url, answer: data => answer({ok: true, status: 200, json: async () => copy(data)})}));
const env = {window: {}, document, location, EventSource, fetch, performance: {now: () => now}, setTimeout: setTimeout_, clearTimeout: clearTimeout_,
  setInterval: setInterval_, requestAnimationFrame: f => frames.push(f), matchMedia: () => ({matches: false, addEventListener() {}}),
  getComputedStyle: () => ({getPropertyValue: () => ''}), devicePixelRatio: 1, innerWidth: 1000, scrollTo() {},
  addEventListener: (kind, f) => { listeners[kind] = f; }};
const {clock, store, draw} = new Function(...Object.keys(env), `${code}\nreturn {clock, store, draw};`)(...Object.values(env));
const settle = () => new Promise(done => setImmediate(done));
async function run(seconds, step = 250) {  // time passes, with a frame each `step` ms
  for (const end = now + seconds * 1000; now < end;) {
    now += step;
    for (const timer of timers.filter(one => one.at <= now)) { clearTimeout_(timer); timer.f(); }
    for (const f of frames.splice(0)) try { f(now); } catch (error) { errors.push(String(error)); }
    await settle();
  }
}
const visit = async hash => { location.hash = hash; listeners.hashchange(); await settle(); };
const shown = more => ({say: $('say').textContent, sub: $('sub').textContent, mode: $('mode').textContent, pulse: $('mode').names.has('live'),
  lost: document.body.names.has('lost'), sources: sources.length, errors, ...more});

/* A quality test with 6 questions and 3 answers. */
function quality() {
  const test = copy(live), row = {kind: 'question', test: 'livecodebench', of: 6, prompt: 200, output: 900, time_s: 8, write_tps: 118, cached: null};
  test.step.records = [[1, true], [2, false], [3, null]].map(([question, correct]) => ({...row, question, correct, t: wall - 90 + question, cut: question === 2, failed: false}));
  test.step.questions = [1, 2, 3, 4, 5, 6].map(question => ({question, name: `Problem ${question}`, detail: 'leetcode, hard'}));
  test.campaign.steps[0].parts_total = null;
  return test;
}
const opened = row => row.children.at(-1).children.map(html).join('');
const button = row => row.children.at(-1).children[0].children.at(-1);
const listed = (root = $('questions')) => root.children.map(row => row.children[0].children.map(part => part.textContent));

/* A test whose campaign writes the live text of question 4. */
const LONG = 'word '.repeat(4000);
function speaking(fields = {}) {
  const test = quality();
  test.step.live = {question: 4, started: wall, read: null, thinking: '', answer: '', chars: [0, 0], answer_at: null, ended: null, ...fields};
  return test;
}
const more = text => sources.at(-1).send('update', {step: {fields: {}, add: {}, requests: [], text}});
const answerAsked = (text = 'Is 4 odd?') => asked.filter(a => a.url.startsWith('/api/question')).at(-1).answer({question: 4, text, answer: null});
const said = () => ({hidden: $('talk').hidden, state: $('talk-state').textContent, count: $('talk-count').textContent, question: $('talk-question').children.map(html).join(''),
  thinking: $('talk-thinking').textContent, answer: $('talk-answer').children.map(html).join(''), reply: $('talk-reply').hidden, title: $('say').textContent, work: $('work').hidden, engine: $('engine').hidden});

/* The steps: a queue with a step in each state. b1 runs, or it is the recording on the page. */
const withClass = (node, name) => (node.children ?? []).flatMap(c => [...(`${c.class ?? ''}`.split(' ').includes(name) ? [c] : []), ...withClass(c, name)]);
function queue(from = live, fields = {}) {
  const data = copy(from), step = (id, phase, status, ended) => ({id, phase, status, stage: null, started: ended && ended - 600, ended, parts_total: null, parts_done: 0, title: `Title of ${id}`});
  data.campaign.phases = [['old', 'HumanEval'], ['many', 'Speed probe'], ['gpqa', 'GPQA'], ['a', 'LiveCodeBench'], ['last', 'MMLU']].map(([id, title]) => ({id, title}));
  data.campaign.steps = [step('h1', 'old', 'ok', wall - 9000), step('s1', 'many', 'ok', wall - 8000), step('s2', 'many', 'failed', wall - 7000), step('g1', 'gpqa', 'ok', wall - 6000),
    {...data.campaign.steps.find(s => s.id === 'b1')}, step('m1', 'last', 'pending', null)];
  Object.assign(data.campaign, {live: true, current: 'b1', ...fields});
  if (!('running' in fields)) data.campaign.running = data.campaign.live;
  data.campaigns = [{...data.campaigns[0], live: data.campaign.live}];
  return data;
}
const recorded = (...ids) => asked.filter(a => a.url === '/api/steps').at(-1).answer([{id: 'alpha', steps: ids.map(id => ({id}))}]);
const cards = () => withClass($('route'), 'step').map(c => [c.class.slice(5).replace(/ open$/, ''), c.tag, c.href ?? null,
  c.children.filter(part => !['flags', 'score'].includes(part.class)).map(part => part.textContent).join('')]);
const pieces = card => withClass(card, 'bar-of')[0].children.map(i => i.class);
/* The flags of each card, its score, and how full each part of its bar is: {right, wrong, done, runs} in percent, without the empty ones. */
const full = bar => Object.fromEntries(bar.children.map(i => [i.class.slice(5), Math.round(parseFloat(i.style.width))]).filter(([, width]) => width));
const marks = () => withClass($('route'), 'step').map(c => ({flags: withClass(c, 'flag').map(f => [f.class.slice(5), f.textContent]),
  score: withClass(c, 'score')[0]?.textContent ?? '', bars: withClass(c, 'bar-of')[0].children.map(full)}));
const list = () => ({hidden: $('recordings').hidden, live: $('live-row').children.map(r => [r.tag, r.href ?? null, r.textContent]), rows: $('recorded').children.map(r => [r.class, r.href ?? null, r.textContent]), all: $('older').hidden, words: $('older').textContent});
const band = () => ({mode: $('mode').textContent, what: $('what').textContent, back: $('back').hidden ? null : [$('back').textContent, $('back').href], engine: $('when').textContent});

const NEXT = [
  {id: 'beta', title: 'The long title of beta', name: 'Beta', place: 1, waiting_for: ['user', 'install'], after: [], next_step: 'Approve it'},
  {id: 'gamma', title: 'Gamma', name: null, place: 2, waiting_for: ['campaign'], after: ['Beta', 'Alpha'], next_step: null},
  {id: 'delta', title: 'Delta', name: null, place: null, waiting_for: [], after: [], next_step: 'Start it'},
  {id: 'more', title: 'More', name: null, place: null, waiting_for: ['new word'], after: [], next_step: 'Wait'}];
const SCENARIOS = {
  async the_steps_of_a_live_queue() {
    sources[0].send('snapshot', queue()); await run(.5);
    const before = cards(); recorded('s1', 's2', 'g1'); await run(1);
    const node = $('route').children[0]; await run(3);
    sources[0].send('update', {situation: {...live.situation, since: wall}}); await run(1);
    const same = $('route').children[0] === node, closed = cards(), phase = () => $('route').children[1], bar = pieces(phase());
    const states = [phase()['aria-expanded']];
    phase().onclick(); await run(.5); states.push(phase()['aria-expanded']);
    const open = cards(); phase().onclick(); await run(.5); states.push(phase()['aria-expanded']);
    return shown({before, cards: closed, list: list(), band: band(), same, bar, open, states, again: cards().length});
  },
  async the_steps_during_a_recording() {
    await visit('#replay=alpha/g1');
    const loading = band(), data = queue(replay); data.step.id = 'g1';
    asked.find(a => a.url.startsWith('/api/replay')).answer(data); await run(.5); recorded('s1', 's2', 'g1'); await run(1);
    const first = {cards: cards(), list: list(), band: band()};
    await run(16);
    const looks = asked.filter(a => a.url.startsWith('/api/state')), after = queue(replay, {live: false, current: null});
    after.campaign.steps[4] = {...after.campaign.steps[4], status: 'ok', ended: wall};
    looks[0].answer({now: wall + 20, campaigns: after.campaigns, campaign: after.campaign}); await run(.5); recorded('s1', 's2', 'g1', 'b1'); await run(1);
    const second = {cards: cards(), band: band()};
    await visit(''); const count = asked.filter(a => a.url.startsWith('/api/state')).length; await run(40);
    return shown({loading, first, second, urls: looks.map(a => a.url), more: asked.filter(a => a.url.startsWith('/api/state')).length - count});
  },
  async a_phase_with_the_live_step() {
    const data = queue();
    for (const s of data.campaign.steps) s.phase = 'many';
    sources[0].send('snapshot', data); await run(.5); recorded('s1'); await run(1);
    const running = cards(), bar = pieces($('route').children[0]);
    $('route').children[0].onclick(); await run(1);
    const fills = marks().filter(card => card.flags.length).map(card => card.bars.find(bar => bar.runs));
    data.campaign.steps = data.campaign.steps.slice(-1).concat({...data.campaign.steps.at(-1), id: 'm2'}); data.campaign.current = null;
    sources[0].send('snapshot', data); await run(1); recorded(); await run(1);
    return shown({running, bar, fills, waiting: cards()});
  },
  async the_bars_and_the_flags() {
    const data = queue(), [h1, s1, s2, g1] = data.campaign.steps, answers = (right, wrong, open, of) => ({right, wrong, open, of});
    Object.assign(g1, {answers: answers(30, 10, 0, 50)}); Object.assign(s1, {answers: answers(0, 1, 3, null)}); Object.assign(s2, {answers: null});
    data.step.records = quality().step.records; data.step.questions = quality().step.questions;
    sources[0].send('snapshot', data); await run(.5); recorded('s1', 's2', 'g1'); await run(1);
    const running = marks();
    await visit('#replay=alpha/g1');
    const old = queue(replay); Object.assign(old.step, {id: 'g1', records: quality().step.records, questions: quality().step.questions});
    Object.assign(old.campaign.steps[4], {answers: answers(2, 0, 0, 4)});
    old.step.records.forEach((r, i) => { r.t = i < 2 ? 0 : wall * 2; });
    asked.find(a => a.url.startsWith('/api/replay')).answer(old); await run(1);
    const watching = marks();
    await visit('');
    const rest = queue(live, {live: false, current: null}); rest.campaign.steps[4] = {...rest.campaign.steps[4], status: 'ok', ended: wall - 5};
    sources.at(-1).send('snapshot', rest); await run(1);
    return shown({running, watching, rest: marks()});
  },
  async the_steps_when_nothing_runs() {
    const data = queue(live, {live: false, current: null});
    data.situation = {key: 'done', title: 'The queue is done', detail: '', since: wall - 5, until: null};
    data.campaign.steps[4] = {...data.campaign.steps[4], status: 'ok', ended: wall - 5}; data.step.ended = wall - 5;
    sources[0].send('snapshot', data); await run(.5); recorded('s1', 's2', 'g1', 'b1'); await run(1);
    const alone = band(), found = {cards: cards(), list: list()};
    sources[0].send('update', {campaigns: [{...data.campaigns[0], id: 'beta', title: 'Beta', live: true}, ...data.campaigns]}); await run(1);
    return shown({alone, ...found, other: band()});
  },
  async a_queue_with_many_recordings() {
    const data = queue(), one = data.campaign.steps[1];
    data.campaign.steps = Array.from({length: 12}, (_, i) => ({...one, id: `s${i}`, ended: wall - 5000 + i}));
    data.campaign.current = null;
    sources[0].send('snapshot', data); await run(.5); recorded(...data.campaign.steps.map(s => s.id)); await run(1);
    const few = list(); $('older').onclick(); await run(1);
    return shown({few, every: list()});
  },
  async the_live_text() {
    sources[0].send('snapshot', speaking()); await run(.5); answerAsked(); await run(.5);
    const read = said(), urls = asked.map(a => a.url).filter(url => url.includes('question'));
    more({read: [20, 20, 0], thinking: 'Let me see <b>it</b>.', chars: [21, 0]}); await run(1.2);
    const half = said(); await run(1.5);
    const think = said();
    more({answer: '**No**', answer_at: wall + 3, chars: [21, 6]}); await run(2);
    const write = said();
    more({ended: true}); await run(1);
    const done = said();
    const next = speaking({question: 5, started: wall + 9}).step.live;
    sources[0].send('update', {step: {fields: {live: next}, add: {}, requests: []}}); await run(.5);
    return shown({read, urls, half, think, write, done, next: said(), name: $('talk-name').textContent});
  },
  async an_engine_with_no_progress_and_live_text() {
    const test = speaking({thinking: LONG, chars: [20000, 0]});
    Object.assign(test.step, {engine: false, requests: [], speed: []});
    test.situation = {key: 'no_engine', title: 'Measuring', detail: 'This engine reports no live progress.', since: wall - 9, until: null};
    sources[0].send('snapshot', test); await run(1); answerAsked(); await run(1);
    return shown(said());
  },
  async pause_to_read() {
    sources[0].send('snapshot', speaking({thinking: LONG, chars: [30000, 0]})); await run(1); answerAsked(); await run(1);
    const moving = said().thinking.length;
    $('talk-hold').onclick(); await run(1);
    const held = said().thinking.length, words = [$('talk-hold').textContent, $('talk-hold')['aria-pressed'], $('talk-left').textContent, $('talk-left').hidden];
    more({thinking: ' new', chars: [30004, 0]});
    await run(2);
    const still_held = said().thinking.length;
    sources[0].send('update', {step: {fields: {live: speaking({question: 5, started: wall + 9, thinking: 'five', chars: [4, 0]}).step.live}, add: {}, requests: []}}); await run(2);
    const other = $('talk-name').textContent;
    $('talk-hold').onclick(); answerAsked(); await run(3);
    return shown({moving, held, words, still_held, other, after: said().thinking, name: $('talk-name').textContent, button: $('talk-hold').textContent, left: $('talk-left').hidden});
  },
  async a_new_connection_does_not_type_again() {
    sources[0].send('snapshot', speaking({thinking: 'one two', chars: [7, 0]})); await run(.5); answerAsked(); await run(3);
    sources[0].send('snapshot', speaking({thinking: 'one two three', chars: [13, 0]})); await run(.25);
    return shown({...said(), asked: asked.filter(a => a.url.startsWith('/api/question')).length});
  },
  async a_new_connection_keeps_the_text() {
    sources[0].send('snapshot', speaking({thinking: LONG, chars: [20000, 0]})); await run(.5); answerAsked(); await run(1);
    sources[0].send('snapshot', speaking({thinking: `${LONG.slice(5)}after`, chars: [20005, 0]})); await run(3);
    $('talk-hold').onclick(); await run(.5);
    return shown({length: said().thinking.length, end: said().thinking.slice(-10), left: $('talk-left').hidden});
  },
  async a_coding_question() {
    const text = '### Question:\nAdd two numbers.\n\nExample 1:\n\nInput: 1 2', out = [];
    for (const records of [true, false]) {
      const test = speaking();
      if (!records) test.step.records = [];
      sources[0].send('snapshot', test); await run(.5); answerAsked(text); await run(.5);
      out.push(said().question); await visit('');
      sources[0] = sources.at(-1);
    }
    return shown({out});
  },
  async a_pause_before_the_question_loads() {
    sources[0].send('snapshot', speaking()); await run(.5);
    $('talk-hold').onclick(); await run(.5); answerAsked(); await run(.5);
    return shown(said());
  },
  async an_answer_that_did_not_come() {
    sources[0].send('snapshot', speaking({thinking: 'one', chars: [3, 0], ended: false})); await run(.5); answerAsked(); await run(1);
    return shown(said());
  },
  async no_live_text_out_of_the_measurement() {
    const test = speaking({thinking: 'one', chars: [3, 0]});
    test.situation = {key: 'paused', title: 'Paused: a person uses the rig', detail: '', since: wall - 9, until: null};
    sources[0].send('snapshot', test); await run(1);
    return shown(said());
  },
  async the_dots_of_the_thinking() {
    const test = speaking({thinking: LONG, answer: 'x', chars: [20000, 1]}), last = Math.max(...test.step.speed.map(p => p[0]));
    const request = {...copy(test.step.requests.at(-1)), id: 999, prompt: 200, start: last - 40, end: null, phases: [[last - 40, 'write']],
      points: [[last - 40, 0, 0], [last - 39, 200, 0], [last - 20, 200, 60], [last, 200, 100]]};
    test.step.requests = [{...request, lane: 0}];
    Object.assign(test.step.live, {started: last - 41, answer_at: last - 20});
    let open = 0, full = 0;
    pen.stroke = () => { open++; }; pen.fill = () => { full++; };
    sources[0].send('snapshot', {...test, now: last + 60}); await run(1); answerAsked(); draw(true); open = full = 0; draw(true);
    return shown({open, full, ring: $('ring').textContent, legend: $('thought').hidden, lane: $('lanes').children[0].children[0].children[0].textContent, at: clock.t - last});
  },
  async a_test() {
    const test = quality();
    sources[0].send('snapshot', test); await run(3);
    const first = {list: listed(), waiting: listed($('waiting')), more: $('more').textContent, score: $('score').textContent, measured: $('measured').hidden,
      bar: marks()[0].bars, sub: $('sub').textContent};
    const row = $('questions').children[0];
    sources[0].send('update', {step: {fields: {}, requests: [], add: {speed: [], memory: [], records: [{...test.step.records[0], question: 4, correct: true}]}}});
    await run(1);
    return shown({...first, after: listed(), icons: $('questions').children.map(node => [node.class, html(node.children[0].children[1])]), same: $('questions').children.includes(row)});
  },
  async an_open_question() {
    const test = quality();
    sources[0].send('snapshot', test); await run(1);
    const now = $('questions').children[0], old = $('questions').children[2], get = () => asked.filter(a => a.url.startsWith('/api/question'));
    old.open = true; old.ontoggle(); now.open = true; now.ontoggle(); await run(1);
    const urls = get().map(a => a.url), data = {expected: null, extracted: null, reason: null, error: null};
    get()[0].answer({...data, question: 3, text: '### Question:\nIs <b>3</b> **odd**?\n\n### Answer: (use the provided format with backticks)\n\n', answer: 'Yes:\n```python\nreturn 3\n```', reason: 'fail_test0:\nline 2'});
    get()[1].answer({...data, question: 4, text: 'Is 4 odd?', answer: null}); await run(1);
    const before = [opened(old), opened(now)];
    button(old).onclick(); await run(1);
    const raw = opened(old), pressed = button(old)['aria-pressed'];
    sources[0].send('update', {step: {fields: {}, requests: [], add: {speed: [], memory: [], records: [{...test.step.records[0], question: 4, correct: false}]}}});
    await run(1);
    get()[2].answer({...data, question: 4, text: 'Is 4 odd?', answer: 'Yes', expected: 'No', extracted: 'Yes'}); await run(1);
    const still_raw = opened(old) === raw;
    button(old).onclick();
    return shown({urls, before, raw, pressed, still_raw, formatted: opened(old) === before[0], after: opened(now), asked: get().length});
  },
  async the_options() {  // [answer of the model, its letter, the right letter] for each question
    const test = quality(), out = [];
    test.step.records = [1, 2, 3, 4].map(question => ({...test.step.records[0], question, test: 'gpqa', correct: question === 1}));
    sources[0].send('snapshot', test); await run(1);
    const text = 'Which?\n\nA. one\nB. two\nAnswer with just the letter.';
    for (const [question, answer, extracted, expected, reason] of [[1, 'B', 'B', 'B', 'correct'], [2, '(A).', 'A', 'B', 'wrong(exp=B,got=A)'],
      [3, 'I think that\nit is A', 'A', 'B', 'wrong(exp=B,got=A)'], [4, 'none', '?', 'B', 'truncated'], [5, null, null, null, null]]) {
      const row = [...$('questions').children].find(node => node.children[0].children[0].textContent === String(question));
      row.open = true; row.ontoggle(); await run(1);
      asked.at(-1).answer({question, text, answer, extracted, expected, reason, error: null}); await run(1);
      out.push(opened(row));
    }
    return shown({out});
  },
  async only_the_wrong() {
    const test = quality(), numbers = () => listed().map(row => row[0]), state = () => [$('all').textContent, $('all')['aria-pressed'], $('wrong').textContent, $('wrong')['aria-pressed']];
    sources[0].send('snapshot', test); await run(1);
    const first = [numbers(), state(), $('rest').hidden];
    $('wrong').onclick(); await run(1);
    const wrong = [numbers(), state(), $('rest').hidden, $('nowrong').hidden];
    const add = (question, correct) => sources[0].send('update', {step: {fields: {}, requests: [], add: {speed: [], memory: [], records: [{...test.step.records[0], question, correct}]}}});
    add(4, true); await run(1);
    const right = [numbers(), state()];
    add(5, false); await run(1);
    const more = [numbers(), state()];
    $('all').onclick(); await run(1);
    return shown({first, wrong, right, more, back: [numbers(), state(), $('rest').hidden]});
  },
  async no_wrong_answer() {
    const test = quality();
    test.step.records.splice(1);
    sources[0].send('snapshot', test); await run(1); $('wrong').onclick(); await run(1);
    return shown({list: listed(), none: $('nowrong').hidden});
  },
  async a_text_that_failed() {
    sources[0].send('snapshot', quality()); await run(1);
    const row = $('questions').children[0], get = () => asked.filter(a => a.url.startsWith('/api/question'));
    row.open = true; row.ontoggle(); await run(1);
    get()[0].answer(null); await run(1);
    const failed = row.children.at(-1).textContent;
    row.open = false; row.ontoggle(); row.open = true; row.ontoggle(); await run(1);
    return shown({failed, asked: get().length});
  },
  async a_formula_in_a_name() {
    const test = quality();
    test.step.questions[0].name = 'mass $m$ and X^{0}';
    sources[0].send('snapshot', test); await run(1);
    const name = () => $('questions').children.at(-1).children[0].children[2], first = name().children[1];
    sources[0].send('update', {campaigns: live.campaigns}); await run(1);
    return shown({name: html(name()), same: name().children[1] === first, scripts: document.head.children.length});
  },
  async an_older_test() {  // no list of questions: only their count is known
    const test = quality();
    test.step.questions = [];
    sources[0].send('snapshot', test); await run(1);
    return shown({list: listed(), waiting: listed($('waiting')).length});
  },
  async an_ended_test() {
    const test = quality();
    Object.assign(test.step, {ended: wall - 1});
    test.campaign.current = null;
    sources[0].send('snapshot', test); await run(1);
    return shown({list: listed(), more: $('more').textContent});
  },
  async ended_step() {  // the step ended with a request still open, and its end is after the last sample
    const last = Math.max(...live.step.speed.map(p => p[0])), ended = copy(live), request = ended.step.requests.at(-1);
    ended.step.ended = last + 4; request.end = request.points.at(-1)[0] = last + 2;
    sources[0].send('snapshot', ended); await run(30);
    const at = clock.t; await run(5);
    return shown({lane: $('lanes').children[request.lane].children[0].children[0].textContent, moved: clock.t - at});
  },
  async long_answer() {  // the last request of the replay writes 23,000 tokens
    const long = copy(replay), request = long.step.requests.at(-1);
    request.points.at(-1)[2] = 23000;
    let dots = 0;
    pen.arc = () => { dots++; };
    await visit('#replay=alpha/b1');
    asked.find(a => a.url.startsWith('/api/replay')).answer(long); await run(1);
    clock.t = clock.end; clock.playing = false; dots = 0; await run(0.25);
    return shown({dots, key: $('dot').textContent});
  },
  async live() { sources[0].send('snapshot', live); await run(3); return shown(); },
  async leave_a_replay_that_loads() {
    await visit('#replay=alpha/b1'); await visit('');
    sources.at(-1).send('snapshot', live); await run(1);
    asked.find(a => a.url.startsWith('/api/replay')).answer(replay); await run(1);
    const before = clock.now(); await run(3);
    return shown({live: store.data.situation !== null, moved: clock.now() - before, drawn: frames.length});
  },
  async two_replays() {
    await visit('#replay=alpha/b1'); await visit('#replay=alpha/b2');
    const [one, two] = asked.filter(a => a.url.startsWith('/api/replay')), other = copy(replay);
    other.step.id = 'b2';
    two.answer(other); await settle(); one.answer(replay); await run(1);
    return shown({step: store.data.step.id});
  },
  async an_error_in_one_picture() {
    sources[0].send('snapshot', {...live, situation: null}); await run(1);
    const failed = errors.length; sources[0].send('snapshot', live); await run(1);
    return shown({failed});
  },
  async silence() {
    sources[0].send('snapshot', live);
    for (let i = 0; i < 6; i++) { await run(15); sources[0].send('alive', {}); }
    const alive = shown({}); await run(60);
    const silent = shown({}); sources.at(-1).send('snapshot', live); await run(1);
    return {alive, silent, back: shown({})};
  },
  async the_next_campaigns() {
    const cardsOf = () => $('nexts').children.map(c => [c.href, c.children.map(part => part.class === 'needs' ? part.children.map(i => i.textContent) : part.textContent)]);
    sources[0].send('snapshot', {...live, next: null}); await run(1);
    const none = $('next').hidden;
    sources[0].send('update', {next: NEXT}); await run(1);
    const found = [$('next').hidden, cardsOf()];
    await visit('#replay=alpha/b1'); asked.find(a => a.url.startsWith('/api/replay')).answer(replay); await run(1);
    return shown({none, found, recording: $('next').hidden});
  },
  async the_screen_with_all_the_campaigns() {
    const rows = id => $(id).children.map(r => [r.tag, r.class ?? null, r.href ?? null, r.children.map(part => part.textContent ?? part)]);
    const one = {...live.campaigns[0], live: false, running: false, updated: null}, all = () => ({now: rows('list-now'), next: rows('list-next').map(r => r[3][0]), old: rows('list-old'), leave: $('leave').textContent});
    await visit('#campaigns');
    const url = sources.at(-1).url, on = document.body.names.has('index');
    sources.at(-1).send('snapshot', {...live, next: null, campaigns: [{...live.campaigns[0], name: 'Short'}, {...one, id: 'beta', title: 'Beta', running: true}, {...one, id: 'gamma', title: 'Gamma'}, {...one, id: 'delta', title: 'Delta'}]});
    await run(.5);
    asked.filter(a => a.url === '/api/steps').at(-1).answer([{id: 'gamma', steps: [{id: 'x'}, {id: 'y'}]}, {id: 'delta', steps: []}]); await run(1);
    const first = all(), title = document.title;
    sources.at(-1).send('update', {next: NEXT, campaigns: []}); await run(1);
    const second = all();
    await visit('');
    return shown({url, on, title, first, second, off: !document.body.names.has('index')});
  },
  async the_queues_that_did_not_start() {
    const data = queue(), plan = (id, phase) => ({id, phase, status: 'planned', started: null, ended: null, parts_total: null, parts_done: 0, answers: null, title: `Title of ${id}`});
    data.campaign.steps.push(plan('p1', 'one'), plan('p2', 'one'), plan('p3', 'two'), plan('p4', 'three'));
    data.campaign.phases.push(...['one', 'two', 'three', 'four'].map(id => ({id, title: `Phase ${id}`})));
    sources[0].send('snapshot', data); await run(.5); recorded(); await run(1);
    const three = cards().slice(-4);
    data.campaign.steps.push(plan('p5', 'four'), plan('p6', 'four'));
    sources[0].send('snapshot', data); await run(1);
    const four = cards().slice(-3), bar = pieces($('route').children.at(-1));
    $('route').children.at(-1).onclick(); await run(1);
    return shown({three, four, bar, open: cards().slice(-2)});
  },
  async the_step_after_a_pause() {
    const data = queue(live, {current: null, name: 'Short'});
    data.campaign.steps[4].status = 'ok'; data.situation = {key: 'cooldown', title: 'Cooling down before the next step', detail: '', since: wall, until: wall + 300};
    sources[0].send('snapshot', data); await run(1);
    const waits = [$('sub').textContent, $('campaign').textContent, $('campaign').title === live.campaign.title];
    sources[0].send('update', {campaign: {...data.campaign, live: false, running: true}}); await run(1);
    return shown({waits, between: $('mode').textContent});
  },
  async the_pulse() {  // live, then a replay, then live again, then a campaign that ended
    sources[0].send('snapshot', live); await run(1);
    const first = shown();
    await visit('#replay=alpha/b1'); asked.find(a => a.url.startsWith('/api/replay')).answer(replay); await run(1);
    const old = shown();
    await visit(''); sources.at(-1).send('snapshot', live); await run(1);
    const back = shown();
    sources.at(-1).send('update', {campaign: {...live.campaign, live: false, running: false}}); await run(1);
    const ended = shown();
    sources.at(-1).send('snapshot', {...live, situation: {...live.situation, key: 'no_data'}}); await run(1);
    const quiet = $('mode').names.has('quiet');
    sources.at(-1).send('snapshot', live); await run(1);
    return {first, old, back, ended, quiet, again: !$('mode').names.has('quiet')};
  },
  async dead_queue() {
    sources[0].send('snapshot', {...live, situation: {key: 'dead', title: 'The queue ended without closing', detail: '', since: wall - 9000}});
    await run(1); return shown();
  },
  async slow_frames() {
    await visit('#replay=alpha/b1'); asked.find(a => a.url.startsWith('/api/replay')).answer(replay); await run(1);
    const before = clock.t; await run(4);
    return shown({speed: (clock.t - before) / 4});
  },
};
SCENARIOS[scenario]().then(result => console.log(JSON.stringify(result)));
