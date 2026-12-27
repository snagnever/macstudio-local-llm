// Run the code of the live page with a false screen, clock and network. usage: node rig_live_page.js PAGE DATA SCENARIO
// DATA is {live, replay}: two snapshots of reader.py. It prints what the page shows, as JSON.
'use strict';
const fs = require('fs');
const [page, dataFile, scenario] = process.argv.slice(2);
const code = fs.readFileSync(page, 'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
const {live, replay} = JSON.parse(fs.readFileSync(dataFile, 'utf8'));
const copy = value => JSON.parse(JSON.stringify(value));

let pen_arc = () => {};
const pen = new Proxy({}, {get: (_, name) => name === 'arc' ? () => pen_arc() : () => {}, set: () => true});
class Node {
  constructor() { this.dataset = {}; this.style = {}; this.children = []; this.textContent = ''; this.hidden = false; this.clientWidth = 800; this.names = new Set();
    this.classList = {add: n => this.names.add(n), remove: n => this.names.delete(n), contains: n => this.names.has(n),
      toggle: (n, on) => on ? this.names.add(n) : this.names.delete(n)}; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  setAttribute(name, value) { this[name] = value; }
  addEventListener() {}
  getContext() { return pen; }
}
const ids = {}, $ = id => ids[id] ??= new Node();
const document = {body: new Node(), documentElement: new Node(), hidden: false, getElementById: $, createElement: () => new Node(),
  createElementNS: () => new Node(), addEventListener() {},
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
const env = {document, location, EventSource, fetch, performance: {now: () => now}, setTimeout: setTimeout_, clearTimeout: clearTimeout_,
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
const shown = more => ({say: $('say').textContent, sub: $('sub').textContent, mode: $('mode').textContent,
  lost: document.body.names.has('lost'), sources: sources.length, errors, ...more});

/* A quality test with 6 questions and 3 answers. */
function quality() {
  const test = copy(live), row = {kind: 'question', test: 'livecodebench', of: 6, prompt: 200, output: 900, time_s: 8, write_tps: 118, cached: null};
  test.step.records = [[1, true], [2, false], [3, null]].map(([question, correct]) => ({...row, question, correct, t: wall - 90 + question, cut: question === 2, failed: false}));
  test.step.questions = [1, 2, 3, 4, 5, 6].map(question => ({question, name: `Problem ${question}`, detail: 'leetcode, hard'}));
  test.campaign.steps[0].parts_total = null;
  return test;
}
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
    return shown({...first, after: listed(), same: $('questions').children.includes(row)});
  },
  async an_open_question() {
    const test = quality();
    sources[0].send('snapshot', test); await run(1);
    const now = $('questions').children[0], old = $('questions').children[2], get = () => asked.filter(a => a.url.startsWith('/api/question'));
    old.open = true; old.ontoggle(); now.open = true; now.ontoggle(); await run(1);
    const urls = get().map(a => a.url), data = {expected: null, extracted: null, reason: null, error: null};
    get()[0].answer({...data, question: 3, text: 'Is <b>3</b> odd?', answer: 'Yes', reason: 'pass'});
    get()[1].answer({...data, question: 4, text: 'Is 4 odd?', answer: null}); await run(1);
    const texts = node => node.children.at(-1).children.map(part => part.children?.[0] ?? part);
    const before = [texts(old), texts(now)];
    sources[0].send('update', {step: {fields: {}, requests: [], add: {speed: [], memory: [], records: [{...test.step.records[0], question: 4, correct: false}]}}});
    await run(1);
    get()[2].answer({...data, question: 4, text: 'Is 4 odd?', answer: 'Yes', expected: 'No', extracted: 'Yes'}); await run(1);
    return shown({urls, before, after: texts(now), asked: get().length});
  },
  async a_text_that_failed() {
    sources[0].send('snapshot', quality()); await run(1);
    const row = $('questions').children[0], get = () => asked.filter(a => a.url.startsWith('/api/question'));
    row.open = true; row.ontoggle(); await run(1);
    get()[0].answer(null); await run(1);
    const failed = row.children.at(-1).children[0].children[0];
    row.open = false; row.ontoggle(); row.open = true; row.ontoggle(); await run(1);
    return shown({failed, asked: get().length});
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
    pen_arc = () => { dots++; };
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
