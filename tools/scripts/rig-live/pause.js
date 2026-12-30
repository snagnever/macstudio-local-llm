/* What the page shows when the engine shows nothing: the pause between two tests (#pause), the parts of a test on an engine with no live
   progress (#plan), and the sensors of the Mac (#mac). The data is situation.pause, step.plan and mac of reader.py.
   It uses the small functions of index.html when it draws, so index.html can come after it. All the text goes in as text. innerHTML gets only numbers. */
'use strict';
const rest = (() => {
  const WINDOW_S = 600, STALE_S = 15, HOLE_S = 20;  // the sensors come every 5 s
  const make = (tag, name, ...children) => el(tag, name ? {class: name} : {}, ...children);
  const svgNode = label => { const node = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); node.setAttribute('role', 'img'); node.setAttribute('aria-label', label); return node; };
  const time = s => s < 60 ? `${Math.max(0, Math.round(s))} s` : `${Math.floor(Math.round(s) / 60)} min${Math.round(s) % 60 ? ` ${Math.round(s) % 60} s` : ''}`;
  const about = s => `about ${time(Math.max(30, Math.round(s / 30) * 30))}`;
  const readSpeed = r => r.scenario === 'cold' && r.prompt && r.ttft_ms ? r.prompt / (r.ttft_ms / 1000) : null;
  const pauseNow = () => clock.replay ? null : store.data?.situation?.pause ?? null;
  const stepOf = id => id == null ? null : store.data.campaign.steps.find(s => s.id === id) ?? null;
  const chipNow = now => { const row = store.data.mac?.at(-1); return row && now - row[0] < STALE_S ? row[1] : null; };

  /* A part of a row: a line, a sign with a word, a name, and what is below it. */
  const column = (state, head, name, ...more) => make('div', state, make('span', 'line-of', state.includes('is-now') ? el('i') : null), make('p', 'head-of', ...head), name && el('b', {}, name), ...more);
  const line = words => words && el('p', {}, words);

  /* The pause. */
  function resultOf(s) {
    if (s.answers?.of) return `${fmt(s.answers.right)} right of ${fmt(s.answers.of)}.`;
    const rows = store.data.step?.id === s.id ? store.data.step.records.filter(r => r.kind === 'probe' && !r.failed) : [];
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

  /* The Mac now. A row is [t, chip in C, GPU %, CPU %, wired GB], and a value can be null. */
  const percent = v => `${fmt(v)}%`;
  const READS = [
    {name: 'Chip temperature', at: 1, low: 30, high: 90, show: v => `${fmt(v)} °C`},
    {name: 'GPU use', at: 2, low: 0, high: 100, show: v => v < 1 ? 'Idle' : percent(v)},
    {name: 'CPU use', at: 3, low: 0, high: 100, show: percent},
    {name: 'Memory in use', at: 4, low: 0, high: 128, show: v => `${fmt(v)} GB`},
  ];
  const macNodes = {note: null};
  function buildMac() {
    macNodes.note = el('p');
    for (const r of READS) {
      Object.assign(r, {big: make('span', 'big'), note: el('small'), svg: svgNode(`${r.name} in the last 10 minutes`)});
      r.box = make('div', 'read-of', el('h3', {}, r.name), r.big, r.note, r.svg);
    }
    $('mac').replaceChildren(make('header', '', el('h2', {}, 'The Mac now'), macNodes.note), make('div', 'four-of', ...READS.map(r => r.box)));
  }
  function noteOf(r, value, p) {
    const {mac, situation} = store.data;
    if (value == null) return '';
    if (r.at === 1) { const end = p?.before != null ? mac.findLast(row => row[0] <= p.since && row[1] != null) : null; return end ? `${r.show(end[1])} at the end of the test` : ''; }
    if (r.at === 4) return p ? value < 15 ? 'No model is loaded' : '' : situation?.key === 'load' ? 'The model is loading' : ['measure', 'no_engine'].includes(situation?.key) ? 'The model is loaded' : '';
    return p && value < 15 ? 'As it should be in a pause' : '';
  }
  /* The times with no test, from the steps of the campaign. */
  function pausesIn(from, to) {
    const ran = store.data.campaign.steps.filter(s => s.started != null && (s.ended ?? to) > from && s.started < to).sort((a, b) => a.started - b.started), out = [];
    let at = from;
    for (const s of ran) { if (s.started > at) out.push([at, s.started]); at = Math.max(at, s.ended ?? to); }
    return at < to ? [...out, [at, to]] : out;
  }
  function drawMac(p, now) {
    if (!macNodes.note) buildMac();
    const {mac} = store.data, last = mac.at(-1), old = now - last[0] >= STALE_S, from = now - WINDOW_S, rows = mac.filter(row => row[0] >= from), pauses = pausesIn(Math.max(from, mac[0][0]), now);
    text(macNodes.note, 'Last 10 minutes. Gray is a pause.');
    for (const r of READS) {
      const value = last[r.at], w = r.svg.clientWidth, h = 96, x0 = 26, base = h - 16, high = Math.max(r.high, 10 * Math.ceil(Math.max(0, ...rows.map(row => row[r.at] ?? 0)) / 10));
      const X = t => x0 + (t - from) / WINDOW_S * (w - x0 - 5), Y = v => base - (Math.max(r.low, v) - r.low) / (high - r.low) * (base - 6);
      r.box.classList.toggle('old', old);
      text(r.big, value == null ? 'Not known' : r.show(value));
      text(r.note, old ? `${span(now - last[0])} ago` : noteOf(r, value, p));
      let body = pauses.map(([a, b]) => `<rect x="${X(a).toFixed(1)}" y="6" width="${Math.max(0, X(b) - X(a)).toFixed(1)}" height="${base - 6}" fill="var(--empty)" opacity=".75"/>`).join('');
      for (const v of [r.low, high]) body += `<line x1="${x0}" x2="${w}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)"/><text x="${x0 - 6}" y="${Y(v) + 4}" text-anchor="end">${v}</text>`;
      if (r.at === 1 && Number.isFinite(p?.limit_c)) body += `<line x1="${x0}" x2="${w}" y1="${Y(p.limit_c)}" y2="${Y(p.limit_c)}" stroke="var(--ink-2)" stroke-dasharray="3 3"/><text x="${x0 + 4}" y="${Y(p.limit_c) + 13}">starts below ${p.limit_c}</text>`;
      let path = '', before = null;
      for (const row of rows) {
        if (row[r.at] == null) { before = null; continue; }
        path += `${before != null && row[0] - before < HOLE_S ? 'L' : 'M'}${X(row[0]).toFixed(1)} ${Y(row[r.at]).toFixed(1)}`;
        before = row[0];
      }
      body += `<path d="${path}" fill="none" stroke="var(--ink-2)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
      if (value != null && !old) body += `<circle cx="${X(last[0]).toFixed(1)}" cy="${Y(value).toFixed(1)}" r="4.5" fill="var(--ink)" stroke="var(--plane)" stroke-width="2"/>`;
      r.svg.innerHTML = `${body}<text x="${x0}" y="${h - 2}">10 min ago</text><text x="${w}" y="${h - 2}" text-anchor="end">now</text>`;  // only numbers
    }
  }

  const hasMac = () => !clock.replay && !!store.data?.mac?.length && !!store.data.campaign?.live;
  let drawn = null;
  function draw(force) {  // at most once in a second, or when the data is new
    const now = clock.now(), key = `${Math.floor(now)} ${store.revision} ${innerWidth}`;
    if (!force && drawn === key) return;
    drawn = key;
    const p = pauseNow(), plan = planNow();
    $('pause').hidden = !p; $('plan').hidden = !plan; $('mac').hidden = !hasMac();
    if (p) drawPause(p, now); else card.key = null;
    if (plan) drawPlan(plan, now); else listed.key = null;
    if (hasMac()) drawMac(p, now);
  }
  function clear() { for (const id of ['pause', 'plan', 'mac']) $(id).hidden = true; drawn = null; }
  return {draw, clear, hasMac, title: titleOf, pause: pauseNow, waits: steps => { const p = pauseNow(); return !!p && steps.some(s => s.id === p.next); }};
})();
