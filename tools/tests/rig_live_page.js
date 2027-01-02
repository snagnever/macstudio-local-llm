// Run the code of the live page with a false screen, clock and network. usage: node rig_live_page.js PAGE DATA SCENARIO
// DATA is {live, replay}: two snapshots of reader.py. It prints what the page shows, as JSON.
'use strict';
const fs = require('fs');
const path = require('path');
const {Node, Text, html, pen} = require('./rig_live_dom.js');
const [page, dataFile, scenario] = process.argv.slice(2);
const code = ['format.js', 'motion.js', 'enter.js', 'talk.js', 'replay.js', 'pause.js', 'check.js', 'scene.js', 'cost.js', 'speed.js', 'profile.js', 'predictions.js', 'result.js', 'guide.js', 'agent.js'].map(name => fs.readFileSync(path.join(path.dirname(page), name), 'utf8')).join('\n') + fs.readFileSync(page, 'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
const {live, replay} = JSON.parse(fs.readFileSync(dataFile, 'utf8'));
const copy = value => JSON.parse(JSON.stringify(value));

const clicks = {};  // what the document hears
const ids = {}, $ = id => ids[id] ??= new Node();
const document = {body: new Node(), documentElement: new Node(), hidden: false, getElementById: id => $(id).gone ? null : $(id), createElement: tag => new Node(tag),
  createElementNS: (_, tag) => new Node(tag), createTextNode: data => new Text(data),
  createRange: () => ({selectNodeContents(node) { this.node = node; }, getBoundingClientRect() { return this.node.getBoundingClientRect(); }}), head: new Node('head'), addEventListener: (kind, f) => { (clicks[kind] ??= []).push(f); },
  querySelectorAll: () => [10, 30, 120].map(x => Object.assign(new Node(), {dataset: {x: String(x)}}))};

let now = 0, frames = [], timers = [], added = 0;  // added: the places that the page put in the history
const wall = live.now, listeners = {}, location = {hash: '', protocol: scenario.endsWith('of_a_visitor') ? 'https:' : 'http:', hostname: 'mac.test'}, navigator = {onLine: true}, sources = [], asked = [], errors = [];
const setTimeout_ = (f, ms = 0) => timers.push({f, at: now + ms}) && timers.at(-1);
const setInterval_ = (f, ms) => { const again = () => { f(); setTimeout_(again, ms); }; return setTimeout_(again, ms); };
const clearTimeout_ = timer => { timers = timers.filter(one => one !== timer); };
/* What a person sees. see(...nodes) says that these nodes are on the screen now. */
let sight = null;
const changes = [], watched = new Set(), see = (...nodes) => sight(nodes.filter(one => watched.has(one)).map(target => ({target, isIntersecting: true}))), changed = () => {  // an attribute is a text here, and enter.js writes one style of a bar
  for (const id of ['route', 'result']) for (const one of $(id).querySelectorAll('i')) if (typeof one.style === 'string') one.style = {text: one.style};
  changes.forEach(f => f([]));
};
class IntersectionObserver { constructor(f) { sight = f; } observe(node) { watched.add(node); } unobserve(node) { watched.delete(node); } disconnect() { watched.clear(); } }
class MutationObserver { constructor(f) { changes.push(f); } observe() {} }
class EventSource {
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSED = 2;
  constructor(url) { this.url = url; this.readyState = 1; this.on = {}; sources.push(this); }
  addEventListener(kind, f) { this.on[kind] = f; }
  close() { this.readyState = 2; }
  send(kind, data) { if (this.readyState !== 2) this.on[kind]?.({data: JSON.stringify({now: wall + now / 1000, ...data})}); }
}
const fetch = (url, options) => new Promise(answer => asked.push({url, signal: options?.signal, answer: data => answer({ok: true, status: 200, json: async () => copy(data)}),
  fail: status => answer({ok: false, status, json: async () => { throw new Error('no JSON'); }})}));
const replays = () => asked.filter(a => a.url.startsWith('/api/replay'));
const history = {replaceState: (_, __, hash) => { location.hash = hash; }, pushState: () => { added++; }};
const kept = {phases: 'scroll'}, localStorage = {getItem: key => kept[key] ?? null, setItem: (key, value) => { kept[key] = value; }, removeItem: key => { delete kept[key]; }};  // the view with everything about each phase
const screen = {wide: false, turn: null, still: false, phone: false};  // a small screen, until a test makes it wide. still: the person asked for less motion
const env = {window: {}, localStorage, document, location, navigator, history, EventSource, IntersectionObserver, MutationObserver, fetch, performance: {now: () => now}, setTimeout: setTimeout_, clearTimeout: clearTimeout_,
  setInterval: setInterval_, requestAnimationFrame: f => frames.push(f), matchMedia: query => ({get matches() { return query === '(max-width:759px)' ? screen.phone : query.includes('min-width') ? screen.wide : query.includes('reduced-motion') && screen.still; }, addEventListener: (_, f) => { if (query.includes('min-width')) screen.turn = f; }}),
  getComputedStyle: () => ({getPropertyValue: name => name}), devicePixelRatio: 1, innerWidth: 1000, innerHeight: 800, scrollY: 0, scrollTo() {},
  addEventListener: (kind, f) => { listeners[kind] = f; }};
if (scenario.startsWith('first_view')) ({first_view_none: () => { delete kept.phases; }, first_view_old: () => { kept.phases = 'gone'; }, first_view_closed: () => { localStorage.getItem = localStorage.setItem = () => { throw new Error('denied'); }; }})[scenario]();
const start = () => new Function(...Object.keys(env), `${code}\nreturn {clock, store, draw, contents, cost, setSpeed, enter, predictions, guide, charts, rows};`)(...Object.values(env));
const {clock, store, draw, contents, cost, setSpeed, enter, predictions, guide, charts, rows: questionRows} = start();
function startAgain() {  // the browser opens the page again: only what it kept is still there
  frames = []; timers = [];
  for (const id of Object.keys(ids)) delete ids[id];
  start();
}
const settle = () => new Promise(done => setImmediate(done));
async function run(seconds, step = 250) {  // time passes, with a frame each `step` ms
  for (const end = now + seconds * 1000; now < end;) {
    now += step;
    for (const timer of timers.filter(one => one.at <= now)) { clearTimeout_(timer); timer.f(); }
    for (const f of frames.splice(0)) try { f(now); } catch (error) { errors.push(String(error)); }
    await settle();
  }
}
async function hide(seconds, meanwhile) {  // a tab in the background: its timers run and it gets no picture
  const kept = frames; frames = [];
  meanwhile(); await run(seconds);
  frames = [...kept, ...frames];
}
const visit = async hash => { location.hash = hash; listeners.hashchange(); await settle(); };
const shown = more => ({say: $('say').textContent, sub: $('sub').textContent, mode: $('mode').textContent, pulse: $('mode').names.has('live'),
  lost: document.body.names.has('lost'), sources: sources.length, errors, ...more});

const PACK = {id: 'fn-concise', known: true, name: 'Fast', base: 'Flash-Next', base_repo: 'Qwen/Flash-Next', maker: 'Qwen', tune: 'Swift 1.5 fine-tune', total: '125B', active: '6B', layers: 48, experts: 512, experts_active: '10 + 1 shared',
  context: '262K', repo: 'ukisai/Fast-GGUF', rev: '0142554', quant: 'GGUF IQ4_XS, n-gram table Q8_0', draft: 'DFlash2, incoai/Fast-DFlash2 @ a22a174', lora: null, disk: 123.3, ngram: 54.4, memory: {'Splash 1.9.2': 71.1}, effort: 'xhigh',
  sampling: 'temperature 1.0, as the maker recommends', engine: 'splash-1.9.2', engine_name: 'Splash 1.9.2'};
/* The rows of a table or of a list of terms: the text of each cell. */
const nodesIn = (node, tags) => (node.children ?? []).flatMap(one => tags.includes(one.tag) ? [one] : nodesIn(one, tags));
const listOf = node => nodesIn(node, ['li']).map(li => { li.children[0].style_ = li.children[0].style; return li; });
const rowsIn = node => nodesIn(node, ['tr', 'dt']).map(one => one.tag === 'tr' ? one.children.map(cell => cell.textContent) : [one.textContent, one.parent.children[1].textContent]);

/* What the page says about its connection, and what a person can do. */
const meeting = () => ({say: $('say').textContent, sub: $('sub').textContent, next: $('next').hidden ? null : $('next').textContent, again: !$('again').hidden,
  blank: document.body.names.has('blank'), lost: document.body.names.has('lost'), trying: document.body.names.has('trying'), cut: document.body.dataset.cut ?? null,
  links: $('elsewhere').hidden ? null : ['else-tracker', 'else-reports', 'else-panel'].filter(id => !$(`${id}-line`).hidden).map(id => $(id).href)});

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
  test.step.live = {question: 4, started: wall, read: null, thinking: '', answer: '', chars: [0, 0], answer_at: null, ended: null, tokens: [], ...fields};
  return test;
}
const more = text => sources.at(-1).send('update', {step: {fields: {}, add: {}, requests: [], text}});
const answerAsked = (text = 'Is 4 odd?') => asked.filter(a => a.url.startsWith('/api/question')).at(-1).answer({question: 4, text, answer: null});
/* A recording with the text of three questions, which the service gives in two parts. It does not play. */
const PARTS = t0 => {
  const row = {text: 'Is 1 odd?', ended: true, read: [[1, 0, 20, 4], [2, 20, 20, 4]], rows: [[3, 0, 'one two '], [4, 0, 'three four'], [6, 1, '**Yes**']]};
  return [{from: null, next: t0 + 100, tries: [{...row, question: 1, started: t0 + 10, until: t0 + 50}, {...row, question: 2, started: t0 + 60, until: t0 + 90, ended: false, text: null}]},
    {from: t0 + 100, next: null, tries: [{...row, question: 3, started: t0 + 100, until: t0 + 150, text: 'Is 3 odd?'}]}];
};
async function playing(texts = true) {
  const test = copy(replay), t0 = test.step.started, [first] = test.step.requests, parts = () => asked.filter(a => a.url.startsWith('/api/texts'));
  Object.assign(test.step, {texts, records: [{kind: 'question', test: 'gpqa', question: 1, of: 3, t: t0 + 50, prompt: 20, output: 40, thinking: 30, correct: true, failed: false}],
    requests: [{...copy(first), id: 7, lane: 0, prompt: 20, cached: 0, thinking: null, start: t0 + 200, end: t0 + 250, phases: [[t0 + 200, 'write']], points: [[t0 + 200, 20, 0], [t0 + 250, 20, 9]]}]});
  await visit('#replay=alpha/b1');
  asked.find(a => a.url.startsWith('/api/replay')).answer(test); await run(.25); clock.playing = false; await run(.25);
  return {t0, parts, go: async s => { clock.t = t0 + s; await run(.5); }};
}
/* The three stages of the live text: the state (on, done, later or bad), the word and the number. Their marks are the ones of the drawing. */
const signOf = node => node.children[0]?.class ?? '';
const stages = () => ($('talk-hold').earlier ?? []).filter(s => !s.hidden).map(({class: kind, children: [, word, count]}) => [kind || 'done', word.textContent, count.textContent]);
const marks = () => $('talk-hold').earlier.map(({children: [mark]}) => signOf(mark));
const scale = () => $('work').title || null;  // the scale of the drawing is a note of it
const lane = i => { const [mark, word, reads, out] = $('lanes').children[i].children[0].children; return [signOf(mark), word.textContent, reads.textContent, out.textContent]; };
const key = () => ['square', 'ring', 'dot'].map(id => $(id).textContent);
/* What one picture draws: the squares (an empty one and the read part), the open dots and the full ones. */
function drawing() {
  const n = {squares: 0, open: 0, full: 0};
  Object.assign(pen, {fillRect: () => { n.squares++; }, stroke: () => { n.open++; }, fill: () => { n.full++; }});
  draw(true);
  return n;
}
/* The colors of the open dots and the full ones that do not move. */
function colorsOf() {
  const colors = {open: new Set(), full: new Set()}, plain = value => value.startsWith('--');
  Object.assign(pen, {fillRect: () => {}, stroke: () => { colors.open.add(pen.style.strokeStyle); }, fill: () => { colors.full.add(pen.style.fillStyle); }});
  draw(true);
  return Object.fromEntries(Object.entries(colors).map(([kind, all]) => [kind, [[...all].filter(plain), [...new Set([...all].filter(c => !plain(c)).flatMap(c => c.match(/--[a-z-]+/g)))].sort()]]));
}
const said = () => ({hidden: $('talk').hidden, state: $('talk-state').textContent, stages: stages(), class: $('talk').class, start: $('talk-start').textContent, question: $('talk-question').children.map(html).join(''),
  thinking: $('talk-thinking').textContent, answer: $('talk-answer').children.map(html).join(''), reply: $('talk-reply').hidden, title: $('say').textContent, work: $('work').hidden, engine: $('engine').hidden});

/* A pause of 12 minutes before the last phase. b1 ended 60 s before the data. */
function pausing(fields = {}) {
  const data = queue(live, {current: null}), since = data.now - 60.5;
  Object.assign(data.campaign.steps[4], {status: 'ok', started: since - 197, ended: since, answers: null});
  data.situation = {key: 'cooldown', title: 'Planned pause', detail: 'Nothing is stuck.', since, until: since + 720,
    pause: {since, until: since + 720, late: false, limit_c: 50, before: 'b1', next: 'm1', next_s: 130, ...fields}};
  data.step.records = [{kind: 'probe', t: since - 9, scenario: 'cold', prompt: 100000, cached: 0, ttft_ms: 100000, output: 200, write_tps: 90, failed: false},
    {kind: 'probe', t: since - 5, scenario: 'identical', prompt: 100000, cached: 99000, ttft_ms: 900, output: 200, write_tps: 94, failed: false}];
  return data;
}

/* A person uses the Mac since 5 minutes. The pause ended an earlier try of b1, which has 12 answers of 100. */
function lent(after = 'goes_on', next = 'b1') {
  const data = queue(live, {current: null}), since = data.now - 300, step = data.campaign.steps[4];
  Object.assign(step, {status: after === 'starts' ? 'ok' : 'interrupted', ended: since, answers: {right: 9, wrong: 3, none: 0, open: 0, of: 100}});
  data.situation = {key: 'paused', title: 'Paused: a person uses the rig', detail: 'The queue goes on after the command rig resume.', since, until: null, asked: null};
  data.campaign.pauses = [{requested: since - 90000, started: since - 89700, ended: since - 86100, next: 'm1', interrupted: false, after: null}, {requested: since - 9000, started: since - 8990, ended: null, next: 'gone', interrupted: true, after: null},
    {requested: since - 360, started: since, ended: null, next, interrupted: after !== 'starts', after}];
  if (!after) data.campaign.pauses = [];  // a queue with older tools
  return data;
}

/* The steps: a queue with a step in each state. b1 runs, or it is the recording on the page. */
const SCREEN_IDS = ['which', 'title', 'about', 'rivals', 'state', 'top', 'data', 'list'];
/* A number as a person sees it: a digit that rolls shows the one that goes out, and "_" is an empty place. */
const seenIn = node => node.childNodes.map(c => c.nodeType === 3 ? c.data : `${c.class}`.split(' ').includes('unseen') ? '' : c.class === 'digit roll' ? c['data-a'] || '_' : seenIn(c)).join('');
const withClass = (node, name) => (node.children ?? []).flatMap(c => [...(`${c.class ?? ''}`.split(' ').includes(name) ? [c] : []), ...withClass(c, name)]);
/* A step that compares predictions: the noise, a change that moves nothing, and a change that moves a little. */
function predicted() {
  const data = queue(), from = data.now - 300, base = {kind: 'predictions', group: 'GSQ-RCO, about 3 bits', noise: false, limit: 2, places: 258, failed: false};
  Object.assign(data.step, {server: false, engine: false, interval_s: null, started: from, ended: null, speed: [], requests: [], plan: null, progress: null, questions: [], other_records: 0, memory: [], records: []});
  data.situation = {key: 'running', title: 'Running the step', detail: '', since: from, until: null};
  return {data, runs: [{...base, side: 'No change, smaller parts', noise: true, kl: 0.0016676, same: 0.98837, t: from + 60}, {...base, side: 'PR 1706', kl: 0, same: 1, t: from + 120},
    {...base, side: 'State in BF16', kl: 0.0022001, same: 0.98062, t: from + 180}]};
}
function movesOf() {
  const box = $('steps'), lanes = withClass(box, 'lane').filter(one => !/names|ticks/.test(one.class)), ticks = withClass(box, 'ticks')[0], say = withClass(box, 'found')[0], drawing = lanes[0]?.children[1].children[0].innerHTML ?? '';
  const progress = withClass(box, 'runs')[0];
  return {lanes: lanes.map(one => [...one.children.filter((_, i) => i !== 1).map(c => c.textContent), one.children[1].children[0].innerHTML.match(/<rect[^>]* width="([^"]*)"/)?.[1] ?? '']),
    names: [box['aria-label'], contents.find(c => c.id === 'steps').label.textContent, box.querySelectorAll('h2')[0]?.textContent], over: withClass(box, 'over').filter(one => /lane/.test(one.class)).length,
    found: say ? [say.class, say.textContent] : null, limit: drawing.match(/class="limit" x1="([^"]*)"/)?.[1] ?? null, ticks: ticks?.children[1].children.map(c => c.textContent),
    what: withClass(box, 'what')[0]?.textContent, how: withClass(box, 'how')[0]?.children.map(c => c.children[0].textContent), limits: withClass(box, 'limits')[0]?.children.map(c => c.textContent) ?? null,
    runs: progress ? [withClass(box, 'sub')[0].textContent, progress.children.map(i => i.class ?? '')] : null};
}
function queue(from = live, fields = {}) {
  const data = copy(from), step = (id, phase, status, ended) => ({id, phase, status, stage: null, started: ended && ended - 600, ended, parts_total: null, parts_done: 0, title: `Title of ${id}`});
  data.campaign.phases = [['old', 'HumanEval'], ['many', 'Speed probe'], ['gpqa', 'GPQA'], ['a', 'LiveCodeBench'], ['last', 'MMLU']].map(([id, title]) => ({id, title}));
  data.campaign.steps = [step('h1', 'old', 'ok', wall - 9000), step('s1', 'many', 'ok', wall - 8000), step('s2', 'many', 'failed', wall - 7000), step('g1', 'gpqa', 'ok', wall - 6000),
    {...data.campaign.steps.find(s => s.id === 'b1')}, step('m1', 'last', 'pending', null)];
  Object.assign(data.campaign, {live: true, current: 'b1', ...fields});
  if (!('running' in fields)) data.campaign.running = data.campaign.live;
  if (!('closed' in fields)) data.campaign.closed = data.campaign.running ? false : null;  // null: nothing says its status
  data.campaigns = [{...data.campaigns[0], live: data.campaign.live}];
  return data;
}
/* The check of an answer: a live test with a grader, and what its line and its details show. */
function graded(check, fields = {}) {
  const test = speaking(fields);
  test.campaign.live = true;
  test.step.check = check && {of: null, done: null, reason: null, code: null, question: 4, ...check};
  return test;
}
const quiet = test => { test.step.live = null; return test; };  // no live text, so a check does not wait for its last words
const opens = async check => { await visit(''); sources.at(-1).send('snapshot', graded(check)); await run(.5); };  // a page that opens now: its result does not play
function verdictLine() {
  const body = $('verdict-body'), more = $('verdict-more'), one = (name, root = body) => withClass(root, name)[0];
  return {hidden: $('verdict').hidden, whose: one('whose')?.textContent ?? null, name: one('open-it')?.textContent ?? null, word: one('is')?.textContent ?? null, sentence: one('why')?.textContent ?? null, note: one('why', more)?.textContent ?? null,
    more: !$('fold').hidden, facts: (one('reason', more)?.children ?? []).map(row => row.children.map(cell => cell.textContent)), bar: !!one('tests-run'), checked: $('engine').names.has('checked')};
}
const OUTPUT = {kind: 'output', test: 33, input: '<b>1 & 2', expected: '9', got: '10', many: false}, WRONG = {state: 'wrong', of: 44, done: 33, reason: OUTPUT};
const CHECKS = [
  {state: 'checking', of: 44, done: 12}, {state: 'checking'}, {state: 'right', of: 43, done: 43}, {state: 'right'}, WRONG,
  {...WRONG, reason: {...OUTPUT, input: '1', got: '', many: true}},
  {state: 'wrong', of: 24, done: 1, reason: {kind: 'error', test: 1, input: '1', expected: '9', error: 'TypeError: x'}},
  {state: 'wrong', reason: {kind: 'error', error: 'AssertionError'}},
  {state: 'wrong', of: 40, done: 7, reason: {kind: 'timeout', test: 7, input: '1', expected: '9'}},
  {state: 'wrong', reason: {kind: 'choice', expected: 'D', got: 'B'}}, {state: 'wrong', reason: {kind: 'value', expected: '4', got: '5'}},
  {state: 'wrong', reason: {kind: 'missing', what: 'code'}}, {state: 'wrong', reason: {kind: 'missing', what: 'result'}}, {state: 'wrong', reason: {kind: 'cut'}},
  ...['fail_test32:mismatch', 'fail_test0:timeout', 'fail_test0:runtime_error: x', 'wrong(exp=D,got=B)', 'truncated', 'no_code', 'no_boxed', 'wrong(exp=C,got=?)', 'no_tests', 'no_fn_name'].map(code => ({state: 'wrong', code})), {state: 'wrong'},
  {state: 'open'}, {state: 'none'}, {state: 'failed'}];
function heard(node) {  // each text that the node gets from now on
  const all = []; let {children} = node;
  Object.defineProperty(node, 'children', {get: () => children, set: now => { children = now; all.push(now.join('')); }});
  return all;
}
/* Question 4 has its answer, and then its check, its record and, with `next`, the start of question 5 come in one update. */
const ANSWERED = {read: [20, 20, 0], thinking: 'one', answer: 'No', chars: [3, 2], answer_at: wall};
async function answered(check = null, fields = {}) { sources[0].send('snapshot', graded(check, {...ANSWERED, ...fields})); await run(1); answerAsked(); await run(3); }
function result(check = WRONG, next = false) {
  const {records} = quality().step, row = {...records[1], question: 4, correct: check.state === 'right', t: wall, cut: false}, full = {of: null, done: null, reason: null, code: null, question: 4, ...check};
  const live = next ? {live: {question: 5, started: wall + 9, read: null, thinking: '', answer: '', chars: [0, 0], answer_at: null, ended: null, tokens: []}} : {};
  sources[0].send('update', {step: {fields: {check: full, ...live}, add: {records: [row]}, requests: [], ...(next ? {} : {text: {ended: true}})}});
}
async function looks(seconds, step = 250) {  // what the page shows in each picture: the word, the sentence, the score, the title, the state of question 4 in the list and the stage
  const all = [];
  for (let i = 0; i < seconds * 1000 / step; i++) {
    await run(step / 1000, step);
    const c = verdictLine(), row = listed().find(([number]) => number === '4');
    all.push({word: c.word, sentence: c.sentence, score: $('score').textContent, title: $('say').textContent, sub: $('sub').textContent, contents: contents.find(one => one.id === 'test').value.textContent, state: row[1], stage: stages().at(-1)});
  }
  return all;
}
const once = values => values.filter((value, i) => value !== values[i - 1]);  // each value one time
const recorded = (...ids) => asked.filter(a => a.url === '/api/steps').at(-1).answer([{id: 'alpha', steps: ids.map(id => ({id}))}]);
/* What the page shows of each phase with a name: its state, its link, the words of its score, the label of the live phase, its sign, its bar in percent. */
/* A campaign that ended, with the numbers of two models in two tests. The answers of a question have the same place in the points of both. */
const tableOf = box => withClass(box, 'duel').flatMap(t => t.children.slice(2)).map(body => body.children.map(row => row.children.map(cell => cell.textContent)));
const tilesOf = box => withClass(box, 'tile').map(t => [t.children[0].textContent, t.children[1].textContent, t.children[2].textContent, withClass(t, 'unseen').map(u => u.textContent), t.children[3].children.filter(c => c.tag === 'b').map(b => b.children.at(-1).textContent ?? b.children.at(-1))]);
const circles = node => (node.children ?? []).flatMap(c => [...(c.tag === 'circle' ? [c] : []), ...circles(c)]);
const finalPhase = () => { const [node] = withClass($('route'), 'final'); return node ? [node.class, node.href ?? null, node['aria-current'] ?? null] : null; };
const ALIBABA = {provider: 'Alibaba', as_of: '2026-12-30', name: null, mark: null, at_most: false}, SIMILAR = {...ALIBABA, name: 'Qwen3.8 Flash', mark: 'similar'};
function measuredCampaign() {
  const step = (id, phase, title, model_id) => ({id, phase, status: 'ok', started: wall - 900, ended: wall - 300, parts_total: null, parts_done: 0, title, model_id, answers: null});
  const steps = [step('s0', 'a', 'Flash-Next Swift 1.5 (slot 1/c)', 'flash'), step('s1', 'a', 'Qwen4-35B base (slot 0/o)', 'qwen'), step('s3', 'b', 'Flash-Next Swift 1.5 (slot 1/c)', 'flash'), step('s4', 'b', 'Qwen4-35B base (slot 0/o)', 'qwen')];
  const real = (ratio, low, high) => ({ratio, low, high, reads: 'likely real'}), noise = (ratio, low, high) => ({ratio, low, high, reads: 'within noise'}), spread = {written: [1000, 100, 900, 2000, 3000], time_s: [10, 1, 9, 20, 30], tps: [100, 94, 100, 114, 120]};
  const model = (name, id, more) => ({model: name, step: id, effort: 'high', answers: 200, cut: 0, total_written: 200000, total_read: 40000, written: 1000, thinking: 900, time_s: 276, tps: 100.1, spread, right: 80, of: 100, rounds: [{right: 80, of: 100}], again: null, energy: null, total_energy: null, waits: false, points: [[1000, 10, true], [2000, 20, true], [500, 5, false]], ...more});
  const usage = [{test: 'livecodebench', unit: 'question', common: 100, all: true, models: [
    model('flash', 's0', {api: .0131028, price: SIMILAR, total_api: 2.62, energy: 4.68085, total_energy: 936.2, split: {api: [.956504, .353776], energy: [337.0212, 131.0638]}, points: [[1000, 10, true, 1, .01], [2000, 20, true, 2, .02], [500, 5, false, 1, .005]], right: 89.5, rounds: [{right: 88, of: 100}, {right: 91, of: 100}], again: {only: [4, 7], of: 100, p: 0.549, reads: 'within noise'}}),
    model('qwen', 's1', {api: .0148566, price: ALIBABA, total_api: 1.49, energy: 5.148, total_energy: 514.8, split: {api: [.98, .50566], energy: [339.768, 175.032]}, written: 2000, thinking: 1990, time_s: 272.7, tps: 151, right: 66, rounds: [{right: 66, of: 100}], cut: 9, points: [[4000, 20, true, 2, .03], [1500, 15, false, 1, .02], [800, 4, false, 1, .01]],
      ratios: {right: real(.74, .64, .84), written: real(2, 1.5, 2.4), thinking: real(2.2, 1.6, 2.6), time_s: noise(.99, .84, 1.16), tps: real(1.51, 1.48, 1.53), written_right: real(2.71, 2.1, 3), time_right: real(1.04, 1.01, 1.08), energy_right: real(1.49, 1.2, 1.8)}})]},
  {test: 'tool-eval-bench', unit: 'task', common: 3, all: true, models: [model('flash', 's3', {right: 2, of: 3, rounds: [{right: 2, of: 3}], thinking: null, tps: null}), model('qwen', 's4', {right: 3, of: 3, rounds: [{right: 3, of: 3}], thinking: null, tps: null, ratios: {written: {ratio: 1, low: null, high: null, reads: 'not enough data'}, time_s: null}})]}];
  const compared = (test, a, b, right, only, of, p, reads) => ({test, of, sides: [{model: 'flash', step: a, right: right[0], effort: 'xhigh'}, {model: 'qwen', step: b, right: right[1], effort: 'high'}], rounds: [{right, only, of, p, reads}], more: []});
  return {...live.campaign, live: false, running: false, closed: true, current: null, regraded: false, result: null, technical: null, energy_price: {usd_per_kwh: .13, without_taxes: true}, steps, phases: [{id: 'a', title: 'LiveCodeBench hard, 100 problems, round 1'}, {id: 'b', title: 'tool-eval-bench, 3 scenarios'}], usage,
    comparisons: [compared('livecodebench', 's0', 's1', [88, 66], [27, 5], 100, 0.0001, 'likely real'), compared('tool-eval-bench', 's3', 's4', [2, 3], [0, 1], 3, 1, 'not enough data')]};
}
const old = node => !withClass({children: [node]}, 'final').length;  // the place of the result has its own test
const phases = () => withClass($('route'), 'phase').filter(c => withClass(c, 'name').length && old(c)).map(c => {
  const words = name => withClass(c, name)[0]?.textContent ?? '', far = withClass(c, 'far')[0];
  return {kind: c.class.slice(6).replace(/ open$/, ''), open: / open$/.test(c.class), tag: c.tag, href: c.href ?? null, name: withClass(c, 'name')[0].children[1].textContent,
    says: words('said'), title: c.title, sign: withClass(c, 'sign')[0].class.slice(5), score: withClass(c, 'score')[0].children.map(one => one.textContent), go: words('go'),
    far: far ? [far.textContent, far.style] : null, bar: Object.fromEntries(withClass(c, 'fill').map(i => [i.class.slice(5), Math.round(parseFloat(i.style.slice(6)))]))};
});
const heading = () => `${$('track-word').textContent} ${$('track-done').textContent}`;
/* The parts of the player: one for each recording of the phase. */
const player = () => $('parts').children.map(p => p === $('seek') ? 'seek' : [p.class, p.href ?? null, p.children[0].children.map(one => one.textContent).join(' ')]);
const list = () => ({hidden: $('recordings').hidden, live: $('live-row').children.map(r => [r.tag, r.href ?? null, r.textContent]), rows: $('recorded').children.map(r => [r.class, r.href ?? null, r.textContent]), all: $('older').hidden, words: $('older').textContent});
const band = () => ({mode: $('mode').textContent, campaign: $('campaign').textContent, what: $('what').textContent, back: $('back').hidden ? null : [$('back').textContent, $('back').href], engine: $('when').textContent});

