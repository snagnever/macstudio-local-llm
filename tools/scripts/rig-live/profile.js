/* The runs of decode-profile, a program of Splash (#steps): the time of each writing step, as a dot. The records come from
   reader.record_of with the kind "profile". It uses the small functions of index.html when it draws. All the text goes in as text, never as HTML.
   The reader of the page does not know the test, so the words above the dots say what a step is, what each mark is, and what the numbers do not say. */
'use strict';
const profile = (() => {
  const kept = {step: null, size: null};  // the number of tokens that the person chose, until another step is on the page
  const mean = values => values.reduce((sum, v) => sum + v, 0) / values.length;
  const many = (n, one) => `${fmt(n)} ${one}${n === 1 ? '' : 's'}`;
  const runsOf = step => (step?.records ?? []).filter(r => r.kind === 'profile');
  const has = step => runsOf(step).some(r => r.steps?.length);

  /* The sides of one number of tokens, in their groups. The reference is first, and the others keep the order of their first run. */
  function groupsOf(all, seen, size) {
    const groups = new Map();
    for (const r of all) {
      const rows = groups.get(r.group) ?? groups.set(r.group, new Map()).get(r.group);
      if (!rows.has(r.side)) rows.set(r.side, {side: r.side ?? '', reference: false, runs: [], coming: false});
      const row = rows.get(r.side);
      row.reference ||= !!r.reference;
      if (r.rows === size) { if (seen.includes(r)) row.runs.push(r); else row.coming = true; }
    }
    return [...groups].map(([name, rows]) => {
      const list = [...rows.values()].sort((a, b) => b.reference - a.reference);
      for (const row of list) {
        const good = row.runs.filter(r => !r.failed && r.wall_ms != null), known = good.filter(r => r.kept > 0);
        Object.assign(row, {good, ms: good.length ? mean(good.map(r => r.wall_ms)) : null, tps: known.length && known.length === good.length ? 1000 * mean(known.map(r => r.kept)) / mean(known.map(r => r.wall_ms)) : null});
      }
      const base = list.find(row => row.reference)?.ms ?? null;
      for (const row of list) row.change = row.reference || base == null || row.ms == null ? null : row.ms / base - 1;
      return {name, rows: list};
    });
  }
  /* The scale has the dots of all the runs of this size, so a recording does not change it while it plays. */
  function scaleOf(runs) {
    const values = runs.filter(r => !r.failed).flatMap(r => [...(r.steps ?? []), r.wall_ms]).filter(v => v != null);
    if (!values.length) return null;
    const low = Math.min(...values), high = Math.max(...values), every = [.1, .2, .5, 1, 2, 5, 10, 20, 50, 100, 200, 500].find(n => (high - low) / n <= 5) ?? 1000;
    const from = Math.floor(low / every) * every, to = Math.max(from + every, Math.ceil(high / every) * every), ticks = [];
    for (let v = from; v <= to + every / 2; v += every) ticks.push(+v.toFixed(1));
    return {from, ticks, x: v => 100 * (v - from) / (to - from)};
  }
  const percent = change => { const n = Math.abs(100 * change).toFixed(1); return n === '0.0' ? '0.0%' : `${change < 0 ? '−' : '+'}${n}%`; };

  function dots(row, scale) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), steps = row.good.flatMap(r => r.steps ?? []);
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', steps.length ? `${many(steps.length, 'step')}, from ${Math.min(...steps).toFixed(2)} to ${Math.max(...steps).toFixed(2)} ms` : 'No result yet');
    const at = v => `${scale.x(v).toFixed(2)}%`;
    svg.innerHTML = scale.ticks.map(v => `<line x1="${at(v)}" x2="${at(v)}" y1="0" y2="100%" stroke="var(--line)"/>`).join('')
      + steps.map((v, i) => `<circle cx="${at(v)}" cy="${8 + i * 7 % 19}" r="3"/>`).join('')
      + (row.ms == null ? '' : `<line class="mean" x1="${at(row.ms)}" x2="${at(row.ms)}" y1="3" y2="31"/>`);  // only numbers
    return svg;
  }
  function rowNode(row, scale, compared) {
    const words = row.good.length ? null : row.runs.length ? 'failed' : row.coming ? 'not yet' : 'no run';
    return el('div', {class: `step-row${row.reference ? ' reference' : ''}`}, el('span', {class: 'who'}, row.side), el('span', {class: 'dots'}, dots(row, scale)),
      el('b', {class: words === 'failed' ? 'bad' : null}, words ?? `${row.ms.toFixed(2)} ms`),
      ...(compared ? [el('span', {class: 'change'}, row.reference ? 'reference' : row.change == null ? '' : percent(row.change))] : []),
      el('span', {class: 'tps'}, row.tps == null ? '' : `${fmt(row.tps)} tokens/s`));
  }

  /* What a step does. With fixed rows, Splash checks the next token and its guesses of the tokens after it, at the same time. */
  function whatOf(size) {
    const does = size > 1 ? `In each step of this test, the model checks ${fmt(size)} tokens at the same time: the next one, and ${size === 2 ? '1 guess of the one after it' : `${fmt(size - 1)} guesses of the ones after it`}. Only the right guesses stay in the text.`
      : 'In each step of this test, the model writes 1 token, with no guess.';
    return ['A token is a word or a piece of a word. The model writes its answer in small steps. ', does, ' This test measures ', el('b', {}, 'how long one step takes'), '. When the same step takes less time, the answer comes faster.'];
  }
  const key = (mark, name, words) => el('div', {}, el('dt', {}, el('i', {class: mark, 'aria-hidden': 'true'}), name), el('dd', {}, words));
  function keys(good, compared, size) {
    const steps = [...new Set(good.map(r => r.steps?.length).filter(Boolean))], context = [...new Set(good.map(r => r.context).filter(Boolean))], kept = good.map(r => r.kept).filter(Boolean);
    const low = Math.min(...kept).toFixed(2), high = Math.max(...kept).toFixed(2);
    return el('dl', {class: 'how'},
      key('dot', 'A dot is one step', `The time that the GPU took for it.${steps.length === 1 ? ` Each run has ${many(steps[0], 'step')}` : ' Each run has many steps'}${context.length === 1 ? `, after the model read a prompt of ${fmt(context[0])} tokens.` : '.'}`),
      key('mean', 'The black line is the mean', 'It is the number in the column “Mean time”: the mean time of a step, in milliseconds (ms). 1,000 ms are 1 second.'),
      compared ? key('change', 'The change', 'The mean time against the row “reference”. Minus is less time, so it is faster. Plus is slower.') : null,
      kept.length ? key('tps', 'Tokens each second', size > 1 ? `The same result as a speed. A step kept ${low === high ? low : `${low} to ${high}`} tokens on average, because some guesses are wrong.` : 'The same result as a speed, with 1 token in each step.') : null);
  }
  function limits(groups, scale, missing) {
    const runs = groups.flatMap(g => g.rows).map(row => row.good.length).filter(Boolean), one = Math.max(...runs) === 1;
    return el('ul', {class: 'limits'},
      missing ? el('li', {}, `The row “reference” has no result with ${many(missing, 'token')} in each step, so there is no change to show.`) : null,
      el('li', {}, one ? 'Each row has only one run. The dots show how much the steps of one run differ. They do not show how much two runs of the same setup differ, so a small change can be chance.'
        : `Each row has ${Math.min(...runs) === Math.max(...runs) ? fmt(runs[0]) : `${fmt(Math.min(...runs))} to ${fmt(Math.max(...runs))}`} runs. Its dots are the steps of all of them, and its mean is the mean of the runs.`),
      el('li', {}, 'This is not the speed of a real answer. The number of tokens in each step is fixed here. In normal use, the engine chooses it for each step.'),
      el('li', {}, `The scale starts at ${scale.ticks[0]} ms and not at zero, so the distance between two rows looks larger than it is. Use the numbers to compare.`));
  }

  function progress(step, ended) {  // the script of the campaign says which run is in progress (state.py part). Without it, the page counts the runs that ended
    const at = step.progress;
    if (clock.replay || step.ended != null) return [];
    if (!at || at.done >= at.of) return [el('p', {class: 'sub'}, `${many(ended, 'run')} ended so far. A run shows here when it ends.`)];
    return [el('p', {class: 'sub'}, `Run ${fmt(at.done + 1)} of ${fmt(at.of)} is in progress${at.now ? `: ${at.now}` : ''}. It shows here when it ends.`),
      el('div', {class: 'runs', 'aria-hidden': 'true'}, ...Array.from({length: Math.min(at.of, 120)}, (_, i) => el('i', {class: i < at.done ? 'old' : i === at.done ? 'now' : null})))];
  }

  function draw(step, t) {
    const box = $('steps'), all = runsOf(step), seen = all.filter(r => !clock.replay || r.t == null || r.t <= t);
    box.hidden = !has(step);  // a file with no time of the steps has only the table of index.html
    if (box.hidden) return;
    const id = `${step.id} ${step.started}`, sizes = [...new Set(all.map(r => r.rows))].filter(Boolean).sort((a, b) => a - b);
    if (kept.step !== id) Object.assign(kept, {step: id, size: null});
    const size = sizes.includes(kept.size) ? kept.size : all[0].rows ?? sizes[0], groups = groupsOf(all, seen, size), scale = scaleOf(all.filter(r => r.rows === size));
    const good = groups.flatMap(g => g.rows.flatMap(row => row.good)), compared = groups.some(g => g.rows.some(row => row.change != null)), missing = groups.some(g => g.rows.some(row => row.reference && row.ms == null) && g.rows.some(row => row.ms != null));
    const buttons = sizes.map(n => { const button = el('button', {type: 'button', 'aria-pressed': n === size}, many(n, 'token')); button.onclick = () => { kept.size = n; draw(step, clock.t); $('steps').querySelector('[aria-pressed=true]')?.focus(); }; return button; });
    box.replaceChildren(...[
      el('header', {}, el('h2', {}, 'Time of one writing step'), sizes.length > 1 ? el('div', {class: 'filter', role: 'group', 'aria-label': 'Tokens in each step'}, el('span', {class: 'sub'}, 'Tokens in each step:'), ...buttons) : null),
      el('p', {class: 'what'}, ...whatOf(size)),
 ...progress(step, all.length),
      good.length ? keys(good, compared, size) : null,
      scale && el('div', {class: `step-rows${compared ? '' : ' alone'}`},
        el('div', {class: 'step-row names'}, el('span', {}, 'What ran'), el('span', {class: 'dots'}, 'Less time is to the left'), el('span', {}, 'Mean time'),
          ...(compared ? [el('span', {}, 'Change')] : []), el('span', {class: 'tps'}, good.some(r => r.kept) ? 'As a speed' : '')),
        ...groups.flatMap(g => [g.name ? el('h3', {}, g.name) : null, ...g.rows.map(row => rowNode(row, scale, compared))]).filter(Boolean),
        el('div', {class: 'step-row ticks', 'aria-hidden': 'true'}, el('span'), el('span', {class: 'dots'}, ...scale.ticks.map(v => el('i', {style: `left:${scale.x(v).toFixed(2)}%`}, `${v} ms`))))),
      good.length ? el('h3', {class: 'not'}, 'What these numbers do not say') : null, good.length ? limits(groups, scale, missing && size) : null,
    ].filter(Boolean));
  }
  return {draw, has, runsOf};
})();
