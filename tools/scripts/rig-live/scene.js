/* A scenario of tool-eval-bench on the page (#scene): what the person asked, each tool that the model called, its answer and the result, and the
   map of all scenarios by skill. The data is step.skills, step.scenario and the records of reader.py. /api/question gives the texts of a scenario.
   The boxes with the texts have a fixed height and scroll inside, so the page below them does not move when another scenario comes.
   It uses the small functions of index.html when it draws, so index.html can come after it. The texts come from a model and from a test: they
   go in as text. */
'use strict';
const scene = (() => {
  const WORD = {right: 'Right', half: 'Right in part', wrong: 'Wrong', failed: 'No answer', now: 'running now', wait: 'not started'};
  const TOOLS = 16, AGAIN_S = 10;  // the tools that the list shows, and the time before a text that did not load is asked again
  const LATER = 'The texts of this scenario come when the test ends.';
  const many = (n, one) => `${fmt(n)} ${one}${n === 1 ? '' : 's'}`, secs = s => s == null ? '' : s < 9.95 ? `${s.toFixed(1)} s` : span(s);
  const stateOf = r => r.failed ? 'failed' : r.correct ? 'right' : r.partial ? 'half' : 'wrong';
  const known = new Map();  // the texts that came, by scenario
  let here = null, held = null, chosen = 'final', shown = null, asking = false, drawn = null, mapped = null;  // held: the scenario that a person reads. chosen: the step of the path whose details show
  let stops = new Map(), spots = new Map(), skills = new Map(), planned = null, talks = false;
  try { talks = localStorage.getItem('scene') === 'talk'; } catch { /* this browser keeps nothing: the choice holds until the page closes */ }

  const badge = state => el('span', {class: `badge ${state}`, 'aria-hidden': 'true'}, state === 'half' ? null : icon(state === 'right' ? 'right' : 'wrong'));
  const short = v => v == null ? 'null' : Array.isArray(v) ? `[${v.map(short).join(', ')}]` : typeof v === 'object' ? `{${Object.keys(v).join(', ')}}` : String(v);
  const line = given => given && typeof given === 'object' ? Object.values(given).map(short).join(', ') : short(given);
  function json(value, pad = '') {
    if (!value || typeof value !== 'object') return [el('span', {class: typeof value === 'string' ? 'string' : 'number'}, typeof value === 'string' ? `"${value}"` : String(value))];
    const list = Array.isArray(value), all = Object.entries(value), [first, last] = list ? '[]' : '{}';
    if (!all.length) return [first + last];
    return [first, ...all.flatMap(([k, v], i) => [`\n${pad}  `, ...list ? [] : [el('span', {class: 'key-word'}, k), ': '], ...json(v, `${pad}  `), i < all.length - 1 ? ',' : '']), `\n${pad}${last}`];
  }
  function gave(call) {
    let value = null;
    try { value = JSON.parse(call.gave); } catch { /* a text */ }
    return el('pre', {class: call.error ? 'error' : null}, ...value && typeof value === 'object' ? json(value) : [call.gave || 'Nothing']);
  }
  const titled = (title, ...nodes) => el('div', {}, el('h3', {}, title), ...nodes);
  const callsOf = s => s.steps.flatMap(step => step.calls ?? []);

  /* The result: what the test wants, what the model did and the goals. */
  function result(s) {
    const done = s.goals.filter(([ok]) => ok).length;
    return [s.want && titled('What the test wants', el('p', {}, s.want)), s.did && titled('What the model did', el('p', {}, s.did)),
      s.goals.length > 0 && titled(`Goals: ${fmt(done)} of ${fmt(s.goals.length)}`, el('ul', {class: 'aims'}, ...s.goals.map(([ok, words]) => el('li', {class: ok ? null : 'no'}, icon(ok ? 'right' : 'wrong'), el('span', {}, el('span', {class: 'unseen'}, ok ? 'Done: ' : 'Not done: '), words))))),
      s.grader && titled('About this check', el('p', {}, s.grader))].filter(Boolean);
  }
  function toolsOf(s) {
    const used = [...new Set(callsOf(s).map(call => call.tool))], all = [...used, ...s.tools.filter(name => !used.includes(name))];
    if (!all.length) return el('p', {class: 'facts'}, 'This scenario has no tools.');
    return el('ul', {class: 'tool-names'}, ...all.slice(0, TOOLS).map(name => el('li', {class: used.includes(name) ? 'used' : null, title: used.includes(name) ? 'The model used it' : null}, name)),
      ...all.length > TOOLS ? [el('li', {}, `${fmt(all.length - TOOLS)} more`)] : []);
  }

  /* The path: one button for each step. The width of a line between two steps is the time of the model. `more` makes the details of a step. */
  function pathOf(s) {
    const longest = Math.max(1, ...s.steps.map(step => step.time_s ?? 0)), list = el('ol', {class: 'walk'}), found = new Map();
    const stop = (key, kind, words, more) => {
      const node = el('button', {type: 'button', class: `stop ${kind}`}, ...words);
      node.onclick = () => choose(key);
      found.set(key, {node, more});
      return node;
    };
    const leg = time => el('span', {class: `leg${time == null ? ' none' : ''}`, title: time == null ? null : 'The time of the model in this turn', style: `width:${time == null ? 16 : Math.round(26 + 74 * time / longest)}px`},
      el('i'), ...time == null ? [] : [el('small', {}, secs(time))]);
    const thought = step => step.think ? [titled('What the model thinks', el('p', {class: 'notes-of'}, step.think))] : [];
    list.append(el('li', {}, stop('ask', 'person', [el('b', {}, 'The person asks'), el('span', {}, s.ask)], () => [titled('What the person asks', ...format.blocks(s.ask ?? '')), titled('Tools that the model can use', toolsOf(s))])));
    s.steps.forEach((step, i) => {
      if (step.by === 'person') return list.append(el('li', {}, leg(null), stop(`${i}`, 'person', [el('b', {}, 'The person answers'), el('span', {}, step.say)], () => [titled('What the person answers', ...format.blocks(step.say))])));
      const own = step.calls.length ? step.calls.map((call, j) => stop(`${i}.${j}`, call.error ? 'call bad' : 'call', [el('b', {title: call.tool}, call.tool), el('span', {}, line(call.input) || 'no input'), el('span', {class: 'back'}, call.brief ?? 'No result')],
        () => [titled(`Input of ${call.tool}`, el('pre', {}, ...json(call.input))), titled(call.error ? 'The tool gave an error' : 'What the tool gave', gave(call)), ...step.say ? [titled('What the model says', ...format.blocks(step.say))] : [], ...thought(step)]))
        : [stop(`${i}`, 'answer', [el('b', {}, el('i', {class: 'part write'}), 'Answer'), el('span', {}, step.say.replace(/[*`#]/g, '') || 'The answer has no text.')], () => [titled('What the model answers', ...format.blocks(step.say || 'The answer has no text.')), ...thought(step)])];
      list.append(el('li', {}, leg(step.time_s), el('div', {class: 'stops'}, ...own)));
    });
    list.append(el('li', {}, leg(null), stop('final', 'final', [badge(s.state), el('b', {}, WORD[s.state])], () => result(s))));
    return [list, found];
  }

  /* The conversation: the same steps as texts. */
  function talkOf(s) {
    const turns = [], item = (mark, by, ...nodes) => turns.push(el('li', {}, el('i', {class: `part ${mark}`}), el('div', {}, el('p', {class: 'by'}, by), ...nodes)));
    for (const step of s.steps) {
      if (step.by === 'person') { item('read', 'The person', ...format.blocks(step.say)); continue; }
      if (step.think) item('think', `Thinking${step.time_s == null ? '' : `, ${secs(step.time_s)} in this turn`}`, el('p', {class: 'notes-of'}, step.think));
      if (step.say) item('write', step.calls.length ? 'The model says' : 'Answer', ...format.blocks(step.say));
      for (const call of step.calls) item('tool', call.error ? 'Calls a tool, which gives an error' : 'Calls a tool', el('p', {class: 'call'}, el('b', {}, call.tool), ` ${line(call.input)}`), gave(call));
    }
    return el('div', {class: 'dialog'}, el('div', {class: 'asked-of'}, titled('What the person asks', ...format.blocks(s.ask ?? '')), titled('Tools that the model can use', toolsOf(s))), el('ol', {class: 'turns'}, ...turns));
  }
  const block = s => [el('div', {class: 'ended-as'}, ...result(s)), s.steps.length ? el('div', {class: 'talk-box', tabindex: 0, role: 'region', 'aria-label': 'The conversation'}, talkOf(s)) : el('p', {class: 'facts'}, LATER)];

  /* A box that has more text below its edge is dim there. */
  const edge = box => box.classList.toggle('below', box.scrollTop + box.clientHeight < box.scrollHeight - 3);
  function fill(box, ...nodes) { box.replaceChildren(...nodes); box.scrollTop = 0; edge(box); }
  function choose(key) {  // the same step again closes it, and the result comes back
    held ??= shown?.number ?? null;  // a person reads: the next scenario waits
    chosen = key === chosen ? 'final' : key;
    details(); drawHold();
  }
  function details() {
    for (const [key, {node}] of stops) node.setAttribute('aria-pressed', String(key === chosen));
    fill($('scene-more'), ...stops.get(chosen)?.more() ?? []);
  }
  function drawHold() {
    text($('scene-hold'), held == null ? 'Pause to read' : 'Follow again');
    $('scene-hold').setAttribute('aria-pressed', String(held != null));
    $('scene-hold').hidden = held == null && !now();  // with no next scenario, nothing takes this one away
  }
  function views() {
    const some = !!shown?.data?.steps.length, talking = talks && some;
    $('scene-path').hidden = $('scene-more').hidden = talking; $('scene-talk').hidden = !talking; $('scene-view').hidden = !some;
    text($('scene-view'), talks ? 'Show the path' : 'Show the conversation');
    for (const name of talking ? ['scene-talk'] : ['scene-path', 'scene-more']) edge($(name));
  }
  function drawOne({number, data}) {
    const r = ended().find(row => row.question === number), state = data?.state ?? (r ? stateOf(r) : 'wrong'), name = data?.name ?? r?.name ?? 'Scenario';
    $('scene-name').replaceChildren(badge(state), el('span', {title: name}, `${fmt(number)}. ${name}`), el('em', {class: state}, WORD[state]));
    const cost = [['read', 'Read', data?.read == null ? '' : `${fmt(data.read)} tokens`], ['write', 'Written', data?.written == null ? '' : `${fmt(data.written)} tokens`],
      ['tool', 'Tools', data?.steps.length ? many(callsOf(data).length, 'call') : ''], ['think', 'Time of the model', secs(data?.time_s)]];
    $('scene-cost').replaceChildren(...cost.filter(one => one[2]).map(([mark, word, value]) => el('span', {}, el('i', {class: `part ${mark}`}), el('b', {}, word), el('span', {}, value))));
    chosen = 'final'; stops = new Map();
    if (data?.steps.length) {
      const [list, found] = pathOf(data);
      stops = found;
      fill($('scene-path'), list); fill($('scene-talk'), talkOf(data)); details();
    } else {
      fill($('scene-path'), el('p', {class: 'facts'}, data ? LATER : 'The texts did not load. The page tries again in some seconds.'));
      fill($('scene-more'), ...data ? result(data) : []);
    }
    views();
  }

  /* The scenarios that ended until this time, and the one of now. A recording knows the next one from its records. */
  const ended = () => testAt(clock.t)?.rows ?? [];
  function now() {
    const {step, situation, campaign} = store.data ?? {};
    if (!step?.skills?.length) return null;
    if (!clock.replay) return campaign?.current === step.id && ['measure', 'no_engine', 'no_data'].includes(situation?.key) ? step.scenario : null;
    return step.records.find(r => r.question != null && r.t != null && r.t > clock.t) ?? null;
  }
  async function ask(number, [campaign, step], key) {
    asking = true;
    let data = null;
    try {
      const response = await fetch(`/api/question?campaign=${encodeURIComponent(campaign)}&step=${encodeURIComponent(step)}&question=${number}`);
      if (response.ok) data = (await response.json()).scenario ?? null;
    } catch { /* below */ }
    asking = false;
    known.set(key, {data, at: performance.now() / 1000});
    draw();  // with less motion, the next picture can be one second away
  }

  function makeMap() {  // all the skills are there from the start, so the map keeps its height
    spots = new Map(); skills = new Map();
    const wide = numbers => numbers.length > 20;
    $('scene-skills').replaceChildren(...[...store.data.step.skills].sort(([, a], [, b]) => wide(a) - wide(b)).map(([name, numbers]) => {
      const count = el('span'), node = el('div', {class: `skill${wide(numbers) ? ' wide' : ''}`}, el('header', {}, el('b', {}, name), count), el('div', {class: 'spots'}, ...numbers.map(number => {
        const spot = el('button', {type: 'button'});
        spot.onclick = () => { held = number; drawHold(); };
        spots.set(number, {node: spot, state: null});
        return spot;
      })));
      skills.set(name, {node, count, numbers});
      return node;
    }));
  }
  function drawMap(rows, at) {
    const plan = JSON.stringify(store.data.step.skills), key = [here, rows.length, at, shown?.number, store.revision].join();
    if (planned !== plan) { planned = plan; mapped = null; makeMap(); }
    if (mapped === key) return;
    mapped = key;
    const done = new Map(rows.map(r => [r.question, r]));
    for (const {node, count, numbers} of skills.values()) {
      const own = numbers.map(n => done.get(n)).filter(Boolean), right = own.filter(r => stateOf(r) === 'right').length;
      text(count, own.length ? `${fmt(right)} of ${fmt(own.length)} right` : 'not started');
      node.classList.toggle('bad', right < own.length);
    }
    for (const [number, spot] of spots) {
      const r = done.get(number), state = r ? stateOf(r) : number === at ? 'now' : 'wait', look = `${state}${number === shown?.number ? ' open' : ''}`;
      if (spot.look === look) continue;
      spot.look = look;
      const words = `Scenario ${number}${r?.name ? `, ${r.name}` : ''}: ${WORD[state].toLowerCase()}`;
      for (const [k, v] of Object.entries({class: look, title: words, 'aria-label': words})) spot.node.setAttribute(k, v);
      spot.node.disabled = !r;
    }
    const test = testAt(clock.t);
    text($('scene-score'), test?.done ? `${countsOf(test)}. ${fmt(2 * test.right + test.part)} of ${fmt(2 * test.done)} points` : 'The first result comes when scenario 1 ends.');
  }
  function draw() {
    const {step, campaign} = store.data ?? {}, has = !!step?.skills?.length && !!campaign && !index && !outcome.on() && !rest.pause();
    $('scene').hidden = !has;
    if (!has) return;
    const id = [campaign.id, step.id, step.started], name = id.join('/');
    if (here !== name) { here = name; held = shown = drawn = null; known.clear(); }
    const rows = ended(), at = now()?.question ?? null;
    if (held != null && !rows.some(r => r.question === held)) held = null;  // a person went back in a recording
    const wanted = held ?? rows.at(-1)?.question ?? null;
    $('scene-one').hidden = wanted == null;
    if (wanted != null) {
      const key = `${name}/${wanted}/${step.ended ?? ''}`, got = known.get(key), look = `${key} ${!!got?.data}`;
      if ((!got || (!got.data && performance.now() / 1000 - got.at > AGAIN_S)) && !asking) ask(wanted, id, key);  // one at a time: a fast recording goes past some scenarios
      if (got && drawn !== look) { drawn = look; shown = {number: wanted, data: got.data}; drawOne(shown); }
    }
    const next = now();
    text($('scene-now'), next ? `Now: ${[`${fmt(next.question)}. ${next.name ?? 'Scenario'}`, next.skill].filter(Boolean).join(', ')}` : '');
    drawMap(rows, at); drawHold();
  }
  return {
    draw, block, now,
    get last() { const r = $('scene').hidden ? null : ended().at(-1); return r ? WORD[stateOf(r)] : ''; },
    listen() {
      $('scene-hold').onclick = () => { held = held == null ? shown?.number ?? null : null; drawHold(); };
      $('scene-view').onclick = () => {
        talks = !talks;
        try { localStorage.setItem('scene', talks ? 'talk' : 'path'); } catch { /* as above */ }
        views();
      };
      for (const name of ['scene-path', 'scene-more', 'scene-talk']) $(name).onscroll = () => edge($(name));
    },
    resize: views,
    reset() { here = held = shown = drawn = mapped = null; known.clear(); $('scene').hidden = true; },
  };
})();
