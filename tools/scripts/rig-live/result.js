/* The result of the campaign (#result): the conclusion, the numbers of the models side by side, and the charts of a campaign that ended.
   The service calculates every ratio, interval and p-value (reader.usage and reader.comparisons). This file only draws them.
   It uses the small functions of index.html when it draws, so index.html can come after it. All the text goes in as text, never as HTML. */
'use strict';
const outcome = (() => {
  const LONGEST = 2.5;   // the ratio that fills the axis of the table
  const SQUARES = 250;   // squares in one drawing of the questions
  const kept = {key: null, test: null, deep: null};  // what a new drawing keeps: the test of the charts, and if the technical part is open
  const READS = {'likely real': 'Likely a real difference', 'within noise': 'Statistical tie', 'not enough data': 'Not enough data', 'not measured': 'Chance not measured', mixed: 'The rounds do not agree'};
  const CLOSE = {'not enough data': 'Not enough data', 'not measured': 'Chance not measured', mixed: 'The rounds do not agree'};
  const chance = p => p < 0.001 ? 'p < 0.001' : `p = ${p.toFixed(p < 0.1 ? 3 : 2).replace(/\.?0+$/, '')}`;
  const count = n => n.toLocaleString('en-US', {maximumFractionDigits: 1});
  const plural = (n, word) => `${fmt(n)} ${word}${n === 1 ? '' : 's'}`;
  const and = words => words.length < 3 ? words.join(' and ') : `${words.slice(0, -1).join(', ')} and ${words.at(-1)}`;

  /* The numbers of a model in a test. `up`: more is better. `none`: the words when the model does not have it.
     `asked`: the row is in the table also when no model has the measure. An older service does not send it. */
  const {each} = cost;
  const hundred = (m, t, key) => { const one = each(m, t, key); return one == null ? null : 100 * one; };
  const WRONG_TOO = 'also counts the wrong answers';
  const MEASURES = {
    right: {name: 'Right answers', up: true, word: 'more', of: m => m.right, show: count, note: roundsOf},
    written: {name: 'Tokens for each answer', word: 'fewer', of: m => m.written, show: n => fmt(n)},
    thinking: {name: 'of which thinking', long: 'Thinking tokens for each answer', word: 'fewer', of: m => m.thinking, show: n => fmt(n), note: m => m.written ? shareOf(m.thinking / m.written) : null},
    time_s: {name: 'Time for each answer', word: 'faster', of: m => m.time_s, show: s => long(s)},
    tps: {name: 'Average speed', up: true, word: 'faster', of: m => m.tps, show: n => `${fmt(n)} tokens/s`, none: 'Not measured'},
    written_right: {name: 'Tokens for each right answer', hint: WRONG_TOO, word: 'fewer', of: (m, t) => each(m, t, 'written'), show: n => fmt(n)},
    time_right: {name: 'Time for each right answer', hint: WRONG_TOO, word: 'faster', of: (m, t) => each(m, t, 'time_s'), show: s => long(s)},
    energy_right: {name: 'Energy for 100 right answers', hint: WRONG_TOO, word: 'less', of: (m, t) => hundred(m, t, 'energy'), show: wh => cost.watts(wh), note: (m, t) => { const usd = cost.power(hundred(m, t, 'energy'), store.data.campaign); return usd == null ? null : cost.dollars(usd); },
      asked: m => m.energy !== undefined, none: m => m.waits ? 'At the end of the test' : m.energy != null && m.right === 0 ? 'No right answers' : 'Not measured'},
    api_right: {name: 'API price for 100 right answers', hint: WRONG_TOO, word: 'less', of: (m, t) => hundred(m, t, 'api'), show: (usd, m) => cost.marked(usd, m.price), note: m => cost.source(m.price),
      none: m => !m.price ? 'No price' : m.api != null && m.right === 0 ? 'No right answers' : 'Not measured'},
  };
  const measured = tests => tests.some(t => t.models.some(m => m.energy != null));
  const shareOf = part => part >= 0.995 && part < 1 ? 'more than 99%' : `${Math.round(100 * part)}%`;
  function roundsOf({rounds, of}) {  // "88 and 91 of 100"
    if (rounds.length < 2) return `of ${fmt(of)}`;
    return rounds.every(r => r.of === rounds[0].of) ? `${and(rounds.map(r => fmt(r.right)))} of ${fmt(rounds[0].of)}` : and(rounds.map(r => `${fmt(r.right)} of ${fmt(r.of)}`));
  }

  /* The tests of the campaign: {name, what, models, common, compared}. `compared` has the comparison of each model with the first one. A
     record of an older test can have a grade and no tokens, and then the test comes from its comparison. */
  const started = c => (c?.comparisons ?? []).filter(x => x.rounds.some(r => r.of));
  function testsOf(c) {
    const free = new Set(started(c)), named = (step, what) => { const [name, size] = partsOf(nameOf(c, c.steps.find(s => s.id === step)).phase); return {name, size, ...what}; };
    const tests = (c.usage ?? []).map(u => {
      const compared = u.models.map((m, i) => i ? [...free].find(x => x.test === u.test && x.sides[0].step === u.models[0].step && x.sides[1].step === m.step) : null);
      for (const x of compared) free.delete(x);
      return named(u.models[0].step, {...u, compared});
    });
    for (const x of free) {
      const models = x.sides.map(({model, step, effort}, at) => {
        const rounds = [...x.rounds.map(r => ({right: r.right[at], of: r.of})), ...x.more.filter(m => m.side === at).map(m => ({right: m.right, of: m.done}))], same = x.rounds.map(r => r.right[at]);
        return {model, step, effort, rounds, right: same.reduce((a, b) => a + b, 0) / same.length, of: x.rounds[0].of};
      });
      tests.push(named(x.sides[0].step, {test: x.test, common: x.rounds[0].of, all: x.rounds.every(r => r.of === x.of), models, compared: [null, x]}));
    }
    return tests;
  }
  /* The models of the tests: {name, quant, says, short, effort, color}. `short` is for the charts, and only when it is clear which model it is. */
  function modelsIn(c, tests) {
    const all = tests.flatMap(t => t.models), ids = modelsOf(c).filter(id => all.some(m => m.model === id)), sides = ids.map(id => sideOf(c, all.find(m => m.model === id)));
    const says = sides.map(s => inSentence(s, sides)), few = says.map(name => name.split(' ')[0].replace(/-\d.*$/, '')), clear = new Set(few).size === few.length;
    return new Map(ids.map((id, i) => [id, {...sides[i], says: says[i], short: clear ? few[i] : says[i], color: colorOf(c, id), effort: all.find(m => m.model === id && m.effort)?.effort ?? packOf(c, id)?.effort ?? 'not recorded'}]));
  }
  const readsOf = compared => { const words = new Set(compared.rounds.map(r => r.reads)); return words.size === 1 ? [...words][0] : 'mixed'; };

  /* How the model at `at` compares with the first model in one measure. The right answers have the exact McNemar test, and the others have the
     95% interval of their ratio. */
  function leadOf(t, at, key) {
    const {of, up, word} = MEASURES[key], values = [t.models[0], t.models[at]].map(m => of(m, t));
    if (values.some(v => v == null)) return null;
    if (key === 'api_right' && cost.reference(t.models[0].price, t.models[at].price)) return {only: true, real: false, best: 0, says: cost.REFERENCE};
    const found = t.models[at].ratios?.[key], ratio = found?.ratio ?? values[1] / values[0], most = Math.max(ratio, 1 / ratio);
    const reads = key === 'right' ? t.compared[at] ? readsOf(t.compared[at]) : 'not measured' : found?.reads ?? 'not measured', real = reads === 'likely real' && values[0] !== values[1];
    const percent = 100 * (up || word === 'faster' ? most - 1 : 1 - 1 / most);
    const size = !Number.isFinite(most) ? count(Math.abs(values[1] - values[0])) : most < 1.1 || word === 'less' ? `${Math.max(1, Math.round(percent))}%` : `${most.toFixed(1)}×`;
    return {ratio, most, real, low: found?.low, high: found?.high, best: (values[1] > values[0]) === !!up ? at : 0, says: real ? `${size} ${word}` : CLOSE[reads] ?? 'Statistical tie'};
  }

  /* Words near the pointer. */
  function tip(node, words) {
    node.onpointermove = e => {
      const box = $('tip');
      box.hidden = false; box.classList.add('wide');
      text(box, typeof words === 'function' ? words(e) : words);
      box.style.left = `${Math.max(8, Math.min(e.clientX + 14, innerWidth - box.offsetWidth - 8))}px`;
      box.style.top = `${e.clientY + 18 + box.offsetHeight > innerHeight ? e.clientY - box.offsetHeight - 12 : e.clientY + 18}px`;
    };
    node.onpointerleave = () => { hideTip(); $('tip').classList.remove('wide'); };
    return node;
  }

  /* The conclusion of the campaign, in the words of its `plain_result`. It is the first thing of the result. */
  const conclusion = ({answer, conditions, tests}) => el('div', {class: 'conclusion'}, el('h3', {}, 'Conclusion'), el('p', {}, answer), conditions && !tests?.length ? el('small', {}, conditions) : null);
  /* The numbers of a campaign (`plain_result`): its sides can be other things than models, such as two versions of an engine. */
  function namedColors(c, tests) {
    const names = [...new Set(tests.flatMap(t => Object.keys(t.sides)))], models = modelsOf(c).map(model => { const {name, quant} = sideOf(c, {model}); return [name, `${name} ${quant}`]; });
    const places = names.map(name => models.findIndex(m => m.includes(name))), known = places.every(at => at >= 0) && new Set(places).size === names.length;
    return new Map(names.map((name, i) => [name, sideColor(known ? places[i] : i)]));
  }
  const pairLine = (name, value, most, words, timed, color) => el('div', {class: `pair${timed ? ' time' : ''}`, style: color}, el('span', {}, name),
    el('span', {class: 'rail', 'aria-hidden': 'true'}, el('i', {style: `width:${100 * value / most}%`})), el('span', {class: 'n'}, el('b', {}, String(value)), ` ${words}`));
  const testBox = ({name, what, reads, lines = [], why}) => el('div', {class: `test${reads ? '' : ' wait'}`}, el('header', {}, el('b', {}, ...titled(name)), el('span', {class: 'is'}, what),
    el('span', {class: `reads${reads ? ' tag' : ''}${reads === 'likely real' ? ' real' : ''}`}, READS[reads] ?? 'Not started')), ...lines, why && el('p', {class: 'why'}, why));
  function inWords(c, result) {
    const colors = namedColors(c, result.tests);
    return el('div', {class: 'compare'}, ...result.tests.map(t => {
      const sides = Object.entries(t.sides), most = t.of ?? Math.max(...sides.map(x => x[1]));
      return testBox({...t, lines: sides.map(([name, n]) => pairLine(name, n, most, t.of ? `of ${fmt(t.of)} right` : t.unit, !t.of, colors.get(name)))});
    }));
  }

  /* The quick summary has these questions for each test: which model has more right answers, which one writes faster, which one answers in
     less time, and which one costs less. A tile has the name of the better model, how much better it is, and a bar for each model. */
  const sizeOf = t => [t.size, t.models.some(m => m.rounds.length > 1) ? t.models.every(m => m.rounds.length === t.models[0].rounds.length) ? `done ${t.models[0].rounds.length === 2 ? 'twice' : `${t.models[0].rounds.length} times`}` : '' : ''].filter(Boolean).join(', ');
  const COSTS = {energy_right: ['energy_right', 'Energy for 100 right answers', says => `uses ${says}`], api_right: ['api_right', 'API price for 100 right answers', says => `costs ${says}`]};
  const TILES = [['right', 'Quality', says => `${says} right answers`], ['tps', 'Speed', says => `writes ${says}`], ['time_s', 'Time', says => `answers ${says}`]];
  function tile(t, [key, title, words], models) {
    const {of, up, show, none} = MEASURES[key], values = t.models.map(m => of(m, t)), most = Math.max(...values.filter(v => v != null));
    const order = values.map((v, i) => i).filter(i => values[i] != null).sort((a, b) => (values[b] - values[a]) * (up ? 1 : -1)), lead = values[0] == null || order.length < 2 ? null : leadOf(t, order[0] || order[1], key);
    const usd = t.models.map(m => MEASURES.api_right.of(m, t)), also = key === 'energy_right' && lead && usd.every(v => v != null) ? el('p', {class: 'also'}, `API price: ${and(t.models.map((m, i) => cost.marked(usd[i], m.price)))}. For reference only.`) : null;
    const best = lead?.real ? models.get(t.models[lead.best].model) : null;
    return el('div', {class: 'tile'}, el('h4', {}, title), el('p', {class: `lead${best ? '' : ' no'}`}, ...(best ? dotOf(best, best.short) : [lead?.says ?? 'Not measured'])),
      el('span', {class: 'ahead'}, best ? words(lead.says) : ''),
      el('div', {class: 'sizes'}, ...t.models.flatMap((m, i) => [el('span', {style: models.get(m.model).color, 'aria-hidden': 'true'}, values[i] ? el('i', {style: `width:${100 * values[i] / most}%`}) : null),
        el('b', {title: models.get(m.model).says}, el('span', {class: 'unseen'}, `${models.get(m.model).short} `), values[i] == null ? typeof none === 'function' ? none(m) : 'Not recorded' : `${show(values[i], m)}${key === 'right' ? ` of ${fmt(m.of)}` : key === 'energy_right' && MEASURES[key].note(m, t) ? `, ${MEASURES[key].note(m, t)}` : ''}`)]), also));
  }
  const testHead = t => [...titled(t.name), el('span', {}, sizeOf(t))];
  function glance(tests, models) {
    const pairs = tests.filter(t => t.models.length > 1), shown = TILES.filter(([key]) => pairs.some(t => t.models.filter(m => MEASURES[key].of(m, t) != null).length > 1));  // a measure that no test has gets no tile
    const costs = pairs.map(cost.kindOf), other = costs.find(Boolean), last = i => other ? [COSTS[costs[i] ?? other]] : [];  // the place of the cost stays too
    return [el('div', {class: 'whos'}, ...[...models.values()].map(m => el('span', {style: m.color}, el('i', {'aria-hidden': 'true'}), m.name, el('small', {}, m.quant)))),
      ...pairs.map((t, i) => el('div', {class: 'glance'}, el('h3', {}, ...testHead(t)), el('div', {class: `tiles${shown.length + last(i).length > 3 ? ' four' : ''}`}, ...[...shown, ...last(i)].map(one => tile(t, one, models)))))];
  }

  /* The table: the first model at the left, another one at the right, and between them an axis whose bar grows to the side of the better one. */
  const cell = (m, t, key, side) => {
    const {of, show, note, none} = MEASURES[key], value = m && of(m, t);
    return el('td', {class: side}, ...(value == null ? [el('small', {}, !m ? key === 'right' ? 'Not done' : '' : (typeof none === 'function' ? none(m) : none) ?? 'Not recorded')] : [el('b', {}, show(value, m)), note && el('small', {}, note(m, t))]));
  };
  const rowHead = key => el('th', {scope: 'row'}, MEASURES[key].name, MEASURES[key].hint && el('small', {}, MEASURES[key].hint));
  const measuresOf = (t, some = t.models) => Object.keys(MEASURES).filter(key => some.some(m => m && (MEASURES[key].of(m, t) != null || MEASURES[key].asked?.(m))));
  function rowOf(t, key, pair, models) {
    const [a, b] = pair.map(id => t.models.find(m => m.model === id)), lead = a && b ? leadOf(t, t.models.indexOf(b), key) : null, winner = lead && models.get(t.models[lead.best].model);
    const bars = lead && !lead.only, width = bars ? Math.max(0.7, 50 * Math.min(1, Math.log(lead.most) / Math.log(LONGEST))) || 0.7 : 0, [first, second] = pair.map(id => models.get(id).short);
    const bar = !bars ? null : el('i', {class: `${lead.best ? 'after' : 'before'}${lead.real ? '' : ' no'}`, style: `${winner.color};width:${width}%`});
    const axis = el('td', {class: 'axis', 'aria-hidden': 'true'}, el('div', {}, bar));
    if (lead && Number.isFinite(lead.ratio)) tip(axis, `${second} has ${lead.ratio.toFixed(2)} times the value of ${first}.${lead.low == null ? '' : ` 95% interval: ${lead.low.toFixed(2)} to ${lead.high.toFixed(2)}.`}`);
    return el('tr', {class: {right: 'big', thinking: 'inner'}[key]}, rowHead(key), cell(a, t, key, 'before'), axis, cell(b, t, key, 'after'),
      el('td', {class: `says${lead?.real ? '' : ' no'}`}, lead && el('b', {}, lead.says), lead?.real ? el('small', {}, `with ${winner.short}`) : null));
  }
  const soFar = t => t.all ? '' : `so far, on the ${plural(t.common, t.unit ?? 'question')} that every model answered`;
  function duel(tests, pair, models) {
    const head = (id, side) => { const m = models.get(id); return el('th', {class: side, scope: 'col', style: m.color}, el('span', {}, m.name), el('small', {}, [m.quant, `effort ${m.effort}`].filter(Boolean).join(', '))); };
    return el('table', {class: 'duel'}, el('colgroup', {}, ...['name', 'value', 'middle', 'value', 'says'].map(name => el('col', {class: name}))),
      el('thead', {}, el('tr', {}, el('td'), head(pair[0], 'before'), el('th', {class: 'axis', scope: 'col'}, el('small', {}, '← better | better →')), head(pair[1], 'after'), el('th', {class: 'says', scope: 'col'}, 'Difference'))),
      ...tests.map(t => el('tbody', {}, el('tr', {class: 'test-of'}, el('td', {colspan: 5}, el('b', {}, ...titled(t.name)), el('span', {}, [sizeOf(t), soFar(t)].filter(Boolean).join(', ')))),
        ...measuresOf(t, t.models.filter(m => pair.includes(m.model))).map(key => rowOf(t, key, pair, models)))));
  }
  const plain = (heads, ...rows) => el('div', {class: 'wide-table'}, el('table', {class: 'plain'}, el('thead', {}, el('tr', {}, ...heads.map(h => typeof h === 'object' ? h : el('th', {scope: 'col'}, h)))), el('tbody', {}, ...rows.flat().filter(Boolean))));
  const line = (first, ...cells) => el('tr', {}, el('th', {scope: 'row'}, ...[first].flat()), ...cells.map(c => typeof c === 'object' ? c : el('td', {}, c)));
  const over = (words, n) => el('tr', {class: 'over'}, el('td', {colspan: n}, words));
  const dotOf = (m, words) => [el('i', {class: 'dot', style: m.color, 'aria-hidden': 'true'}), words];
  /* A model alone has no other side: a column for each test. */
  function alone(tests, models) {
    const keys = Object.keys(MEASURES).filter(key => tests.some(t => measuresOf(t).includes(key)));
    return plain([models.size === 1 ? [...models.values()][0].says : 'Test', ...tests.map(t => el('th', {scope: 'col'}, t.name, el('small', {}, [models.size === 1 ? '' : models.get(t.models[0].model).says, sizeOf(t), soFar(t)].filter(Boolean).join(', '))))],
      keys.map(key => el('tr', {}, rowHead(key), ...tests.map(t => cell(t.models[0], t, key, null)))));
  }
  function tables(tests, models) {
    const pairs = new Map(), left = [];
    for (const t of tests) for (const m of t.models.slice(1)) { const ids = [t.models[0].model, m.model], key = ids.join('\n'); if (!pairs.has(key)) pairs.set(key, {ids, tests: []}); pairs.get(key).tests.push(t); }
    for (const t of tests.filter(t => t.models.length === 1)) ([...pairs.values()].find(p => p.ids.includes(t.models[0].model))?.tests ?? left).push(t);
    return [...[...pairs.values()].map(p => duel(p.tests, p.ids, models)), left.length ? alone(left, models) : null].filter(Boolean);
  }

  /* The charts. A point of an answer is [tokens, seconds, right, Wh, US$], from the first round of its model. */
  const svg = (tag, attributes = {}, ...children) => { const node = document.createElementNS('http://www.w3.org/2000/svg', tag); for (const [k, v] of Object.entries(attributes)) if (v != null) node.setAttribute(k, v); node.append(...children); return node; };
  const canvas = (w, h, says) => svg('svg', {class: 'chart-of', viewBox: `0 0 ${w} ${h}`, role: 'img', 'aria-label': says});
  const gridLine = (x1, y1, x2, y2) => svg('line', {class: 'grid', x1, y1, x2, y2});
  const label = (x, y, words, anchor = 'start', kind = null) => svg('text', {x, y, 'text-anchor': anchor, class: kind}, words);
  const figure = (title, about, wide, ...children) => el('div', {class: `fig${wide ? ' wide' : ''}`}, el('h4', {}, title), about && el('p', {}, about), ...children);
  const legend = (...items) => el('div', {class: 'legend'}, ...items.map(([style, words, open]) => el('span', {}, el('i', {style, class: open ? 'open' : null, 'aria-hidden': 'true'}), words)));
  const answersOf = t => t.models.map(m => (m.points ?? []).filter(p => p[0] > 0 && p[1] > 0));
  const drawable = t => answersOf(t).some(rows => rows.length > 1);
  const median = values => { const all = [...values].sort((a, b) => a - b); return (all[(all.length - 1) >> 1] + all[all.length >> 1]) / 2; };
  const logScale = (low, high, from, to) => { const a = Math.log(low), b = Math.log(high); return v => from + (to - from) * (Math.log(v) - a) / (b - a); };

  /* The names at the ends of the lines, with a space between them. */
  function apart(ends) {
    ends.sort((a, b) => a.y - b.y).forEach((one, k) => { if (k) one.y = Math.max(one.y, ends[k - 1].y + 15); });
    return ends;
  }
  const pen = {svg, canvas, gridLine, label, figure, apart, tip};
  function squares(compared, names, wide = false) {
    const [first] = compared.rounds, both = first.right[0] - first.only[0], per = Math.ceil(first.of / SQUARES), groups = [['both', 'Both right', both], ['first', `Only ${names[0].short}`, first.only[0]], ['second', `Only ${names[1].short}`, first.only[1]], ['neither', 'Neither', first.of - both - first.only[0] - first.only[1]]];
    const colors = names.map((m, i) => m.color.replace('--side', `--side-${'ab'[i]}`)).join(';');
    return figure('The same questions, side by side', `Each square is ${per === 1 ? 'one question' : `${fmt(per)} questions`}. ${plural(first.only[0] + first.only[1], 'question')} ${first.only[0] + first.only[1] === 1 ? 'separates' : 'separate'} the two models (${chance(first.p)}).${compared.rounds.length > 1 ? ' This is round 1.' : ''}`, wide,
      el('div', {class: 'squares', style: colors}, ...groups.map(([kind, words, n]) => el('div', {}, el('div', {class: 'grid-of', 'aria-hidden': 'true'}, ...Array.from({length: n && Math.max(1, Math.round(n / per))}, () => el('i', {class: kind}))), el('b', {}, fmt(n)), el('small', {}, words)))));
  }
  function limitChart(t, names) {
    const series = answersOf(t).map(rows => rows.filter(p => p[2]).map(p => p[1]).sort((a, b) => a - b)), top = Math.max(...answersOf(t).map(rows => rows.length)), longest = Math.max(1, ...series.flat());
    const unit = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600].find(n => longest / n <= 5) ?? nice(longest / 4), end = Math.ceil(longest / unit) * unit, minutes = end > 120;
    const W = 520, H = 250, left = 34, right = 34 + 7.2 * Math.max(...names.map(m => m.short.length)), base = H - 28, X = s => left + (W - left - right) * s / end, Y = n => base - (base - 10) * n / top;
    const at = (i, s) => series[i].filter(one => one <= s).length, chart = canvas(W, H, `Right answers against the time limit of each question. ${names.map((m, i) => `${m.short}: ${series[i].length}`).join(', ')}.`);
    for (const share of [0, .25, .5, .75, 1]) { const n = Math.round(share * top); chart.append(gridLine(left, Y(n), W - right, Y(n)), label(left - 7, Y(n) + 4, fmt(n), 'end')); }
    for (let s = 0; s <= end; s += unit) chart.append(label(X(s), H - 8, `${+(s / (minutes ? 60 : 1)).toFixed(1)}${s === end ? minutes ? ' min' : ' s' : ''}`, 'middle'));
    for (const {i, y} of apart(names.map((m, i) => ({i, y: Y(series[i].length) + 4})))) {
      let path = `M${X(0)},${Y(0)}`;
      series[i].forEach((s, n) => { path += `H${X(s).toFixed(1)}V${Y(n + 1).toFixed(1)}`; });
      chart.append(svg('g', {style: names[i].color}, svg('path', {d: `${path}H${X(end)}`, fill: 'none', stroke: 'var(--side)', 'stroke-width': 2.5, 'stroke-linejoin': 'round'}), svg('circle', {cx: X(end), cy: Y(series[i].length), r: 4.5, fill: 'var(--side)'})),
        label(W - right + 10, y, `${fmt(series[i].length)} ${names[i].short}`, 'start', 'name'));
    }
    const hair = gridLine(0, 10, 0, base); hair.setAttribute('visibility', 'hidden'); hair.setAttribute('class', 'hair'); chart.append(hair);
    tip(chart, e => {
      const box = chart.getBoundingClientRect(), s = Math.max(0, Math.min(end, ((e.clientX - box.left) * W / box.width - left) / (W - left - right) * end));
      for (const [k, v] of [['visibility', 'visible'], ['x1', X(s)], ['x2', X(s)]]) hair.setAttribute(k, v);
      return `With a limit of ${long(s)}: ${names.map((m, i) => `${m.short} ${fmt(at(i, s))}`).join(', ')} right`;
    });
    return figure('Right answers with a time limit', `How many answers are right and ready, if each question has only this time.${turnOf(series, names, at)}`, false, chart);
  }
  /* The moment when the model that has more right answers at the end takes the lead. A lead of one or two answers before it is not in the words. */
  function turnOf(series, names, at) {
    if (series.length !== 2 || series[0].length === series[1].length) return '';
    const best = series[0].length > series[1].length ? 0 : 1, times = series.flat().sort((a, b) => a - b), lead = s => at(1 - best, s) - at(best, s);
    if (!times.some(s => lead(s) > 2)) return '';
    return ` ${names[1 - best].short} is ahead until about ${long(times.findLast(s => lead(s) > 0))}, and then ${names[best].short} is.`;
  }
  const TICKS = [10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000, 100000, 200000];
  function lengthChart(t, names) {
    const rows = answersOf(t), all = rows.flat().map(p => p[0]), low = Math.min(...all) * .9, high = Math.max(...all) * 1.08, left = 20 + 7.2 * Math.max(...names.map(m => m.short.length)), W = 1090, tall = 122, H = tall * rows.length + 34;
    const X = logScale(low, high, left, W - 20), chart = canvas(W, H, `Tokens of each answer. ${names.map((m, i) => rows[i].length ? `Half of the answers of ${m.short} are below ${fmt(median(rows[i].map(p => p[0])))}` : '').filter(Boolean).join('. ')}.`);
    for (const n of TICKS) if (n >= low && n <= high) chart.append(gridLine(X(n), 4, X(n), H - 26), label(X(n), H - 8, fmt(n), 'middle'));
    rows.forEach((points, i) => {
      const middle = tall * i + tall / 2 + 5, group = svg('g', {style: names[i].color}), put = [];
      chart.append(label(0, middle + 4, names[i].short, 'start', 'name'), group);
      for (const [tokens, seconds, right] of [...points].sort((a, b) => a[0] - b[0])) {  // a dot moves up or down until it has a place
        const x = X(tokens);
        let y = middle;
        for (let k = 0; k < 10; k++) { y = middle + (k % 2 ? 1 : -1) * Math.ceil(k / 2) * 9.5; if (!put.some(p => Math.hypot(p[0] - x, p[1] - y) < 9.4)) break; }
        put.push([x, y]);
        group.append(tip(svg('circle', {cx: x.toFixed(1), cy: y, r: right ? 4.4 : 3.6, fill: right ? 'var(--side)' : 'var(--surface)', stroke: 'var(--side)', 'stroke-width': right ? 0 : 1.6}), `${names[i].short}: ${fmt(tokens)} tokens in ${long(seconds)}, ${right ? 'right' : 'not right'}`));
      }
      if (!points.length) return;
      const half = median(points.map(p => p[0])), late = X(half) > W - 160;
      chart.append(svg('line', {class: 'half', x1: X(half), x2: X(half), y1: middle - 60, y2: middle + 50}), label(X(half) + (late ? -6 : 6), middle - 50, `half below ${fmt(half)}`, late ? 'end' : 'start', 'name'));
    });
    const cut = t.models.filter(m => m.cut).map(m => `${plural(m.cut, 'answer')} of ${names[t.models.indexOf(m)].short}`);
    return figure('The length of each answer', `Tokens written, with the thinking. Each dot is one answer.${cut.length ? ` ${and(cut)} stopped at the limit of tokens${t.models.some(m => m.rounds.length > 1) ? ', in all the rounds' : ''}.` : ''}`, true,
      legend(['background:var(--ink-2)', 'Right'], [null, 'Wrong, or no answer', true]), chart);
  }

  /* The technical part. */
  const comparedIn = tests => tests.flatMap(t => t.models.slice(1).map((m, i) => ({t, at: i + 1, m})));
  function intervals(tests, models) {
    const groups = comparedIn(tests).map(({t, at, m}) => ({title: `${t.name}: ${[m, t.models[0]].map(one => models.get(one.model).short).join(' divided by ')}`, rows: Object.keys(MEASURES).filter(key => m.ratios?.[key]?.low != null).map(key => [MEASURES[key].long ?? MEASURES[key].name, m.ratios[key]])})).filter(g => g.rows.length);
    if (!groups.length) return null;
    const ends = groups.flatMap(g => g.rows.flatMap(([, r]) => [r.low, r.high])).filter(v => v > 0), low = Math.max(.05, Math.min(.8, ...ends) * .95), high = Math.min(20, Math.max(1.25, ...ends) * 1.05);
    const lines = groups.flatMap(g => [[g.title], ...g.rows]), W = 1090, tall = 25, H = lines.length * tall + 34, right = 190, scale = logScale(low, high, 226, W - right), X = v => scale(Math.max(low, Math.min(high, v)));
    const chart = canvas(W, H, 'Ratios of the two models, with their 95% intervals. The table of the numbers is above.');
    for (const v of [.1, .2, .5, .75, 1, 1.5, 2, 3, 5, 10]) if (v >= low && v <= high) { const mark = gridLine(X(v), 4, X(v), H - 28); if (v === 1) mark.setAttribute('class', 'one'); chart.append(mark, label(X(v), H - 10, `${v}×`, 'middle')); }
    lines.forEach(([name, r], i) => {
      const y = i * tall + 18;
      if (!r) return chart.append(label(0, y + 4, name, 'start', 'name'));
      const real = r.reads === 'likely real', color = real ? 'var(--ink)' : 'var(--done)';
      chart.append(tip(svg('g', {}, svg('rect', {x: 0, y: y - 12, width: W, height: tall, fill: 'transparent'}), label(12, y + 4, name), svg('line', {x1: X(r.low), x2: X(r.high), y1: y, y2: y, stroke: color, 'stroke-width': 2}),
        svg('circle', {cx: X(r.ratio), cy: y, r: 4.5, fill: real ? color : 'var(--surface)', stroke: color, 'stroke-width': 2}), label(W - right + 16, y + 4, `${r.ratio.toFixed(2)} (${r.low.toFixed(2)} to ${r.high.toFixed(2)})`, 'start', 'value')),
        `${name}: the interval ${real ? 'does not have 1, so the difference is likely real' : 'has 1, so the difference can come from chance'}.`));
    });
    return figure('One model divided by the other, with 95% intervals', 'At 1× the two are equal. An open circle has 1 in its interval, so the difference can come from chance. The scale is logarithmic.', true, chart);
  }
  function axes(says, {left = 54, base = 320, W = 520, H = 360}, X, ticksX, nameX, Y, ticksY, nameY) {
    const chart = canvas(W, H, says), short = v => v >= 1000 ? `${v / 1000}K` : String(v);
    for (const v of ticksX) chart.append(gridLine(X(v), 8, X(v), base), label(X(v), base + 16, short(v), 'middle'));
    for (const v of ticksY) chart.append(gridLine(left, Y(v), W - 10, Y(v)), label(left - 7, Y(v) + 4, short(v), 'end'));
    const turned = label(12, base / 2, nameY, 'middle'); turned.setAttribute('transform', `rotate(-90 12 ${base / 2})`);
    chart.append(label((left + W - 10) / 2, H - 4, nameX, 'middle'), turned);
    return chart;
  }
  const POWERS = [10, 100, 1000, 10000, 100000, 1000000];
  function sameQuestion(t, at, names) {
    const a = names[0], b = names[at], points = (t.models[0].points ?? []).map((p, i) => [p, t.models[at].points?.[i]]).filter(([p, q]) => p?.[0] > 0 && q?.[0] > 0);
    if (points.length < 2) return null;
    const all = points.flatMap(([p, q]) => [p[0], q[0]]), low = Math.min(...all) * .85, high = Math.max(...all) * 1.15, X = logScale(low, high, 54, 510), Y = logScale(low, high, 320, 8), ticks = POWERS.filter(v => v > low && v < high);
    const chart = axes(`Tokens of the same question in ${a.short} and ${b.short}`, {}, X, ticks, `Tokens, ${a.short}`, Y, ticks, `Tokens, ${b.short}`), more = points.filter(([p, q]) => q[0] > p[0]).length;
    chart.append(svg('line', {class: 'half', x1: X(low), y1: Y(low), x2: X(high), y2: Y(high)}));
    for (const [p, q] of points) {
      const side = p[2] && !q[2] ? a : q[2] && !p[2] ? b : null, none = !p[2] && !q[2];
      chart.append(tip(svg('circle', {cx: X(p[0]).toFixed(1), cy: Y(q[0]).toFixed(1), r: 4.4, style: side?.color, fill: side ? 'var(--side)' : none ? 'var(--surface)' : 'var(--ink-2)', stroke: none ? 'var(--done)' : 'var(--surface)', 'stroke-width': none ? 1.6 : 1}),
        `${a.short}: ${fmt(p[0])} tokens, ${p[2] ? 'right' : 'not right'}. ${b.short}: ${fmt(q[0])} tokens, ${q[2] ? 'right' : 'not right'}.`));
    }
    return figure('The same question in the two models', `${t.name}, round 1. Above the dashed line, ${b.short} wrote more tokens: ${fmt(more)} of ${plural(points.length, 'question')}. Both scales are logarithmic.`, false,
      legend(['background:var(--ink-2)', 'Both right'], [`${a.color};background:var(--side)`, `Only ${a.short}`], [`${b.color};background:var(--side)`, `Only ${b.short}`], [null, 'Neither', true]), chart);
  }
  function speedChart(t, names) {
    if (t.models.every(m => m.tps == null)) return null;  // the time includes other things than the writing
    const rows = answersOf(t), all = rows.flat(), low = Math.min(...all.map(p => p[0])) * .85, high = Math.max(...all.map(p => p[0])) * 1.15, fast = Math.max(...all.map(p => p[0] / p[1])), step = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000].find(n => fast / n <= 6) ?? nice(fast / 4), top = Math.ceil(fast / step) * step;
    const X = logScale(low, high, 54, 510), Y = v => 320 - 312 * v / top, chart = axes('Speed against the tokens of each answer', {}, X, POWERS.filter(v => v > low && v < high), 'Tokens of the answer', Y, Array.from({length: Math.round(top / step) + 1}, (_, i) => i * step), 'Tokens/s');
    rows.forEach((points, i) => { for (const [tokens, seconds] of points) chart.append(tip(svg('circle', {cx: X(tokens).toFixed(1), cy: Y(tokens / seconds).toFixed(1), r: 4.4, style: names[i].color, fill: 'var(--side)', stroke: 'var(--surface)'}), `${names[i].short}: ${fmt(tokens)} tokens at ${fmt(tokens / seconds)} tokens/s`)); });
    return figure('Speed and length of the answer', `${t.name}, round 1. Each dot is one answer. Its time has the reading of the prompt too.`, false, legend(...names.map(m => [`${m.color};background:var(--side)`, m.short])), chart);
  }
  const upTo = p => p < 0.001 ? '< 0.001' : p.toFixed(3).replace(/0$/, '');
  function chanceTable(tests, models) {
    const name = m => models.get(m.model).short, reading = {'likely real': 'Likely real', 'within noise': 'Within noise', 'not enough data': 'Not enough data'};
    const between = tests.flatMap(t => t.compared.flatMap((x, at) => (x?.rounds ?? []).map((r, i, all) => line(`${t.name}${all.length > 1 ? `, round ${i + 1}` : ''}: ${name(t.models[0])}, ${name(t.models[at])}`, fmt(r.only[0]), fmt(r.only[1]), upTo(r.p), reading[r.reads]))));
    const again = tests.flatMap(t => t.models.filter(m => m.again).map(m => line(`${t.name}, ${name(m)}`, fmt(m.again.only[0]), fmt(m.again.only[1]), upTo(m.again.p), reading[m.again.reads])));
    return between.length + again.length ? figure('Is the difference real?', 'The exact McNemar test counts only the questions that one side gets right and the other does not.', true,
      plain(['The same questions', 'Only the first right', 'Only the second right', 'p', 'Reading'], between, again.length ? [over('The same model, round 1 against round 2: the size of chance', 5), ...again] : [])) : null;
  }
  function spreadTable(tests, models) {
    const rows = tests.flatMap(t => { const mine = [['written', 'Tokens for each answer', n => fmt(n)], ['time_s', 'Time for each answer', s => long(s)], ['tps', 'Speed of each answer, tokens/s', n => fmt(n)]]
      .flatMap(([key, title, show]) => t.models.filter(m => m.spread?.[key]).map(m => line(dotOf(models.get(m.model), `${title}, ${models.get(m.model).short}`), ...m.spread[key].map(show)))); return mine.length ? [over(t.name, 6), ...mine] : []; });
    return rows.length ? figure('Spread of the answers', 'All the rounds together. 90% of the answers are between the columns 5% and 95%.', true, plain(['Measure', 'Mean', '5%', 'Median', '95%', 'Highest'], rows)) : null;
  }
  function totalsTable(tests, models) {
    const priced = tests.some(t => t.models.some(m => m.total_api != null)), price = m => m.total_api == null ? MEASURES.api_right.none(m) : cost.marked(m.total_api, m.price);
    const powered = measured(tests), kwh = m => m.total_energy == null ? MEASURES.energy_right.none(m) : (m.total_energy / 1000).toLocaleString('en-US', {maximumSignificantDigits: 3});
    const rows = tests.flatMap(t => t.models.filter(m => m.total_written != null).map(m => line(dotOf(models.get(m.model), `${t.name}, ${models.get(m.model).short}`), fmt(m.answers), fmt(m.total_written), m.total_read == null ? 'Not recorded' : fmt(m.total_read), fmt(m.cut ?? 0), ...(powered ? [kwh(m)] : []), ...(priced ? [price(m)] : []))));
    return rows.length ? figure('Totals', 'The tokens of all the rounds. A model that did a test two times has a larger total. The tokens read count each request, also the part that came from the cache.', true, plain(['Test and model', 'Answers', 'Written', 'Read', 'Stopped at the limit', ...(powered ? ['Electricity, kWh'] : []), ...(priced ? ['API price'] : [])], rows)) : null;
  }
  function method(tests) {
    const n = comparedIn(tests).reduce((sum, {m}) => sum + Object.values(m.ratios ?? {}).filter(r => r?.low != null).length, 0), tasks = tests.some(t => t.models.some(m => m.tps == null && m.time_s != null));
    return figure('Method', '', true, el('ul', {class: 'method'}, ...['The averages count only the questions that every model answered. A question with two rounds counts once, with its mean.',
      n ? 'The intervals come from 2,000 bootstrap samples of the questions, with the two models paired.' : '',
      'The average speed is all the tokens divided by all the time of the answers, with the reading of the prompt. The mean speed of the answers is a different number: there, a short answer counts as much as a long one.',
      tasks ? 'When the time of a task includes the commands that the model ran, the page gives no speed.' : '',
      'The tokens and the time for each right answer divide the total of all the answers by the right ones.',
      ...(measured(tests) ? ['The power comes from the sensors of the Mac, not from the wall socket.', 'The energy includes what the Mac uses when it is idle.', 'The cost of the electricity uses the energy price of the field.'] : []),
      tests.some(t => t.models.some(m => m.price)) ? 'The API price is a reference from one provider and one date. It does not measure this Mac.' : '',
      n > 1 ? `The chart of the intervals makes ${fmt(n)} comparisons. With so many, one of them can look real by chance.` : ''].filter(Boolean).map(words => el('li', {}, words))));
  }

  /* The charts of one test. The buttons change the test here and in the two technical charts that show single answers. */
  function closer(tests, models) {
    const shown = tests.filter(t => drawable(t) || t.compared.some(Boolean));
    if (!shown.length) return {nodes: [], deep: () => []};
    const now = () => shown.find(t => t.models[0].step === kept.test) ?? [...shown].sort((a, b) => b.models.length - a.models.length || realIn(b) - realIn(a))[0], named = t => t.models.map(m => models.get(m.model));
    const figures = el('div', {class: 'figs'}), points = el('div', {class: 'figs'}), buttons = shown.length > 1 ? shown.map(t => { const button = el('button', {type: 'button'}, t.name); button.onclick = () => { kept.test = t.models[0].step; pick(); }; return button; }) : [];
    const pick = () => {
      const t = now(), names = named(t);
      buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(shown[i] === t)));  // the same buttons stay, so the keyboard keeps its place
      const pairs = t.compared.flatMap((x, at) => x ? [[x, [names[0], names[at]]]] : []), budget = cost.budget(t, names, pen, store.data.campaign), single = budget && drawable(t) && pairs.length % 2;  // the two charts of right answers are side by side
      figures.replaceChildren(...[cost.split(t, names, pen, store.data.campaign), ...pairs.map(([x, two], i) => squares(x, two, single && i === pairs.length - 1)), ...(drawable(t) ? [limitChart(t, names), budget, lengthChart(t, names)] : [budget])].filter(Boolean));
      points.replaceChildren(...(drawable(t) ? [...t.models.slice(1).map((m, i) => sameQuestion(t, i + 1, names)), speedChart(t, names)].filter(Boolean) : []));
    };
    pick();
    return {nodes: [el('div', {class: 'pick'}, el('h3', {}, 'A closer look'), el('span', {role: 'group', 'aria-label': 'Test of the charts'}, ...buttons)), figures], points};
  }
  const realIn = t => t.compared.filter(x => x && readsOf(x) === 'likely real').length;
  function deep(tests, models, points) {
    const drawer = el('details', {class: 'drawer deep'}, el('summary', {}, el('h3', {}, 'Technical Analysis'), el('span', {class: 'brief'}, 'Intervals, p-values, percentiles and the method'), icon('down')),
      el('div', {class: 'figs'}, intervals(tests, models)), points, el('div', {class: 'figs'}, chanceTable(tests, models), spreadTable(tests, models), totalsTable(tests, models), method(tests)));
    drawer.open = !!kept.deep?.open;
    return kept.deep = drawer;
  }

  /* Has the campaign a result, and is it what the page shows now? A recording shows its test, and not the result. */
  const has = c => !!c && !!(c.result || started(c).length || c.usage?.length || speed.has(c));
  const on = () => { const c = store.data?.campaign; return !clock.replay && !!c?.closed && !c.live && has(c); };
  function waiting(c, tests, phases) {  // the tests that did not start, one line for each
    const names = new Set(tests.map(t => termIn(t.name) ?? t.name)), out = [];
    for (const p of phases) {
      const [name, what] = partsOf(p.name), id = termIn(name) ?? name;
      if (p.steps.every(s => s.started == null) && !names.has(id)) { names.add(id); out.push(testBox({name, what})); }
    }
    return out.length ? [el('div', {class: 'compare'}, ...out)] : [];
  }
  function foot(c, tests, models) {
    const rounds = tests.some(t => t.models.some(m => m.rounds.length > 1)), engines = (c.technical?.engines ?? []).map(versionsOf).join(', '), several = tests.some(t => t.models.length > 1);
    return el('p', {class: 'foot'}, [`Thinking effort: ${[...models.values()].map(m => `${m.says} ${m.effort}`).join(', ')}.`, engines && `Engine: ${engines}.`, several && 'A gray bar is a difference that can come from chance.',
      rounds && 'When a model did a test more than once, the numbers are the mean of its rounds, and the charts of single answers have the first one.', c.regraded && 'The grader had an error, so some answers were graded again. The page has the corrected grades.'].filter(Boolean).join(' '));
  }
  function draw() {
    const c = store.data.campaign, box = $('result');
    box.hidden = !has(c) || (clock.replay && !!c.closed);
    if (box.hidden) return;
    const phases = phasesOf(c), done = doneOf(phases), key = JSON.stringify([c.id, c.closed, c.regraded, c.result, c.comparisons, c.usage, c.speeds, speed.has(c) && c.phases, c.technical, c.energy_price, done]);
    if (kept.key === key) return;
    if (kept.id !== c.id) Object.assign(kept, {id: c.id, test: null, deep: null});
    kept.key = key;
    const found = testsOf(c);
    const tests = c.closed ? found.sort((a, b) => realIn(b) - realIn(a)) : found, models = modelsIn(c, tests), {result, closed} = c, head = words => el('h3', {class: 'next-part'}, words);
    box.classList.toggle('final', !!closed);
    const numbers = tests.length ? tables(tests, models) : [], pairs = tests.some(t => t.models.length > 1), look = closed ? closer(tests, models) : null;
    const price = measured(tests) ? cost.tariff.field(c, () => { kept.key = null; draw(); }) : null, back = cost.tariff.hold();
    box.replaceChildren(...[
      el('h2', {}, ...(closed ? [icon('right'), 'Final Result'] : result ? ['Result'] : ['Result so far', el('span', {}, done < phases.length ? `Partial: ${done} of ${phases.length} phases done` : 'Partial: more tests can come')])),
      result ? conclusion(result) : null,
      ...(result?.tests?.length ? [inWords(c, result), result.conditions && el('p', {class: 'foot'}, result.conditions)] : closed && pairs ? glance(tests, models) : []),
      numbers.length && (closed || result) ? head('All the numbers') : null, ...numbers, cost.versus(tests, models, c), price, ...speed.nodes(c, tests.length > 0, pen),
      ...(closed ? [...look.nodes, tests.length ? deep(tests, models, look.points) : null] : result ? [] : waiting(c, tests, phases)),
      tests.length ? foot(c, tests, models) : null].filter(Boolean));
    back();
  }
  return {draw, has, on};
})();