const NEXT = [
  {id: 'beta', title: 'The long title of beta', name: 'Beta', place: 1, waiting_for: ['user', 'install'], after: [], next_step: 'Approve it', readiness: 'approval'},
  {id: 'gamma', title: 'Gamma', name: null, place: 2, waiting_for: ['campaign'], after: ['Beta', 'Alpha'], next_step: null, readiness: 'preparing'},
  {id: 'delta', title: 'Delta', name: null, place: null, waiting_for: [], after: [], next_step: 'Start it', readiness: 'ready'},
  {id: 'more', title: 'More', name: null, place: null, waiting_for: ['new word'], after: [], next_step: 'Wait', readiness: 'preparing'},
  {id: 'plan', title: 'Plan', name: null, place: null, waiting_for: ['scripts'], after: [], next_step: 'Approve the plan', readiness: 'approval'}];
/* The notes of the agent. Two of them are older than the page. */
const noted = (notes = [{t: wall - 86400, agent: 'claude', text: 'The campaign starts.', phase: null}, {t: wall - 1200, agent: 'claude', text: 'It does not fit.', phase: 'a'}]) => ({...copy(live), notes});
const agentRows = root => nodesIn(root, ['h3', 'li']).map(one => one.tag === 'h3' ? one.textContent.startsWith('Today') ? 'Today' : 'day' : one.children[1].children.map(c => c.textContent).join(' | '));
function dock() {
  if ($('dock').hidden) return {view: null};
  const box = $('dock'), names = box.names, panel = box.children.slice(1).findLast(one => !one.names.has('goes')), words = withClass(panel ?? new Node(), 'agent-word'), [face] = withClass(box, 'agent-open'), [count] = withClass(box, 'agent-unread');
  return {view: box.dataset.view, text: panel?.textContent ?? '', calls: names.has('calls'), talks: names.has('talks'), fresh: names.has('fresh'), unread: count?.textContent ?? null, label: face['aria-label'],
    words: words.length ? [words.filter(w => w.names.has('in')).length, words.length] : null};
}
const press = name => withClass($('dock'), name).at(-1).onclick();
const chatRows = () => nodesIn(withClass($('dock'), 'agent-old').at(-1), ['li']).map(one => one.children[1].children.map(c => c.textContent).join(' | '));
/* The place of a target of the agent. */
const stateOf = at => { const found = guide.find(at); return !found ? 'absent' : found.hidden ? 'hidden' : 'shown'; };
/* A title on the page that the cursor can go to, and what the cursor does. */
async function titled() {
  sources[0].send('snapshot', noted()); await run(1);
  const title = new Node('h2'), at = {kind: 'part', id: 'track'}, calls = {arrives: 0, lost: 0}; $('track').append(title); Object.assign(title, {left: 300, right: 500, top: 400, bottom: 430});
  const point = () => guide.point(at, {from: [60, 740], label: new Node(), arrives: () => { calls.arrives++; return Object.assign(new Node('div'), {class: 'balloon', offsetWidth: 370, offsetHeight: 150}); }, lost: () => { calls.lost++; }});
  return {title, at, calls, point, tip: guide.find(at).tip};
}
const placeOf = name => withClass($('dock'), name)[0]?.style.transform?.match(/-?[\d.]+/g).map(Number) ?? null, pointer = () => placeOf('guide-cursor');
const guided = name => withClass($('dock'), 'guide')[0]?.names.has(name) ?? null;
/* The agent writes notes about the title of titled(). */
async function pointing(more) {
  const base = await titled(), first = noted(), notes = [...first.notes], balloon = () => withClass($('dock'), 'agent-balloon').filter(one => !one.names.has('goes')).at(-1);
  const write = (text, at = base.at, age = 0) => { notes.push({t: wall + now / 1000 - age, agent: 'claude', text, phase: 'a', at}); return notes.at(-1); };
  const send = () => sources.at(-1).send('update', {notes: copy(notes)}), say = async (text, at, age) => { write(text, at, age); send(); await run(.1, 50); };
  const words = () => { const box = balloon(); return box ? withClass(box, 'agent-words')[0].textContent.trim() : null; }, state = () => [dock().view, guide.on, words()];
  return {...base, first, notes, write, send, say, state, balloon, words, ...more};
}
const SCENARIOS = {
  async the_steps_of_a_live_queue() {
    sources[0].send('snapshot', queue()); await run(.5);
    const before = phases(); recorded('s1', 's2', 'g1'); await run(1);
    const node = $('route').children[0]; await run(3);
    sources[0].send('update', {situation: {...live.situation, since: wall}}); await run(1);
    return shown({before, phases: phases(), heading: heading(), list: list(), band: band(), same: $('route').children[0] === node});
  },
  async the_recordings_of_a_phase() {  // s1 and s2 are one phase
    const start = step => { const data = queue(replay), s = data.campaign.steps.find(one => one.id === step); Object.assign(data.step, {id: step, started: s.started, ended: s.ended, speed: [], memory: [], requests: []}); return data; };
    const load = async step => { asked.filter(a => a.url.startsWith('/api/replay')).at(-1).answer(start(step)); await run(.5); };
    const see = () => ({hash: location.hash, player: player(), clock: $('clock').textContent, play: $('play').textContent, at: Math.round(clock.t - clock.start), lost: document.body.names.has('lost'), added});
    await visit('#replay=alpha/s1'); await load('s1'); recorded('s1', 's2', 'g1'); await run(.5);
    const first = see(); clock.t = clock.end - 1; await run(1);
    const between = see(); await load('s2');
    const second = see(); clock.t = clock.end - 1; await run(1);
    const end = see(); $('play').onclick(); await settle(); await load('s1');
    const again = see();
    await visit('#replay=alpha/g1'); await load('g1');
    return shown({first, between, second, end, again, alone: player()});
  },
  async the_steps_during_a_recording() {
    await visit('#replay=alpha/g1');
    const loading = band(), data = queue(replay); data.step.id = 'g1';
    asked.find(a => a.url.startsWith('/api/replay')).answer(data); await run(.5); recorded('s1', 's2', 'g1'); await run(1);
    const first = {phases: phases(), list: list(), band: band()};
    await run(16);
    const looks = asked.filter(a => a.url.startsWith('/api/state')), after = queue(replay, {live: false, current: null});
    after.campaign.steps[4] = {...after.campaign.steps[4], status: 'ok', ended: wall};
    looks[0].answer({now: wall + 20, campaigns: after.campaigns, campaign: after.campaign}); await run(.5); recorded('s1', 's2', 'g1', 'b1'); await run(1);
    const second = {phases: phases(), band: band()};
    await visit(''); const count = asked.filter(a => a.url.startsWith('/api/state')).length; await run(40);
    return shown({loading, first, second, urls: looks.map(a => a.url), more: asked.filter(a => a.url.startsWith('/api/state')).length - count});
  },
  async a_phase_with_the_live_step() {
    const data = queue(), answers = right => ({right, wrong: 0, none: 0, open: 0, of: 50});
    for (const s of data.campaign.steps) s.phase = 'many';
    sources[0].send('snapshot', data); await run(.5); recorded('s1'); await run(1);
    const running = phases();
    const steps = data.campaign.steps; Object.assign(steps[0], {answers: answers(50)}); Object.assign(steps[4], {answers: null, parts_done: 10, parts_total: null});
    data.campaign.steps = [steps[0], steps[4], steps[5]];
    sources[0].send('snapshot', data); await run(1);
    const test = phases();  // 50 questions with a result, 10 with no result yet, and a step that waits
    data.campaign.steps = steps.slice(-1).concat({...steps.at(-1), id: 'm2'}); data.campaign.current = null;
    sources[0].send('snapshot', data); await run(1); recorded(); await run(1);
    return shown({running, test, waiting: phases()});
  },
  async the_scores_of_the_phases() {
    const data = queue(), [h1, s1, s2, g1] = data.campaign.steps, answers = (right, wrong, open, of, none = 0) => ({right, wrong, none, open, of});
    Object.assign(g1, {answers: answers(30, 10, 0, 50, 4)}); Object.assign(s1, {answers: answers(0, 1, 3, null)}); Object.assign(s2, {answers: null});
    data.step.records = quality().step.records; data.step.questions = quality().step.questions;
    sources[0].send('snapshot', data); await run(.5); recorded('s1', 's2', 'g1'); await run(1);
    const running = phases();
    await visit('#replay=alpha/g1');
    const old = queue(replay); Object.assign(old.step, {id: 'g1', records: quality().step.records, questions: quality().step.questions});
    Object.assign(old.campaign.steps[4], {answers: answers(2, 0, 0, 4)});
    old.step.records.forEach((r, i) => { r.t = i < 2 ? 0 : wall * 2; });
    asked.find(a => a.url.startsWith('/api/replay')).answer(old); await run(1);
    const watching = phases();
    await visit('');
    const rest = queue(live, {live: false, current: null}); rest.campaign.steps[4] = {...rest.campaign.steps[4], status: 'ok', ended: wall - 5};
    sources.at(-1).send('snapshot', rest); await run(1);
    return shown({running, watching, rest: phases()});
  },
  async the_steps_when_nothing_runs() {
    const data = queue(live, {live: false, current: null});
    data.situation = {key: 'done', title: 'The queue is done', detail: '', since: wall - 5, until: null};
    data.campaign.steps[4] = {...data.campaign.steps[4], status: 'ok', ended: wall - 5}; data.step.ended = wall - 5;
    sources[0].send('snapshot', data); await run(.5); recorded('s1', 's2', 'g1', 'b1'); await run(1);
    const alone = band(), found = {phases: phases(), list: list()};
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
  async the_text_of_a_recording() {
    const {t0, go, parts} = await playing(), out = {};
    out.urls = parts().map(a => a.url); await go(5); out.before = said().hidden;
    parts()[0].answer(PARTS(t0)[0]); await run(.5); out.urls.push(...parts().slice(1).map(a => a.url)); out.start = said().hidden;
    await go(11.5); out.read = said();
    await go(13.85); out.part = said().thinking; await go(15); out.think = said(); out.lane = lane(0);
    await go(16); out.write = said(); await go(55); out.done = said(); await go(13.85); out.back = said().thinking;
    await go(95); out.failed = said(); await go(105); out.waits = said();  // the next part did not come yet
    parts()[1].answer(PARTS(t0)[1]); await run(.5); out.next = said(); out.name = $('talk-name').textContent; out.asked = parts().length;
    return shown(out);
  },
  async a_recording_stops_while_a_person_reads() {
    const {t0, go, parts} = await playing(), out = {}, look = () => [clock.playing, $('talk-hold').textContent, $('play').textContent, said().thinking];
    parts()[0].answer(PARTS(t0)[0]); await go(14); setSpeed(1); $('play').onclick(); await run(.25);
    $('talk-hold').onclick(); await run(1); out.held = look(); const t = clock.t;
    $('talk-hold').onclick(); await run(1); out.follows = look(); out.moved = clock.t - t;
    $('talk-hold').onclick(); await run(.25); $('play').onclick(); await run(.25); out.plays = look().slice(0, 3);
    $('talk-hold').onclick(); await run(.25); $('seek').oninput({target: {value: String(t0 + 12)}}); await run(.25); out.seeks = look();
    return shown(out);
  },
  async a_part_of_the_text_that_does_not_come() {
    const {t0, go, parts} = await playing();
    await go(15); parts()[0].fail(500); await run(1); const first = [parts().length, said().hidden];
    await run(6); parts()[1].answer(PARTS(t0)[0]); await run(.5); const then = [said().hidden, said().thinking];
    await visit(''); sources.at(-1).send('snapshot', live); await run(1);
    return shown({first, then, left: said().hidden, aborted: parts().at(-1).signal.aborted});
  },
  async a_recording_with_no_text() { const {parts, go} = await playing(false); await go(15); return shown({asked: parts().length, hidden: said().hidden}); },
  async the_thinking_of_a_question() {
    sources[0].send('snapshot', quality()); await run(1);
    const open = async (row, data) => { row.open = true; row.ontoggle(); asked.at(-1).answer({text: 'Is it odd?', expected: null, extracted: null, reason: null, error: null, ...data}); await run(.5); };
    const row = $('questions').children.find(one => one.children[0].children[0].textContent === '1'), body = () => row.children.at(-1).children, thought = () => body().find(one => one.class === 'thought');
    store.data.step.records[0].thinking = 1234;
    await open(row, {answer: 'Yes', thinking: 'a <b>c'}); const out = {texts: opened(row), closed: thought().open ?? null};
    thought().open = true; thought().ontoggle(); button(row).onclick(); out.open = thought().open;
    return shown(out);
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
  async the_tokens_of_the_live_text() {  // 60 tokens of thinking and 40 of the answer
    const test = speaking({thinking: LONG, answer: 'x', chars: [20000, 1]}), last = Math.max(...test.step.speed.map(p => p[0]));
    const request = {...copy(test.step.requests.at(-1)), id: 999, prompt: 200, start: last - 40, end: null, phases: [[last - 40, 'write']],
      points: [[last - 40, 0, 0], [last - 39, 200, 0], [last - 20, 200, 60], [last, 200, 100]]};
    test.step.requests = [{...request, lane: 0}];
    test.step.questions = [{question: 4, name: 'Defect', detail: ''}];
    Object.assign(test.step.live, {started: last - 41, answer_at: last - 20, read: [200, 200, 0], tokens: [[20000, 60], [20001, 100]], ended: null});
    sources[0].send('snapshot', {...test, now: last + 60}); await run(1); answerAsked(); await run(1);
    const now = drawing();
    $('talk-hold').onclick(); await run(.5); const held = drawing(); $('talk-hold').onclick(); await run(.5);
    return shown({...said(), name: $('talk-name').textContent, when: $('when').hidden, now, held, scale: scale(), key: !$('key').hidden, marks: marks(), colors: colorsOf(), lanes: $('lanes').children.filter(n => !n.hidden).length});
  },
  async the_median_of_a_test() {  // the answers of the test have 900 tokens, and the request of now wrote 2,700
    const test = quality(), last = Math.max(...test.step.speed.map(p => p[0]));
    for (const r of test.step.records) if (r.kind === 'question') r.output = 900;
    test.step.requests = [0, 1].map(lane => ({id: 90 + lane, lane, prompt: 200, cached: 0, start: last - 40, end: null, phases: [[last - 40, 'write']], points: [[last - 40, 200, 0], [last, 200, lane ? 2700 : 1000]]}));
    sources[0].send('snapshot', {...test, now: last + 60}); await run(3);
    const marks = () => $('lanes').children.map(n => n.children[2]).map(m => m.hidden ? null : [m.textContent, m.children[0].style.width]);
    const seen = marks(), out = [0, 1].map(i => lane(i)[3]);
    Object.assign(store.data.step, {live: speaking({thinking: 'one', chars: [3, 0], tokens: [[3, 2700]]}).step.live}); store.data.step.live.started = last - 41; store.data.step.requests.shift();
    store.revision++; await run(1); answerAsked(); await run(3);
    const talks = [marks()[0], scale()];
    store.data.step.records.splice(2); store.revision++; draw(true);
    return shown({seen, out, talks, few: scale()});
  },
  async the_scale_of_the_dots() {  // an earlier answer had 200,000 tokens, and the answers of the test have 900
    const test = quality(), last = Math.max(...test.step.speed.map(p => p[0]));
    for (const r of test.step.records) if (r.kind === 'question') r.output = 900;
    const request = (id, start, end, size) => ({id, lane: 0, prompt: 200, cached: 0, start, end, phases: [[start, 'write']], points: [[start, 200, 0], [end ?? last, 200, size]]});
    test.step.requests = [request(1, last - 90, last - 50, 200000), request(2, last - 40, null, 1000)];
    sources[0].send('snapshot', {...test, now: last + 60}); await run(3);
    const usual = [key()[2], drawing().full];
    store.data.step.requests[1].points[1][2] = 5500; store.revision++; await run(.032, 16);
    const start = [key()[2], drawing().full]; await run(.24, 16); const middle = drawing().full; await run(1, 16);
    const sizes = []; Object.assign(pen, {arc: (x, y, r) => sizes.push(r)}); const end = drawing().full;
    return shown({usual, start, middle, end, sizes});
  },
  async the_front_of_an_answer(local = false) {  // 200 tokens, then 100 more, then the end
    const test = copy(live), last = Math.max(...test.step.speed.map(p => p[0])), out = {};
    test.step.requests = [{id: 1, lane: 0, prompt: 640, cached: 0, start: last - 9, end: null, phases: [[last - 9, 'write']], points: [[last - 9, 640, 200]]}];
    const sizes = () => { const all = []; Object.assign(pen, {arc: (x, y, r) => all.push(+r.toFixed(3))}); draw(true); return [...all]; };
    sources[0].send('snapshot', {...test, local, now: last + 60}); await run(local ? 3 : 1); out.first = sizes();
    const request = store.data.step.requests[0];
    request.points[0][2] = 300; store.revision++; out.start = sizes(); await run(.1, 16); out.middle = sizes(); await run(1, 16); out.grown = sizes();
    request.end = last - 1; store.revision++; await run(.1, 16); out.stops = sizes(); await run(1, 16); out.end = sizes();
    return shown(out);
  },
  the_front_on_the_rig: () => SCENARIOS.the_front_of_an_answer(true),
  async whole_words_come_in() {
    const words = 'alpha beta gamma delta epsilon zeta eta theta iota kappa lambda', seen = new Set();
    sources[0].send('snapshot', speaking({question: 4})); await run(.5); answerAsked(); await run(1);
    more({thinking: words, chars: [words.length, 0]});
    for (let i = 0; i < 90; i++) { await run(.016, 16); seen.add(said().thinking); }
    more({thinking: 'x mu', chars: [words.length + 4, 0]});
    for (let i = 0; i < 90; i++) { await run(.016, 16); seen.add(said().thinking); }
    return shown({seen: [...seen], words});
  },
  async the_median_of_a_step() {  // three requests ended with 100, 300 and 500 tokens
    const test = copy(live), last = Math.max(...test.step.speed.map(p => p[0]));
    test.step.requests = [100, 300, 500, 400].map((size, i) => ({id: i, lane: 0, prompt: 200, cached: 0, start: last - 40 + i, end: i < 3 ? last - 39 + i : null, phases: [[last - 40 + i, 'write']],
      points: [[last - 40 + i, 200, 0], [last - 39 + i, 200, size]]}));
    sources[0].send('snapshot', test); await run(20); draw(true);
    return shown({mark: $('lanes').children[0].children[2].textContent, out: lane(0)[3]});
  },
  async answers_with_no_exact_end() {  // five requests ended: the samples have only the first tokens of two of them
    const test = copy(live), last = Math.max(...test.step.speed.map(p => p[0])), out = [];
    const sizes = [[100], [300], [500], [40, true], [0, true]];
    const ended = order => order.map((k, i) => ({id: k, lane: 0, prompt: 200, cached: 0, at_least: !!sizes[k][1], start: last - 40 + i, end: last - 39 + i, phases: [[last - 40 + i, 'write']],
      points: [[last - 40 + i, 200, 0], [last - 39 + i, 200, sizes[k][0]]]}));
    for (const order of [[0, 1, 2, 4, 3], [0, 1, 2, 3, 4], [0, 1, 3, 4, 2]]) {
      test.step.requests = ended(order);
      sources[0].send('snapshot', copy(test)); await run(20); draw(true); out.push(lane(0)[3]);
    }
    return shown({mark: $('lanes').children[0].children[2].textContent, out});
  },
  async the_squares_roll() {  // a prompt of 640 tokens, and one square is 64 tokens
    const test = copy(live), last = Math.max(...test.step.speed.map(p => p[0])), out = {};
    test.step.requests = [{id: 1, lane: 0, prompt: 640, cached: 0, start: last - 9, end: null, phases: [[last - 9, 'read']], points: [[last - 9, 200, 0]]}];
    const squares = () => {  // the parts of each square: the top and the height, in parts of a square. A gray one has one part, and a blue one has two
      const rects = [], all = new Map(); Object.assign(pen, {fillRect: (x, y, w, h) => rects.push([x, y, h])}); draw(true);
      const size = rects[0][2];
      for (const [x, y, h] of rects.slice(0, -1)) all.set(x, [...all.get(x) ?? [], [y, h].map(v => +(v / size).toFixed(2))]);
      return [...all.values()];
    };
    sources[0].send('snapshot', {...test, local: test.local, now: last + 60}); await run(1);
    out.first = squares();
    store.data.step.requests[0].points[0][1] = 400; store.revision++; await run(.016, 16);
    out.start = squares(); out.tops = [];
    for (let i = 0; i < 45; i++) { await run(.016, 16); const all = squares(); out.tops.push(all[5].at(-1)[0]); if (i === 5) out.middle = all; }  // the last of the squares that roll
    await run(1, 16); out.end = squares();
    store.data.step.requests[0].points[0][1] = 100; store.revision++; await run(.016, 16); out.back = squares();
    return shown(out);
  },
  async the_numbers_roll() {
    const test = copy(live), last = Math.max(...test.step.speed.map(p => p[0])), seen = [], node = () => $('lanes').children[0].children[0];
    test.step.requests = [{id: 1, lane: 0, prompt: 640, cached: 0, start: last - 9, end: null, phases: [[last - 9, 'read']], points: [[last - 9, 200, 0]]}];
    const point = store_ => store_.data.step.requests[0].points[0], digits = () => withClass(node().children[3], 'roll').map(d => [d.textContent, d['data-a'], d['data-b']]);
    const write = async (read, written) => { point(store)[1] = read; point(store)[2] = written; store.revision++; await run(.016, 16); };
    sources[0].send('snapshot', {...test, now: last + 60}); await run(1);
    const out = {word: node().children[1].children[0]};
    await write(640, 95); out.first = [lane(0)[3], digits()]; const turn = node().children[1].children[0]; out.turn = [turn.class, turn['data-old'], turn.textContent];
    await run(.6, 16); await write(640, 118); out.start = [lane(0)[3], digits()];
    for (let i = 0; i < 40; i++) { await run(.016, 16); seen.push(digits().map(d => d[1]).join('|')); }
    out.turns = new Set(seen).size; out.end = [lane(0)[3], digits()];
    await write(640, 130); await write(640, 131); out.waits = lane(0)[3]; await run(.6, 16); out.last = lane(0)[3];
    await write(640, 20); out.less = [lane(0)[3], digits()];
    return shown(out);
  },
  async the_text_rolls(local = false) {
    const box = $('talk-thinking'), tops = [];
    Object.assign(box, {scrollHeight: 66, clientHeight: 66});
    sources[0].send('snapshot', {...speaking({thinking: 'one ', chars: [4, 0]}), local}); await run(.5); answerAsked(); await run(2);
    box.scrollHeight = 88; more({thinking: 'two ', chars: [8, 0]});
    for (let i = 0; i < 120; i++) { await run(.016, 16); tops.push(+box.scrollTop.toFixed(2)); }
    box.scrollHeight = 900; more({thinking: 'three ', chars: [14, 0]}); await run(local ? 3 : 1.5, 16);
    const far = box.scrollTop;
    $('talk-hold').onclick(); await run(.1, 16); box.scrollTop = 5; await run(1, 16);
    return shown({tops, far, held: box.scrollTop});
  },
  async no_movement_on_the_rig() {
    const {tops} = await SCENARIOS.the_text_rolls(true); $('talk-hold').onclick();
    const test = copy(live), last = Math.max(...test.step.speed.map(p => p[0]));
    test.step.requests = [{id: 1, lane: 0, prompt: 640, cached: 0, start: last - 9, end: null, phases: [[last - 9, 'read']], points: [[last - 9, 200, 0]]}];
    sources[0].send('snapshot', {...test, local: true, now: last + 60}); await run(3);
    Object.assign(store.data.step.requests[0].points[0], {1: 640, 2: 118}); store.revision++; await run(1.5);
    const header = $('lanes').children[0].children[0], heights = new Set();
    Object.assign(pen, {fillRect: (x, y, w, h) => heights.add(h)}); draw(true);
    return shown({tops: [...new Set(tops)], text: lane(0), plain: header.children.slice(1).every(n => n.children.every(c => typeof c === 'string')), heights: heights.size});
  },
  async the_reading_of_a_question() {
    const test = speaking({read: [100, 400, 0]});
    test.step.requests = [];
    sources[0].send('snapshot', test); await run(.5); answerAsked(); await run(2);
    return shown({...said(), now: drawing(), key: key()});
  },
  async the_text_is_before_the_engine() {  // the samples of the engine come later than the text: it says 0 of 640 tokens, and the model thinks already
    const test = speaking({read: [0, 640, 128]}), last = Math.max(...test.step.speed.map(p => p[0])), out = {};
    test.step.requests = []; test.step.live.started = last - 3;
    sources[0].send('snapshot', {...test, now: last + 1}); await run(.5); answerAsked(); await run(1); out.before = [drawing().squares, scale()];
    more({thinking: 'one', chars: [3, 0]}); await run(3); out.thinks = [stages(), {...drawing()}, scale()];
    // Now the list has the request, but the time of the drawing is before its first token.
    store.data.step.requests = [{id: 999, lane: 0, prompt: 640, cached: 128, start: last + 60, end: null, phases: [[last + 60, 'read']], points: [[last + 60, 0, 0], [last + 65, 640, 40]]}];
    store.data.step.live.started = last + 60; store.revision++; await run(1); out.listed = drawing();
    return shown(out);
  },
  /* The engine told its first tokens a long time before the time of the drawing, and it has no newer sample. */
  async the_dots_go_with_the_text() {
    const test = speaking({read: [200, 200, 0]}), last = Math.max(...test.step.speed.map(p => p[0])), out = {};
    const look = () => { const {open, full} = drawing(); return {open, full, stages: stages().slice(1, 3).map(([kind, , count]) => [kind, count])}; };
    test.step.requests = []; test.step.live.started = last - 3;
    for (const r of test.step.records) if (r.kind === 'question') r.output = 900;  // one dot is 2 tokens
    sources[0].send('snapshot', {...test, now: last + 1}); await run(.5); answerAsked(); await run(1); out.reads = look();
    more({thinking: 'x'.repeat(400), chars: [400, 0]}); await run(3); out.first = look();        // no sample yet: .27 tokens for each character
    more({tokens: [[400, 200]]}); await run(1); out.sample = look();                             // the sample says .5
    more({thinking: 'x'.repeat(200), chars: [600, 0]}); await run(3); out.after = look();        // 200 + 200 * .5
    more({tokens: [[400, 200], [600, 280]]}); await run(1); out.fewer = look();                  // the estimate was too high: no dot goes out
    more({answer: 'y'.repeat(150), answer_at: last, chars: [600, 150]}); await run(3); out.answer = look();  // 280 + 150 * 280 / 600
    more({ended: true}); await run(1); out.ended = [$('talk-state').textContent, look()];
    more({tokens: [[400, 200], [600, 280], [750, 340]]}); await run(1); out.exact = look();      // the record of the question
    return shown(out);
  },
  async the_dots_of_a_page_that_comes_late() {  // it has only the end of the text, and the samples of all of it
    const test = speaking({read: [200, 200, 0], thinking: LONG, chars: [40000, 0], tokens: [[20000, 5000], [40000, 11000]]});
    test.step.requests = [];
    sources[0].send('snapshot', test); await run(1); answerAsked(); await run(1);
    return shown({stages: stages()});
  },
  async expand_and_pause() {
    sources[0].send('snapshot', speaking({thinking: 'one', chars: [3, 0]})); await run(.5); answerAsked(); await run(2);
    const look = () => [$('talk').class, $('talk-open')['aria-expanded'], $('talk-more').textContent, $('talk-hold').textContent], out = [look()];
    for (const id of ['talk-open', 'talk-hold', 'talk-open', 'talk-hold']) { $(id).onclick(); await run(.5); out.push(look()); }
    const box = $('talk-question'), all = () => [$('talk-all').hidden, $('talk-all').textContent, $('talk-asked').names.has('all')];
    $('talk-open').onclick(); Object.assign(box, {scrollHeight: 900, clientHeight: 300}); $('talk-hold').onclick(); $('talk-hold').onclick(); await run(.5);
    const long = [all()];
    for (const _ of [1, 2]) { $('talk-all').onclick(); await run(.5); long.push(all()); }
    $('talk-all').onclick();
    sources[0].send('update', {step: {fields: {live: speaking({question: 5, started: wall + 9}).step.live}, add: {}, requests: []}}); await run(.5); answerAsked(); await run(2);
    return shown({out, long, next: all(), stays: $('talk').class});
  },
  async the_requests_in_the_engine() {
    const test = copy(live), last = Math.max(...test.step.speed.map(p => p[0]));
    const request = (lane, phase, done, written, more) => ({id: lane, lane, prompt: 9000, cached: 0, start: last - 40, end: null, phases: [[last - 40, phase]], points: [[last - 40, done, written]], ...more});
    test.step.requests = [request(0, 'read', 4500, 0), request(1, 'write', 9000, 1200, {cached: 8000}), request(2, 'wait', 0, 0), request(3, 'write', 9000, 55, {end: last - 9})];
    sources[0].send('snapshot', test); await run(20); draw(true);
    return shown({lanes: [0, 1, 2, 3].map(lane), now: drawing(), key: key(), listed: !$('key').hidden, scale: scale(), cached: !$('reused').hidden});
  },
  async no_answer_and_scenarios() {
    const test = quality(); Object.assign(test.step.records.filter(r => r.kind === 'question')[1], {empty: true});
    sources[0].send('snapshot', test); await run(1);
    const question = {score: $('score').textContent, filter: $('wrong').textContent, row: $('questions').children.map(node => node.children[0].children.at(-1).textContent).filter(words => words.includes('No answer'))};
    const cases = copy(live), row = {kind: 'case', t: wall, session: null, test: 'tool-eval-bench', prompt: 10, output: 5, time_s: 2, turns: 1, correct: false, partial: false, failed: false};
    cases.step.questions = []; cases.step.records = [{...row, case: 'TC-01', correct: true}, {...row, case: 'TC-02', partial: true}, {...row, case: 'TC-03', failed: true}];
    sources[0].send('snapshot', cases); await run(1);
    const table = $('tables').children[0].children[1].children.map(tr => tr.children.slice(0, 2).map(td => td.textContent));
    return shown({question, table, list: $('test').hidden});
  },
  async scenarios_from_the_log() {  // tool_eval.py has no records yet, so the results have no tokens
    const cases = copy(live), row = {kind: 'case', t: null, session: null, test: 'tool-eval-bench', of: 112, prompt: null, cached: null, output: null, time_s: 44.5, turns: null, correct: false, partial: false, failed: false};
    cases.step.questions = []; cases.step.records = [{...row, case: 'TC-01', correct: true}, {...row, case: 'TC-02'}];
    sources[0].send('snapshot', cases); await run(1);
    const [first] = phases();
    return shown({phase: [first.title, first.bar, first.score, first.far], says: withClass($('route'), 'said').map(node => node.textContent), rows: $('tables').children[0].children[1].children.map(tr => tr.children.map(td => td.textContent))});
  },
  async the_scenarios() {
    const row = {kind: 'case', session: null, test: 'tool-eval-bench', of: 112, prompt: 900, cached: null, output: 50, time_s: 9, turns: 2, correct: false, partial: false, failed: false, calls: 1, skill: 'Tool selection'};
    const one = (question, t, more) => ({...row, question, case: `TC-0${question}`, name: `Name ${question}`, t, ...more}), test = copy(live), first = copy(live);
    Object.assign(first.step, {questions: [], records: [], skills: [['Tool selection', [1, 2, 3]], ['Hard mode', [70]]], scenario: {question: 1, name: 'Name 1', skill: 'Tool selection'}});
    sources[0].send('snapshot', first); await run(1);
    const spots = () => withClass($('scene-skills'), 'spots').flatMap(box => box.children), map = () => spots().map(spot => spot.class), get = () => asked.filter(a => a.url.startsWith('/api/question'));
    const look = () => ({name: $('scene-name').children.map(node => node.textContent).join('|'), now: $('scene-now').textContent, map: map(), hold: $('scene-hold').hidden ? null : $('scene-hold').textContent});
    const empty = {...look(), one: $('scene-one').hidden, title: $('title').textContent, score: $('scene-score').textContent, sub: $('sub').textContent};
    Object.assign(test.step, {questions: [], skills: first.step.skills, records: [one(1, wall - 60, {correct: true}), one(2, wall - 20, {partial: true})], scenario: {question: 3, name: 'Name 3', skill: 'Tool selection'}});
    sources[0].send('snapshot', test); await run(1);
    const url = get().at(-1).url;
    const scenario = {name: 'Name 2', skill: 'Tool selection', state: 'half', ask: 'Where is <b>Paris</b>?', tools: ['maps', 'search'], want: 'It calls maps once.', did: 'It called maps two times.', goals: [[true, 'find Paris'], [false, 'one call']], time_s: 9, read: 900, written: 50, grader: 'Read this check with care.',
      steps: [{by: 'model', time_s: 4, think: 'I need a map.', say: '', calls: [{tool: 'maps', input: {city: 'Paris'}, gave: '{"error": "no map"}', brief: 'no map', error: true}]}, {by: 'person', say: 'Try again.'}, {by: 'model', time_s: 2, think: null, say: 'In **France**.', calls: []}]};
    get().at(-1).answer({question: 2, scenario}); await run(1);
    const stops = () => withClass($('scene-path'), 'stop'), result = {...look(), cost: $('scene-cost').children.map(node => node.textContent), stops: stops().map(node => node.textContent), more: $('scene-more').textContent, score: $('scene-score').textContent, toc: $('toc').textContent};
    stops()[1].onclick(); const opened = {more: $('scene-more').textContent, pressed: stops().map(node => node['aria-pressed']), hold: look().hold};
    sources[0].send('update', {step: {fields: {scenario: {question: 70, name: 'Name 70', skill: 'Hard mode'}}, requests: [], add: {speed: [], memory: [], records: [one(3, wall, {failed: true})]}}}); await run(1);
    const held = look();
    stops()[1].onclick(); const closed = $('scene-more').textContent === result.more;
    $('scene-view').onclick(); const talk = {path: $('scene-path').hidden, more: $('scene-more').hidden, talk: $('scene-talk').hidden, text: $('scene-talk').textContent, kept: kept.scene, button: $('scene-view').textContent};
    $('scene-view').onclick(); $('scene-hold').onclick(); await run(1);
    get().at(-1).fail(503); await run(1);
    const failed = {...look(), path: $('scene-path').textContent, asked: get().length}; await run(11);
    const again = get().length; get().at(-1).answer({question: 3, scenario: {...scenario, name: 'Name 3', state: 'failed', steps: [], goals: [], want: null, grader: null, did: 'The server did not answer.'}}); await run(1);
    const late = {path: $('scene-path').textContent, more: $('scene-more').textContent, view: $('scene-view').hidden};
    spots()[0].onclick(); await run(1);
    const mark = get().at(-1).url.split('&').at(-1);
    const rows = $('questions').children, list = {title: $('test-title').textContent, rows: listed(), cost: rows.map(node => node.children[0].children.at(-1).textContent), tables: $('tables').children.length, hidden: $('test').hidden};
    rows.at(-2).open = true; rows.at(-2).ontoggle(); await run(1); get().at(-1).answer({question: 2, scenario}); await run(1);
    const waits = rows[0]; waits.open = true; waits.ontoggle(); await run(1);
    return shown({empty, url, result, opened, held, closed, talk, failed, again, late, mark, list, row: rows.at(-2).children[1].textContent, waits: waits.children[1].textContent});
  },
  async a_test() {
    const test = quality();
    sources[0].send('snapshot', test); await run(3);
    const first = {list: listed(), waiting: listed($('waiting')), more: $('more').textContent, score: $('score').textContent, measured: $('measured').hidden,
      bar: phases()[0].bar, sub: $('sub').textContent};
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
    return shown({lane: lane(request.lane)[1], moved: clock.t - at});
  },
  async long_answer() {  // the last request of the replay writes 23,000 tokens
    const long = copy(replay);
    long.step.requests.at(-1).points.at(-1)[2] = 23000;
    await visit('#replay=alpha/b1');
    asked.find(a => a.url.startsWith('/api/replay')).answer(long); await run(1);
    clock.t = clock.end; clock.playing = false; await run(0.25);
    return shown({...drawing(), key: key()});
  },
  async the_dots_of_a_recording() {
    const long = copy(replay), [first] = long.step.requests, counts = [], keys = [];
    Object.assign(first, {lane: 0, start: long.step.started, end: null, phases: [[long.step.started, 'write']], points: [[long.step.started, first.prompt, 0], [long.step.started + 100000, first.prompt, 23000]]});
    long.step.requests = [first];
    await visit('#replay=alpha/b1');
    asked.find(a => a.url.startsWith('/api/replay')).answer(long); await run(.25); clock.playing = false;
    first.points[1][0] = clock.end; store.data.step.requests[0].points[1][0] = clock.end;
    for (const part of [.1, .3, .5, .7, .9]) { clock.t = clock.start + part * (clock.end - clock.start); await run(1); counts.push(drawing().full); keys.push(key()[2]); }
    return shown({counts, keys});
  },
  async the_thinking_of_a_recording() {  // three requests with 100 tokens: the first one thought for 60 of them, the second one for none, and no record tells it for the third one
    const test = copy(replay), t0 = test.step.started, [first] = test.step.requests, seen = {};
    test.step.requests = [60, 0, null].map((thinking, i) => ({...copy(first), id: 90 + i, lane: 0, thinking, start: t0 + 100 * i, end: t0 + 100 * i + 50, phases: [[t0 + 100 * i, 'write']],
      points: [[t0 + 100 * i, first.prompt, 0], [t0 + 100 * i + 50, first.prompt, 100]]}));
    await visit('#replay=alpha/b1');
    asked.find(a => a.url.startsWith('/api/replay')).answer(test); await run(.25); clock.playing = false;
    for (const [name, t] of Object.entries({thinks: 20, answers: 45, ended: 60, no_thinking: 160, not_known: 260})) {
      clock.t = t0 + t; await run(1);
      const {open, full} = drawing(); seen[name] = [open, full, $('thought').hidden, key()[1], key()[2]];
    }
    return shown(seen);
  },
  async live() { sources[0].send('snapshot', live); await run(3); return shown({result: $('result').textContent}); },
  async a_recording_that_opens() {
    const b1 = live.campaign.steps.find(s => s.id === 'b1'); b1.ended = b1.started + 1200;
    sources[0].send('snapshot', live); await run(1);
    const see = () => ({say: $('say').textContent, sub: $('sub').textContent, ask: $('ask').textContent, mode: $('mode').textContent, back: $('back').textContent, busy: $('data')['aria-busy'] ?? null,
      opening: document.body.names.has('opening'), fresh: document.body.names.has('fresh'), off: [!!$('play').disabled, !!$('seek').disabled], title: document.title, again: $('again').hidden, playing: clock.playing});
    const before = see(); await visit('#replay=alpha/b1');
    const click = see(); await run(.4, 50);
    const wait = see(); replays().at(-1).answer(replay); await run(.5);
    const plays = see(); await visit('#replay=other/x1'); await run(.4, 50);
    return shown({before, click, wait, plays, other: see()});
  },
  async a_recording_that_opens_at_once() {
    sources[0].send('snapshot', live); await run(1);
    const says = new Set(); await visit('#replay=alpha/b1'); await run(.1, 50); says.add($('say').textContent); replays().at(-1).answer(replay); await settle(); await settle(); const first = $('say').textContent;
    for (let i = 0; i < 10; i++) { await run(.1, 50); says.add($('say').textContent); }
    return shown({says: [...says], first});
  },
  async a_recording_that_does_not_open() {
    const see = () => [$('say').textContent, $('sub').textContent, $('again').hidden, $('data')['aria-busy'] === 'true', $('play').disabled];
    sources[0].send('snapshot', live); await run(1);
    await visit('#replay=alpha/b1'); await run(.4, 50); replays().at(-1).fail(503); await run(.2);
    const busy = see(), before = replays().length; $('again').onclick(); await run(.4, 50);
    const again = see(), more = replays().length - before; replays().at(-1).answer(replay); await run(.5);
    const plays = see(); await visit('#replay=alpha/x'); await run(.4, 50); replays().at(-1).fail(404); await run(.2);
    return shown({busy, again, more, plays, none: see()});
  },
  async the_next_recording_is_ready() {  // s1 and s2 are one phase
    const start = step => { const data = queue(replay), s = data.campaign.steps.find(one => one.id === step); Object.assign(data.step, {id: step, started: s.started, ended: s.ended, speed: [], memory: [], requests: []}); return data; };
    const opening = []; const look = async seconds => { for (let i = 0; i < seconds * 10; i++) { await run(.1, 50); opening.push(document.body.names.has('opening')); } };
    await visit('#replay=alpha/s1'); replays().at(-1).answer(start('s1')); await run(.2); recorded('s1', 's2', 'g1'); await run(.5);
    const early = replays().length; clock.t = clock.end - 10 * clock.speed; await look(1);
    const ahead = replays().map(a => a.url.split('step=')[1]); replays().at(-1).answer(start('s2')); await look(1);
    const still = store.data.step.id; clock.t = clock.end - 1; await look(1);
    const second = {step: store.data.step.id, hash: location.hash, asked: replays().length, playing: clock.playing};
    await visit('#replay=alpha/s1'); replays().at(-1).answer(start('s1')); await run(.5); clock.t = clock.end - 10 * clock.speed; await run(.5);
    const left = replays().at(-1); await visit(''); 
    return shown({early, ahead, still, second, opening: opening.some(Boolean), aborted: left.signal.aborted, left: left.url.split('step=')[1]});
  },
  async a_next_recording_that_failed_is_asked_again() {
    const start = step => { const data = queue(replay), s = data.campaign.steps.find(one => one.id === step); Object.assign(data.step, {id: step, started: s.started, ended: s.ended, speed: [], memory: [], requests: []}); return data; };
    await visit('#replay=alpha/s1'); replays().at(-1).answer(start('s1')); await run(.2); recorded('s1', 's2', 'g1'); await run(.5);
    clock.t = clock.end - 10 * clock.speed; await run(.5); replays().at(-1).fail(503); await run(2);
    const tries = replays().length; clock.t = clock.end - 1; await run(.5);
    const then = replays().length; replays().at(-1).answer(start('s2')); await run(.5);
    return shown({tries, then, step: store.data.step.id});
  },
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
  async the_first_connection() {
    const first = meeting(); await run(4); const early = meeting(); await run(2);
    const slow = meeting(); sources[0].send('snapshot', live); await run(1);
    return shown({first, early, slow, then: meeting()});
  },
  async the_first_connection_fails() {
    await run(1); const seen = [];
    for (let i = 0; i < 7; i++) {
      sources.at(-1).onerror(); await settle(); const before = sources.length, fails = meeting(), from = now;
      while (sources.length === before) await run(.25);
      seen.push([fails.next, Math.round((now - from) / 1000)]);
      if (!i) seen.first = [fails, meeting()];
    }
    sources.at(-1).onerror(); await run(1); const count = meeting().next, before = sources.length;
    $('again').onclick(); const click = [sources.length - before, meeting()];
    sources.at(-1).send('snapshot', live); await run(1); const back = meeting();
    sources.at(-1).onerror(); await settle();
    return shown({seen, first: seen.first, count, click, back, after: store.data != null, sub: $('sub').textContent});
  },
  async the_first_connection_fails_of_a_visitor() { sources[0].onerror(); await settle(); return shown(meeting()); },
  async a_connection_that_ends() {
    sources[0].send('snapshot', live); await run(1); sources[0].onerror(); await settle();
    const one = meeting(); await run(4); sources.at(-1).onerror(); await settle();
    const two = meeting(); $('again').onclick(); await settle();
    return shown({one, two, kept: store.data != null, click: meeting()});
  },
  async a_connection_that_the_service_refuses() {
    const out = {};
    for (const status of [503, 403]) {
      const events = sources.at(-1); events.readyState = 2; events.onerror(); await settle();
      asked.filter(a => a.url.startsWith('/api/events')).at(-1).fail(status); await settle(); await settle();
      out[status] = meeting(); const before = sources.length; await run(status === 503 ? 31 : 120);
      out[`tries_${status}`] = sources.length - before;
    }
    return shown(out);
  },
  async a_device_with_no_network() {
    navigator.onLine = false; sources[0].onerror(); await settle(); const off = meeting(), before = sources.length;
    navigator.onLine = true; listeners.online(); await settle();
    return shown({off, tries: sources.length - before});
  },
  async the_list_loses_its_connection() {
    await visit('#campaigns'); sources.at(-1).send('snapshot', live); await run(1);
    sources.at(-1).onerror(); await run(4); sources.at(-1).onerror(); await settle(); return shown(meeting());
  },
  async a_connection_with_no_answer() { sources[0].readyState = 0; await run(21); return shown(meeting()); },
  async another_campaign_that_does_not_come() {
    sources[0].send('snapshot', live); await run(1); await visit('#campaign=beta'); await run(.1, 50);
    const quick = meeting(); await run(.2, 50); const wait = meeting(); sources.at(-1).onerror(); await settle(); const fails = meeting();
    await visit('#replay=beta/b1'); await run(.4, 50); replays().at(-1).fail(404); await run(1); const recording = meeting(), before = sources.length; await run(60);
    return shown({quick, wait, fails, recording, tries: sources.length - before});
  },
  async the_latest_campaigns() {
    const rows = () => $('latest').children.map(li => [li.children[0].href, ...li.children.map(c => c.textContent)]), other = (id, more) => ({...live.campaigns[0], id, name: null, title: `Title of ${id}`, live: false, running: false, closed: true, ...more});
    sources[0].send('snapshot', live); await run(1);
    const none = [rows(), $('others-brief').textContent];
    const listed = ['a', 'b', 'c', 'd', 'e', 'f'].map((id, i) => ({id, title: `Title of ${id}`, name: `Name of ${id}`, question: i ? null : 'Is it fast?', finished: `2026-12-0${8 - i}`}));
    sources[0].send('update', {finished: [{id: 'alpha', title: 'Alpha', name: null, question: null, finished: '2026-12-09'}, ...listed], campaigns: [live.campaigns[0], other('b'), other('c', {closed: false})]});
    asked.filter(a => a.url === '/api/steps').at(-1).answer([{id: 'b', steps: [{id: 'x'}, {id: 'y'}]}, {id: 'c', steps: [{id: 'x'}]}]); await run(1);
    return shown({none, rows: rows(), brief: $('others-brief').textContent, closed: !$('others-drawer').open,
      arrows: ['recordings', 'pauses', 'tech', 'others'].map(id => ($(`${id}-brief`).later ?? []).map(node => node.class))});
  },
  async the_result() {
    const box = $('result'), steps = ['b1', 'q1', 'b2'].map((id, i) => ({id, phase: ['a', 'a', 'b'][i], status: 'ok', started: wall - 900, ended: wall - 300, parts_total: null, parts_done: 0, title: i % 2 ? 'Qwen4 base (slot 0/o)' : `Swift 1.5 (slot 1/c), round ${i + 1}`, model_id: i % 2 ? 'qwen4-original' : 'swift-concise'}));
    steps.push({...steps[0], id: 'd1', phase: 'c', status: 'pending', started: null, ended: null});
    const round = {right: [80, 58], only: [26, 4], of: 100, p: 0.00006, reads: 'likely real'}, sides = [{model: 'swift-concise', step: 'b1', right: 80, effort: 'xhigh'}, {model: 'qwen4-original', step: 'q1', right: 58, effort: null}];
    const technical = {computer: {Machine: 'Mac'}, engines: [{name: 'Splash', versions: ['1.8.2', '1.9.2'], releases: 'https://x.test/', how: [['Fast', 'It is fast.']], about: 'An engine.'}],
      models: [{id: 'qwen4-original', name: 'Qwen4 base', base: 'Qwen4', base_repo: 'q/w', maker: 'Q', tune: 'Base', total: '35B', active: '3B', layers: 40, repo: 'u/w', rev: '1', quant: 'GGUF Q8, n-gram table Q8_0 (local pack)', disk: 62.3, memory: {'Splash 1.8.2': 41.8}, effort: 'high', sampling: 'greedy'}]};
    const base = {...live.campaign, live: true, running: true, closed: false, current: 'b2', steps, phases: [{id: 'a', title: 'LiveCodeBench hard, 100 problems, round 1'}, {id: 'b', title: 'LiveCodeBench hard, 100 problems, round 2'}, {id: 'c', title: 'DeepSWE, 3 tasks'}],
      technical, comparisons: [{test: 'livecodebench', of: 100, sides, rounds: [round], more: [{side: 0, step: 'b2', right: 51, done: 60}]}]};
    const look = () => ({hidden: box.hidden, conclusion: withClass(box, 'conclusion').map(p => p.textContent), second: box.children[1]?.class, tiles: withClass(box, 'tile').map(t => t.children.slice(0, 3).map(part => part.textContent)), order: contents.filter(c => !c.button.hidden).map(c => c.label.textContent), text: box.textContent, bars: withClass(box, 'pair').map(p => p.children[1].children[0].style), colors: withClass(box, 'pair').map(p => p.style),
      final: box.classList.contains('final'), labels: withClass(box, 'reads').map(r => r.class), table: tableOf(box)});
    sources[0].send('snapshot', live); await run(1);
    const none = [look().hidden, $('tech').hidden];
    sources[0].send('update', {campaign: base}); await run(1);
    const so_far = look(), tech = $('tech-body').textContent, brief = $('tech-brief').textContent;
    sources[0].send('update', {campaign: {...base, comparisons: [{...base.comparisons[0], rounds: [round, {...round, p: 1, reads: 'within noise'}], more: []}]}}); await run(1);
    const two = look(), pack = technical.models[0];
    sources[0].send('update', {campaign: {...base, technical: {...technical, models: [pack, {...pack, id: 'swift-concise', quant: 'MLX oQ4e: MXFP4 experts'}]}}}); await run(1);
    const packs = look().text;
    const ended = {...base, live: false, running: false, closed: true};
    sources[0].send('update', {campaign: {...ended, comparisons: [], result: {answer: 'Yes.', conditions: 'Effort high.', tests: [
      {name: 'HumanEval', what: '164 tasks', of: 164, sides: {Old: 82, New: 164}, reads: 'not enough data'}, {name: 'Turn', what: 'Shorter is better', unit: 's', sides: {Old: 5, New: 4}, reads: 'likely real'}]}}}); await run(1);
    const end = look(), noise = {...round, right: [80, 78], p: 0.8, reads: 'within noise'};
    sources[0].send('update', {campaign: {...ended, comparisons: [{...base.comparisons[0], sides: [sides[0], {...sides[1], right: 78}], rounds: [noise], more: []}, base.comparisons[0]]}}); await run(1);
    const words = look().tiles;
    return shown({none, so_far, tech, brief, two, packs, end, words});
  },
  async the_speeds() {  // the speed tests in "Result so far": each case is what the page shows for one state of the campaign
    const box = $('result'), step = (id, phase, more) => ({id, phase, status: 'ok', started: wall - 900, ended: wall - 300, parts_total: null, parts_done: 0, title: `Base: agent turn, ${id}`, model_id: 'nemo', answers: null, ...more});
    const base = {...live.campaign, live: true, running: true, closed: false, current: 'b2', result: null, comparisons: [], usage: [], technical: null, steps: [step('a1', 'a'), step('b1', 'b'), step('b2', 'b', {status: 'running', ended: null}), step('c1', 'c', {status: 'pending', started: null, ended: null})],
      phases: [{id: 'a', title: 'Iteration 1: pack GSQ against base'}, {id: 'b', title: 'Iteration 2: BF16 against pack GSQ'}, {id: 'c', title: 'HumanEval, 164 tasks'}]};
    const side = (starts, state = null) => ({starts, mean: starts.length ? starts.reduce((a, b) => a + b) / starts.length : null, state}), ratio = (ratio, low, high, reads) => ({ratio, low, high, reads});
    const one = (key, sides, ratios, more) => ({key, context: 131072, prompt: 125543, texts: null, sides, ratios: [null, ...ratios], ...more}), texts = {prompt: null, texts: 8};
    const phase = (measures, more) => ({phase: 'b', sides: [{name: 'base configuration', model: 'nemo'}, {name: 'pack GSQ', model: 'nemo'}], measures, more: [], ...more});
    const real = one('turn_tps', [side([100, 102]), side([125, 127])], [ratio(1.248, 1.2, 1.3, 'likely real')]), unsure = one('turn_s', [side([6.08, 6.11]), side([5.27, 5.11])], [ratio(.851, .703, 1.031, 'within noise')]);
    const same = one('read_s', [side([107.66, 107.65]), side([107.83, 107.86])], [ratio(1.002, 1, 1.003, 'likely real')]), half = one('text_tps', [side([84.1]), side([], 'runs')], [null], texts);
    const look = async change => { sources[0].send('update', {campaign: {...base, ...change}}); await run(1); return box.hidden ? null : {text: box.textContent, final: box.classList.contains('final'), heads: nodesIn(box, ['h3']).map(h => h.textContent), how: withClass(box, 'how').map(p => p.textContent),
      tests: withClass(box, 'test').map(t => t.textContent), labels: withClass(box, 'reads').map(r => [r.class, r.textContent]), rails: withClass(box, 'rail').map(r => [r.class, r.children[0]?.style, r.children.slice(1).length]), colors: withClass(box, 'pair').map(p => p.style),
      rows: withClass(box, 'numbers').flatMap(d => rowsIn(d)), past: withClass(box, 'past-of').flatMap(t => rowsIn(t)), brief: contents.find(c => c.id === 'result')?.button.textContent}; };
    sources[0].send('snapshot', live); await run(1);
    const now = [phase([real, unsure, same, half], {more: [{name: 'tool calls', states: ['waits', 'failed']}]})], earlier = phase([real, one('text_tps', [side([84.1]), side([70])], [ratio(.832, .8, .86, 'likely real')], texts)], {phase: 'a'});
    const first = await look({speeds: now}), drawer = withClass(box, 'numbers')[0]; drawer.open = true;
    const open = (await look({speeds: [earlier, ...now]}), withClass(box, 'numbers')[0].open);
    const tipped = (() => { const pair = withClass(box, 'pair')[0]; pair.onpointermove({clientX: 10, clientY: 10}); const words = $('tip').textContent; pair.onpointerleave(); return [words, $('tip').hidden]; })();
    const three = phase([one('turn_tps', [side([100, 102]), side([125, 127]), side([103, 99])], [real.ratios[1], ratio(1, .9, 1.1, 'within noise')])], {sides: [{name: 'base', model: 'nemo'}, {name: 'pack GSQ', model: 'nemo'}, {name: null, model: 'nemo'}]});
    const unnamed = {sides: [{name: null, model: 'nemo'}, {name: null, model: 'nemo'}]}, models = {sides: [{name: null, model: 'nemo'}, {name: null, model: 'flash'}]}, slower = one('turn_s', [side([5, 5.1]), side([6, 6.1])], [ratio(1.2, 1.1, 1.3, 'likely real')]);
    const ended = {live: false, running: false, closed: true, current: null, steps: base.steps.map(s => ({...s, status: 'ok', started: wall - 900, ended: wall - 300}))}, quality = measuredCampaign();
    return shown({none: await look({speeds: []}), absent: await look({}), first, open, tipped, both: await look({speeds: [earlier, ...now]}), three: await look({speeds: [three]}), unnamed: await look({speeds: [phase([real], unnamed)]}), models: await look({speeds: [phase([real], models)]}),
      slower: await look({speeds: [phase([slower])]}), alone: await look({speeds: [phase([one('turn_tps', [side([100, 102]), side([125])], [ratio(1.24, null, null, 'not enough data')])])]}), few: await look({speeds: [phase([one('text_tps', [side([84]), side([99])], [ratio(1.18, null, null, 'not enough data')], {prompt: null, texts: 3})])]}),
      contexts: await look({speeds: [phase([{...real, context: 32768}, real])]}), single: await look({speeds: [phase([one('turn_tps', [side([103.6], 'waits'), side([], 'runs')], [null])])]}), cased: await look({speeds: [phase([real], {sides: [{name: 'Splash 1.9.3', model: 'nemo'}, {name: 'oMLX 0.8.9', model: 'nemo'}]})]}), ended: await look({...ended, speeds: now}), words: await look({...ended, speeds: now, result: {answer: 'Keep the pack.'}}), quality: await look({...quality, live: true, closed: false, running: true, speeds: [phase([real], {phase: 'a'})]})});
  },
  async the_speeds_in_the_phases() {
    const route = $('route'), count = (open, wrong = 0) => ({right: 0, wrong, none: 0, open, of: null}), step = (id, phase, more) => ({id, phase, status: 'ok', started: wall - 900, ended: wall - 300, parts_total: null, parts_done: 0, title: `Title of ${id}`, model_id: 'nemo', answers: count(8), ...more}), waits = {status: 'pending', started: null, ended: null, answers: null};
    const side = starts => ({starts, mean: starts.length ? starts.reduce((a, b) => a + b) / starts.length : null, state: null}), ratio = (ratio, low, high, reads = 'likely real') => ({ratio, low, high, reads}), real = ratio(1.22, 1.2, 1.3), unsure = ratio(1.219, .947, 1.568, 'within noise');
    const one = (key, values, ratios, more) => ({key, context: 131072, prompt: null, texts: key === 'text_tps' ? 8 : null, sides: values.map(side), ratios: [null, ...ratios], ...more}), two = [{name: 'base configuration', model: 'nemo'}, {name: 'pack GSQ', model: 'nemo'}];
    const phase = (id, measures, sides = two) => ({phase: id, sides, measures, more: []}), three = [...two, {name: 'KV cache in BF16', model: 'nemo'}];
    const speeds = [phase('clear', [one('turn_tps', [[100, 102], [123, 123.4]], [real]), one('text_tps', [[80], [70]], [ratio(.87, .8, .9)])]), phase('slower', [one('turn_tps', [[106.4], [91.7]], [ratio(.862, .838, .886)])]), phase('same', [one('turn_tps', [[100], [100.4]], [ratio(1.004, .99, 1.01, 'within noise')])]),
      phase('alone', [one('turn_tps', [[103], []], [null])]), phase('three', [one('turn_tps', [[100], [123], [101]], [real, unsure])], three), phase('texts', [one('text_tps', [[85.8], [101.1]], [real], {context: 32768}), one('text_tps', [[85.8], [94.8]], [real])]),
      phase('both', [one('turn_tps', [[100], [123]], [real])]), phase('live', [one('turn_tps', [[103.56, 102.35], [123.12, 127.88]], [unsure])])];
    const ids = ['smoke', ...speeds.map(s => s.phase), 'later'], steps = ids.slice(0, -2).flatMap(id => [step(`${id}1`, id), step(`${id}2`, id)]);
    steps[1] = {...steps[1], status: 'failed', answers: count(0)}; Object.assign(steps.find(s => s.id === 'clear1'), {status: 'failed'}); steps.find(s => s.id === 'slower1').answers = count(6, 2);
    for (const s of steps.filter(s => s.phase === 'both')) s.answers = {right: 9, wrong: 1, none: 0, open: 0, of: 10};
    const campaign = {...live.campaign, live: true, running: true, closed: false, current: 'live1', result: null, comparisons: [], usage: [], technical: null, speeds, steps: [...steps, step('live1', 'live', {status: 'running', ended: null}), step('live2', 'live', waits), step('later1', 'later', waits)], phases: ids.map(id => ({id, title: `Phase ${id}`}))};
    const texts = () => Object.fromEntries(withClass(route, 'phase').filter(c => withClass(c, 'score').length && old(c)).map(c => [c.dataset.step.replace(/^now /, ''), {score: withClass(c, 'score')[0].children.map(n => n.textContent), title: c.title, said: withClass(c, 'said')[0].textContent}]));
    const view = async name => { $('view').value = name; $('view').onchange(); await run(1); return texts(); }, send = async change => { sources.at(-1).send('update', {campaign: {...campaign, ...change}}); await run(1); return texts(); };
    sources[0].send('snapshot', live); await run(.5); sources[0].send('update', {campaign}); await run(1); recorded(...steps.map(s => s.id)); route.clientWidth = 1200;
    const scroll = await view('scroll'), past = rowsIn(withClass($('result'), 'past-of')[0]), views = {};
    for (const name of ['row', 'list', 'cards', 'groups', 'small']) { views[name] = await view(name); if (name === 'list') {  // the groups then have the earlier phases open too
      withClass(route, 'fold')[0].onclick(); await run(1); views[name] = texts(); } }
    await view('small'); const hints = withClass(route, 'hint').map(h => h.textContent);
    await view('scroll'); const node = route.children[1]; await run(1); const kept_node = node === route.children[1];
    const changed = (await send({speeds: speeds.map(s => s.phase === 'live' ? {...s, measures: [one('turn_tps', [[100], [140]], [real])]} : s)})).live.score;
    const closed = {live: false, running: false, closed: true, current: null, steps: campaign.steps.map(s => ({...s, status: 'ok', started: wall - 900, ended: wall - 300}))}, ended = await send({...closed, result: {answer: 'Keep the pack.'}}), box = $('result').textContent;
    await visit('#replay=alpha/live1'); asked.filter(a => a.url.startsWith('/api/replay')).at(-1).answer({...replay, step: {...replay.step, id: 'live1'}, campaign: {...campaign, ...closed, id: 'alpha'}}); await run(1);
    return shown({scroll, past, views, hints, kept_node, changed, ended, box, recording: texts()});
  },
  async the_final_result() {
    const box = $('result'), ended = measuredCampaign(), send = async campaign => { sources[0].send('update', {campaign}); await run(1); };
    const say = name => withClass(box, name).map(one => one.textContent), hidden = () => ['engine', 'charts', 'test', 'measured'].map(id => $(id).hidden);
    sources[0].send('snapshot', live); await run(1);
    await send({...ended, live: true, running: true, closed: false});
    const running = {text: box.textContent, tiles: say('tile').length, charts: withClass(box, 'chart-of').length, hidden: hidden(), table: tableOf(box), phase: finalPhase()};
    await send(ended);
    const [deep] = withClass(box, 'deep'), look = () => ({bars: withClass(box, 'pick')[0].children[1].children.map(b => [b.textContent, b['aria-pressed']]), figures: withClass(box, 'fig').map(f => f.children[0].textContent), dots: withClass(box, 'chart-of').map(c => circles(c).length)});
    const tiles = tilesOf(box);
    const final = {text: box.textContent, tiles, table: tableOf(box), hidden: hidden(), ended: document.body.names.has('ended'), mode: $('mode').textContent, what: $('what').textContent, phase: finalPhase(), squares: say('squares'), open: !!deep.open, first: look(), top: contents.filter(c => !c.button.hidden).map(c => c.id)};
    deep.open = true;
    withClass(box, 'pick')[0].children[1].children[1].onclick();
    final.second = look();
    await send({...ended, regraded: true});
    final.after = {open: withClass(box, 'deep')[0].open, chosen: look().bars, foot: withClass(box, 'foot')[0].textContent};
    const views = {};
    for (const view of ['groups', 'small', 'cards', 'row', 'list', 'scroll']) { $('view').value = view; $('view').onchange(); await run(1); views[view] = finalPhase(); }
    await visit('#replay=alpha/b1'); asked.filter(a => a.url.startsWith('/api/replay')).at(-1).answer({...replay, campaign: {...ended, id: 'alpha', steps: [...ended.steps, ...replay.campaign.steps], phases: [...ended.phases, ...replay.campaign.phases]}}); await run(1);
    return shown({running, final, views, recording: {hidden: box.hidden, engine: $('engine').hidden, phase: finalPhase(), ended: document.body.names.has('ended')}});
  },
  async the_result_of_other_campaigns() {
    const box = $('result'), ended = measuredCampaign(), look = async campaign => { sources[0].send('update', {campaign}); await run(1); return {text: box.textContent, tables: withClass(box, 'duel').map(t => t.children[1].textContent), alone: withClass(box, 'wide-table').length, tiles: withClass(box, 'tile').map(t => t.children[1].textContent), second: [box.children[1]?.class, box.children[1]?.textContent], hidden: box.hidden, phase: finalPhase()}; };
    sources[0].send('snapshot', live); await run(1);
    const [hard] = ended.usage, third = {...hard.models[1], model: 'third', step: 's2'};
    const steps = [...ended.steps, {...ended.steps[0], id: 's2', title: 'Third', model_id: 'third'}], [compared] = ended.comparisons;
    return shown({
      one: await look({...ended, comparisons: [], usage: [{...hard, models: [hard.models[0]]}]}),
      three: await look({...ended, steps, usage: [{...hard, models: [...hard.models, third]}], comparisons: [compared, {...compared, sides: [compared.sides[0], {...compared.sides[1], model: 'third', step: 's2'}]}]}),
      words: await look({...ended, result: {answer: 'Yes.', conditions: 'Effort high.', tests: [{name: 'Turn', what: 'Shorter is better', unit: 's', sides: {Old: 5, New: 4}, reads: 'likely real'}]}}),
      alone: await look({...ended, result: {answer: 'It can.', conditions: 'A trial.'}}),
      bare: await look({...ended, usage: [], comparisons: [], result: {answer: 'It can.'}}),
      empty: await look({...ended, usage: [], comparisons: []}),
    });
  },
  async the_words_of_a_cost() {
    const lab = {provider: 'Lab', as_of: '2026-12-30', name: null, mark: null, at_most: false}, near = {...lab, name: 'Near 2', mark: 'similar'};
    return shown({dollars: [0, 1.4e-7, 0.00041, 0.06799, 0.0996, 0.1, 1.464, 1234.5].map(cost.dollars),
      marked: [lab, near, {...lab, mark: 'base'}, {...lab, at_most: true}, {...near, at_most: true}].map(p => cost.marked(1.464, p)),
      source: [lab, near, {...lab, mark: 'base'}].map(cost.source), reference: [[lab, lab], [lab, {...lab, mark: 'base'}], [near, lab], [lab, {...lab, at_most: true}]].map(p => cost.reference(...p))});
  },
  async the_api_price_in_the_table() {  // `hard` changes the two models of the first test
    const box = $('result'), look = async (first = {}, second = {}) => {
      const campaign = measuredCampaign(), {models} = campaign.usage[0]; Object.assign(models[0], first); Object.assign(models[1], second);
      sources[0].send('update', {campaign}); await run(1);
      const figure = title => withClass(box, 'fig').find(f => f.children[0].textContent === title);
      return {row: tableOf(box)[0].find(cells => cells[0].startsWith('API price')) ?? null, bar: withClass(box, 'duel')[0].children[2].children.at(-1).children[2].children[0].children.length, totals: figure('Totals').textContent,
        method: figure('Method').textContent, intervals: figure('One model divided by the other, with 95% intervals').textContent, text: box.textContent};
    };
    sources[0].send('snapshot', live); await run(1);
    const ratios = {...measuredCampaign().usage[0].models[1].ratios, api_right: {ratio: 1.5376, low: 1.2, high: 1.9, reads: 'likely real'}}, none = {api: null, price: null, total_api: null};
    return shown({reference: await look(), sure: await look({price: ALIBABA}, {ratios}), base: await look({price: {...ALIBABA, mark: 'base'}}, {ratios}),
      one: await look({}, none), neither: await look(none, none), old: await look({api: undefined, price: undefined, total_api: undefined}, {api: undefined, price: undefined, total_api: undefined}),
      zero: await look({}, {right: 0}), free: await look({api: 0, price: ALIBABA}, {api: 0})});
  },
  async the_energy_price() {
    const box = $('result'), send = async change => { const campaign = measuredCampaign(); change?.(campaign); sources.at(-1).send('update', {campaign}); await run(1); };
    const row = () => tableOf($('result'))[0].find(cells => cells[0].startsWith('Energy for')), rate = () => withClass($('result'), 'rate')[0], part = tag => rate().children.find(c => c.tag === tag);
    const words = () => rate().children.map(c => c.tag === 'input' ? c.value : c.hidden ? '' : c.textContent).join(''), warning = () => part('output').textContent;
    const type = value => { part('input').value = value; part('input').oninput(); }, enter = value => { type(value); part('input').onkeydown({key: 'Enter'}); }, leave = async value => { type(value); part('input').onblur(); await run(1); };
    sources[0].send('snapshot', live); await run(1); await send();
    const node = part('input'), before = asked.length, steps = [], warnings = {}, step = what => { steps.push([what, row(), words(), warning()]); warnings[what] = warning(); };
    step('start');
    enter('0,26'); step('0,26'); const other_value = words(), kept_value = kept['usd-per-kwh'];
    await leave('0'); step('0');
    for (const wrong of ['', '-1', 'abc', '1e3', 'Infinity', '9'.repeat(400)]) { await leave(wrong); step(wrong); }
    part('button').onclick(); step('default');
    const kept_after_default = kept['usd-per-kwh'] ?? null, invalid = [node['aria-invalid']];
    // A click on a button takes the focus from the field first. The button must stay in its place until the click comes.
    const drawn = box.replaceChildren, press = async (value, click) => {
      let draws = 0; box.replaceChildren = (...nodes) => { draws++; drawn.apply(box, nodes); };
      listeners.pointerdown?.({}); type(value); part('input').onblur(); await run(1); const held = draws;
      listeners.pointerup?.({}); const before_click = draws; click?.(); await run(1); box.replaceChildren = drawn;
      return {held, before_click, after: draws > 0, cost: row()[1], kept: kept['usd-per-kwh'] ?? null};
    };
    const pressed = {other: await press('0.26'), reset: await press('0.5', () => part('button').onclick())};
    // New data comes while a person types. A browser takes the focus from a node that moves, and it says so.
    const put = box.replaceChildren;
    box.replaceChildren = (...nodes) => { document.activeElement = null; node.onblur(); put.apply(box, nodes); };
    Object.assign(node, {focus: () => { document.activeElement = node; }, selectionStart: 1, selectionEnd: 2, setSelectionRange: (a, b) => { node.selected = [a, b]; }});
    node.focus(); type('0.2'); await send(c => { c.regraded = true; });
    const while_typing = {text: node.value, focus: document.activeElement === node, selected: node.selected, cost: row()[1], same: part('input') === node};
    document.activeElement = null; node.selected = null; await send();
    const not_typing = [document.activeElement, node.selected];
    const reset = part('button'); reset.focus = () => { document.activeElement = reset; };
    enter('0.26'); reset.focus(); reset.onclick(); const after_reset = document.activeElement === reset; document.activeElement = null;
    box.replaceChildren = put;
    enter('0.26'); startAgain(); sources.at(-1).send('snapshot', live); await run(1); await send(); const opened_again = row()[1];
    part('button').onclick(); localStorage.setItem = localStorage.removeItem = () => { throw new Error('denied'); };
    enter('0.26'); await send(c => { c.regraded = true; }); const no_storage = row()[1];
    part('button').onclick(); const no_storage_default = row()[1];
    await send(c => { delete c.energy_price; }); const no_price = row()[1], empty = words();
    enter('0.26'); const own = row()[1];
    return shown({steps, warnings, other_value, kept_value, kept_after_default, invalid, while_typing, not_typing, after_reset, pressed, opened_again, no_storage, no_storage_default, no_price, empty, own, asked: asked.slice(before).map(a => a.url).filter(url => !url.startsWith('/api/steps'))});
  },
  async the_energy_that_is_missing() {
    const box = $('result'), look = async change => {
      const campaign = measuredCampaign(); change?.(campaign.usage[0].models, campaign); sources[0].send('update', {campaign}); await run(1);
      const figure = title => withClass(box, 'fig').find(f => f.children[0].textContent === title)?.textContent;
      return {rows: tableOf(box).map(t => t.find(cells => cells[0].startsWith('Energy for')) ?? null), field: withClass(box, 'rate').length, totals: figure('Totals'), method: figure('Method'), intervals: figure('One model divided by the other, with 95% intervals'), text: box.textContent};
    };
    const none = {energy: null, total_energy: null};
    sources[0].send('snapshot', live); await run(1);
    return shown({all: await look(), old: await look(models => models.forEach(m => Object.assign(m, none))),
      runs: await look((models, c) => { Object.assign(c, {live: true, running: true, closed: false}); models.forEach(m => Object.assign(m, none, {waits: true})); }),
      one: await look(([, b]) => { Object.assign(b, none, {ratios: {...b.ratios, energy_right: null}}); }), no_right: await look(([, b]) => { Object.assign(b, {right: 0, ratios: {...b.ratios, energy_right: null}}); }),
      small: await look(([a]) => { a.energy = .0716; }), before: await look((models, c) => { for (const m of c.usage.flatMap(u => u.models)) for (const key of ['energy', 'total_energy', 'waits']) delete m[key]; })});
  },
  async this_mac_or_the_api() {
    const box = $('result'), board = () => withClass(box, 'versus')[0], sides = () => withClass(board(), 'against'), none = {energy: null, total_energy: null}, unpriced = {api: null, price: null, total_api: null};
    const send = async change => { const campaign = measuredCampaign(); change?.(campaign.usage[0].models, campaign); sources[0].send('update', {campaign}); await run(1); };
    const texts = node => [withClass(node, 'times')[0].textContent, ...withClass(node, 'way').map(way => way.children[0].textContent), withClass(node, 'rod').length], all = [];
    const look = async change => { await send(change); all.push(box.textContent); return board() ? texts(sides()[0]) : null; }, price = more => ([a]) => { a.price = {...ALIBABA, ...more}; };
    const rate = (usd, then) => (models, campaign) => { campaign.energy_price.usd_per_kwh = usd; then?.(models); };
    sources[0].send('snapshot', live); await run(1);
    const found = {similar: await look(), limit: withClass(board(), 'limit')[0].textContent, widths: withClass(board(), 'rod').map(rod => Math.round(10 * parseFloat(rod.style.slice(6))) / 10),
      groups: withClass(board(), 'one-test').map(g => [g.children[0].textContent, withClass(g, 'against').map(one => one.children[0].textContent)]), order: box.children.map(one => one.class).filter(name => ['duel', 'versus', 'rate'].includes(name))};
    Object.assign(found, {exact: await look(price()), base: await look(price({mark: 'base'})), at_most: await look(price({at_most: true})), at_most_similar: await look(price({...SIMILAR, at_most: true})), median: await look(price({provider: 'median of 5 providers'})),
      cheap_api: await look(rate(14, price())), cheap_at_most: await look(rate(14, price({at_most: true}))), near_ten: await look(rate(.2808, price())),
      old: await look(models => models.forEach(m => Object.assign(m, none))), runs: await look((models, c) => { Object.assign(c, {live: true, running: true, closed: false}); models.forEach(m => Object.assign(m, none, {waits: true})); }),
      no_api: await look(([a]) => { Object.assign(a, unpriced); }), no_price: await look((models, c) => { delete c.energy_price; }), zero: await look(rate(0)), free_api: await look(([a]) => { Object.assign(a, {api: 0, price: ALIBABA}); }),
      failed: await look(([a]) => { a.of += 1; }), neither: await look(models => models.forEach(m => Object.assign(m, none, unpriced)))});
    await send(([a]) => { Object.assign(a, {right: 0}); }); found.no_right = sides().map(one => one.children[0].textContent);
    await send(models => models.forEach(m => { m.right = 0; })); found.nobody_right = withClass(box, 'versus').length;
    return shown({...found, all});
  },
  async the_cost_in_the_final_result() {
    const box = $('result'), send = async change => { const campaign = measuredCampaign(); change?.(campaign.usage[0].models, campaign); sources[0].send('update', {campaign}); await run(1); };
    const titles = () => withClass(box, 'fig').map(f => f.children[0].textContent), budget = () => withClass(box, 'budget')[0], slider = () => withClass(budget(), 'slide')[0];
    const reads = () => [withClass(budget(), 'sum')[0].textContent, ...withClass(budget(), 'got').map(b => b.textContent)], move = value => { slider().value = String(value); slider().oninput({target: slider()}); };
    sources[0].send('snapshot', live); await run(1);
    await send();
    const one = {tiles: tilesOf(box), figures: titles(), halves: withClass(box, 'half-of').map(h => h.children[0].textContent), about: withClass(box, 'half-of').map(h => h.children[1].textContent),
      bills: withClass(box, 'bill').map(b => [withClass(b, 'all')[0].textContent, withClass(b, 'lost')[0].textContent]), parts: withClass(box, 'parts').map(b => b['aria-label']), focus: withClass(box, 'parts').map(b => b.tabindex),
      widths: withClass(box, 'parts').map(b => b.children.map(i => Math.round(parseFloat(i.style.slice(6))))), buttons: withClass(box, 'kinds').flatMap(k => k.children.map(b => [b.textContent, b['aria-pressed']])),
      also: withClass(box, 'also').map(p => p.textContent), budget: {start: reads(), about: withClass(box, 'fig').find(f => f.children[0].textContent === 'Right answers for a budget').textContent}};
    const buttons = () => withClass(box, 'kinds').flatMap(k => k.children), second = buttons()[1];
    second.onclick(); Object.assign(one.budget, {api: reads(), says: slider()['aria-valuetext'], label: slider()['aria-label'], buttons: buttons().map(b => [b.textContent, b['aria-pressed']]), same: buttons()[1] === second});
    withClass(box, 'parts')[0].onfocus(); one.tip = [$('tip').hidden, $('tip').textContent]; withClass(box, 'parts')[0].onblur(); one.gone = $('tip').hidden;
    move(40); one.budget.at_40 = reads();
    await send((models, campaign) => { campaign.regraded = true; }); one.budget.again = [...reads(), String(slider().value)]; one.budget.kept = buttons().map(b => b['aria-pressed']);
    move(100); one.budget.at_100 = reads(); one.budget.text = withClass(box, 'fig').find(f => f.children[0].textContent === 'Right answers for a budget').textContent;
    move(0); one.budget.at_0 = reads();
    const all = async change => { await send(change); return {tiles: tilesOf(box), also: withClass(box, 'also').length, figures: titles(), text: box.textContent, row: tableOf(box)[0].find(cells => cells[0].startsWith('API price')) ?? null, bills: withClass(box, 'bill').length,
      halves: withClass(box, 'half-of').map(h => h.children[0].textContent), all: withClass(box, 'all').map(b => b.textContent), buttons: buttons().length, budget: budget() ? reads() : null}; };
    const dark = {energy: null, total_energy: null}, without = m => Object.assign(m, dark, {split: {...m.split, energy: null}, points: m.points.map(p => [...p.slice(0, 3), null, p[4]])});
    const look = change => all((models, campaign) => { models.forEach(without); change(models, campaign); });  // a campaign with no measure of the energy
    buttons()[0].onclick(); one.budget.electricity = reads();
    move(50);
    one.one_energy = await all(([, b]) => { without(b); });
    one.no_tariff = await all((models, campaign) => { delete campaign.energy_price; });
    one.free = await all((models, campaign) => { campaign.energy_price.usd_per_kwh = 0; });
    one.tie = (await all(([, b]) => { b.ratios.energy_right = {ratio: 1.1, low: .9, high: 1.3, reads: 'within noise'}; })).tiles[3];
    one.limit = await all(models => { for (const m of models) m.price = {...m.price, at_most: true}; });
    one.energy_gap = await all(([a]) => { a.points[1][3] = null; });
    one.energy_only = await all(models => { for (const m of models) Object.assign(m, {api: null, price: null, total_api: null, split: {...m.split, api: null}, points: m.points.map(p => [...p.slice(0, 4), null])}); });
    one.nobody_right = await all(([, b]) => { Object.assign(b, {right: 0, ratios: {...b.ratios, energy_right: null}, split: {api: [0, 1.4], energy: [0, 500]}, points: b.points.map(p => [p[0], p[1], false, p[3], p[4]])}); });
    const ratio = {ratio: 1.5376, low: 1.2, high: 1.9, reads: 'likely real'}, none = {api: null, price: null, total_api: null, split: {api: null}};
    one.same_weights = (await look(([a, b]) => { a.price = ALIBABA; b.ratios.api_right = ratio; })).tiles[3];
    one.none = (await look(models => { for (const m of models) Object.assign(m, none, {points: m.points.map(p => [...p.slice(0, 4), null])}); })).tiles.map(t => t[0]);
    one.at_most = await look(models => { for (const m of models) m.price = {...m.price, at_most: true}; });
    one.gap = await look(([a]) => { a.points[1][4] = null; });
    one.no_right = await look(([, b]) => { Object.assign(b, {right: 0, split: {api: [0, 1.4]}, points: b.points.map(p => [p[0], p[1], false, null, p[4]])}); });
    one.no_price = await look(([, b]) => { Object.assign(b, none, {points: b.points.map(p => [...p.slice(0, 4), null])}); });
    one.failed = await look(([a, b]) => { a.of += 1; b.of += 1; });  // a request that failed is graded and has no cost
    one.failed_one = await look(([, b]) => { b.of += 1; });
    one.old = await look(models => { for (const m of models) { for (const key of ['api', 'price', 'split', 'total_api', 'energy', 'total_energy', 'waits']) delete m[key]; m.points = m.points.map(p => p.slice(0, 3)); } });
    return shown(one);
  },
  async the_words_at_the_top() {
    const head = () => [$('ask').textContent, $('about').textContent], more = fields => ({campaign: {...live.campaign, ...fields}}), before = $('title').hidden;
    sources[0].send('snapshot', live); await run(1);
    const plain = head(), help = $('help-campaign').textContent;
    const states = [], above = [];
    for (const fields of [{live: true}, {live: false, closed: false}, {live: false, closed: true}, {live: false, closed: null}]) {
      sources[0].send('update', more({question: 'Is it fast?', about: 'We measure it.', ...fields})); await run(1);
      states.push(head()[1]); above.push($('which').textContent);
    }
    return shown({before, after: $('title').hidden, plain, help, ask: head()[0], states, above, asks: $('help-campaign').textContent, title: document.title});
  },
  async the_model_is_the_subject() {
    const test = speaking({read: [100, 400, 0]}), step = test.campaign.steps[0], phase = test.campaign.phases.find(p => p.id === step.phase);
    phase.title = 'LiveCodeBench hard, the other arm'; step.title = test.step.title = 'Flash-Next Swift 1.5 (slot 1/c)'; test.step.model_id = 'flashnext-concise';
    test.campaign.steps.push({...step, id: 'b9', title: 'Qwen4-35B base', status: 'pending', started: null});
    sources[0].send('snapshot', test); await run(1);
    const button = $('sub').children[0], first = [button.tag, button.textContent, $('sub').textContent];
    await run(3);
    return shown({first, same: $('sub').children[0] === button});
  },
  async the_head_names_the_model() {
    const test = speaking({read: [100, 400, 0]}), step = test.campaign.steps[0], phase = test.campaign.phases.find(p => p.id === step.phase);
    phase.title = 'LiveCodeBench hard, 100 problems'; step.title = test.step.title = 'Flash-Next Swift 1.5, uncensored, round 2 (slot 3/uc)'; test.step.model_id = step.model_id = 'flashnext-free';
    test.step.model = {...PACK, id: 'flashnext-free', name: 'Flash-Next Swift 1.5 + Heretic v2 LoRA', lora: 'Heretic v2, someone/heretic @ c6bd0c1, applied at runtime'};
    const see = () => ({say: $('say').textContent, sub: $('sub').textContent, button: [$('model-open').hidden, $('model-open').textContent, $('model-open')['aria-expanded']], more: $('model-more').hidden ? null : rowsIn($('model-more'))});
    sources[0].send('snapshot', test); await run(1);
    const small = see(); screen.wide = true; screen.turn(); const wide = see();
    $('model-open').onclick(); const open = see(); $('model-open').onclick(); const shut = see();
    test.situation = {key: 'load', title: 'Loading the model', detail: '', since: wall}; test.step.model_id = null; test.step.live = null;
    sources[0].send('snapshot', test); await run(1); const load = see();
    test.situation = {key: 'cooldown', title: 'Cooling down before the next step', detail: '', since: wall, until: null}; test.campaign.current = null; test.step.model_id = 'flashnext-free';
    sources[0].send('snapshot', test); await run(1); const cooldown = see();
    test.step.model = {id: 'x', name: 'Trial-GGUF', known: false, repo: null, rev: null, quant: 'Q2_0', draft: null, lora: null, effort: null, engine: null, engine_name: null}; $('model-open').onclick();
    sources[0].send('snapshot', test); await run(1); const trial = see();
    await visit('#replay=alpha/b1'); await run(.5, 50); const opening = see();
    replay.step.model = null; asked.at(-1).answer(replay); await run(1);
    return shown({small, wide, open, shut, load, cooldown, trial, opening, none: see()});
  },
  async the_name_of_the_model_in_a_step_with_another_name() {  // two versions of an engine: the title of the step does not have the model
    const test = quality(), step = test.campaign.steps[0]; step.title = test.step.title = 'Splash 1.9.2, round 1'; test.step.model_id = step.model_id = 'fn-concise'; test.step.model = PACK;
    sources[0].send('snapshot', test); await run(1); return shown();
  },
  async the_sides_at_the_top() {
    const see = () => $('rivals').hidden ? null : {says: $('rivals').textContent, sides: listOf($('rivals')).map(li => [li.class ?? '', li.children[0].style_, li.textContent]), table: $('rival-table').hidden ? null : rowsIn($('rival-table'))};
    const test = quality(), {campaign, step} = test, q4 = {...PACK, id: 'q4', name: 'Qwen4 base', tune: 'Base', quant: 'GGUF Q8_K_XL', effort: 'high'}, other = {...PACK, id: 'fn-free', name: 'Fast + Heretic v2 LoRA', lora: 'Heretic v2'};
    const side = (model, version) => ({model, engine: version ? `splash-${version}` : null, engine_name: version ? `Splash ${version}` : null, pack: null}), says = {};
    const show = async (name, change = {}) => { sources[0].send('snapshot', {...test, ...change, campaign: {...campaign, ...change.campaign}, step: {...step, ...change.step}}); await run(1); says[name] = see(); };
    const on = (model_id, model) => ({campaign: {...change2, steps: campaign.steps.map((s, i) => i ? s : {...s, model_id})}, step: {model_id, model}});
    const technical = {computer: {}, engines: [{name: 'Splash', versions: ['1.9.2']}], models: [PACK, q4]}, change2 = {technical, compares: [side('q4'), side('fn-concise')]};
    await show('none'); await show('running', on('fn-concise', PACK));
    $('rival-open').onclick(); await show('open', on('fn-concise', PACK)); $('rival-open').onclick();
    await show('outside', on('fn-free', other));
    await show('loading', {...on(null, PACK), situation: {key: 'load', title: 'Loading the model', since: wall}});
    await show('last', {...on('fn-concise', PACK), situation: {key: 'cooldown', title: 'Cooling down', since: wall, until: null}});
    const engines = {technical, compares: [side('fn-concise', '1.8.2'), side('fn-concise', '1.9.2')]};
    await show('engines', {campaign: engines, step: {model_id: 'fn-concise', model: PACK}});
    await show('engine_not_known', {campaign: engines, step: {model_id: 'fn-concise', model: {...PACK, engine: null, engine_name: null}}});
    $('rival-open').onclick(); await show('engines_open', {campaign: engines, step: {model_id: 'fn-concise', model: PACK}}); $('rival-open').onclick();
    const two = ['fn-concise', 'q4'].map((model_id, i) => ({...campaign.steps[0], id: i ? 'b9' : campaign.steps[0].id, model_id}));
    await show('no_sides', {campaign: {technical, compares: [], steps: two}, step: {model_id: 'fn-concise', model: PACK}});
    await show('one_model', {campaign: {technical, compares: []}, step: {model_id: 'fn-concise', model: PACK}});
    await show('no_pack', {campaign: {technical: null, compares: [side('new-one'), side('fn-concise')]}, step: {model_id: 'fn-concise', model: null}});
    return shown(says);
  },
  async before_the_first_question() {  // the server is ready, and the test did not send a question yet
    const say = async (fields, r) => {
      const test = speaking(), found = r ? [{...copy(live.step.requests[0]), lane: 0, start: wall - 20, end: null, points: [[wall - 20, 0, 0], [wall - 10, 9000, 50]], prompt: 9000, phases: [[wall - 20, 'write']]}] : [];
      test.campaign.steps.find(s => s.id === test.step.id).title = test.step.title = 'Flash-Next Swift 1.5';
      test.step.model_id = 'flashnext-concise'; Object.assign(test.step, {live_text: true, live: null, records: [], requests: found}, fields);
      sources[0].send('snapshot', test); await run(1);
      return $('say').textContent;
    };
    const {records} = quality().step;
    return shown({first: await say({}), resumed: await say({records}), other_test: await say({live_text: false}), request: await say({}, true), asked: await say({live: speaking().step.live})});
  },
  async the_line_below_the_title() {  // a recording, during a request and in the gap after it
    replay.campaign.steps.find(s => s.id === 'b1').title = replay.step.title = 'Flash-Next Swift 1.5 (slot 1/c)'; replay.step.model_id = 'flashnext-concise';
    const r = replay.step.requests.find(one => one.end != null); replay.step.requests = [r];
    await visit('#replay=alpha/b1'); asked.at(-1).answer(replay); await run(1);
    const at = t => { clock.playing = false; clock.t = t; draw(true); const [rest] = $('sub').children.slice(-1); return {say: $('say').textContent, sub: $('sub').textContent, own: [rest.class, rest.textContent]}; };
    return shown({during: at((r.start + r.end) / 2), gap: at(r.end + 1)});
  },
  async the_order_of_the_page() {
    const order = () => [$('top').children.map(one => Object.keys(ids).find(id => ids[id] === one)), contents.filter(c => ['engine', 'track', 'result'].includes(c.id)).map(c => c.id), $('toc').children.map(b => contents.findIndex(c => c.button === b)).every((at, i) => at === i)];
    const campaign = {...live.campaign, closed: false}, ended = {...campaign, closed: true, live: false, usage: [], comparisons: [], result: null}, turn = on => { screen.wide = on; screen.turn(); };
    sources[0].send('snapshot', {...live, campaign}); await run(1);
    const small = order(); turn(true); const wide = order();
    sources[0].send('update', {campaign: ended}); await run(1);
    const end = order(); turn(false); const small_end = order(); turn(true);
    await visit('#replay=alpha/b1'); asked.filter(a => a.url.startsWith('/api/replay')).at(-1).answer({...replay, campaign: {...replay.campaign, closed: true}}); await run(1);
    return shown({small, wide, end, small_end, replay: order()});
  },
  async the_contents() {
    const seen = () => contents.filter(c => !c.button.hidden).map(c => [c.label.textContent, c.value.textContent]), now = () => contents.filter(c => c.button.names.has('now')).map(c => c.id);
    const test = quality(); sources[0].send('snapshot', test); await run(1);
    recorded(); await run(1);
    const first = [seen(), now()];
    $('charts').top = 90; $('track').top = 400; $('others').top = 900; $('engine').top = -300; for (const id of ['test', 'measured', 'recordings']) $(id).top = 700;
    listeners.scroll(); const moved = now();
    contents.find(c => c.id === 'others').button.onclick(); listeners.scroll();
    const chosen = [now(), $('others-drawer').open, $('others').seen];
    listeners.wheel(); listeners.scroll(); const after = now();
    $('what').onclick();
    return shown({first, moved, chosen, after, phases: $('track').seen});
  },
  async many_questions() {
    const test = quality(), look = () => [$('questions').names.has('few'), $('every').hidden, $('every').textContent];
    sources[0].send('snapshot', test); await run(1);
    const six = look(), row = test.step.records[0];
    test.step.records = Array.from({length: 14}, (_, i) => ({...row, question: i + 1})); test.step.questions = Array.from({length: 20}, (_, i) => ({question: i + 1, name: `Problem ${i + 1}`, detail: ''}));
    sources[0].send('snapshot', test); await run(1);
    const many = look(); $('every').onclick(); await run(1);
    return shown({six, many, all: look()});
  },
  async the_screen_with_all_the_campaigns() {
    const rows = id => $(id).children.map(r => [r.tag, r.class ?? null, r.href ?? null, r.children.map(part => part.textContent ?? part)]);
    const one = {...live.campaigns[0], live: false, running: false, closed: null, updated: null}, all = () => ({now: rows('list-now'), next: rows('list-next').map(r => r[3].length > 1 ? r[3] : r[3][0]), old: rows('list-old'), leave: $('leave').textContent});
    await visit('#campaigns');
    const url = sources.at(-1).url, on = document.body.names.has('index');
    sources.at(-1).send('snapshot', {...live, next: null, campaigns: [{...live.campaigns[0], name: 'Short'}, {...one, id: 'beta', title: 'Beta', question: 'Is it fast?', running: true, closed: false}, {...one, id: 'gamma', title: 'Gamma'}, {...one, id: 'delta', title: 'Delta'}, {...one, id: 'one', title: 'One'}]});
    await run(.5);
    asked.filter(a => a.url === '/api/steps').at(-1).answer([{id: 'gamma', steps: [{id: 'x'}, {id: 'y'}]}, {id: 'delta', steps: []}, {id: 'one', steps: [{id: 'x'}]}]); await run(1);
    const first = all(), title = document.title;
    sources.at(-1).send('update', {next: NEXT, campaigns: [], finished: [{id: 'old', title: 'Old', name: 'Name of old', question: 'Is it old?', finished: '2026-12-01'}]}); await run(1);
    const second = all();
    await visit('');
    return shown({url, on, title, first, second, off: !document.body.names.has('index')});
  },
  async the_views_of_the_phases() {
    const data = queue(), plan = (id, phase) => ({id, phase, status: 'planned', started: null, ended: null, parts_total: null, parts_done: 0, answers: null, title: `Title of ${id}`});
    const names = ['one', 'two', 'three', 'four', 'five'];
    data.campaign.steps.push(...names.map(id => plan(`p-${id}`, id)));
    data.campaign.phases.push(...names.map(id => ({id, title: `Phase ${id}`})));
    const route = $('route'), words = name => withClass(route, name).map(node => node.textContent);
    /* The number of each phase, by its shape. */
    const shapes = () => ({full: phases().filter(p => !p.kind.startsWith('line')).map(p => p.name.split('.')[0]).join(' '), slim: withClass(route, 'slim').map(c => c.children[1].textContent).join(' '),
      line: withClass(route, 'line').filter(old).map(c => c.children[1].textContent.slice(0, -1)).join(' '), item: withClass(route, 'item').map(c => c.children[0].textContent.slice(0, -1)).join(' '),
      entry: withClass(route, 'entry').filter(old).map(c => withClass(c, 'num')[0].textContent.slice(0, -1)).join(' '), card: withClass(route, 'card').filter(old).map(c => withClass(c, 'head')[0].children[0].textContent)});
    const look = async (view, width = 1200) => {
      route.clientWidth = width; $('view').value = view; $('view').onchange(); await run(1);
      return {...shapes(), folds: words('fold'), heads: withClass(route, 'group').flatMap(g => g.children.filter(c => c.tag === 'h3').map(c => c.textContent)), on: [...route.names].filter(name => name.startsWith('as-'))};
    };
    sources[0].send('snapshot', data); await run(.5); recorded('h1', 's1', 's2', 'g1'); await run(1);
    Object.defineProperties(Node.prototype, {offsetLeft: {get() { return route.children.indexOf(this) * 214; }}, offsetWidth: {value: 210}});
    const options = $('view').children.map(o => [o.value ?? o.attributes?.value, o.textContent]), found = {};
    for (const view of ['groups', 'small', 'cards', 'row', 'list', 'scroll']) found[view] = {...await look(view), kept: kept.phases, edges: ['before', 'after'].map(id => $(id).hidden ? null : $(id).textContent)};
    const place = async (width, left) => { if (left != null) route.scrollLeft = left; await look('scroll', width); return route.scrollLeft; };
    found.places = [await place(1200), await place(1200, 7), await place(380, 7)];
    found.phone = await look('row', 380);
    await look('small');
    const fold = () => withClass(route, 'fold').at(-1);
    fold().onclick(); await run(1);
    found.open = {...shapes(), folds: words('fold')};
    fold().onclick(); await run(1);
    found.shut = {...shapes(), folds: words('fold')};
    await look('groups');
    found.entry = withClass(route, 'entry').slice(0, 2).map(c => [c.href ?? null, withClass(c, 'sign').map(s => s.class), c.children.at(-3).textContent, withClass(c, 'go')[0]?.textContent, c.title]);
    await look('small');
    const slim = withClass(route, 'slim')[0], [name, says] = [withClass(slim, 'hint')[0].children[0].textContent, withClass(slim, 'said')[0].textContent];
    found.hint = [name, slim.href, says];
    await visit('#replay=alpha/h1'); asked.find(a => a.url.startsWith('/api/replay')).answer(queue(replay, {current: 'b1'})); await run(1);
    found.watching = await look('groups');
    const many = queue(), extra = ['x1', 'x2', 'x3', 'x4', 'x5'].map((id, i) => ({...many.campaign.steps[0], id, phase: id, answers: {right: 3, wrong: 1, none: 1, open: 0, of: 5}}));
    many.campaign.steps.unshift(...extra); many.campaign.phases.unshift(...extra.map(({id}) => ({id, title: `Phase ${id}`})));
    await visit(''); sources.at(-1).send('snapshot', many); await run(1);
    found.many = {...shapes(), folds: words('fold')};
    withClass(route, 'fold')[0].onclick(); await run(1);
    found.all = {...shapes(), folds: words('fold')};
    await look('cards');
    found.bar = withClass(route, 'card')[0].children[1].children.at(-1).children.map(c => c.class === 'bar-of' ? c.children.map(i => [i.class, i.style]) : c.textContent);
    return shown({options, ...found, heading: heading()});
  },
  async the_step_after_a_pause() {
    const data = queue(live, {current: null, name: 'Short'});
    data.campaign.steps[4].status = 'ok'; data.situation = {key: 'checking', title: 'Checking the rig before the next step', detail: '', since: wall, until: null};
    sources[0].send('snapshot', data); await run(1);
    const waits = [$('sub').textContent, $('campaign').textContent, $('campaign').title === live.campaign.title];
    sources[0].send('update', {campaign: {...data.campaign, live: false, running: true}}); await run(1);
    return shown({waits, between: $('mode').textContent});
  },
  async the_pause() {  // between two phases: one countdown, what ended and what comes. The charts of the test before it are gone
    const hidden = () => ['pause', 'mac', 'plan', 'engine', 'charts', 'measured', 'test'].filter(id => $(id).hidden), box = $('pause'), says = name => withClass(box, name).map(one => one.textContent);
    sources[0].send('snapshot', live); await run(1);
    const test = hidden(), data = pausing();
    sources[0].send('snapshot', data); await run(1);
    const first = {hidden: hidden(), head: says('head-of'), count: says('clock-of')[0], names: box.children[0].children.map(c => c.children.find(n => n.tag === 'b')?.textContent ?? null),
      words: box.textContent, full: withClass(box, 'line-of')[1].children[0].style.transform, signs: withClass($('route'), 'far').map(f => f.textContent), where: withClass($('route'), 'pause-sign').length};
    const node = box.children[0]; await run(30); sources[0].send('alive', {}); await run(30);
    const later = {count: says('clock-of')[0], same: node === box.children[0]};
    const {since} = data.situation.pause, until = s => ({...data, situation: {...data.situation, until: since + s, pause: {...data.situation.pause, until: since + s}}}), sized = {};
    for (const s of [120, 240]) { const one = until(s); one.now = since + 30; sources[0].send('snapshot', one); await run(1); sized[s] = says('is-now')[0]; }  // the first pause of a queue can be as short as the one between two tests
    data.situation = {...data.situation, title: 'Too warm', until: null, pause: {...data.situation.pause, late: true}};
    data.mac = [[wall + 60, 50.5, 0, 1, 3]];
    sources[0].send('snapshot', data); await run(1);
    const late = {count: says('clock-of')[0], words: box.textContent, say: $('say').textContent};
    sources[0].send('update', {mac: null}); await run(1);
    const unknown = says('clock-of')[0];
    sources[0].send('snapshot', live); await run(1);
    return shown({test, first, later, sized, late, unknown, after: hidden()});
  },
  async the_energy_of_a_pause() {  // the power and the temperature, above the bar of the test that ended and above the bar of the pause
    const box = $('pause'), traces = () => withClass(box, 'trace-of'), tags = node => withClass(node, 'value-of').filter(n => !n.hidden).map(n => [n.textContent, n.style.left, n.style.right, n.style.bottom]);
    const look = () => traces().map(node => ({tags: tags(node), svg: node.children[0]?.innerHTML ?? null}));
    const data = pausing(), {since} = data.situation, start = since - 197;
    data.mac = [[since - 3, 72, 100, 1, 59, 37, 111], [since + 1, 71, 79, 2, 3, 29, null], [since + 6, 41, 0, 1, 3, 0, 6], [since + 56, 44, 0, 1, 3, 0, 5.6]];
    data.situation.pause.used = {wh: 17.2, watts: 114.8, rows: [[start + 5, 47, 42], [start + 10, 70, 120], [start + 190, 71.7, 110.9]]};
    sources[0].send('snapshot', data); await run(1);
    const first = {traces: look(), words: box.textContent, mac: $('mac').hidden, parents: traces().map(n => n.parent.class)}, node = traces()[1];
    sources[0].send('update', {mac_add: [[since + 61, 43, 0, 1, 3, 0, 5.8]]}); await run(1);
    const next = {traces: look(), same: node === traces()[1]};
    data.situation.pause.limit_c = null; data.situation.pause.used = {wh: null, watts: null, rows: [[start + 5, 47, null]]};
    sources[0].send('snapshot', data); await run(1); const part = {traces: look(), words: box.textContent};
    data.situation.pause.used = null;
    sources[0].send('snapshot', data); await run(1); const unknown = look();
    await run(20); const old = look();  // no new row: the values are not the ones of now
    Object.assign(data.situation.pause, {late: true, limit_c: 50, until: since + 30});
    sources[0].send('snapshot', data); await run(1); const late = look();
    sources[0].send('snapshot', {...data, mac: null}); await run(1);
    return shown({first, next, part, unknown, old, late, none: traces().length});
  },
  async the_pause_after_a_quality_test() {
    const data = pausing();
    Object.assign(data.campaign.steps[4], {answers: {right: 41, wrong: 7, none: 2, open: 0, of: 50}});
    sources[0].send('snapshot', data); await run(1);
    return shown({words: $('pause').textContent});
  },
  async a_person_uses_the_mac() {
    const see = async data => { sources[0].send('snapshot', data); await run(2); return {say: $('say').textContent, sub: $('sub').textContent, mode: $('mode').textContent, pulse: $('mode').names.has('live'), quiet: $('mode').names.has('quiet'),
      signs: withClass($('route'), 'pause-sign').length, far: withClass($('route'), 'pause-far').map(f => f.textContent), bad: withClass($('route'), 'bad').length, scores: withClass($('route'), 'score').map(n => n.textContent),
      titles: ($('route').children ?? []).map(n => n.title).filter(Boolean), heading: $('track-done').textContent, contents: contents.find(c => c.id === 'track').value.textContent, part: contents.filter(c => c.id === 'pauses' && !c.button.hidden).map(c => c.label.textContent)}; };
    const out = {goes_on: await see(lent()), again: await see(lent('again')), starts: await see(lent('starts', 'm1')), older: await see(lent(null))};
    const first = lent('goes_on', 'm1'); first.campaign.pauses = first.campaign.pauses.slice(2); sources[0].send('snapshot', first); await run(1); out.one = $('pauses-brief').textContent;
    out.recording = await (async () => {  // the test that waits is not a failure for a person who watches a recording either
      const {campaign} = lent('goes_on', 'm1'), [b1, m1] = campaign.steps.slice(4); b1.status = 'ok'; Object.assign(m1, {status: 'interrupted', started: wall - 900, ended: wall - 300});
      await visit('#replay=alpha/b1'); asked.find(a => a.url.startsWith('/api/replay')).answer({...replay, campaign}); await run(1);
      return {signs: withClass($('route'), 'pause-sign').length, bad: withClass($('route'), 'bad').length};
    })();
    return shown(out);
  },
  async a_request_for_a_pause() {
    const subs = {};
    for (const waits of ['answer', 'step', 'unknown', 'soon']) {
      const data = copy(live); data.situation = {...data.situation, asked: {since: wall - 60, waits}};
      sources[0].send('snapshot', data); await run(2); subs[waits] = $('sub').textContent;
    }
    sources[0].send('snapshot', live); await run(2);
    return shown({subs, without: $('sub').textContent});
  },
  /* The notes of the agent: the face, the note that comes in, and the conversation with all of them. */
  async the_notes_of_the_agent() {
    const none = quality(); none.notes = []; sources[0].send('snapshot', none); await run(1);
    const before = [$('dock').hidden, $('agent-notes').hidden];
    sources[0].send('snapshot', noted()); await run(1);
    const out = {before, first: dock(), heard: $('heard').textContent, hidden: $('agent-notes').hidden, title: $('agent-notes-title').textContent, brief: $('agent-notes-brief').textContent, role: $('agent-notes-role').textContent,
      list: agentRows($('agent-notes-list')), contents: contents.filter(c => c.id === 'agent-notes' && !c.button.hidden).map(c => c.value.textContent)};
    press('agent-open'); await run(.5); out.opened = {...dock(), rows: chatRows()};
    await run(25); out.stays = dock().view;
    sources[0].send('update', {notes: [...noted().notes, {t: wall + now / 1000, agent: 'claude', text: 'A new one.', phase: 'a'}]}); await run(.25);
    out.calls = dock(); await run(3); out.during = {...dock(), rows: chatRows(), heard: $('heard').textContent, list: agentRows($('agent-notes-list'))[1]};
    listeners.keydown({key: 'Escape'}); await run(.5); out.escape = dock();
    press('agent-open'); await run(.5); press('agent-open'); await run(.5); out.twice = dock().view;
    press('agent-open'); await run(.5); press('agent-shut'); await run(.5); out.shut = dock().view;
    press('agent-open'); await run(.5); press('agent-shade'); await run(.5); out.shade = dock().view;
    return shown(out);
  },
  async the_test_of_a_note() {  // six tests in four phases, and a note before, during and after them
    const answers = (right, wrong, of) => ({right, wrong, none: 0, open: 0, of});
    const step = (id, phase, started, ended, more) => ({...copy(live.campaign.steps[0]), id, phase, title: `exact: ${id}`, status: ended == null ? 'running' : 'ok', started: started && wall - started, ended: ended && wall - ended, parts_total: null, parts_done: 0, answers: null, ...more});
    const test = noted(Object.entries({before: 950, alone: 850, first: 750, between: 650, second: 550, whole: 450, broken: 250, now: 50}).map(([text, ago]) => ({t: wall - ago, agent: 'claude', text, phase: null})));
    const speeds = [{phase: 'p2', sides: [{name: 'A', model: 'nemo'}, {name: 'B', model: 'nemo'}], more: [], measures: [{key: 'turn_tps', context: 32768, prompt: 27000, texts: null, sides: [50, 60].map(mean => ({starts: [mean, mean], mean, state: null})),
      ratios: [null, {ratio: 1.2, low: .7, high: 2, reads: 'within noise'}]}]}];
    Object.assign(test.campaign, {speeds, phases: ['Load', 'Speed', 'Tools', 'Code'].map((title, i) => ({id: `p${i + 1}`, title})), steps: [step('s1', 'p1', 900, 880, {answers: answers(4, 1, 5)}),
      step('s2', 'p2', 800, 700, {answers: answers(6, 0, null)}), step('s3', 'p2', 600, 500), step('s4', 'p3', 400, 300, {status: 'failed', answers: answers(2, 1, 20)}), step('s5', 'p3', 100, null), step('s6', 'p4', null, null, {status: 'planned'})]});
    const look = () => { const [top] = withClass($('dock'), 'agent-top-note').slice(-1); return [...withClass(top, 'agent-at'), ...withClass(withClass($('dock'), 'agent-old').at(-1), 'agent-at')].map(one => {
      const [{textContent: result}] = withClass(one, 'agent-result'); return [one.textContent.slice(0, one.textContent.length - result.length), result]; }); };
    const step5 = async change => { const next = copy(test.campaign); Object.assign(next.steps[4], change); sources[0].send('update', {campaign: next}); await run(1); return look()[0]; };
    sources[0].send('snapshot', test); await run(1); press('agent-open'); await run(.5);
    const out = {open: look(), some: await step5({parts_done: 7}), part: await step5({parts_done: 2, parts_total: 5}), asks: await step5({answers: answers(3, 1, 20)}), ended: await step5({status: 'ok', ended: wall, answers: answers(15, 5, 20)})};
    press('agent-shut'); await run(.5); sources[0].send('update', {notes: [...test.notes, {t: wall + now / 1000, agent: 'claude', text: 'Done.', phase: 'p3'}]}); await run(4);
    out.balloon = withClass(withClass($('dock'), 'agent-balloon').at(-1), 'agent-at').map(one => one.textContent);
    const show = async change => { const other = copy(test); change(other); sources[0].send('snapshot', other); await run(1); press('agent-open'); await run(.5); const seen = look()[0] ?? null; press('agent-shut'); await run(.5); return seen; };
    const clear = d => { for (const s of d.campaign.steps) s.started = s.ended = null; };
    out.stopped = await show(d => Object.assign(d.campaign.steps[4], {status: 'interrupted', ended: wall - 60}));
    out.known = await show(d => { clear(d); d.notes.at(-1).phase = 'p2'; }); out.none = await show(d => { d.campaign.steps = []; });
    return shown(out);
  },
  async a_note_comes_in() {
    const first = noted(); sources[0].send('snapshot', first); await run(1); const start = dock();
    sources[0].send('update', {notes: [...first.notes, {t: wall + now / 1000, agent: 'claude', text: 'It runs again with 64k.', phase: 'a'}]}); await run(.25);
    const out = {start, calls: dock(), heard: $('heard').textContent};
    await run(1.5); out.part = dock(); await run(3); out.all = dock();
    await run(15); out.stays = dock().view; await run(6); out.closes = dock();
    sources[0].send('snapshot', {...first, now: wall + now / 1000, notes: [...first.notes, {t: wall + 1, agent: 'claude', text: 'It runs again with 64k.', phase: 'a'}]}); await run(.5); out.again = dock();  // a new connection
    await run(60); press('agent-open'); await run(.5); out.old = dock(); press('agent-shut'); await run(.5); out.read = dock();
    return shown(out);
  },
  async a_deleted_note_goes_away() {
    const first = noted(), wrong = {t: wall + 1, agent: 'claude', text: 'A wrong note.', phase: 'a'}; sources[0].send('snapshot', first); await run(1);
    sources[0].send('update', {notes: [...first.notes, wrong]}); await run(4);
    const out = {before: [dock().view, $('heard').textContent, dock().unread]};
    sources[0].send('update', {notes: first.notes}); await run(1);
    out.after = [dock().view, $('heard').textContent, $('agent-notes-brief').textContent, JSON.stringify(agentRows($('agent-notes-list'))).includes('wrong'), dock().unread];
    sources[0].send('update', {notes: []}); await run(1);
    out.none = [$('dock').hidden, $('agent-notes').hidden, $('heard').textContent];
    return shown(out);
  },
  async notes_that_come_while_nobody_looks() {  // two together, and then one that is old when it comes
    const first = noted(), at = s => wall + now / 1000 - s, more = [...first.notes]; sources[0].send('snapshot', first); await run(1);
    more.push({t: at(2), agent: 'claude', text: 'One.', phase: 'a'}, {t: at(1), agent: 'claude', text: 'Two.', phase: 'a'}); sources[0].send('update', {notes: [...more]}); await run(4);
    const both = dock(); await run(25); const closed = dock();
    await run(1000); more.push({t: at(900), agent: 'claude', text: 'Three.', phase: 'a'}); sources.at(-1).send('snapshot', {...first, now: at(0), notes: [...more]}); await run(1);  // a new connection
    const late = dock(); sources.at(-1).send('update', {notes: [...more, {t: at(0), agent: 'claude', text: 'Four.', phase: 'a'}]}); await run(4); press('agent-more'); await run(.5);
    const opened = dock(); press('agent-shut'); await run(.5); return shown({both, closed, late, opened, read: dock()});
  },
  async a_note_that_a_person_reads_stays_open() {
    const first = noted(); sources[0].send('snapshot', first); await run(1);
    sources[0].send('update', {notes: [...first.notes, {t: wall + 1, agent: 'claude', text: 'It runs again.', phase: 'a'}]}); await run(3);
    $('dock').onpointerenter({pointerType: 'mouse'}); await run(70); const held = dock();
    $('dock').onpointerleave(); await run(15); const near = dock().view; await run(8); return shown({held, near, left: dock().view});
  },
  async the_first_note_of_a_campaign_comes_in() {
    const first = noted([]); sources[0].send('snapshot', first); await run(1);
    sources[0].send('update', {notes: [{t: wall + 1, agent: 'codex', text: 'The campaign starts.', phase: null}]}); await run(4);
    return shown({first: dock(), more: withClass($('dock'), 'agent-more').length, title: $('agent-notes-title').textContent, list: agentRows($('agent-notes-list'))});
  },
  async the_writers_of_the_notes() {
    const out = {}, say = async (...agents) => { sources[0].send('snapshot', noted(agents.map((agent, i) => ({t: wall - 900 + i, agent, text: `Note ${i}.`, phase: 'a'})))); await run(1);
      const logo = withClass($('dock'), 'agent-chip').length, {label} = dock(); press('agent-open'); await run(.5);
      const tags = withClass($('dock'), 'agent-tag').map(one => one.textContent); press('agent-shut'); await run(.5);
      return {title: $('agent-notes-title').textContent, label, logo, tags, rows: agentRows($('agent-notes-list')).slice(1)}; };
    for (const agent of ['claude', 'codex', 'qwen', 'opencode', 'Hermes', '<b>x</b>', 'constructor', null]) out[agent] = await say(agent);
    out.two = await say('codex', 'claude', 'codex');
    return shown(out);
  },
  async the_face_goes_away_with_the_campaign() {
    const out = {}, show = async (name, change) => { const test = noted(); change(test); sources.at(-1).send('snapshot', test); await run(1); out[name] = [dock().view, $('agent-notes').hidden, $('agent-notes-role').textContent]; };
    await show('between', d => { d.campaign.live = false; d.campaign.closed = false; });
    await show('closed', d => { d.campaign.live = false; d.campaign.closed = true; });
    await show('live', () => {});
    await visit('#campaigns'); await run(1); out.index = dock().view;
    await visit('#replay=alpha/b1'); replays().at(-1).answer({...replay, notes: noted().notes}); await run(2); out.replay = [dock().view, $('agent-notes').hidden];
    return shown(out);
  },
  async a_note_in_a_pause() {
    const pause = {...lent(), notes: noted().notes}; sources[0].send('snapshot', pause); await run(1);
    sources[0].send('update', {notes: [...pause.notes, {t: wall + now / 1000, agent: 'claude', text: 'So far, 31 of 50 answers are right.', phase: 'a'}]}); await run(4);
    return shown({mode_: $('mode').textContent, note: dock()});
  },
  /* The targets of the notes. 16 questions: 12 have an answer, 13 runs, 14 is next, and 15 and 16 wait. */
  async the_guide_finds_a_question() {
    const test = quality(), row = test.step.records[0], of = 16;
    test.step.records = Array.from({length: 12}, (_, i) => ({...row, of, question: i + 1, correct: ![2, 5].includes(i + 1), cut: false, t: wall - 100 + i}));
    test.step.questions = Array.from({length: of}, (_, i) => ({question: i + 1, name: `Problem ${i + 1}`, detail: 'hard'}));
    sources[0].send('snapshot', test); await run(1);
    const {id: step, started} = test.step, question = (id, more) => ({kind: 'question', id, step, started, ...more}), all = [...'x'.repeat(of)].map((_, i) => i + 1);
    const seen = () => all.reduce((n, id) => n + (questionRows.nodes.get(id).node.seen ?? 0), 0), open = async id => { guide.find(question(id)).reveal(); await run(1); return stateOf(question(id)); };
    const states = {newest: stateOf(question(12)), eleventh: stateOf(question(4)), waits: stateOf(question(16)), no_such: stateOf(question(17)), other_step: stateOf(question(12, {step: 'b0'})), other_try: stateOf(question(12, {started: started - 60}))};
    const look = seen(), eleventh = await open(4), closed = !$('rest').open, waits = await open(16);
    $('wrong').onclick(); await run(1); const filter = [stateOf(question(12))]; filter.push(await open(12));
    const pressed = $('wrong')['aria-pressed'], moves = [stateOf(question(13))];
    sources[0].send('update', {step: {fields: {}, add: {records: [{...row, of, question: 13, correct: true, t: wall}]}, requests: []}}); await run(1); moves.push(stateOf(question(13)));
    return shown({states, reveal: [eleventh, waits], closed, filter, pressed, moves, scrolled: [look, seen()]});
  },
  async the_guide_finds_a_point_of_a_chart() {
    const test = copy(live), {id: step, started} = test.step, speed = (from, to, value) => Array.from({length: (to - from) / 5 + 1}, (_, i) => [started + from + 5 * i, 900, value]);
    test.step.records = []; test.step.speed = [...speed(60, 120, 61), [started + 125, null, null], ...speed(300, 400, 39)];
    sources[0].send('snapshot', test); await run(1);
    const c = charts[1], point = (t, more) => ({kind: 'chart', id: 'writing', t: started + t, step, started, ...more}), middle = ({box}) => [box.x + box.w / 2, box.y + box.h / 2];
    Object.assign(c.svg, {left: 100, top: 50, right: 900, bottom: 200});
    const is = (found, t, v) => middle(found).every((value, i) => Math.abs(value - [100 + c.X(started + t), 50 + c.Y(v)][i]) < .01);
    const found = guide.find(point(91)), right = is(found, 90, 61), high = c.Y(61);  // the nearest value
    sources[0].send('update', {step: {fields: {}, add: {speed: [[started + 405, 900, 600]]}, requests: []}}); await run(1);
    const scale = is(guide.find(point(91)), 90, 61) && c.Y(61) !== high, states = {gap: stateOf(point(200)), before: stateOf(point(5)), other_step: stateOf(point(91, {step: 'b0'}))};
    guide.find(point(91)).reveal(); const scrolled = c.svg.seen;
    c.svg.clientWidth = 0; states.no_engine = stateOf(point(91)); c.svg.clientWidth = 800;
    sources[0].send('snapshot', {...lent(), notes: []}); await run(1); states.in_a_pause = stateOf(point(91));
    return shown({box: [found.box.w, found.box.h], tip: found.tip.map((v, i) => Math.round(v - middle(found)[i])), right, scale, states, scrolled});
  },
  async the_guide_finds_a_phase_in_each_view() {  // 14 phases, and the seventh runs
    const data = queue(), {steps} = data.campaign, [done] = steps, runs = steps.find(s => s.id === 'b1'), waits = steps.at(-1), ids = Array.from({length: 14}, (_, i) => `p${i + 1}`), route = $('route');
    data.campaign.phases = ids.map(id => ({id, title: `Phase ${id}`}));
    data.campaign.steps = ids.map((phase, i) => i === 6 ? {...runs, phase} : {...(i < 6 ? done : waits), id: `s${i + 1}`, phase});
    sources[0].send('snapshot', data); await run(1); route.clientWidth = 1200;
    Object.defineProperties(Node.prototype, {offsetLeft: {get() { return route.children.indexOf(this) * 214; }}, offsetWidth: {value: 210},
      scrollIntoView: {value() { if (this.parent === route) route.scrollLeft = this.offsetLeft - 500; }}});
    const phase = id => ({kind: 'phase', id}), out = {};
    for (const view of ['scroll', 'groups', 'small', 'cards', 'row', 'list']) {
      $('view').value = view; $('view').onchange(); await run(1);
      const one = out[view] = {now: stateOf(phase('p7')), no_such: stateOf(phase('p0')), all: ids.map(id => stateOf(phase(id))), after: []};
      for (const id of ids) { const found = guide.find(phase(id)); if (found.hidden) { found.reveal(); await run(.5); } one.after.push(stateOf(phase(id))); }
      const fold = withClass(route, 'fold').at(-1); if (fold) { for (const button of [0, 1]) withClass(route, 'fold')[button]?.onclick(); await run(.5); }
    }
    return shown(out);
  },
  async the_guide_finds_the_title_of_a_part() {
    for (const id of ['test', 'track', 'measured']) $(id).append(Object.assign(new Node('h2'), {left: 20, right: 220, top: 100, bottom: 130}));
    sources[0].send('snapshot', quality()); await run(1);
    const part = id => ({kind: 'part', id}), {box, tip, reveal} = guide.find(part('test')); reveal();
    return shown({states: Object.fromEntries(['test', 'track', 'measured'].map(id => [id, stateOf(part(id))])), box, tip, scrolled: $('test').querySelector('h2').seen});
  },
  async the_guide_finds_the_elements_of_a_pause() {
    const part = id => ({kind: 'part', id}), see = () => Object.fromEntries(['pause', 'timer', 'last', 'next', 'temperature', 'power', 'gpu', 'mac', 'test', 'score', 'no_such', 'toString'].map(id => [id, stateOf(part(id))]));
    $('test').append(new Node('h2'), $('score')); sources[0].send('snapshot', quality()); await run(1); const test = see();
    const data = pausing(); data.mac = [[data.now - 70, 80, 99, 5, 60, 50, 90], [data.now - 3, 52, 0, 2, 20, 1, 12]]; sources[0].send('snapshot', data); await run(1);
    const words = id => guide.node(id)?.textContent ?? null;
    return shown({test, pause: see(), words: Object.fromEntries(['timer', 'next', 'temperature', 'power'].map(id => [id, words(id)]))});
  },
  async the_cursor_points_at_the_timer() {
    const {say, state, notes} = await pointing(); sources.at(-1).send('snapshot', {...pausing(), notes}); await run(1);
    Object.assign(withClass($('pause'), 'clock-of')[0], {left: 300, right: 400, top: 300, bottom: 330});
    await say('The timer.', {kind: 'part', id: 'timer'}); await run(5, 50); const points = [state(), guided('marks')];
    sources.at(-1).send('snapshot', {...quality(), notes: copy(notes)}); await run(3, 50); return shown({points, after: state()});
  },
  async a_question_has_its_words_marked() {
    const test = quality(); sources[0].send('snapshot', test); await run(1);
    const {parts} = questionRows.nodes.get(2), put = (i, left, right) => Object.assign(parts[i], {left, right, top: 300, bottom: 320});
    put(0, 40, 60); put(2, 90, 400); put(4, 800, 995);
    const right = () => { const {box} = guide.find({kind: 'question', id: 2, step: test.step.id, started: test.step.started}); return box.x + box.w; }, wide = right();
    screen.phone = true; return shown({wide, phone: right(), cost: 800});
  },
  async a_note_with_no_motion() {
    screen.still = true; const first = noted(); sources[0].send('snapshot', first); await run(1);
    sources[0].send('update', {notes: [...first.notes, {t: wall + 1, agent: 'claude', text: 'It runs again.', phase: 'a'}]}); await run(1);
    const open = dock(); await run(25); return shown({open, closes: dock().view});
  },
  async the_places_of_the_guide() {
    const size = {w: 1000, h: 800, foot: 0}, big = {w: 370, h: 150}, spot = (x, y, foot = 0) => { const {side, at} = guide.spot([x, y], {...size, foot}); return [side, at]; };
    const beside = (at, side, phone = false) => { const {x, y, corner} = guide.beside(at, side, big, {...size, phone}); return [x, y, corner]; };
    return shown({spot: {middle: spot(500, 400), below: spot(500, 1400), above: spot(500, -300), left: spot(4, 1400), right: spot(990, -300), foot: spot(500, 700, 150)},
      beside: {room: beside([500, 400], 'here'), right_edge: beside([900, 400], 'here'), low: beside([500, 700], 'here'), down: beside([500, 786], 'down'), up: beside([500, 14], 'up'), phone: beside([500, 300], 'here', true)}});
  },
  async the_cursor_goes_to_its_target() {
    const {calls, point, tip} = await titled(), from = [60, 740]; point(); guide.draw();
    const start = pointer(), before = [guided('marks'), calls.arrives], began = now; await run(.3, 50); const half = pointer();
    while (!calls.arrives && now - began < 5000) await run(.05, 50);
    const arrived_after = (now - began) / 1000; await run(.5, 50);
    const out = {from, tip, start, half, before, arrived_after, end: pointer(), after: [guided('marks'), calls.arrives], balloon: withClass($('dock'), 'balloon').length, said: guided('says')};
    let home = 0; guide.leave([60, 740], () => { home++; }); const left = [guided('marks'), withClass($('dock'), 'balloon').length]; await run(2, 50);
    return shown({...out, left, home, on: guide.on, gone: withClass($('dock'), 'guide').length});
  },
  async the_cursor_stays_on_the_screen() {  // it goes up and down along each side of the screen
    const {title, at} = await titled(), out = {};
    for (const [side, left] of [['left', 20], ['right', 880]]) for (const [way, from, top] of [['up', 760, 60], ['down', 40, 700]]) {
      Object.assign(title, {left, right: left + 80, top, bottom: top + 30}); guide.drop(); guide.point(at, {from: [left + 30, from], label: new Node(), arrives: () => new Node(), lost() {}});
      const all = []; for (let i = 0; i < 24; i++) { await run(.05, 50); all.push(pointer()[0]); }
      out[`${side}_${way}`] = [Math.min(...all), Math.max(...all)];
    }
    return shown(out);
  },
  async the_cursor_follows_a_scroll() {
    const {title, point, calls} = await titled(), scroll = y => { title.top -= y; title.bottom -= y; }; point(); await run(3, 50);
    const there = pointer(); scroll(100); guide.draw(); const moved = there[1] - pointer()[1];
    scroll(-900); await run(3, 50); const edge = [guided('far') ? 'far' : '', guided('marks')], low = pointer(), up = guided('up');
    scroll(900); await run(3, 50); const back = [guided('far') ? 'far' : '', guided('marks')];
    scroll(900); await run(3, 50); return shown({moved, edge, low, up, back, high: [pointer(), guided('up')], arrives: calls.arrives});
  },
  async the_cursor_waits_for_a_hidden_target() {
    Object.assign(Node.prototype, {left: 300, right: 500, top: 400, bottom: 430});  // each node is on the screen
    const {calls} = await titled(), test = {...quality(), notes: noted().notes}, row = test.step.records[0]; test.step.records = Array.from({length: 12}, (_, i) => ({...row, of: 12, question: i + 1, t: wall - 100 + i}));
    sources[0].send('snapshot', test); await run(1); $('test').append(new Node('h2'));
    const {id: step, started} = test.step; guide.point({kind: 'question', id: 2, step, started}, {from: [0, 0], label: new Node(), arrives: () => { calls.arrives++; return new Node(); }, lost: () => { calls.lost++; }}); await run(3, 50);
    const waits = [calls.arrives, guided('far'), guided('marks')]; guide.reveal(); await run(3, 50);
    return shown({waits, shows: [calls.arrives, guided('marks')], lost: calls.lost});
  },
  async a_target_goes_away() {
    const {at, calls, point} = await titled(); point(); await run(3, 50); $('track').replaceChildren(); await run(1);
    const out = {lost: calls.lost, on: guide.on, nodes: withClass($('dock'), 'guide').length}; return shown({...out, absent: guide.point(at, {from: [0, 0], label: new Node(), arrives: () => new Node(), lost() {}})});
  },
  async the_guide_with_no_motion() {
    screen.still = true; const {title, calls, point, tip} = await titled(); point(); const at_once = [guided('marks'), calls.arrives, pointer()];
    title.top += 50; title.bottom += 50; clicks.scroll.forEach(f => f()); const after = pointer(); let back = 0; guide.leave([0, 0], () => { back++; });
    return shown({tip, at_once, moved: after[1] - tip[1], home: [guide.on, back]});
  },
  async a_note_points() {
    const {title, say, state, balloon} = await pointing(), calls = []; Object.assign($('dock').children[0], {left: 900, right: 960, top: 700, bottom: 760});
    await say('In question 2, no answer.'); calls.push(state(), dock().calls); await run(1.3, 50); const leaves = [state(), pointer()]; await run(4, 50);
    const out = {calls, leaves, points: state(), heard: $('heard').textContent, buttons: nodesIn(balloon(), ['button']).map(one => one['aria-label'] ?? one.textContent), words: dock().words, label: withClass($('dock'), 'guide-label')[0].textContent, tip: pointer()};
    $('dock').onpointerenter({pointerType: 'mouse'}); await run(40); out.held = dock().view; $('dock').onpointerleave(); await run(25, 50); out.closes = [...state(), dock().unread];
    press('agent-open'); await run(.5); const [show] = withClass($('dock'), 'agent-show'); out.offers = !show.hidden; show.onclick(); await run(5, 50); out.again = state();
    listeners.keydown({key: 'Escape'}); await run(2, 50); out.escape = state();
    press('agent-open'); await run(.5); press('agent-show'); await run(5, 50); press('agent-more'); await run(.5); out.chat = state().slice(0, 2);
    press('agent-shut'); await run(.5); press('agent-open'); await run(.5); press('agent-show'); await run(5, 50); press('agent-shut'); await run(2, 50); out.shut = state();
    return shown({...out, scrolled: title.seen ?? 0});
  },
  async a_note_cannot_point() {
    const {at, say, state, notes, first} = await pointing(), out = {}, {id: step, started} = first.step;
    for (const [why, to] of Object.entries({absent: {kind: 'phase', id: 'none'}, other_try: {kind: 'chart', id: 'writing', t: started, step, started: started - 900}, no_target: null})) { await say(why, to); await run(3, 50); out[why] = state(); }
    sources.at(-1).send('snapshot', {...lent(), notes: copy(notes)}); await run(1); await say('in_a_pause', {kind: 'part', id: 'test'}); await run(3, 50); out.in_a_pause = state();
    return shown(out);
  },
  async the_target_of_a_note_goes_away() {
    const {say, state} = await pointing(); await say('It is here.'); await run(5, 50); const before = state(); $('track').replaceChildren(); await run(3, 50); const gone = state();
    press('agent-shut'); await run(.5); press('agent-open'); await run(1.5); return shown({before, gone, after: state(), hidden: withClass($('dock'), 'agent-show')[0].hidden, view: dock().view});
  },
  async two_notes() {
    const {title, at, write, send, say, state} = await pointing(), other = {kind: 'part', id: 'measured'}, there = Object.assign(new Node('h2'), {left: 300, right: 500, top: 200, bottom: 230}); $('measured').append(there);
    write('The first.'); write('The second.'); send(); await run(6, 50); const together = state(), from = pointer();
    await say('The third.', other); const starts = pointer(); await run(4, 50); const next = state(), to = pointer();
    await say('The fourth.', null); await run(5, 50); const no_target = state();
    press('agent-more'); await run(.5); await say('The fifth.'); await run(3, 50); return shown({together, near: Math.hypot(starts[0] - from[0], starts[1] - from[1]), next, to, no_target, in_chat: [dock().view, guide.on, dock().text.includes('The fifth.')]});
  },
  async a_note_points_and_the_page_changes() {
    const {first, notes, say, state} = await pointing(), out = {}, again = () => sources.at(-1).send('snapshot', {...first, now: wall + now / 1000, notes: copy(notes)});
    await say('It is here.'); await run(5, 50); out.before = [state(), dock().words]; again(); await run(.1, 50); out.new_connection = [state(), dock().words];
    listeners.resize(); await run(.5, 50); out.resized = state(); const closed = {...first, notes: copy(notes)}; closed.campaign = {...closed.campaign, live: false, closed: true};
    sources.at(-1).send('snapshot', closed); await run(1); out.closed = state(); again(); await run(1); out.first_view = state();
    await say('Old.', undefined, 700); await run(3, 50); out.old = state(); await say('New.'); await run(5, 50); out.points = state(); await visit('#campaigns'); await run(1); out.index = state();
    await visit('#replay=alpha/b1'); replays().at(-1).answer({...replay, notes: copy(notes)}); await run(2); out.replay = state(); return shown(out);
  },
  async a_note_points_with_no_motion() {
    screen.still = true; const {say, state} = await pointing(); await say('It is here.'); await run(1.2); const open = state(), {words, calls} = dock(); await run(25); return shown({open, words, calls, closes: state()});
  },
  async a_note_of_a_test_that_ended() {  // the pause between two tests: the data still has the last one
    const {say, state, notes} = await pointing(), test = {...quality(), notes}, {id: step, started} = test.step; test.step.speed = [60, 65, 70, 75].map(t => [started + t, 900, 61]); sources.at(-1).send('snapshot', test); await run(1);
    const question = {kind: 'question', id: 1, step, started}, chart = {kind: 'chart', id: 'writing', t: started + 65, step, started}, before = [stateOf(question), stateOf(chart)];
    sources.at(-1).send('snapshot', {...pausing(), step: test.step, notes}); await run(1);
    const out = {before, same: store.data.step.id === step && questionRows.nodes.has(1)}; await say('A question.', question); await run(3, 50); out.question = state();
    await say('A chart.', chart); await run(3, 50); out.chart = state(); return shown(out);
  },
  async the_cursor_on_a_phone() {
    screen.phone = true; Object.defineProperty(Node.prototype, 'offsetHeight', {get() { return this.class === 'guide-tell' ? 265 : 0; }});
    const {title, say} = await pointing(); title.top = 600; title.bottom = 620; await say('It is here.'); await run(5, 50);
    const low = [guided('far'), guided('marks'), pointer()], tell = placeOf('guide-tell'); withClass($('dock'), 'guide-show')[0].onclick(); const margin = title.style.scrollMarginBottom, scrolled = title.seen;
    title.top = 250; title.bottom = 270; await run(3, 50); const free = [guided('far'), guided('marks')]; screen.phone = false; guide.reveal();
    return shown({low, tell, margin, scrolled, free, wide: title.style.scrollMarginBottom});
  },
  async a_question_with_no_name() {
    const test = quality(); sources[0].send('snapshot', test); await run(1); const {id: step, started} = test.step, row = questionRows.nodes.get(1);
    Object.assign(row.parts[0], {left: 100, right: 120, top: 410, bottom: 430}); return shown({box: guide.find({kind: 'question', id: 1, step, started}).box});
  },
  async the_keyboard_and_the_cursor() {
    Node.prototype.focus = function () { document.activeElement = this; }; const keys = one => { one.matches = names => names === ':focus-visible' || Node.prototype.matches.call(one, names); }, {say, state} = await pointing(), out = {}, held = () => { const one = document.activeElement; return [one?.class ?? null, !!one && $('dock').contains(one)]; }, [face] = $('dock').children, inside = name => withClass($('dock'), name).at(-1);
    await say('The first.'); await run(5, 50); inside('guide-show').focus(); inside('guide-show').onclick(); out.show_me = held();
    await say('The second.'); await run(5, 50); out.second = [held(), state()];
    keys(face); await run(25, 50); out.closes = state()[0];  // the keyboard is on the face, and not on the balloon
    await say('The third.'); await run(5, 50); inside('agent-shut').focus(); keys(inside('agent-shut')); await run(25, 50); out.stays = state()[0];
    inside('agent-shut').onclick(); await run(2, 50); out.shut = held(); return shown(out);
  },
  async the_history_of_the_pauses() {
    const rows = () => $('pauses-list').children.map(li => li.children.map(c => c.textContent));
    sources[0].send('snapshot', live); await run(1); const none = $('pauses').hidden;
    sources[0].send('snapshot', lent()); await run(1);
    const out = {none, hidden: $('pauses').hidden, brief: $('pauses-brief').textContent, rows: rows()};
    await run(120); return shown({...out, later: $('pauses-brief').textContent, last: rows()[0]});
  },
  async a_pause_with_nothing_before_it() {
    const data = pausing({before: null, next_s: null});
    sources[0].send('snapshot', data); await run(1);
    return shown({heads: withClass($('pause'), 'head-of').map(h => h.textContent)});
  },
  async the_mac_now() {
    const box = $('mac'), all = name => withClass(box, name), reads = () => all('read-of').map(r => [r.children[0].children[0].textContent, r.children[0].children[1].textContent, r.children[2].textContent, r.names.has('old')]);
    const charts = () => [$('charts').hidden, $('charts').className], title = () => box.children[0].children.slice(0, 2).map(n => n.textContent), svg = i => all('read-of')[i].children[1];
    const menu = () => box.children.at(-1).children.filter(n => n.tag === 'label').map(({children: [input, name, state]}) => [name.textContent, input.checked, state.textContent]);
    const pick = (i, on) => { const input = box.children.at(-1).children.filter(n => n.tag === 'label')[i].children[0]; input.checked = on; input.onchange(); };
    const lineOf = node => node.innerHTML.match(/class="level" d="([^"]*)"/)[1].split('M').slice(1).map(part => part.split('L').length);  // the values in each part of the line
    sources[0].send('snapshot', {...live, mac: null}); await run(1);
    const none = [box.hidden, charts()];
    sources[0].send('snapshot', {...live, mac: [[wall - 65, 70, 40, 7, 58.2, 20], [wall - 5, 73.6, 96, 7, 58.2, 36.4]]}); await run(1);
    const test = {hidden: box.hidden, title: title(), reads: reads(), charts: charts(), menu: menu()};
    svg(0).getBoundingClientRect = () => ({left: 0, top: 0, width: 600, height: 65}); svg(0).onpointermove({clientX: 535, clientY: 9});
    const before = {title: title(), reads: reads(), marks: all('read-of').map(r => r.children[3].hidden)};
    svg(0).onpointerleave();
    before.after = [reads(), all('read-of').map(r => r.children[3].hidden)];
    pick(3, true); pick(0, false); await run(1);
    const other = {names: reads().map(r => r[0]), kept: kept.sensors};
    for (const i of [1, 2, 3]) pick(i, false);
    const nothing = [reads().length, all('none-of')[0].hidden];
    box.children.at(-1).children.at(-1).children[1].onclick(); await run(1);
    const reset = reads().map(r => r[0]);
    sources[0].send('snapshot', {...live, mac: [[wall - 5, 73.6, 96, 7, 58.2]]}); await run(1);
    sources[0].send('snapshot', {...live, mac: [[wall - 700, 40, 0, 1, 3, 0], [wall - 60, 70, 90, 1, 3, 40], [wall - 55, 71, 90, 1, 3, 40], [wall - 50, null, 90, 1, 3, 40], [wall - 45, 72, 90, 1, 3, 40], [wall - 5, 73, 96, 1, 3, 40]]}); await run(1);
    const lines = all('read-of').map(r => lineOf(r.children[1])), ends = all('read-of').map(r => (r.children[1].innerHTML.match(/<circle/g) ?? []).length);
    sources[0].send('snapshot', {...live, mac: [[wall - 5, 73.6, 96, 7, 58.2]]}); await run(1);
    const older = {names: reads().map(r => r[0]), menu: menu()[1]};  // rows with no power
    sources[0].send('update', {mac_add: [[wall + 1, null, 0, 1, 58.2, null]]}); await run(1);
    const blank = reads();
    await run(30);
    const stale = reads();
    const data = pausing();
    data.mac = [[wall - 65, 79.2, 97, 9, 63, 36], [wall - 40, 70, 0, 1, 3, .4], [wall, 54.6, 0, 1, 3, .4]];
    sources[0].send('snapshot', data); await run(1);
    const pause = {hidden: box.hidden, title: title(), reads: reads(), charts: $('charts').hidden, own: withClass($('pause'), 'value-of').length};
    sources[0].send('update', {mac_add: [[wall + 5, 52, 0, 1, 3, 2]]}); await run(1); pause.next = reads();
    sources[0].send('snapshot', {...lent(), mac: [[lent().now - 2, 48, 30, 4, 20, 9]]}); await run(1);
    const person = {hidden: box.hidden, reads: reads()};
    const start = replay.step.started, sensors = [0, 100, 200].map((s, i) => [start + s, 60 + i, 90, 5, 58, 30 + i]);
    await visit('#replay=alpha/b1'); asked.find(a => a.url.startsWith('/api/replay')).answer({...replay, mac: sensors}); await run(1);
    clock.playing = false; clock.t = start + 103; draw(true);
    const recording = {hidden: box.hidden, title: title(), reads: reads(), charts: charts()};
    await visit('#replay=alpha/b2'); asked.findLast(a => a.url.startsWith('/api/replay')).answer(replay); await run(1);
    return shown({none, test, before, other, nothing, reset, lines, ends, older, blank, stale, pause, person, recording, old: [box.hidden, charts()]});
  },
  async the_speeds_of_the_ssd() {  // the two lines have one top: the highest speed of the 10 minutes, or 100 MB/s
    const box = $('mac'), all = name => withClass(box, name), reads = () => all('read-of').map(r => [r.children[0].children[0].textContent, r.children[0].children[1].textContent]), svg = () => all('read-of').at(-1).children[1];
    const lines = () => [...svg().innerHTML.matchAll(/class="level" d="M([^"]*)" fill="none" stroke="([^"]*)"/g)].map(([, d, ink]) => [ink, d.split('L').map(point => +point.split(' ')[1])]);
    const row = () => [...all('reads-of')[0].names].join(' '), letters = () => all('read-of').at(-1).children[0].children[1].children.slice(0, 2).map(part => part.children[0].style.color), option = i => box.children.at(-1).children.filter(n => n.tag === 'label')[i];
    const send = async rows => { sources[0].send('snapshot', {...live, mac: rows.map(([ago, read, wrote]) => [wall - ago, 70, 96, 7, 58, 36, 120, read, wrote])}); await run(1); return {reads: reads(), lines: lines(), row: row(), letters: letters(), menu: option(4).children[2].textContent}; };
    const quiet = await send([[10, 50, 0], [5, 100, 25]]), load = await send([[700, 9000, 0], [10, 6000, 0], [5, 3000, 1500]]);
    await send([[300, 6000, 0], [5, 3000, 1500]]);
    svg().getBoundingClientRect = () => ({left: 0, top: 0, width: 600, height: 52}); svg().onpointermove({clientX: 298, clientY: 9});
    const pointed = [reads().at(-1)[1], svg().innerHTML.match(/<circle/g).length]; svg().onpointerleave();
    const half = (await send([[5, null, 7]])).reads.at(-1)[1], input = option(3).children[0]; input.checked = true; input.onchange(); await run(1);
    return shown({quiet, load, pointed, half, five: [reads().map(r => r[0]), row()]});
  },
  async one_time_on_all_the_charts() {  // a person points at a chart, and the others show the same time
    const data = copy(live), from = data.now - 3600, chart = i => $('charts').children[i], read = i => withClass($('mac'), 'read-of')[i], of = '/api/sensors';
    const mark = node => { const m = withClass(node, 'moment')[0], [, band, line, dot, words] = m.children; return m.hidden ? null : {band: !band.hidden, dot: !dot.hidden, words: words.textContent, says: !words.hidden}; };
    const look = () => ({values: [0, 1, 2].map(i => chart(i).children[0].children[1].textContent), marks: [0, 1, 2].map(i => mark(chart(i))), title: $('mac').children[0].children.slice(0, 2).map(n => n.textContent),
      sensors: withClass($('mac'), 'read-of').map(r => r.children[0].children[1].textContent), dots: withClass($('mac'), 'read-of').map(mark)});
    const point = (node, x) => { node.getBoundingClientRect = () => ({left: 0, top: 0, width: node.clientWidth, height: 150}); node.onpointermove({clientX: x, clientY: 9}); };
    Object.assign(data.step, {started: from, estimate_s: 3600, interval_s: 5, speed: [[from + 895, 400, null], [from + 900, 420, null], [from + 1200, null, 90], [from + 3595, null, 100]], memory: [[from, 60], [from + 1800, 70], [from + 3595, 80]]});
    data.mac = [[data.now - 600, 71, 90, 5, 60, 40], [data.now - 300, 72, 91, 5, 60, 41], [data.now - 2, 74, 96, 7, 60, 43]];
    sources[0].send('snapshot', data); await run(1);
    const w = chart(0).children[1].clientWidth, x = s => 38 + s / 3600 * (w - 38), now = look();
    point(chart(2).children[1], x(900));
    const waits = {...look(), urls: asked.filter(a => a.url.startsWith(of)).map(a => a.url)};
    point(chart(2).children[1], x(899));  // the same request
    asked.find(a => a.url.startsWith(of)).answer([[from + 700, 50, 10, 5, 60, 20], [from + 900, 55, 20, 5, 60, 30], [data.now - 300, 1, 1, 1, 1, 1]]); await run(1);
    const old = {...look(), asked: asked.filter(a => a.url.startsWith(of)).length};
    sources[0].send('update', {mac_add: [[data.now + 3, 75, 97, 7, 60, 44]]}); await run(1);
    const kept = look().sensors;
    chart(2).children[1].onpointerleave();
    const left = look();
    point(read(0).children[1], read(0).children[1].clientWidth / 2);
    const middle = look();
    await run(20); const stays = !!look().marks[0]; await run(12);
    return shown({now, waits, old, kept, left, middle, stays, end: look()});
  },
  async the_parts_of_a_test() {  // an engine that says nothing before the end of each part
    const data = queue(), from = data.now, box = $('plan'), part = () => box.children[0].children.map(c => c.children.slice(1).map(n => n.textContent));
    Object.assign(data.step, {engine: false, started: from - 90, speed: [], requests: [], plan: {names: ['cold', 'identical', 'other thing'], done: 1},
      records: [{kind: 'probe', t: from - 20, scenario: 'cold', prompt: 100000, cached: 0, ttft_ms: 50000, output: 200, write_tps: 92.4, failed: false}]});
    data.situation = {key: 'no_engine', title: 'Measuring', detail: 'This engine reports no live progress.', since: from - 80, until: null};
    data.mac = [[from, 70, 96, 7, 60]];
    sources[0].send('snapshot', data); await run(1);
    const first = {parts: part(), say: $('say').textContent, charts: $('charts').hidden};
    sources[0].send('snapshot', {...data, mac: null}); await run(1);
    const alone = $('charts').className;
    sources[0].send('snapshot', {...data, step: {...data.step, plan: null}}); await run(1);
    return shown({first, alone, none: box.hidden});
  },
  async a_step_with_no_server() {  // a program that the queue runs alone: no speeds and no records, and the memory of the sensors
    const data = queue(), from = data.now;
    Object.assign(data.step, {server: false, engine: false, interval_s: null, started: from - 90, ended: null, speed: [], requests: [], plan: null, questions: [], other_records: 0,
      records: [], memory: [[from - 60, 20], [from - 10, 41.9]]});
    data.situation = {key: 'running', title: 'Running the step', detail: 'This step has no model server.', since: from - 90, until: null};
    const look = () => ({charts: [$('charts').hidden, $('charts').className], memory: $('charts').children[2].children[0].children[1].textContent, none: $('none').textContent,
      name: contents.find(c => c.id === 'charts').label.textContent});
    sources[0].send('snapshot', data); await run(1);
    const alone = look();
    sources[0].send('snapshot', {...data, step: {...data.step, server: true}}); await run(1);
    return shown({alone, server: look()});
  },
  async the_runs_of_decode_profile() {
    const data = queue(), from = data.now - 90, run1 = {kind: 'profile', side: 'oq base', rows: 4, wall_ms: 22.804, failed: false, t: from + 10};
    Object.assign(data.step, {server: false, engine: false, interval_s: null, started: from, ended: null, speed: [], requests: [], plan: null, questions: [], other_records: 0, memory: [],
      records: [run1, {...run1, rows: 1, wall_ms: 12.5, t: from + 20}, {...run1, wall_ms: 23, t: from + 30}, {...run1, side: 'oq all', wall_ms: null, failed: true, t: from + 40}]});
    data.situation = {key: 'running', title: 'Running the step', detail: '', since: from, until: null};
    sources[0].send('snapshot', data); await run(1);
    const [table] = $('tables').children, [caption, head, body] = table.children;
    return shown({tables: $('tables').children.length, caption: caption.textContent, head: head.children[0].children.map(c => c.textContent),
      rows: body.children.map(r => r.children.map(c => c.textContent)), bad: body.children[1].children[2].class, none: $('none').hidden, section: $('measured').hidden});
  },
  async the_steps_of_decode_profile() {
    const data = queue(), from = data.now - 300, run1 = {kind: 'profile', group: 'oQ4e', side: 'No change', reference: true, rows: 2, wall_ms: 22, kept: 1.62, context: 32768, steps: [21.5, 22, 22.5], failed: false, t: from + 60};
    const other = {...run1, side: 'All changes', reference: false, wall_ms: 17.77, steps: [17.5, 18], t: from + 120};
    Object.assign(data.step, {server: false, engine: false, interval_s: null, started: from, ended: null, speed: [], requests: [], plan: null, questions: [], other_records: 0, memory: [], records: [other, run1]});
    data.situation = {key: 'running', title: 'Running the step', detail: '', since: from, until: null};
    const box = $('steps'), lanes = () => withClass(box, 'lane').filter(one => !/names|ticks/.test(one.class)).map(one => [...one.children.filter((_, i) => i !== 1).map(c => c.textContent), (one.children[1].children[0].innerHTML.match(/<circle/g) ?? []).length]);
    const look = () => ({lanes: lanes(), what: withClass(box, 'what')[0].textContent, how: withClass(box, 'how')[0]?.children.map(c => c.children[0].textContent), limits: withClass(box, 'limits')[0]?.children.map(c => c.textContent), pressed: withClass(box, 'filter')[0]?.children.slice(1).map(b => [b.textContent, String(b['aria-pressed'])])});
    sources[0].send('snapshot', data); await run(1);
    const first = look(), groups = box.querySelectorAll('h3').map(h => h.textContent), part = contents.find(c => c.id === 'steps').button.hidden;
    sources[0].send('snapshot', {...data, step: {...data.step, records: [run1, {...run1, wall_ms: 23}, other, {...other, side: 'PR 1', failed: true, wall_ms: null, steps: null}, {...other, rows: 4, kept: 2.09, wall_ms: 22.32}]}}); await run(1);
    const more = look(), at = () => [box.querySelectorAll('p').at(-1).textContent, withClass(box, 'runs')[0]?.children.map(i => i.class ?? '')], counted = at();
    sources[0].send('snapshot', {...data, step: {...data.step, progress: {of: 4, done: 2, now: 'oQ4e, PR 1, 2 tokens'}, records: [run1, {...run1, wall_ms: 23}, other, {...other, side: 'PR 1', failed: true, wall_ms: null, steps: null}, {...other, rows: 4, kept: 2.09, wall_ms: 22.32}]}}); await run(1);
    const named = at(); withClass(box, 'filter')[0].children[2].onclick();
    const four = look();
    sources[0].send('snapshot', {...data, step: {...data.step, records: [{...run1, steps: null}]}}); await run(1);
    return shown({first, groups, part, more, four, counted, named, old: [box.hidden, $('tables').children.length]});
  },
  async the_predictions_of_each_change() {
    const {data, runs: [noise, same, other]} = predicted();
    const send = async (records, more = {}) => { sources[0].send('snapshot', {...data, step: {...data.step, ...more, records}}); await run(1); return movesOf(); };
    const end = await send([same, noise, other], {ended: data.now - 1}), names = ['No change, smaller parts', 'PR 1706', 'State in BF16', 'Neural Engine'];
    const now = await send([noise, same], {progress: {of: 4, done: 2, now: 'State in BF16', names}});
    const first = await send([], {progress: {of: 4, done: 0, now: 'GPU alone', names}});
    const over = await send([noise, same, {...other, kl: 0.0061}]);
    const failed = await send([noise, same, {...other, kl: null, same: null, failed: true}]);
    return shown({end, now, first, over, failed});
  },
  async the_predictions_with_no_noise() {
    const {data, runs: [, , other]} = predicted(), run1 = {...other, side: 'gsq st16', limit: null, group: null};
    sources[0].send('snapshot', {...data, step: {...data.step, records: [run1, {...run1, side: 'gsq turbo', kl: null, same: null, failed: true}]}}); await run(1);
    const [table] = $('tables').children, [head, body] = table.children, hidden = $('steps').hidden;
    const found = {hidden, head: head.children[0].children.map(c => c.textContent), rows: body.children.map(r => r.children.map(c => c.textContent))};
    sources[0].send('snapshot', {...data, step: {...data.step, records: [{kind: 'profile', side: 'No change', rows: 2, wall_ms: 22, steps: [21, 23], failed: false, t: data.now - 60}]}}); await run(1);
    return shown({...found, after: [$('steps').hidden, contents.find(c => c.id === 'steps').label.textContent]});
  },
  async the_predictions_in_a_recording() {
    const {data, runs} = predicted();
    sources[0].send('snapshot', {...data, step: {...data.step, records: runs}}); await run(1);
    clock.replay = true; predictions.draw(store.data.step, runs[0].t + 1);
    return shown(movesOf());
  },
  async the_pause_after_the_types_of_text() {
    const data = pausing(), since = data.situation.since, row = {kind: 'text', context: 32768, prompt: 30000, cached: 0, failed: false};
    data.step.records = [{...row, t: since - 30, task: 'cold', ttft_ms: 30000, output: 1, write_tps: null}, ...[80, 85, 99].map((write_tps, i) =>
      ({...row, t: since - 20 + i, task: 'code-sql', ttft_ms: 1500, output: 1024, write_tps}))];
    sources[0].send('snapshot', data); await run(1);
    return {result: $('pause').children[0].children[0].children.at(-1).textContent, errors};
  },
  async the_types_of_text() {  // decode_probe.py: on an engine with no live progress, the records are the only speeds
    const data = queue(), from = data.now, row = {kind: 'text', context: 32768, prompt: 30000, failed: false};
    const values = () => $('charts').children.map(c => c.children[0].children[1].textContent), lines = () => $('charts').children.map(c => (c.children[1].innerHTML.match(/<path d="([^"]*)"/)?.[1] ?? '').replace(/[\d.]+ ?/g, ''));
    Object.assign(data.step, {engine: false, interval_s: null, started: from - 90, speed: [], requests: [], plan: null, other_records: 0, records: [
      {...row, t: from - 60, task: 'cold', cached: 0, ttft_ms: 30000, output: 1, write_tps: null},
      {...row, t: from - 50, task: 'code-python', cached: 28500, ttft_ms: 1620, output: 1024, write_tps: 82.67},
      {...row, t: from - 45, task: 'code-sql', cached: 28500, ttft_ms: 1500, output: 1024, write_tps: 85},
      {...row, t: from - 32, task: 'cold', context: 131072, prompt: 9000, cached: 0, ttft_ms: 10000, output: 1, write_tps: null},
      {...row, t: from - 30, task: 'new-task', cached: 28500, ttft_ms: null, output: null, write_tps: null, failed: true},
      {...row, t: from - 20, task: 'prose-pt', cached: 28500, ttft_ms: 1500, output: 900, write_tps: 91.2}]});
    data.situation = {key: 'no_engine', title: 'Measuring', detail: 'This engine reports no live progress.', since: from - 80, until: null};
    data.mac = null;
    sources[0].send('snapshot', data); await run(1);
    const [table] = $('tables').children, cells = table.children.flatMap(part => part.children.map(line => line.children.map(cell => cell.textContent)));
    const alone = {values: values(), lines: lines(), charts: [$('charts').hidden, $('charts').className], cells, none: $('none').hidden};
    sources[0].send('snapshot', {...data, mac: [[from, 70, 96, 7, 60]]}); await run(1);
    const mac = [$('charts').hidden, $('charts').className];
    sources[0].send('snapshot', {...data, step: {...data.step, engine: true, interval_s: 10, speed: [[from - 40, 500, 44]]}}); await run(1);
    return shown({alone, mac, live: values()});
  },
  async the_pulse() {  // live, then a replay, then live again, then a campaign that ended
    sources[0].send('snapshot', live); await run(1);
    const first = shown();
    await visit('#replay=alpha/b1'); asked.find(a => a.url.startsWith('/api/replay')).answer(replay); await run(1);
    const old = shown();
    await visit(''); sources.at(-1).send('snapshot', live); await run(1);
    const back = shown();
    sources.at(-1).send('update', {campaign: {...live.campaign, live: false, running: false, closed: true}}); await run(1);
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
  async the_words_of_a_check() {
    const words = [];
    for (const check of CHECKS) { await opens(check); const c = verdictLine(); words.push([c.word, c.sentence, c.note, c.facts]); }
    return shown({words});
  },
  async a_check_with_few_facts() {  // one test, a reason with no number of its test or no number of tests, and a check that starts
    const words = [];
    for (const check of [{state: 'right', of: 1, done: 1}, {state: 'wrong', reason: {kind: 'timeout'}}, {state: 'wrong', reason: {kind: 'output', test: 2}}, {state: 'checking', of: 44, done: 0}]) {
      await opens(check); words.push([verdictLine().sentence, verdictLine().facts]);
    }
    return shown({words});
  },
  async when_the_line_is_there() {
    const see = async test => { sources.at(-1).send('snapshot', quiet(test)); await run(1.5); return verdictLine(); }, failed = {failed: true, correct: null};
    const records = (test, fields) => { for (const r of test.step.records) Object.assign(r, fields); return test; };
    const out = {}, first = graded(null, {question: 1}); first.step.records = [];
    out.first = await see(first);
    out.checking = await see(graded(CHECKS[0]));
    out.wrong = await see(graded(WRONG)); out.said = $('verdict-said').textContent;
    out.only_failed = await see(records(graded({state: 'failed'}), failed));
    const paused = graded(WRONG); paused.situation = {key: 'paused', title: 'Paused: a person uses the rig', detail: '', since: wall - 9, until: null};
    out.rig_pause = await see(paused);
    out.ungraded = await see(records(graded({state: 'open'}), {correct: null}));
    out.ungraded_checking = await see(records(graded({state: 'checking'}), {correct: null}));
    const cases = graded(null); cases.step.questions = []; cases.step.records = [{kind: 'case', t: wall, test: 'tool-eval-bench', case: 'TC-01', prompt: 10, output: 5, time_s: 2, turns: 1, correct: true, partial: false, failed: false}];
    out.case = await see(cases);
    const probe = graded(null); probe.step.questions = []; probe.step.records = [{kind: 'probe', t: wall, scenario: 'cold', prompt: 100000, cached: 0, ttft_ms: 100000, output: 200, write_tps: 90, failed: false}];
    out.probe = await see(probe);
    out.pause = await see({...pausing(), step: graded(WRONG).step});
    const off = graded(WRONG); off.campaign.live = false;
    out.not_live = await see(off);
    await see(graded(WRONG));
    const tape = copy(replay); Object.assign(tape.step, {records: quality().step.records, questions: quality().step.questions, check: {...graded(WRONG).step.check}});
    await visit('#replay=alpha/b1'); out.left = verdictLine(); asked.find(a => a.url.startsWith('/api/replay')).answer(tape); await run(1);
    out.recording = verdictLine();
    return shown(out);
  },
  async the_check_is_the_fourth_stage() {
    const see = async (check, fields) => { sources[0].send('snapshot', graded(check, fields)); await run(.5); answerAsked(); await run(4); return stages(); };
    const old = {...WRONG, question: 3}, done = {read: [20, 20, 0], thinking: 'one', answer: 'No', chars: [3, 2], answer_at: wall, ended: true}, out = {};
    out.think = await see(old, {read: [20, 20, 0], thinking: 'one', chars: [3, 0]}); out.marks = marks();
    out.checking = await see(CHECKS[0], done); out.over = await see(WRONG, done); out.plain = await see({state: 'right'}, done);
    out.none = await see({state: 'none'}, done);
    const test = graded({state: 'open'}, done); for (const r of test.step.records) r.correct = null;
    sources[0].send('snapshot', test); await run(1); out.ungraded = stages();
    return shown(out);
  },
  async what_a_screen_reader_hears() {
    const said = heard($('verdict-said')), out = {}, see = async (name, test) => { sources[0].send('snapshot', quiet(test)); await run(1.5); out[name] = said.splice(0); };
    const step = (id, check) => { const test = graded(check); test.step.id = test.campaign.current = id; return test; };
    await see('there', graded({...WRONG, question: 3})); await see('named', (test => { test.step.questions[2].name = 'Another name'; return test; })(graded({...WRONG, question: 3})));
    await see('checking', graded(CHECKS[0])); await see('more', graded({...CHECKS[0], done: 30}));
    await see('result', graded(WRONG)); await see('again', graded(WRONG));
    await see('next_step', step('b2', null)); await see('first', step('b2', {state: 'right', question: 1})); await see('later_step', step('b3', {state: 'right', question: 6}));
    return shown(out);
  },
  async the_stage_that_does_not_change() {
    sources[0].send('snapshot', graded(CHECKS[0], {read: [20, 20, 0], thinking: 'one', answer: 'No', chars: [3, 2], answer_at: wall, ended: true})); await run(1); answerAsked(); await run(4);
    const node = $('talk-hold').earlier[3], set = node.setAttribute; let times = 0;
    node.setAttribute = function (...all) { times++; set.apply(this, all); };
    await run(2);
    return shown({times, stage: stages()[3]});
  },
  async a_result_comes(step = 250) {
    await answered(); result();
    const all = await looks(4, step), wrong = all.findIndex(one => one.word === 'Wrong'), of = name => all.map(one => one[name]);
    return shown({words: once(of('word')), sentences: of('sentence'), titles: once(of('title')), took: (wrong + 1) * step / 1000, scores_before: of('score').slice(0, wrong), score_after: all[wrong].score,
      before: all[wrong - 1], after: all[wrong], stages: once(of('stage').map(String))});
  },
  async a_result_that_was_there() {
    sources[0].send('snapshot', graded(WRONG, {...ANSWERED, ended: true})); await run(.25);
    const {word, sentence} = verdictLine(), later = await looks(3);
    return shown({first: [word, sentence], later: once(later.map(one => one.word))});
  },
  async the_next_question_starts_at_once() {
    await answered(); result(WRONG, true);
    const all = await looks(3);
    return shown({words: once(all.map(one => one.word)), score_after: all.at(-1).score, title: all.at(-1).title, titles: once(all.map(one => one.title))});
  },
  async a_result_with_less_motion() {
    screen.still = true; await answered(); result();
    const all = await looks(4), changes = all.filter(one => one.word);  // one look each second
    return shown({words: once(changes.map(one => one.word)), scores: once(changes.map(one => one.score))});
  },
  async the_tests_of_a_check_come_in() {  // the tests of two looks, the result with the last ones, and one with no number of tests
    await answered({state: 'checking', of: 44, done: 0}, {ended: true});
    const more = async (fields, seconds) => { sources[0].send('update', {step: {fields: {check: {...store.data.step.check, ...fields}}, add: {}, requests: []}}); return (await looks(seconds)).map(one => one.sentence); };
    const out = {two: await more({done: 2}, 1), ten: await more({done: 10}, 1.5)};
    result({state: 'right', of: 44, done: 44}); out.last = once((await looks(2)).map(one => one.word)); out.score = $('score').textContent;
    return shown(out);
  },
  async a_result_after_the_last_words() {
    await answered(null, {thinking: '', answer: '', chars: [0, 0], answer_at: null});
    more({answer: 'word '.repeat(300), chars: [0, 1500]}); result();
    const all = [];
    for (let i = 0; i < 40; i++) { const [one] = await looks(.1, 100); all.push({...one, answer: $('talk-answer').textContent.length}); }
    const counts = all.findIndex(one => /^Test ([2-9]|\d\d)/.test(one.sentence ?? ''));
    return shown({at_the_count: all[counts].answer, titles: once(all.map(one => one.title)), stage: all[0].stage, words: once(all.map(one => one.word))});
  },
  async a_result_in_the_background() {
    const back = async () => { const all = await looks(1, 50); return {words: once(all.map(one => one.word)), scores: once(all.map(one => one.score)), said: $('verdict-said').textContent}; }, out = {};
    await answered(); await hide(30, () => result()); out.whole = await back();
    live.step.started++;  // another run of the step: the page did not say its result
    await answered(); result(); await run(.5); out.half = verdictLine().word; await hide(30, () => {}); out.rest = await back();
    return shown(out);
  },
  async a_result_after_a_lost_connection() {
    await answered(); sources[0].onerror(); await run(4);  // the page opens a new connection after 3 s
    const test = graded(WRONG, {...ANSWERED, ended: true}); test.step.records.push({...test.step.records[1], question: 4});
    sources.at(-1).send('snapshot', test);
    return shown({words: once((await looks(2, 50)).map(one => one.word)), said: $('verdict-said').textContent});
  },
  async a_result_with_no_live_text() {
    const test = graded({...WRONG, question: 3}); test.step.live = null;
    sources[0].send('snapshot', test); await run(2);
    const said = heard($('verdict-said')), {records} = test.step;
    sources[0].send('update', {step: {fields: {check: {...test.step.check, question: 4}}, add: {records: [{...records[1], question: 4}]}, requests: []}});
    const all = await looks(1, 50);
    return shown({words: once(all.map(one => one.word)), scores: once(all.map(one => one.score)), said});
  },
  async a_pause_during_a_result() {  // the line goes away, so its result does not wait for it
    await answered(); result(); await run(.5);
    const before = $('score').textContent; store.data.campaign.live = false; await run(.25);
    return shown({before, after: $('score').textContent, hidden: verdictLine().hidden});
  },
  async a_check_that_goes_away(end = {}) {  // the check of question 5 starts and stops, and the service goes back to the result of question 4
    const send = fields => sources[0].send('update', {step: {fields, add: {}, requests: []}});
    await answered(); result(WRONG, true); await looks(3);
    const four = copy(store.data.step.check), said = heard($('verdict-said'));
    send({check: {...four, question: 5, state: 'checking', done: 3, reason: null}, live: {...store.data.step.live, ...ANSWERED, ended: true}});
    answerAsked(); const during = (await looks(6)).at(-1);
    send({check: four, ...end});
    const all = await looks(3);
    return shown({during: [during.word, during.sentence], words: once(all.map(one => one.word)), scores: once(all.map(one => one.score)), said, comes: withClass($('verdict-body'), 'comes').length});
  },
  a_check_that_goes_away_with_its_step: () => SCENARIOS.a_check_that_goes_away({ended: wall + 20, live: null}),
  async a_result_before_its_record() {
    await answered(); const {check} = graded(WRONG).step;
    sources[0].send('update', {step: {fields: {check}, add: {}, requests: [], text: {ended: true}}});
    const before = await looks(3); result();
    const after = await looks(2), of = (all, name) => once(all.map(one => one[name]));
    return shown({before: [of(before, 'word'), of(before, 'score')], after: [of(after, 'word'), of(after, 'score')]});
  },
  async the_record_says_why(quick = false) {  // the live check has no reason, and the record of the question has one. quick: it comes before the result is on the page
    await answered(); const bare = {state: 'wrong', of: 44, done: 33}, said = heard($('verdict-said'));
    result(bare); const before = await looks(quick ? .5 : 3);
    const first = said.splice(0);
    sources[0].send('update', {step: {fields: {check: {...store.data.step.check, code: 'no_tests'}}, add: {}, requests: []}});
    const after = await looks(3), of = (all, name) => once(all.map(one => one[name]));
    return shown({before: of(before, 'word'), after: of(after, 'word'), sentence: of(after, 'sentence').at(-1), scores: of(after, 'score'), first, said, comes: withClass($('verdict-body'), 'comes').length});
  },
  the_record_says_why_at_once: () => SCENARIOS.the_record_says_why(true),
  async a_question_that_does_not_load() {  // the request for its text never ends, or it ends late
    sources[0].send('snapshot', graded(null, ANSWERED)); await run(1); result();
    const all = await looks(9), late = all.findIndex(one => one.word === 'Wrong'), asked_ = $('talk-question').children.map(html).join(''), thinking = $('talk-thinking').textContent;
    const said = heard($('verdict-said')); answerAsked(); const after = await looks(3);
    return shown({words: once(all.map(one => one.word)), scores: once(all.map(one => one.score)), took: 1 + (late + 1) / 4, asked: asked_, thinking,
      after: [once(after.map(one => one.word)), once(after.map(one => one.score)), once(after.map(one => one.title))], said, question: $('talk-question').children.map(html).join('')});
  },
  async a_test_with_no_grade() {
    const test = graded(null); for (const r of test.step.records) r.correct = null;
    sources[0].send('snapshot', test); await run(1);
    return shown({contents: contents.find(one => one.id === 'test').value.textContent});
  },
  async the_check_of_an_engine_that_says_nothing() {  // the line is alone in the part of the engine
    const test = graded(WRONG); Object.assign(test.step, {engine: false, requests: [], speed: [], live: null});
    test.situation = {key: 'no_engine', title: 'Measuring', detail: '', since: wall - 9, until: null};
    sources[0].send('snapshot', test); await run(1);
    const there = [$('engine').hidden, $('work').hidden, verdictLine().word];
    test.step.check = null; for (const r of test.step.records) r.correct = null;
    sources[0].send('snapshot', test); await run(1);
    return shown({there, none: $('engine').hidden});
  },
  async the_name_opens_the_question() {
    sources[0].send('snapshot', graded({...WRONG, question: 2})); await run(1);
    const button = withClass($('verdict-body'), 'open-it')[0], row = $('questions').children[3];
    $('wrong').onclick(); button.onclick(); await run(1);
    const same = async check => { sources[0].send('snapshot', quiet(graded(check))); await run(2); return withClass($('verdict-body'), 'open-it')[0] === button; };
    const first = [row.open, row.seen, $('all')['aria-pressed']];
    const kept = [await same(CHECKS[0])], body = $('verdict-body').children; kept.push(await same({...CHECKS[0], done: 13}), body === $('verdict-body').children);
    return shown({first, kept, sentence: verdictLine().sentence, width: withClass($('verdict-body'), 'tests-run')[0].children[0].style.width});
  },
  async the_map_of_errors() {  // a mark is 9 px, with 4 px to the next one
    const marks = () => $('marks').children.map(node => node.class), out = {}, test = answered => { const all = graded(answered && {...answered, question: 5}); all.step.records.push({...all.step.records[0], question: 4, correct: null, empty: true}); return all; };
    const send = async all => { sources[0].send('snapshot', quiet(all)); await run(1.5); };
    const none = graded(null, {question: 1}); none.step.records = []; await send(none); out.none = [$('line').hidden, $('line-score').textContent];
    await send(test(null)); Object.assign(out, {marks: marks(), label: $('marks')['aria-label'], score: $('line-score').textContent});
    $('marks').children.forEach((node, i) => Object.assign(node, {left: i * 13, right: i * 13 + 9, bottom: 9}));
    const near = {clientX: 24, clientY: 12}, tips = x => { $('marks').onpointermove({clientX: x, clientY: 4}); return $('tip').textContent; };  // below the second mark
    $('marks').onpointermove(near); out.tip = $('tip').textContent; out.tips = [4, 30, 43, 56, 69].map(tips); $('marks').onpointerleave(); out.gone = $('tip').hidden;
    $('marks').onclick(near); await run(.5); out.opened = +$('questions').children.find(row => row.open).children[0].children[0].textContent;
    const nodes = $('marks').children, first = nodes[0], set = first.setAttribute; let times = 0;
    first.setAttribute = function (...all) { times++; set.apply(this, all); };
    await send(test(CHECKS[0])); out.checking = marks(); out.tip_checking = tips(56);
    const last = test(WRONG); last.step.records.push({...last.step.records[1], question: 5});
    await send(last); out.last = marks(); out.tip_last = tips(56); Object.assign(out, {times, same: nodes[0] === $('marks').children[0]});
    for (const n of [100, 200, 201]) {
      const many = graded({...WRONG, question: 2}); many.step.questions = Array.from({length: n}, (_, i) => ({question: i + 1, name: `Problem ${i + 1}`, detail: ''}));
      await send(many); Object.assign(out, {[`of_${n}`]: $('marks').hidden ? null : $('marks').children.length, [`row_${n}`]: ['--n', '--few'].map(name => $('marks').style[name])});
    }
    return shown(out);
  },
  async the_map_waits_for_the_result() {  // the marks and the score in each picture
    await answered(); result();
    const all = [];
    for (let i = 0; i < 12; i++) { await run(.25); all.push([$('marks').children[3].class, verdictLine().word, $('score').textContent[0], listed().find(([number]) => number === '4')[1]].join()); }
    return shown({all: once(all)});
  },
  async the_details_open() {
    const fold = () => $('fold'), see = () => ({open: $('verdict').names.has('open'), shows: !$('verdict-more').hidden, button: !fold().hidden, label: fold()['aria-label'], expanded: fold()['aria-expanded'], kept: kept.check ?? null});
    const send = async check => { sources.at(-1).send('snapshot', quiet(graded(check))); await run(1.5); return see(); }, out = {};
    out.first = await send(WRONG);
    fold().onclick(); await run(.5); out.open = see();
    out.right = await send({state: 'right', of: 43, done: 43}); out.noted = await send({state: 'wrong', code: 'fail_test32:mismatch'});
    startAgain(); out.new_visit = await send(WRONG);
    fold().onclick(); await run(.5); out.shut = see();
    delete kept.check; localStorage.getItem = localStorage.setItem = () => { throw new Error('denied'); };
    startAgain(); await visit(''); out.no_storage = [(await send(WRONG)).open];
    for (let i = 0; i < 2; i++) { fold().onclick(); await run(.5); out.no_storage.push(see().open); }
    return shown(out);
  },
  async a_sentence_that_does_not_fit() {  // the button is there also with no details, because it shows all of the sentence
    const send = async (state, wide) => { Node.prototype.scrollWidth = wide; sources.at(-1).send('snapshot', quiet(graded({state}))); await run(1.5); return !$('fold').hidden; };  // a node has 800 px
    const out = {fits: await send('none', 800), cut: await send('failed', 900)};
    $('fold').onclick(); await run(.5); out.open = !$('fold').hidden; out.again = await send('none', 800);
    startAgain(); $('verdict-body').clientWidth = 0; await send('failed', 0);  // the line is not on the page yet, so nothing has a width
    $('verdict-body').clientWidth = 800; Node.prototype.scrollWidth = 900; await run(.5); out.placed = !$('fold').hidden;
    return shown(out);
  },
  async the_arrow_keeps_the_focus() {  // to hide a node takes its focus away
    const button = $('fold'), send = async check => { sources.at(-1).send('snapshot', quiet(graded(check))); await run(1.5); return active(); };
    const active = () => document.activeElement === button ? 'arrow' : document.activeElement?.class ?? null, out = {};
    let hides = false; Object.defineProperty(button, 'hidden', {get: () => hides, set: value => { hides = value; if (value && document.activeElement === button) document.activeElement = null; }});
    Node.prototype.focus = function () { document.activeElement = this; };
    await send(WRONG); button.focus(); out.kept = [];
    for (let i = 0; i < 2; i++) { button.onclick(); await run(.5); out.kept.push(active()); }
    Node.prototype.scrollWidth = 900; out.cut = await send({state: 'failed'});
    button.onclick(); await run(.5); out.opened = active();
    Node.prototype.scrollWidth = 800; out.gone = [await send({state: 'none'}), hides];
    return shown(out);
  },
  async whose_result_it_is() {  // the check of question 4, then question 5, then no live text
    const whose = () => verdictLine().whose, out = {};
    await answered(CHECKS[0], {ended: true}); out.checking = whose(); result(); await run(3); out.result = [whose(), verdictLine().word];
    $('talk-hold').onclick(); result(WRONG, true); await run(1); out.reads = whose(); $('talk-hold').onclick(); await run(.5);  // the person still reads question 4
    out.next = [whose(), verdictLine().word, withClass($('verdict-body'), 'whose')[0].title];
    $('talk-hold').onclick(); await run(.5); out.held = whose();
    sources[0].send('update', {step: {fields: {check: {...store.data.step.check, question: 6}}, add: {}, requests: []}}); await run(3); out.newer = [whose(), withClass($('verdict-body'), 'whose')[0].title];
    $('talk-hold').onclick();
    sources[0].send('snapshot', quiet(graded(WRONG))); await run(1); out.no_text = whose();
    const none = graded(null, {question: 1}); none.step.records = []; sources[0].send('snapshot', quiet(none)); await run(1);
    return shown({...out, none: [whose(), verdictLine().sentence, verdictLine().more]});
  },
  async an_open_question_has_its_check() {
    sources[0].send('snapshot', quality()); await run(1);
    const row = $('questions').children.find(node => node.children[0].children[0].textContent === '2'), out = {};
    const data = {question: 2, text: 'Is it odd?', answer: 'No', expected: null, extracted: null, reason: 'fail_test32:mismatch', error: null}, check = {question: 2, of: null, done: null, reason: null, code: null};
    const answers = {with: {check: {...check, ...WRONG}}, right: {check: {...check, state: 'right', of: 43, done: 43}}, without: {check: null},
      fault: {reason: 'no_tests', check: {...check, state: 'wrong', code: 'no_tests'}},
      value: {expected: '4', extracted: '5', check: {...check, state: 'wrong', reason: {kind: 'value', expected: '4', got: '5'}}}};
    row.open = true; row.ontoggle(); await run(.5);
    for (const [name, more] of Object.entries(answers)) {
      asked.at(-1).answer({...data, ...more}); await run(.5); out[name] = opened(row);
      sources[0].send('update', {step: {fields: {records: copy(store.data.step.records)}, add: {}, requests: []}}); await run(.5);  // a new record: the page asks again
    }
    return shown(out);
  },
  async the_bars_grow() {
    const box = $('result'), campaign = measuredCampaign(), waiting = () => box.querySelectorAll('.sizes>span').filter(one => one.dataset.waits === '').length, moving = one => (one.children[0]?.moves ?? []).map(({frames, currentTime}) => [frames.transform[0], currentTime]);
    const sizes = () => box.querySelectorAll('.sizes>span'), number = at => sizes()[at].nextElementSibling, send = async seconds => { sources.at(-1).send('update', {campaign: copy(campaign)}); await run(.05, 50); changed(); await run(seconds, 50); };
    sources[0].send('snapshot', copy(live)); await run(.2, 50); await send(.2);
    const before = {waits: waiting(), of: sizes().length, moves: sizes().flatMap(moving), text: number(0).textContent};
    see(...sizes().slice(0, 2)); await run(.2, 50);
    const first = {waits: waiting(), moves: sizes().slice(0, 3).map(moving), places: [0, 1].map(i => sizes()[i].children[0].style.transformOrigin), text: number(0).textContent, seen: seenIn(number(0))};
    const old = sizes()[0]; campaign.usage[0].models[1].right--; await send(.1);
    const second = {again: sizes()[0] !== old, waits: waiting(), moves: sizes().slice(0, 3).map(moving), seen: seenIn(number(0)), text: number(0).textContent};
    await run(1, 50);
    const end = {text: number(0).textContent, digits: box.querySelectorAll('.digit').length};
    campaign.usage[0].models[1].right--; await send(.2);
    const third = {waits: waiting(), moves: sizes().slice(0, 3).map(moving), digits: box.querySelectorAll('.digit').length};
    await visit('#campaign=alpha'); sources.at(-1).send('snapshot', {...copy(live), campaign: copy(campaign)}); await run(.05, 50); changed(); await run(.3, 50);
    return shown({before, first, second, end, third, other: waiting()});
  },
  async the_bars_with_less_motion() {
    screen.still = true;
    sources[0].send('snapshot', {...copy(live), campaign: measuredCampaign()}); await run(2); changed(); await run(2);
    const box = $('result');
    return shown({bars: box.querySelectorAll('.sizes>span').length, waits: box.querySelectorAll('.sizes>span').filter(one => one.dataset.waits === '').length, moves: SCREEN_IDS.flatMap(id => $(id).moves ?? []).length, digits: box.querySelectorAll('.digit').length});
  },
  async the_movement_of_a_screen() {
    const state = () => SCREEN_IDS.map(id => ($(id).moves ?? []).map(({frames, ended}) => `${frames.opacity ? 'leaves' : 'comes'}${ended ? ', ended' : ''}`).join(' | ')), all = () => [...new Set(state())];
    const out = {start: all()};
    sources[0].send('snapshot', copy(live)); await run(.5); out.new_data = all();
    await visit('#campaign=alpha'); out.leaves = all();
    await run(.2, 50); out.waits = all();  // the words of the page come, so the old screen does not stay hidden
    sources.at(-1).send('snapshot', copy(live)); await run(.3, 50); out.comes = all();
    await visit('#campaigns'); sources.at(-1).send('snapshot', copy(live)); out.at_once = all();
    $('view').value = 'list'; $('view').onchange(); out.view = $('route').moves.length;
    return shown(out);
  },
  async a_live_value_rolls() {
    const chart = $('charts').children[1].children[0].children[1], node = new Node('span'), look = (one = node) => [one.textContent, seenIn(one)], digits = () => node.querySelectorAll('.digit').length;
    const say = async (words, seconds, pointed) => { node.textContent = words; enter.value(node, pointed); await run(seconds, 50); return look(); };
    sources[0].send('snapshot', copy(live)); await run(.15, 50);
    const out = {chart: look(chart)};
    out.zero = await say('1,250 tokens/s', .1); await run(1, 50); out.end = [...look(), digits()];
    out.up = await say('1,310 tokens/s', .1); await run(1, 50);
    out.down = await say('990.5 tokens/s', .1); out.soon = await say('985 tokens/s', .1);  // a new value during the movement is there at once
    await run(1, 50); out.pointed = await say('40 tokens/s', .1, true); out.leaves = await say('985 tokens/s', .1);  // the pointer goes away
    await run(1, 50); out.words = await say('no data yet', .1);
    await run(1, 50); screen.still = true; out.still = await say('77 tokens/s', .1);
    return shown({...out, digits: digits()});
  },
  async a_part_that_opens() {
    const drawer = new Node('details'), summary = new Node('summary'), press = target => clicks.click.forEach(f => f({target})), marks = [];
    drawer.append(summary, new Node('p'));
    press(summary); marks.push(drawer.dataset.comes ?? null);
    delete drawer.dataset.comes; drawer.open = true; press(summary); marks.push(drawer.dataset.comes ?? null);  // it closes
    drawer.open = false; screen.still = true; press(summary); marks.push(drawer.dataset.comes ?? null);
    return shown({marks});
  },
  async slow_frames() {
    await visit('#replay=alpha/b1'); asked.find(a => a.url.startsWith('/api/replay')).answer(replay); await run(1);
    const before = clock.t; await run(4);
    return shown({speed: (clock.t - before) / 4});
  },
};
for (const name of ['first_view_none', 'first_view_old', 'first_view_closed']) SCENARIOS[name] = async () => {  // what the browser kept: nothing, a view that is gone, or no access
  const first = $('view').value;
  $('view').value = 'list'; $('view').onchange(); await run(1);
  return shown({first, then: $('view').value, kept: kept.phases ?? null});
};
SCENARIOS[scenario]().then(result => console.log(JSON.stringify(result)));
