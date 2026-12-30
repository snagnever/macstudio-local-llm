/* What 100 right answers cost, in US$. The service calculates the API price of each answer (reader.usage). This file has its words and its
   charts, and result.js puts them in their places. It uses the small functions of index.html, and `pen` has the ones of result.js. All the
   text goes in as text, never as HTML. */
'use strict';
const cost = (() => {
  const kept = {at: 50};  // what a new drawing keeps: the budget, in percent of the axis
  const dollars = usd => `$${usd === 0 ? '0' : usd < 0.1 ? usd.toLocaleString('en-US', {minimumSignificantDigits: 2, maximumSignificantDigits: 2}) : usd.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2})}`;

  /* The marks of an API price: "≈" when the provider does not sell these weights, and "at most" when the record does not say which tokens
     came from the cache. The difference of two such prices can be wrong in both directions, so the page does not name the cheaper one. */
  const marked = (usd, price) => `${price.at_most ? 'at most ' : ''}${price.mark ? '≈ ' : ''}${dollars(usd)}`;
  const source = ({provider, as_of, name, mark}) => [mark === 'similar' ? `${name}, a similar model` : mark ? 'Price of the base model' : '', provider, as_of].filter(Boolean).join(', ');
  const reference = (...prices) => prices.some(p => p.mark === 'similar' || p.at_most);
  const REFERENCE = 'Reference price only';
  /* A measure for each right answer. The table and the charts use this one rule: the right answers must be of the same questions as the
     measure. A request that failed has a grade and no measure. */
  const each = (m, t, key) => m.right && m[key] != null && m.of === t.common ? m[key] * t.common / m.right : null;
  /* The costs that the charts can show. `parts`: US$ [in right answers, in wrong answers], added up.
     `at`: a point of reader.points(). A price "at most" has another error in each question, so it is only in the table. */
  const kinds = t => [
    {key: 'api', name: 'API price', title: 'The same tokens from a provider', parts: m => m.split?.api, at: point => point[4], show: (usd, m) => m ? marked(usd, m.price) : dollars(usd),
      about: (models, names) => [`${[...new Set(models.map(m => `${m.price.provider}, ${m.price.as_of}`))].join('; ')}.`, ...notes(models, names)].join(' ')},
  ].filter(() => t.models.some(m => m.price) && !t.models.some(m => m.price?.at_most));
  const notes = (models, names) => models.map((m, i) => m.price?.mark === 'similar' ? `≈ The price of ${names[i].short} is the one of a similar model, ${m.price.name}.` : m.price?.mark ? `≈ The price of ${names[i].short} is the one of its base model.` : '').filter(Boolean);
  /* The measure of the fourth tile of the summary. */
  const kindOf = t => t.models.filter(m => each(m, t, 'api') != null).length > 1 ? 'api_right' : null;
  const dot = m => el('i', {class: 'dot', style: m.color, 'aria-hidden': 'true'});

  /* Where the money goes: a bar for each model, with the part of the right answers and the part of the wrong ones. */
  function split(t, names, pen) {
    const halves = kinds(t).map(kind => {
      const rows = t.models.map((m, i) => ({m, name: names[i], parts: each(m, t, kind.key) != null && kind.parts(m)?.map(v => 100 * v / m.right)})).filter(row => row.parts), all = row => row.parts[0] + row.parts[1], most = Math.max(...rows.map(all));
      return rows.length ? el('div', {class: 'half-of'}, el('h5', {}, kind.title), el('p', {}, kind.about(rows.map(row => row.m), rows.map(row => row.name))), ...rows.map(row => bill(row, all(row), most, kind, pen))) : null;
    }).filter(Boolean);
    return halves.length ? pen.figure('What 100 right answers cost', 'The wrong answers have a cost too.', true, el('div', {class: 'costs'}, ...halves),
      el('p', {class: 'key'}, el('span', {}, el('i', {'aria-hidden': 'true'}), 'Right answers'), el('span', {}, el('i', {class: 'hatch', 'aria-hidden': 'true'}), 'Wrong answers'))) : null;
  }
  function bill({m, name, parts}, all, most, kind, pen) {
    const says = `${kind.show(parts[0])} in right answers and ${kind.show(parts[1])} in wrong answers`, width = part => `width:${most ? 100 * part / most : 0}%`;
    const bar = pen.tip(el('div', {class: 'parts', role: 'img', tabindex: 0, 'aria-label': says}, el('i', {style: width(parts[0])}), el('i', {class: 'hatch', style: width(parts[1])})), says);
    bar.onfocus = () => { const box = bar.getBoundingClientRect(); bar.onpointermove({clientX: box.left, clientY: box.bottom}); };  // the keyboard gets the same words
    bar.onblur = bar.onpointerleave;
    return el('div', {class: 'bill', style: name.color}, el('div', {}, el('span', {}, dot(name), name.name), el('b', {class: 'all'}, kind.show(all, m))), bar,
      el('p', {class: 'lost'}, `${all ? Math.round(100 * parts[1] / all) : 0}% went to wrong answers`));
  }

  /* How many right answers an amount of money gives. The answers are in the order of the test, the same for every model: the shape of a
     line depends on this order, and its end does not. A cost with a hole in a question has no line. */
  function budget(t, names, pen) {
    const sides = t.models.map((m, i) => ({m, name: names[i]})).filter(({m}) => m.right && m.points?.length);
    const found = kinds(t).filter(kind => sides.length && sides.every(({m}) => m.points.every(point => kind.at(point) != null)));
    return found.length ? money(t, sides, found[0], pen) : null;
  }
  function money(t, sides, kind, pen) {
    const lines = sides.map(({m}) => { let spent = 0, right = 0; return m.points.map(point => [spent += kind.at(point), right += point[2] ? 1 : 0]); });
    const end = Math.max(...lines.map(line => line.at(-1)[0])), top = Math.max(...lines.map(line => line.length)), short = sides.map(({name}) => name.short);
    const W = 520, H = 230, left = 34, right = 34 + 7.2 * Math.max(...short.map(name => name.length)), base = H - 28, X = usd => left + (W - left - right) * (end ? usd / end : 0), Y = n => base - (base - 10) * n / top;
    const rightAt = (line, usd) => line.findLast(([spent]) => spent <= usd + 1e-9)?.[1] ?? 0;
    const chart = pen.canvas(W, H, `Right answers against the money spent. ${short.map((name, i) => `${name}: ${lines[i].at(-1)[1]} for ${kind.show(lines[i].at(-1)[0])}`).join(', ')}.`);
    for (const n of new Set([0, .25, .5, .75, 1].map(share => Math.round(share * top)))) chart.append(pen.gridLine(left, Y(n), W - right, Y(n)), pen.label(left - 7, Y(n) + 4, fmt(n), 'end'));
    for (const share of [0, .5, 1]) chart.append(pen.label(X(end * share), H - 8, kind.show(end * share), 'middle'));
    const hair = pen.gridLine(0, 10, 0, base); hair.setAttribute('class', 'hair');
    chart.append(hair);
    const marks = lines.map((line, i) => {
      const [spent, n] = line.at(-1), path = line.map(([usd, one]) => `H${X(usd).toFixed(1)}V${Y(one).toFixed(1)}`).join(''), mark = pen.svg('circle', {r: 5, fill: 'var(--side)', stroke: 'var(--surface)', 'stroke-width': 2});
      chart.append(pen.svg('g', {style: sides[i].name.color}, pen.svg('path', {d: `M${X(0)},${Y(0)}${path}H${X(end)}`, fill: 'none', stroke: 'var(--side)', 'stroke-width': 2.5, 'stroke-linejoin': 'round'}), pen.svg('circle', {cx: X(spent), cy: Y(n), r: 4.5, fill: 'var(--side)'}), mark));
      return mark;
    });
    for (const {i, y} of pen.apart(lines.map((line, i) => ({i, y: Y(line.at(-1)[1]) + 4})))) chart.append(pen.label(W - right + 10, y, `${fmt(lines[i].at(-1)[1])} ${short[i]}`, 'start', 'name'));

    const sum = el('b', {class: 'sum'}), got = sides.map(() => el('b', {class: 'got'})), slide = el('input', {class: 'slide', type: 'range', min: 0, max: 100, step: 'any', 'aria-label': 'Budget', style: `margin-left:${100 * left / W}%;width:${100 * (W - left - right) / W}%`});
    const move = at => {
      const usd = end * (kept.at = Math.max(0, Math.min(100, at))) / 100, now = lines.map(line => rightAt(line, usd));
      sum.textContent = kind.show(usd); got.forEach((node, i) => { node.textContent = fmt(now[i]); });
      slide.value = String(kept.at); slide.setAttribute('aria-valuetext', `${kind.show(usd)}: ${now.map((n, i) => `${fmt(n)} right with ${short[i]}`).join(', ')}`);
      hair.setAttribute('x1', X(usd)); hair.setAttribute('x2', X(usd));
      marks.forEach((mark, i) => { mark.setAttribute('cx', X(Math.min(usd, lines[i].at(-1)[0]))); mark.setAttribute('cy', Y(now[i])); });
    };
    slide.oninput = () => move(Number(slide.value));
    chart.onpointermove = chart.onpointerdown = e => { const box = chart.getBoundingClientRect(); move(100 * ((e.clientX - box.left) * W / box.width - left) / (W - left - right)); };
    move(kept.at);
    const rounds = t.models.some(m => m.rounds?.length > 1);
    return pen.figure('Right answers for a budget', `${kind.name} of the answers, in the order of the test.${rounds ? ' This is round 1.' : ''}`, false, el('div', {class: 'budget'},
      el('div', {class: 'reads-at'}, el('div', {}, el('small', {}, 'With a budget of'), sum), ...sides.map(({name}, i) => el('div', {}, el('small', {}, dot(name), `right with ${name.short}`), got[i]))), chart, slide),
      ...notes(sides.map(side => side.m), sides.map(side => side.name)).map(words => el('p', {class: 'mark-of'}, words)));
  }
  return {dollars, marked, source, reference, REFERENCE, each, kindOf, split, budget};
})();
