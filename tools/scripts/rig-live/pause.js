/* What the page shows when the engine shows nothing: the pause between two tests (#pause), the parts of a test on an engine with no live
   progress (#plan), the sensors of the Mac (#mac), and the times that a person used the Mac (#pauses). The data is situation.pause, step.plan,
   mac and campaign.pauses of reader.py.
   It uses the small functions of index.html when it draws, so index.html can come after it. All the text goes in as text. innerHTML gets only numbers. */
'use strict';
const rest = (() => {
  const WINDOW_S = 600, STALE_S = 15, HOLE_S = 20;  // the sensors come every 5 s
  const make = (tag, name, ...children) => el(tag, name ? {class: name} : {}, ...children);
  const svgNode = label => { const node = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); node.setAttribute('role', 'img'); node.setAttribute('aria-label', label); return node; };
  const time = s => s < 60 ? `${Math.max(0, Math.round(s))} s` : `${Math.floor(Math.round(s) / 60)} min${Math.round(s) % 60 ? ` ${Math.round(s) % 60} s` : ''}`;
  const about = s => `about ${time(Math.max(30, Math.round(s / 30) * 30))}`;
  const pauseNow = () => clock.replay ? null : store.data?.situation?.pause ?? null;
  const lent = () => store.data?.campaign?.pauses?.find(p => p.after) ?? null;  // a person uses the Mac now
  const stepOf = id => id == null ? null : store.data.campaign.steps.find(s => s.id === id) ?? null;
  const chipNow = now => { const row = store.data.mac?.at(-1); return row && now - row[0] < STALE_S ? row[1] : null; };

  /* A part of a row: a line, a sign with a word, a name, and what is below it. */
  const column = (state, head, name, ...more) => make('div', state, make('span', 'line-of', state.includes('is-now') ? el('i') : null), make('p', 'head-of', ...head), name && el('b', {}, name), ...more);
  const line = words => words && el('p', {}, words);

  /* The pause. */
  function resultOf(s) {
    if (s.answers?.of) return `${fmt(s.answers.right)} right of ${fmt(s.answers.of)}.`;
    const rows = store.data.step?.id === s.id ? store.data.step.records.filter(r => ['probe', 'text'].includes(r.kind) && !r.failed) : [];
    const read = rows.map(readSpeed).find(v => v != null), speeds = rows.map(r => r.write_tps).filter(v => v != null).sort((a, b) => a - b), n = speeds.length;
    const wrote = n ? `wrote at ${fmt((speeds[n - 1 >> 1] + speeds[n >> 1]) / 2)} tokens/s.` : null;
    return read && wrote ? `Read a new prompt at ${fmt(read)} tokens/s and ${wrote}` : wrote && upper(wrote);
  }
  const card = {key: null, bar: null, count: null, words: null};
  function drawPause(p, now) {
    const {campaign} = store.data, before = stepOf(p.before), next = stepOf(p.next), chip = chipNow(now), cools = p.limit_c != null, late = p.late && cools;
    const key = JSON.stringify([campaign.id, p, before && resultOf(before)]);
    if (card.key !== key) {
      Object.assign(card, {key, bar: null, count: make('span', 'clock-of'), words: el('p')});
      const phase = next && phasesOf(campaign).find(f => f.steps.some(s => s.id === next.id)), other = phase?.steps[0].id === next?.id;
      const now = column(`is-now${late ? ' busy' : ''}`, [icon('pause'), late ? 'Pause, longer than planned' : 'Pause'], null, card.count, card.words);
      card.bar = now.children[0].children[0];
      $('pause').replaceChildren(make('div', `beside${before ? '' : ' two'}`, ...[
        before && column('is-done', [icon('right'), 'Just finished'], nameOf(campaign, before).name, line(before.started != null ? `In ${time(before.ended - before.started)}.` : null), line(resultOf(before))),
        now,
        next && column('is-next', [icon('wait'), 'Next'], nameOf(campaign, next).name, line(late || p.until == null ? 'Starts by itself.' : `Starts at ${hour(p.until)}${cools ? ' if the chip is cool' : ''}.`),
          line(other && campaign.phases.length ? `First test of phase ${phase.number}.` : null), line(p.next_s ? `Takes ${about(p.next_s)}.` : null))].filter(Boolean)));
    }
    const left = Math.max(0, Math.ceil((p.until ?? now) - now)), whole = p.until - p.since, warm = chip != null && chip >= p.limit_c;
    text(card.count, late ? warm ? `${chip.toFixed(1)} °C` : 'Waiting' : clockText(left));
    text(card.words, late ? warm ? `The next test starts below ${p.limit_c} °C.` : chip == null ? 'The next test starts when the Mac is cool and its memory is free.' : 'The next test starts when the memory is free.'
      : left ? `left of ${span(whole)}.${cools ? ' The pause is longer before a new phase.' : ''}` : 'The next test starts now.');
    card.bar.style.width = late ? '0' : `${Math.min(100, 100 * (now - p.since) / Math.max(1, whole)).toFixed(2)}%`;
  }

  /* The parts of a test. The engine tells nothing before the end of a part, so the part and its time show that the test goes on. */
  const partName = name => NAMES[name] ?? upper(name);
  function planNow() {
    const {step, situation, campaign} = store.data;
    return !clock.replay && step?.plan && campaign?.current === step.id && situation?.key === 'no_engine' ? step.plan : null;
  }
  const titleOf = () => { const plan = planNow(); return plan && plan.done < plan.names.length ? `Part ${plan.done + 1} of ${plan.names.length}: ${partName(plan.names[plan.done])}` : null; };
  const listed = {key: null, since: null};
  function drawPlan(plan, now) {
    const {step, situation} = store.data, rows = step.records.filter(r => r.kind === 'probe'), key = JSON.stringify([step.id, step.started, plan, rows.length]);
    const start = i => i ? rows[i - 1]?.t ?? null : situation.since;
    if (listed.key !== key) {
      Object.assign(listed, {key, since: null});
      $('plan').replaceChildren(make('div', 'beside parts', ...plan.names.map((name, i) => {
        const r = rows[i], from = start(i);
        if (i < plan.done) return column('is-done', [icon('right'), r?.t != null && from != null ? time(r.t - from) : 'Done'], partName(name),
          line(!r ? null : r.failed ? 'It failed.' : r.write_tps == null ? null : `${readSpeed(r) ? `Read at ${fmt(readSpeed(r))}, wrote at` : 'Wrote at'} ${fmt(r.write_tps)} tokens/s.`));
        if (i > plan.done) return column('is-next', [icon('wait'), 'Next'], partName(name));
        listed.since = from == null ? null : el('p');
        return column('is-now busy', [el('i', {class: 'light'}), 'Now'], partName(name), listed.since);
      })));
    }
    if (listed.since) text(listed.since, `${time(now - start(plan.done))} so far.`);
  }

  /* The Mac now. A row is [t, chip in C, GPU %, CPU %, wired GB, GPU in W], and a value can be null. A sensor with no value in all the rows is not
     on the page. An amount has a column of dots, and a level has one dot for each moment. `on` is the choice of a person who chose nothing. */
  const SENSORS = [
    {id: 'temp', name: 'Temperature', full: 'Chip temperature', at: 1, unit: '°C', low: 30, high: 90, on: true},
    {id: 'power', name: 'GPU power', at: 5, unit: 'W', low: 0, high: 60, on: true},
    {id: 'use', name: 'GPU use', at: 2, unit: '%', low: 0, high: 100, on: true, amount: true},
    {id: 'cpu', name: 'CPU use', at: 3, unit: '%', low: 0, high: 100, on: false, amount: true},
  ];
  const MEMORY = {id: 'memory', name: 'Memory', full: 'Memory in use', at: 4, unit: 'GB', low: 0, high: 128, amount: true};  // only in a pause: a test has its own chart of it
  const PITCH = 5, LEVELS = 13;  // the space of a dot in px, and the dots from the lowest value to the highest
  const chosen = Object.fromEntries(SENSORS.map(s => [s.id, s.on]));
  try { for (const [id, on] of Object.entries(JSON.parse(localStorage.getItem('sensors')) ?? {})) if (id in chosen) chosen[id] = !!on; } catch { /* the default */ }
  const macNodes = {title: null};
  function choose(id, on) {
    chosen[id] = on;
    try { localStorage.setItem('sensors', JSON.stringify(chosen)); } catch { /* this browser keeps nothing: the choice holds until the page closes */ }
    draw(true);
  }
  function buildMac() {
    for (const s of [...SENSORS, MEMORY]) {
      Object.assign(s, {big: make('span', 'big'), note: el('small'), svg: svgNode(`${s.full ?? s.name} in the last 10 minutes`)});
      s.mark = markNode('var(--ink)');
      s.box = make('div', 'read-of', make('div', 'top-of', el('h3', {title: s.full}, s.name), s.big), s.svg, s.note, s.mark.node);
      s.svg.onpointermove = e => { const box = s.svg.getBoundingClientRect(); pointAt(Math.min(clock.replay ? clock.t : clock.now(), s.stop - WINDOW_S * (1 - (e.clientX - box.left) / box.width)), s.mark.node); };
      s.svg.onpointerleave = () => pointAt(null);
    }
    for (const s of SENSORS) {
      s.box_of = el('input', {type: 'checkbox'}); s.state = el('span');
      s.box_of.onchange = () => choose(s.id, s.box_of.checked);
      s.line = el('label', {}, s.box_of, el('span', {}, s.full ?? s.name), s.state);
    }
    const reset = el('button', {type: 'button'}, 'Restore default'), open = el('button', {class: 'sliders', type: 'button', popovertarget: 'sensors', 'aria-label': 'Sensors', title: 'Sensors'}, icon('set'));
    reset.onclick = () => { for (const s of SENSORS) chosen[s.id] = s.on; choose('temp', true); };
    const menu = el('div', {id: 'sensors', popover: '', 'aria-label': 'Sensors on the page'}, el('h3', {}, 'Sensors on the page'), ...SENSORS.map(s => s.line), el('footer', {}, 'Saved in this browser', reset));
    open.onclick = () => { const {right, bottom} = open.getBoundingClientRect(); menu.style.top = `${bottom + scrollY + 6}px`; menu.style.right = `${document.documentElement.clientWidth - right}px`; };  // before the browser opens it
    Object.assign(macNodes, {title: el('h2'), when: el('p'), list: make('div', 'reads-of'), none: el('p', {class: 'none-of'}, 'No sensor is selected.')});
    $('mac').replaceChildren(el('header', {}, macNodes.title, macNodes.when, open), macNodes.list, macNodes.none, menu);
  }
  const dots = list => list.map(([x, y, r]) => `M${(PITCH * (x + .5) - r).toFixed(2)} ${PITCH * (y + .5)}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`).join('');
  const meshes = new Map();
  function meshOf(columns) {
    if (!meshes.has(columns)) meshes.set(columns, dots(Array.from({length: columns * LEVELS}, (_, i) => [Math.floor(i / LEVELS), i % LEVELS, .55])));
    return meshes.get(columns);
  }
  function drawSensor(s, rows, now, end, p) {
    const {at} = browse, known = rows.filter(row => row[s.at] != null), last = known.at(-1), old = at == null && !!last && now - last[0] >= STALE_S, shown = v => fmt(v);
    const near = at == null ? last : known.reduce((a, b) => a && Math.abs(a[0] - at) <= Math.abs(b[0] - at) ? a : b, null);
    const here = near && (at == null || Math.abs(near[0] - at) < HOLE_S) ? near : null, limit = s.at === 1 && Number.isFinite(p?.limit_c) ? p.limit_c : null;
    s.box.classList.toggle('old', old);
    const say = here ? `${shown(here[s.at])} ${s.unit}` : '–';
    if (s.said !== say) { s.said = say; s.big.replaceChildren(...(here ? [shown(here[s.at]), el('small', {}, s.unit)] : ['–'])); }
    text(s.note, at != null ? '' : old ? `${span(now - last[0])} ago` : limit != null ? `Next test below ${limit} °C` : '');
    /* The edges of the columns do not move with the clock, so a dot stays the same until the next column starts. */
    const columns = Math.max(12, Math.floor(s.svg.clientWidth / PITCH)), size = WINDOW_S / columns, stop = s.stop = Math.ceil(end / size) * size, top = LEVELS - 1;
    const low = limit == null ? s.low : Math.min(40, limit - 10), high = limit == null ? s.high : Math.max(75, limit + 10);  // in a pause, the chip that cools is what matters
    const share = v => Math.max(0, Math.min(1, (v - low) / (high - low))), place = t => Math.ceil((t - stop + WINDOW_S) / size) - 1;
    const sums = Array.from({length: columns}, () => []);
    for (const row of known) sums[place(row[0])]?.push(row[s.at]);
    const shares = sums.map(all => all.length ? share(all.reduce((a, b) => a + b, 0) / all.length) : null), sorted = shares.filter(f => f != null).sort((a, b) => a - b), usual = top * (sorted[sorted.length >> 1] ?? 0);
    const level = f => s.amount ? (f > .03 ? Math.max(1, Math.round(f * LEVELS)) : 0) - 1 : Math.round(Math.abs(f * top - usual) < .75 ? usual : f * top);  // a value between two rows does not jump
    const marked = here && !old ? place(here[0]) : -1, column = at == null ? -1 : marked >= 0 ? marked : place(at), lit = [], below = [], dark = [], pointed = [];
    shares.forEach((f, x) => {
      const y = f == null ? -1 : level(f);
      if (y < 0) return;
      if (s.amount) for (let k = 0; k < y; k++) (x === column ? pointed : below).push([x, top - k, 1.8]);
      (x === marked ? dark : lit).push([x, top - y, 1.8]);
    });
    if (column >= 0 && column < columns) for (let y = 0; y < LEVELS; y++) pointed.push([column, y, .8]);  // the pointed time is a column of the mesh
    let body = `<path d="${meshOf(columns)}${dots(below)}" fill="var(--station)"/>${pointed.length ? `<path d="${dots(pointed)}" fill="var(--pointed)"/>` : ''}<path d="${dots(lit)}" fill="var(--ink-2)"/><path d="${dots(dark)}" fill="var(--ink)"/>`;
    if (limit != null) { const y = (PITCH * (LEVELS - .5 - share(limit) * top)).toFixed(1), line = `<path d="M0 ${y}H${PITCH * columns}"`; body += `${line} stroke="var(--plane)" stroke-width="5"/>${line} stroke="var(--ink)" stroke-width="1.3" stroke-dasharray="6 4"/>`; }
    s.svg.setAttribute('viewBox', `0 0 ${PITCH * columns} ${PITCH * LEVELS}`);
    s.svg.innerHTML = body;  // only numbers
    const scale = s.svg.clientWidth / columns;
    if (column < 0 || column >= columns) { s.mark.node.hidden = true; return; }
    s.mark.node.style.height = `${(LEVELS * scale).toFixed(1)}px`;
    s.mark.put({x: (column + .5) * scale, dot: marked >= 0 && shares[marked] != null && [(marked + .5) * scale, (top - Math.max(0, level(shares[marked])) + .5) * scale], words: momentOf(at), width: s.svg.clientWidth, halfColumn: scale / 2});
  }
  /* The end of the 10 minutes. With a time that a person points at on the charts of the whole test, these minutes are around it. */
  const stopOf = now => browse.at != null && browse.around ? Math.min(now, browse.at + WINDOW_S / 2) : now;
  function drawMac(p, now) {
    if (!macNodes.title) buildMac();
    const {mac} = store.data, end = stopOf(now), rows = mac.filter(row => row[0] > end - WINDOW_S - 30 && row[0] <= end + STALE_S), has = s => mac.some(row => row[s.at] != null);
    const list = [...SENSORS.filter(s => chosen[s.id]), ...(p ? [MEMORY] : [])].filter(has);
    text(macNodes.title, clock.replay || end < now ? 'The Mac' : 'The Mac now');
    text(macNodes.when, end < now ? `10 min around ${momentOf(browse.at)}` : 'Last 10 min');
    macNodes.none.hidden = list.length > 0;
    if (macNodes.list.children.length !== list.length || list.some((s, i) => macNodes.list.children[i] !== s.box)) macNodes.list.replaceChildren(...list.map(s => s.box));
    macNodes.list.classList.toggle('many', list.length > 3);
    for (const s of SENSORS) {
      const last = rows.findLast(row => row[s.at] != null);
      s.box_of.checked = chosen[s.id]; s.line.classList.toggle('no', !has(s));
      text(s.state, last ? `${fmt(s.unit === '%' ? Math.round(last[s.at]) : last[s.at])} ${s.unit}` : has(s) ? '' : 'No data');
    }
    for (const s of list) drawSensor(s, rows, now, end, p);
  }

  /* The times that a person used the Mac during the campaign (#pauses): the newest first. A pause whose queue died has no end. */
  let told = null;
  const lasts = (p, now) => p.after ? now - p.started : p.ended == null ? null : p.ended - p.started;
  function drawPauses() {
    const {campaign} = store.data, all = campaign?.pauses ?? [], now = clock.now(), key = JSON.stringify([campaign?.id, all, lent() && Math.floor((now - lent().started) / 60)]);
    $('pauses').hidden = !all.length;
    if (told === key) return;
    told = key;
    text($('pauses-brief'), `${fmt(all.length)} pause${all.length === 1 ? '' : 's'}, ${span(all.reduce((sum, p) => sum + (lasts(p, now) ?? 0), 0))}`);
    $('pauses-list').replaceChildren(...[...all].reverse().map(p => {
      const step = stepOf(p.next), name = step ? nameOf(campaign, step).full : 'a test', took = lasts(p, now), asked = p.requested == null ? '' : ` The person asked ${span(p.started - p.requested)} before.`;
      return el('li', {}, el('span', {}, day(p.started)), el('span', {class: 'when'}, took == null ? 'No end recorded' : `${span(took)}${p.after ? ' so far' : ''}`),
        el('p', {}, `${p.interrupted ? 'It interrupted' : 'Before'} ${name}.${asked}`));
    }));
  }

  const hasMac = () => !!store.data?.mac?.length && (clock.replay || !!store.data.campaign?.live);
  let drawn = null;
  function draw(force) {  // at most once in a second, or when the data is new
    const now = clock.replay ? clock.t : clock.now(), key = `${Math.floor(clock.replay ? now / 5 : now)} ${store.revision} ${innerWidth}`;  // a recording can go 120 times as fast, and its rows are 5 s apart
    if (!force && drawn === key) return;
    drawn = key;
    const p = pauseNow(), plan = planNow();
    $('pause').hidden = !p; $('plan').hidden = !plan; $('mac').hidden = !hasMac();
    if (p) drawPause(p, now); else card.key = null;
    if (plan) drawPlan(plan, now); else listed.key = null;
    if (hasMac()) drawMac(p, now);
    drawPauses();
  }
  function clear() { pointAt(null); for (const id of ['pause', 'plan', 'mac', 'pauses']) $(id).hidden = true; drawn = null; }
  return {draw, clear, hasMac, stop: () => stopOf(clock.replay ? clock.t : clock.now()), title: titleOf, pause: pauseNow, lent, waits: steps => { const p = pauseNow() ?? lent(); return !!p && steps.some(s => s.id === p.next); }};
})();
