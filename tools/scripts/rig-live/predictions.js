/* How far each change of an engine moves the predictions of the model (#steps). The records come from reader.record_of with the kind
   "predictions". It uses the small functions of index.html when it draws. All the text goes in as text, never as HTML.
   A distance of 0.0019 says nothing to the reader, so each bar is a multiple of the noise: the distance that the engine has with no change. */
'use strict';
const predictions = (() => {
  const TITLE = 'How far each change moves the predictions';
  const runsOf = step => (step?.records ?? []).filter(r => r.kind === 'predictions');
  const comingOf = step => !clock.replay && step?.ended == null ? step?.progress?.names ?? [] : [];  // the script of the campaign says them (state.py part)
  const noiseOf = (runs, group) => runs.findLast(r => r.noise && r.group === group && !r.failed && r.kl > 0)?.kl ?? null;
  /* Without the noise of each group there is no scale, and the page has only the table of index.html. */
  const has = step => { const runs = runsOf(step); return runs.length ? runs.every(r => noiseOf(runs, r.group) != null) : comingOf(step).length > 0; };
  const distance = r => r.kl == null ? '' : r.kl === 0 ? '0' : r.kl < 0.00005 ? r.kl.toExponential(1) : r.kl.toFixed(4);
  const same = r => r.same == null || !r.places ? '' : `${fmt(r.same * r.places)} of ${fmt(r.places)}`;
  const many = (n, one) => `${fmt(n)} ${one}${n === 1 ? '' : 's'}`;

  /* The sides in their groups. The last run of a side counts, the noise is first, and the runs to come are in the last group. */
  function groupsOf(all, seen, coming, now) {
    const groups = new Map(all.map(r => [r.group, new Map()]));
    for (const r of seen) groups.get(r.group).set(r.side, {...r, state: r.failed || r.kl == null ? 'failed' : 'ended', times: r.failed || r.kl == null ? null : r.kl / noiseOf(all, r.group)});
    if (!groups.size) groups.set(null, new Map());
    const last = [...groups.values()].at(-1);
    for (const side of coming) if (!last.has(side)) last.set(side, {side, state: side === now ? 'running' : 'not yet', times: null});
    return [...groups].map(([name, rows]) => ({name, rows: [...rows.values()].sort((a, b) => !!b.noise - !!a.noise)}));
  }
  const over = (row, limit) => !row.noise && limit != null && row.times > limit;
  const wordsOf = row => row.state !== 'ended' ? row.state : row.kl === 0 ? 'identical' : `${row.times.toFixed(1)}×`;

  function bar(row, limit, x) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), line = limit == null ? '' : x(limit);
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', row.state !== 'ended' ? 'No result' : `${row.kl === 0 ? 'No distance' : `${wordsOf(row)} the noise`}${limit == null ? '' : `. The limit is ${limit}×`}`);
    svg.innerHTML = '<line class="zero" x1="0" x2="0" y1="0" y2="100%"/>' + (row.times ? `<rect y="9" height="16" rx="2" width="${x(row.times)}"/>` : '')
      + (line && `<line class="limit" x1="${line}" x2="${line}" y1="0" y2="100%"/>`);  // only numbers
    return svg;
  }
  const lane = (row, limit, x) => el('div', {class: `lane${row.noise ? ' noise' : ''}${over(row, limit) ? ' over' : ''}`}, el('span', {class: 'who'}, row.side ?? ''), el('span', {class: 'dots'}, bar(row, limit, x)),
    el('b', {class: {failed: 'bad', ended: null, running: 'soft', 'not yet': 'soft'}[row.state]}, wordsOf(row)), el('span', {class: 'soft'}, distance(row)), el('span', {class: 'soft'}, same(row)));

  const key = (mark, name, words) => el('div', {}, el('dt', {}, mark ? el('i', {class: mark, 'aria-hidden': 'true'}) : null, name), el('dd', {}, words));
  function keys(limit, noise, places) {
    return el('dl', {class: 'how'},
      key('moved', 'The bar is the distance', 'The mean distance between the two sets of probabilities, as a multiple of the noise. Zero is no difference at all.'),
      key('noise', 'The gray bar is the noise', `The engine with no change, in another way of working that is also right${noise ? `: “${noise}”` : ''}. Its predictions move a little too. This distance is 1×.`),
      limit == null ? null : key('rule', `The line is the limit, ${limit}×`, 'The campaign set it before the test. A bar that goes past the line moves the predictions more than the campaign accepts.'),
      key(null, 'Same first choice', `At how many of the ${places ? `${fmt(places)} ` : ''}places the most probable token is the same.`));
  }
  function verdictOf(rows, limit) {
    const all = rows.filter(r => !r.noise), count = state => all.filter(r => r.state === state).length, high = all.filter(r => over(r, limit));
    const good = count('ended') - high.length, failed = count('failed'), open = all.length - count('ended') - failed, be = n => n === 1 ? 'is' : 'are', of = n => `${fmt(n)} of ${many(all.length, 'change')}`;
    if (limit == null || !count('ended') && !failed) return null;
    const says = high.length ? [`${of(high.length)} ${be(high.length)} above the limit: ${high.map(r => r.side).join('; ')}.`] : [];
    if (failed) says.push(`${of(failed)} ${failed === 1 ? 'has' : 'have'} no result.`);
    if (!says.length) says.push(open ? `${of(good)} ended, within the limit.` : all.length === 1 ? 'The change is within the limit.' : all.length === 2 ? 'Both changes are within the limit.' : `All ${fmt(good)} changes are within the limit.`);
    else if (failed && good) says.push(open ? `${many(good, 'change')} ended within the limit.` : good === 1 ? 'The other is within the limit.' : 'The others are within the limit.');
    return el('p', {class: `found${high.length || failed ? ' over' : ''}`}, says.join(' '));
  }
  function progress(at, coming) {
    if (!coming.length || at.done >= at.of) return [];
    const words = !at.now || coming.includes(at.now) ? `Run ${fmt(at.done + 1)} of ${fmt(at.of)} is in progress${at.now ? `: ${at.now}` : ''}. It shows here when it ends.` : `In progress: ${at.now}. The other runs are compared with it.`;
    return [el('p', {class: 'sub'}, words), el('div', {class: 'runs', 'aria-hidden': 'true'}, ...coming.map((side, i) => el('i', {class: i < at.done ? 'old' : side === at.now ? 'now' : null})))];
  }

  function draw(step, t) {
    if (!has(step)) { $('steps').setAttribute('aria-label', 'Time of one writing step'); return; }  // profile.js draws the same part
    const all = runsOf(step), seen = all.filter(r => !clock.replay || r.t == null || r.t <= t), coming = comingOf(step), at = step.progress, groups = groupsOf(all, seen, coming, at?.now);
    const rows = groups.flatMap(g => g.rows), limit = all.find(r => r.limit > 0)?.limit ?? null, places = all.find(r => r.places)?.places;
    const top = Math.max(2.5, 1.25 * (limit ?? 0), ...all.filter(r => !r.failed && r.kl != null).map(r => 1.1 * r.kl / noiseOf(all, r.group))), x = v => `${(100 * v / top).toFixed(1)}%`;
    const ticks = [[0, '0'], [1, '1×'], ...(limit == null ? [] : [[limit, `limit ${limit}×`]])], ended = rows.some(r => !r.noise && r.state === 'ended');
    $('steps').hidden = false; $('steps').setAttribute('aria-label', TITLE);
    $('steps').replaceChildren(...[
      el('header', {}, el('h2', {}, TITLE)),
      el('p', {class: 'what'}, 'A token is a word or a piece of a word. Before it writes a token, the model gives a probability to each token that it knows. Each change here makes the engine calculate in another way. ',
        `This test reads one text and compares those probabilities at ${places ? fmt(places) : 'many'} places, `, el('b', {}, 'with the change and without it'), '. The closer they are, the less the change touches what the model writes.'),
      ...progress(at, coming),
      keys(limit, rows.find(r => r.noise)?.side, places),
      verdictOf(rows, limit),
      el('div', {class: 'lanes-of moves'},
        el('div', {class: 'lane names'}, el('span', {}, 'What ran'), el('span', {class: 'dots'}, 'Closer to no change is to the left'), el('span', {}, 'Against noise'), el('span', {}, 'Distance (KL)'), el('span', {}, 'Same first choice')),
        ...groups.flatMap(g => [g.name ? el('h3', {}, g.name) : null, ...g.rows.map(row => lane(row, limit, x))]).filter(Boolean),
        el('div', {class: 'lane ticks', 'aria-hidden': 'true'}, el('span'), el('span', {class: 'dots'}, ...ticks.map(([v, words]) => el('i', {style: `left:${x(v)}`, class: v === limit ? 'top' : null}, words))))),
      ended ? el('h3', {class: 'not'}, 'What these numbers do not say') : null,
      ended ? el('ul', {class: 'limits'},
        el('li', {}, 'This is not a test of quality. It says how far the predictions move, and not if the answers are better or worse.'),
        limit == null ? null : el('li', {}, 'Do not rank the changes that are within the limit. Their distances are about as small as the noise.'),
        el('li', {}, 'All the places are in one text. Another text can give other distances.')) : null,
    ].filter(Boolean));
  }
  return {draw, has, distance, same};
})();
