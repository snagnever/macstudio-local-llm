/* What the page shows when the engine shows nothing: the pause between two tests (#pause), the parts of a test on an engine with no live
   progress (#plan), the sensors of the Mac (#mac), and the times that a person used the Mac (#pauses). The data is situation.pause, step.plan,
   mac and campaign.pauses of reader.py.
   It uses the small functions of index.html when it draws, so index.html can come after it. All the text goes in as text. innerHTML gets only numbers. */
'use strict';
const rest = (() => {
  const WINDOW_S = 600, STALE_S = 15, HOLE_S = 20;  // the sensors come every 5 s
  const USUAL_S = 120;  // the pause between two tests of one phase: --gap-s of tools/bench/run_queue.py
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

  /* The values of one place of the rows, as parts of a line: a time with no value is a gap. Each point is [x, y] in px. */
  function partsOf(rows, at, X, Y, hole = HOLE_S) {
    const parts = [];
    let before = -Infinity;
    for (const row of rows) {
      if (row[at] == null) continue;
      if (row[0] - before > hole) parts.push([]);
      parts.at(-1).push([X(row[0]).toFixed(1), Y(row[at]).toFixed(1)]);
      before = row[0];
    }
    return parts;
  }
  const lineOf = parts => parts.map(part => `M${part.map(point => point.join(' ')).join('L')}${part.length > 1 ? '' : 'h.01'}`).join('');
  const areaOf = (parts, base) => parts.map(part => `M${part.map(point => point.join(' ')).join('L')}V${base}H${part[0][0]}Z`).join('');

  /* The energy of the pause: above the bar of the test that ended and above the bar of the pause, the power of the whole Mac is an area, and the
     temperature of the chip is a line that gets paler when it cools. They have no scale: the value is beside the end of each one. A row is [t, chip in C, W]. */
  const HIGH = 88, WATTS = 130, CHIP = [30, 100], COOL = 38, HOT = 72, ROOM = 74;  // in px, W, and C. HIGH is in index.html too. ROOM: the width of a value
  const upC = c => HIGH * Math.max(0, Math.min(1, (c - CHIP[0]) / (CHIP[1] - CHIP[0])));
  const warm = c => `color-mix(in oklab,var(--chip-hot) ${Math.round(100 * Math.max(0, Math.min(1, (c - COOL) / (HOT - COOL))))}%,var(--chip-cool))`;
  const valueTag = id => { const words = el('span'), sign = el('i'); return {node: make('span', `value-of of-${id}`, sign, words), put(said, ink, place) { text(words, said); sign.style.background = ink; Object.assign(this.node.style, {left: 'auto', right: 'auto', ...place}); this.node.hidden = false; }}; };
  function traceOf(id, label) {
    const svg = svgNode(label), chip = valueTag('temp'), watts = valueTag('power');
    return {id, svg, chip, watts, node: make('span', 'trace-of', svg, watts.node, chip.node)};
  }
  /* from, to: the time at the two ends of the bar. top: the power at the top of the chart. */
  function drawTrace(trace, rows, {from, to, top, hole, limit}) {
    const w = trace.svg.clientWidth, X = t => (t - from) / Math.max(1, to - from) * w, upW = v => HIGH * Math.min(1, v / top);
    const watts = partsOf(rows, 2, X, v => HIGH - upW(v), hole), chip = partsOf(rows, 1, X, c => HIGH - upC(c), hole);
    const stops = rows.filter(row => row[1] != null).map(row => `<stop offset="${(X(row[0]) / Math.max(1, w)).toFixed(3)}" stop-color="${warm(row[1])}"/>`);
    let body = `<defs><linearGradient id="${trace.id}" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="${w}" y2="0">${stops.join('')}</linearGradient></defs>`;
    body += `<path class="watts" d="${areaOf(watts, HIGH)}" fill="var(--watts)" opacity=".28"/><path d="${lineOf(watts)}" fill="none" stroke="var(--watts)" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/>`;
    if (limit != null) body += `<path class="limit" d="M0 ${(HIGH - upC(limit)).toFixed(1)}H${w}" stroke="var(--ink-2)" stroke-width="1.3" stroke-dasharray="6 4"/>`;
    body += `<path class="chip" d="${lineOf(chip)}" fill="none" stroke="url(#${trace.id})" stroke-width="3.5" stroke-linejoin="round" stroke-linecap="round"/>`;
    trace.svg.innerHTML = body;  // only numbers
    return {w, X, upW};
  }
  /* The two charts. `card.test` has the test that ended and does not change, and `card.now` has the pause until now. */
  function drawTraces(p, now) {
    const {mac} = store.data, rows = mac.map(row => [row[0], row[1], row[6] ?? null]), used = p.used, late = p.late || p.until == null;
    const start = [1, 2].map(at => rows.findLast(row => row[0] <= p.since && row[0] > p.since - HOLE_S && row[at] != null)?.[at] ?? null);
    const pause = [[p.since, ...start], ...rows.filter(row => row[0] > p.since && row[0] <= now + STALE_S)], top = Math.max(WATTS, ...[...(used?.rows ?? []), ...pause].map(row => 1.06 * (row[2] ?? 0)));
    const [chip, watts] = [1, 2].map(at => pause.findLast(row => row[at] != null && now - row[0] < STALE_S)?.[at] ?? null), end = Math.max(now, pause.at(-1)[0]);
    if (chip != null || watts != null) pause.push([end, chip, watts]);  // the last value holds until the next one
    const {w, X, upW} = drawTrace(card.now, pause, {from: p.since, to: late ? Math.max(end, p.until ?? 0) : p.until, top, limit: p.limit_c});
    const x = X(end), tight = (innerWidth <= 760 || p.next == null) && x > w - ROOM;  // on a wide page, the values can go over the empty place above "Next"
    const places = [[chip, chip == null ? 0 : upC(chip), card.now.chip, `${fmt(chip)} °C`, chip == null ? '' : warm(chip)], [watts, watts == null ? 0 : upW(watts), card.now.watts, `${fmt(watts)} W`, 'var(--watts)']]
      .filter(([value, , tag]) => { tag.node.hidden = value == null; return value != null; }).sort((a, b) => a[1] - b[1]);  // in the order of the lines
    let low = 0;
    places.forEach(([, up, tag, said, ink], i) => {
      const bottom = Math.max(low, up - 8);
      low = bottom + 18;
      tag.put(said, ink, tight ? {right: '0px', bottom: `${46 + 18 * i}px`} : {left: `${(x + 10).toFixed(1)}px`, bottom: `${bottom.toFixed(1)}px`});
    });
    const key = `${card.test.svg.clientWidth} ${top}`;
    if (!used || card.test.key === key) return;
    card.test.key = key;
    const test = stepOf(p.before), last = used.rows.findLast(row => row[1] != null)?.[1];
    drawTrace(card.test, used.rows, {from: test.started, to: test.ended, top, hole: Math.max(HOLE_S, (test.ended - test.started) / 40)});
    if (used.watts == null) card.test.watts.node.hidden = true; else card.test.watts.put(`${fmt(used.watts)} W on average`, 'var(--watts)', {left: '12px', bottom: '8px'});
    if (last == null) card.test.chip.node.hidden = true; else card.test.chip.put(`${fmt(last)} °C`, warm(last), {right: '8px', bottom: `${(upC(last) < 50 ? Math.max(28, upC(last) + 6) : upC(last) - 24).toFixed(1)}px`});
  }

  /* The pause. */
  const energyOf = p => p.used?.wh == null ? '' : `, with ${p.used.wh < 10 ? p.used.wh.toFixed(1) : fmt(p.used.wh)} Wh`;
  function resultOf(s) {
    if (s.answers?.of) return `${fmt(s.answers.right)} right of ${fmt(s.answers.of)}.`;
    const rows = store.data.step?.id === s.id ? store.data.step.records.filter(r => ['probe', 'text'].includes(r.kind) && !r.failed) : [];
    const read = rows.map(readSpeed).find(v => v != null), speeds = rows.map(r => r.write_tps).filter(v => v != null).sort((a, b) => a - b), n = speeds.length;
    const wrote = n ? `wrote at ${fmt((speeds[n - 1 >> 1] + speeds[n >> 1]) / 2)} tokens/s.` : null;
    return read && wrote ? `Read a new prompt at ${fmt(read)} tokens/s and ${wrote}` : wrote && upper(wrote);
  }
  const card = {key: null, bar: null, count: null, words: null, test: null, now: null};
  function drawPause(p, now) {
    const {campaign} = store.data, before = stepOf(p.before), next = stepOf(p.next), chip = chipNow(now), cools = p.limit_c != null, late = p.late && cools;
    const key = JSON.stringify([campaign.id, p, before && resultOf(before), hasMac()]);
    if (card.key !== key) {
      Object.assign(card, {key, bar: null, count: make('span', 'clock-of'), words: el('p')});
      const phase = next && phasesOf(campaign).find(f => f.steps.some(s => s.id === next.id)), other = phase?.steps[0].id === next?.id;
      const now = column(`is-now${late ? ' busy' : ''}`, [icon('pause'), late ? 'Pause, longer than planned' : 'Pause'], null, card.count, card.words);
      card.bar = now.children[0].children[0];
      const done = before && column('is-done', [icon('right'), 'Just finished'], nameOf(campaign, before).name, line(before.started != null ? `In ${time(before.ended - before.started)}${energyOf(p)}.` : null), line(resultOf(before)));
      const coming = next && column('is-next', [icon('wait'), 'Next'], nameOf(campaign, next).name, line(late || p.until == null ? 'Starts by itself.' : `Starts at ${hour(p.until)}${cools ? ' if the chip is cool' : ''}.`),
        line(other && campaign.phases.length ? `First test of phase ${phase.number}.` : null), line(p.next_s ? `Takes ${about(p.next_s)}.` : null));
      $('pause').replaceChildren(make('div', `beside${before ? '' : ' two'}`, ...[done, now, coming].filter(Boolean)));
      Object.assign(card, {test: null, now: null});
      if (hasMac()) {  // each column has the place of a chart, so the bars stay on one line
        Object.assign(card, {test: traceOf('heat-test', 'The power of the Mac and the temperature of the chip in the test'), now: traceOf('heat-pause', 'The power of the Mac and the temperature of the chip in the pause')});
        now.prepend(card.now.node);
        done?.prepend(p.used ? card.test.node : make('span', 'trace-of'));
        coming?.prepend(make('span', 'trace-of'));
      }
    }
    const left = Math.max(0, Math.ceil((p.until ?? now) - now)), whole = p.until - p.since, warm = chip != null && chip >= p.limit_c;
    text(card.count, late ? warm ? `${chip.toFixed(1)} °C` : 'Waiting' : clockText(left));
    text(card.words, late ? warm ? `The next test starts below ${p.limit_c} °C.` : chip == null ? 'The next test starts when the Mac is cool and its memory is free.' : 'The next test starts when the memory is free.'
      : left ? `left of ${span(whole)}.${!cools ? '' : whole > USUAL_S + 1 ? ` The pause is longer before a new phase, and the next test starts below ${p.limit_c} °C.` : ` The next test starts below ${p.limit_c} °C.`}` : 'The next test starts now.');
    card.bar.style.transform = `scaleX(${late ? 0 : Math.min(1, (now - p.since) / Math.max(1, whole)).toFixed(4)})`;
    if (card.now) drawTraces(p, now);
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

  /* The Mac now. A row is [t, chip in C, GPU %, CPU %, wired GB, GPU in W, whole Mac in W, SSD read in MB/s, SSD write in MB/s], and a value can be null. A sensor
     with no value in all the rows is not on the page. Each one is a line with no scale: the value is beside its name. `on` is the choice of a person who chose
     nothing. A sensor with `lines` has two lines on one chart, and their names are below it. Its top is the highest value on
     the chart, when it is above `high`: a model that loads reads the SSD 100 times as fast as a test. */
  const SENSORS = [
    {id: 'temp', name: 'Temperature', full: 'Chip temperature', at: 1, unit: '°C', low: 30, high: 90, on: true},
    {id: 'power', name: 'GPU power', at: 5, unit: 'W', low: 0, high: 60, on: true},
    {id: 'use', name: 'GPU use', at: 2, unit: '%', low: 0, high: 100, on: true},
    {id: 'cpu', name: 'CPU use', at: 3, unit: '%', low: 0, high: 100, on: false},
    {id: 'ssd', name: 'SSD', full: 'SSD read and write', hint: 'The top of the chart is the highest speed in these 10 minutes, and at least 100 MB/s', unit: 'MB/s', low: 0, high: 100, on: true,
      lines: [{at: 7, word: 'Read', ink: 'var(--ink-2)'}, {at: 8, word: 'Write', ink: 'var(--second)'}]},
  ];
  for (const s of SENSORS) s.lines ??= [{at: s.at, ink: 'var(--ink-2)'}];
  const knows = (s, row) => s.lines.some(l => row[l.at] != null);
  const TOP = 6, BASE = 48, END = 5;  // in px: the highest value, the lowest one, and the room of the last dot at the right. The height is in index.html
  const chosen = Object.fromEntries(SENSORS.map(s => [s.id, s.on]));
  try { for (const [id, on] of Object.entries(JSON.parse(localStorage.getItem('sensors')) ?? {})) if (id in chosen) chosen[id] = !!on; } catch { /* the default */ }
  const macNodes = {title: null};
  function choose(id, on) {
    chosen[id] = on;
    try { localStorage.setItem('sensors', JSON.stringify(chosen)); } catch { /* this browser keeps nothing: the choice holds until the page closes */ }
    draw(true);
  }
  function buildMac() {
    for (const s of SENSORS) {
      Object.assign(s, {big: make('span', 'big'), note: el('small'), svg: svgNode(`${s.full ?? s.name} in the last 10 minutes`)});
      s.mark = markNode(s.lines[0].ink);
      s.box = make('div', `read-of of-${s.id}`, make('div', 'top-of', el('h3', {title: s.hint ?? s.full}, s.name), s.big), s.svg, s.note, s.mark.node);
      s.keys = s.lines.length > 1 ? make('p', 'keys-of', ...s.lines.map(l => { const sign = el('i'); sign.style.background = l.ink; return el('span', {}, sign, l.word); })) : null;
      if (s.keys) s.box.append(s.keys);
      s.svg.onpointermove = e => { const box = s.svg.getBoundingClientRect(); pointAt(Math.min(clock.replay ? clock.t : clock.now(), s.stop - WINDOW_S * (1 - (e.clientX - box.left) / (box.width - END))), s.mark.node); };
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
  function drawSensor(s, rows, now, stop) {
    const {at} = browse, known = rows.filter(row => knows(s, row)), last = known.at(-1), old = at == null && !!last && now - last[0] >= STALE_S, shown = row => s.lines.map(l => row[l.at] == null ? '–' : fmt(row[l.at])).join(' / ');
    const near = at == null ? last : known.reduce((a, b) => a && Math.abs(a[0] - at) <= Math.abs(b[0] - at) ? a : b, null);
    const here = near && (at == null || Math.abs(near[0] - at) < HOLE_S) ? near : null;
    s.box.classList.toggle('old', old);
    const say = here ? `${shown(here)} ${s.unit}` : '–';
    if (s.said !== say) { s.said = say; s.big.replaceChildren(...(here ? [shown(here), el('small', {}, s.unit)] : ['–'])); enter.value(s.big, at != null); }
    text(s.note, at != null ? '' : old ? `${span(now - last[0])} ago` : '');
    if (s.keys) s.keys.hidden = at != null;  // the time of the pointer has this place
    const w = s.svg.clientWidth, from = (s.stop = stop) - WINDOW_S, X = t => (t - from) / WINDOW_S * (w - END), drawn = known.filter(row => row[0] >= from);
    const high = Math.max(s.high, ...(s.lines.length > 1 ? drawn.flatMap(row => s.lines.map(l => row[l.at] ?? 0)) : [])), Y = v => BASE - Math.max(0, Math.min(1, (v - s.low) / (high - s.low))) * (BASE - TOP);
    let body = `<path d="M0 ${BASE}H${w}" stroke="var(--line)"/>`;
    for (const l of [...s.lines].reverse()) {  // the first line is above the other one
      const parts = partsOf(drawn, l.at, X, Y);
      body += `<path d="${areaOf(parts, BASE)}" fill="${l.ink}" opacity=".08"/><path class="level" d="${lineOf(parts)}" fill="none" stroke="${l.ink}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
      if (last && !old && last[l.at] != null) body += `<circle cx="${X(last[0]).toFixed(1)}" cy="${Y(last[l.at]).toFixed(1)}" r="4.5" fill="${l.ink}" stroke="var(--plane)" stroke-width="2"/>`;
    }
    s.svg.innerHTML = body;  // only numbers and the inks of SENSORS
    if (at == null || at < from || at > stop) { s.mark.node.hidden = true; return; }
    s.mark.put({x: X(at), dot: here && here[0] >= from && here[s.lines[0].at] != null && [X(here[0]), Y(here[s.lines[0].at])], words: momentOf(at), width: w});
  }
  /* The end of the 10 minutes. With a time that a person points at on the charts of the whole test, these minutes are around it. */
  const stopOf = now => browse.at != null && browse.around ? Math.min(now, browse.at + WINDOW_S / 2) : now;
  function drawMac(now) {
    if (!macNodes.title) buildMac();
    const {mac} = store.data, end = stopOf(now), rows = mac.filter(row => row[0] > end - WINDOW_S - 30 && row[0] <= end + (clock.replay || end < now ? 0 : STALE_S)), has = s => mac.some(row => knows(s, row));
    const list = SENSORS.filter(s => chosen[s.id] && has(s));
    text(macNodes.title, clock.replay || end < now ? 'The Mac' : 'The Mac now');
    text(macNodes.when, end < now ? `10 min around ${momentOf(browse.at)}` : 'Last 10 min');
    macNodes.none.hidden = list.length > 0;
    if (macNodes.list.children.length !== list.length || list.some((s, i) => macNodes.list.children[i] !== s.box)) macNodes.list.replaceChildren(...list.map(s => s.box));
    macNodes.list.classList.toggle('many', list.length === 4); macNodes.list.classList.toggle('five', list.length > 4);
    for (const s of SENSORS) {
      const last = rows.findLast(row => knows(s, row)), say = v => v == null ? '–' : fmt(s.unit === '%' ? Math.round(v) : v);
      s.box_of.checked = chosen[s.id]; s.line.classList.toggle('no', !has(s));
      text(s.state, last ? `${s.lines.map(l => say(last[l.at])).join(' / ')} ${s.unit}` : has(s) ? '' : 'No data');
    }
    const stop = Math.max(end, rows.at(-1)?.[0] ?? end);  // the clock of this device can be a little behind the newest row
    for (const s of list) drawSensor(s, rows, now, stop);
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
    $('pause').hidden = !p; $('plan').hidden = !plan; $('mac').hidden = !hasMac() || !!p;  // the pause has its own charts, and the GPU has no work
    if (p) drawPause(p, now); else card.key = null;
    if (plan) drawPlan(plan, now); else listed.key = null;
    if (hasMac() && !p) drawMac(now);
    drawPauses();
  }
  function clear() { pointAt(null); for (const id of ['pause', 'plan', 'mac', 'pauses']) $(id).hidden = true; drawn = null; }
  return {draw, clear, hasMac, stop: () => stopOf(clock.replay ? clock.t : clock.now()), title: titleOf, pause: pauseNow, lent, waits: steps => { const p = pauseNow() ?? lent(); return !!p && steps.some(s => s.id === p.next); }};
})();
