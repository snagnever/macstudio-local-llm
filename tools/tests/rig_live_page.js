// Run the code of the live page with a false screen, clock and network. usage: node rig_live_page.js PAGE DATA SCENARIO
// DATA is {live, replay}: two snapshots of reader.py. It prints what the page shows, as JSON.
'use strict';
const fs = require('fs');
const path = require('path');
const {Node, html, pen} = require('./rig_live_dom.js');
const [page, dataFile, scenario] = process.argv.slice(2);
const code = fs.readFileSync(path.join(path.dirname(page), 'format.js'), 'utf8') + fs.readFileSync(page, 'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
const {live, replay} = JSON.parse(fs.readFileSync(dataFile, 'utf8'));
const copy = value => JSON.parse(JSON.stringify(value));

const ids = {}, $ = id => ids[id] ??= new Node();
const document = {body: new Node(), documentElement: new Node(), hidden: false, getElementById: $, createElement: tag => new Node(tag),
  createElementNS: (_, tag) => new Node(tag), head: new Node('head'), addEventListener() {},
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
const {clock, store} = new Function(...Object.keys(env), `${code}\nreturn {clock, store};`)(...Object.values(env));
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

const SCENARIOS = {
  async a_test() {
    const test = quality();
    sources[0].send('snapshot', test); await run(3);
    const first = {list: listed(), waiting: listed($('waiting')), more: $('more').textContent, score: $('score').textContent, measured: $('measured').hidden,
      bar: $('route').children[0].children[1].children[0].children[0].children[1].style.width, sub: $('sub').textContent};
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
  async another_campaign() {
    sources[0].send('snapshot', live); await run(1);
    const alone = $('pick').hidden;
    sources[0].send('update', {campaigns: [{...live.campaigns[0], id: 'beta', title: 'Beta'}, ...live.campaigns]}); await run(1);
    return shown({alone, hidden: $('pick').hidden, options: $('pick').children.map(o => o.children[0])});
  },
  async the_campaign_is_gone() {
    sources[0].send('snapshot', {...live, campaign: null, step: null, campaigns: [{...live.campaigns[0], id: 'beta'}]}); await run(1);
    return shown({hidden: $('pick').hidden});
  },
  async the_pulse() {  // live, then a replay, then live again, then a campaign that ended
    sources[0].send('snapshot', live); await run(1);
    const first = shown();
    await visit('#replay=alpha/b1'); asked.find(a => a.url.startsWith('/api/replay')).answer(replay); await run(1);
    const old = shown();
    await visit(''); sources.at(-1).send('snapshot', live); await run(1);
    const back = shown();
    sources.at(-1).send('update', {campaign: {...live.campaign, live: false}}); await run(1);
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
