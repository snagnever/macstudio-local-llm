/* What 100 right answers cost, in US$. The service gives the energy of each answer in Wh and its API price (reader.usage). This file has the
   price of the energy, the words and the charts, and result.js puts them in their places. It uses the small functions of index.html, and `pen` has the ones of result.js. All the
   text goes in as text, never as HTML. */
'use strict';
const cost = (() => {
  const kept = {at: 50, kind: null};  // what a new drawing keeps: the budget, in percent of the axis, and its cost
  const dollars = usd => `$${usd === 0 ? '0' : usd < 0.1 ? usd.toLocaleString('en-US', {minimumSignificantDigits: 2, maximumSignificantDigits: 2}) : usd.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2})}`;

  const watts = wh => `${wh.toLocaleString('en-US', {minimumFractionDigits: wh && wh < 10 ? 1 : 0, maximumFractionDigits: wh < 10 ? 1 : 0})} Wh`;

  /* The price of the energy, in US$ for each kWh: the one that a person typed, or the one of stacks.yaml (`energy_price` of the campaign). The browser keeps
     the typed one, and it goes to no other place. */
  const tariff = (() => {
    const KEY = 'usd-per-kwh', price = c => c?.energy_price, found = words => { const usd = /^(\d+(\.\d*)?|\.\d+)$/.test(words) ? Number(words) : NaN; return Number.isFinite(usd) ? usd : null; };
    let own, parts = null, typed = false, moves = false, changed = null;  // own: undefined until the first use. typed: the field has words that are not the price yet
    const mine = () => { if (own === undefined) { own = null; try { own = found(localStorage.getItem(KEY) ?? ''); } catch { /* this browser keeps nothing: the price holds until the page closes */ } } return own; };
    const value = c => mine() ?? price(c)?.usd_per_kwh ?? null;
    /* A press on a button takes the focus from the field before the click. A new drawing at that moment replaces the button, and the browser
       then sends no click. So the page draws again after the press ends. */
    let down = false, waits = false;
    const press = on => () => { down = on; if (!on && waits) later(); };
    for (const [kind, on] of [['pointerdown', true], ['pointerup', false], ['pointercancel', false]]) addEventListener(kind, press(on), true);
    function later() { waits = down; if (!down) setTimeout(() => changed()); }
    function set(usd, then = () => changed()) {
      own = usd; typed = false; warn('');
      try { if (usd == null) localStorage.removeItem(KEY); else localStorage.setItem(KEY, String(usd)); } catch { /* as above */ }
      then();
    }
    const warn = words => { text(parts.warning, words); parts.input.setAttribute('aria-invalid', String(!!words)); };
    function read(then) {  // when the person finishes, so "0." is not a price of zero
      if (!typed || moves) return;
      const usd = found(parts.input.value.trim().replace(',', '.'));
      if (usd == null) warn('Write a number, such as 0.13.'); else set(usd, then);
    }
    function build() {
      const input = el('input', {id: 'energy-price', type: 'text', inputmode: 'decimal', autocomplete: 'off', 'aria-describedby': 'energy-price-words energy-price-warning'}), words = el('span', {id: 'energy-price-words'});
      const reset = el('button', {type: 'button'}, 'Use the default'), warning = el('output', {id: 'energy-price-warning', for: 'energy-price'});
      input.oninput = () => { typed = true; };
      input.onkeydown = e => { if (e.key === 'Enter') read(); };
      input.onblur = () => read(later);
      reset.onclick = () => set(null);
      return {box: el('div', {class: 'rate'}, el('label', {for: 'energy-price'}, 'Energy price: $'), input, words, reset, warning), input, words, reset, warning};
    }
    /* Always the same node, so the words that a person types stay when new data comes. */
    function field(c, then) {
      parts ??= build(); changed = then;
      if (!typed) parts.input.value = String(value(c) ?? '');
      text(parts.words, `for each kWh${mine() == null && price(c)?.without_taxes ? ', without taxes' : ''}.`);
      parts.reset.hidden = price(c)?.usd_per_kwh == null;
      return parts.box;
    }
    /* Before a new drawing moves the field. It gives the function that puts the focus and the selection back. */
    function hold() {
      const {input, reset} = parts ?? {}, active = document.activeElement;
      if (!active || (active !== input && active !== reset)) return () => {};
      const from = [input.selectionStart, input.selectionEnd];
      moves = true;
      return () => { active.focus({preventScroll: true}); if (active === input) input.setSelectionRange(...from); moves = false; };
    }
    return {value, field, hold};
  })();
  const power = (wh, c) => { const usd = tariff.value(c); return wh == null || usd == null ? null : wh / 1000 * usd; };

  /* The marks of an API price: "≈" when the provider does not sell these weights, and "at most" when the record does not say which tokens
     came from the cache. The difference of two such prices can be wrong in both directions, so the page does not name the cheaper one. */
  const marked = (usd, price) => `${price.at_most ? 'at most ' : ''}${price.mark ? '≈ ' : ''}${dollars(usd)}`;
  const source = ({provider, as_of, name, mark}) => [mark === 'similar' ? `${name}, a similar model` : mark ? 'Price of the base model' : '', provider, as_of].filter(Boolean).join(', ');
  const reference = (...prices) => prices.some(p => p.mark === 'similar' || p.at_most);
  const REFERENCE = 'Reference price only';
  /* A measure for each right answer. The table and the charts use this one rule: the right answers must be of the same questions as the
     measure. A request that failed has a grade and no measure. */
  const each = (m, t, key) => m.right && m[key] != null && m.of === t.common ? m[key] * t.common / m.right : null;
  /* The costs that the charts can show, in Wh or in US$. `parts`: [in right answers, in wrong answers], added up. `at`: a point of
     reader.points(). `also`: a second number of the total. `scale`: the words of the budget, when they are not the ones of `show`.
     A price "at most" has another error in each question, so it is only in the table. */
  const kinds = (t, c) => [
    ...(t.models.some(m => m.energy != null) ? [electricity(c)] : []),
    ...(t.models.some(m => m.price) && !t.models.some(m => m.price?.at_most) ? [PROVIDER] : [])];
  const electricity = c => {
    const usd = tariff.value(c), money = wh => dollars(power(wh, c));
    return {key: 'energy', name: 'Electricity', title: 'Electricity on this Mac', parts: m => m.split?.energy, at: point => point[3], about: () => 'Measured by the sensors of the Mac.',
      show: usd == null ? watts : money, also: usd == null ? null : watts, scale: usd ? money : watts};  // with an energy price of zero, a budget in US$ says nothing
  };
  const PROVIDER = {key: 'api', name: 'API price', title: 'The same tokens from a provider', parts: m => m.split?.api, at: point => point[4], show: (usd, m) => m ? marked(usd, m.price) : dollars(usd),
      about: (models, names) => [`${[...new Set(models.map(m => `${m.price.provider}, ${m.price.as_of}`))].join('; ')}.`, ...notes(models, names)].join(' ')};
  const notes = (models, names) => models.map((m, i) => m.price?.mark === 'similar' ? `≈ The price of ${names[i].short} is the one of a similar model, ${m.price.name}.` : m.price?.mark ? `≈ The price of ${names[i].short} is the one of its base model.` : '').filter(Boolean);
  /* The measure of the fourth tile of the summary. */
  const kindOf = t => [['energy', 'energy_right'], ['api', 'api_right']].find(([key]) => t.models.filter(m => each(m, t, key) != null).length > 1)?.[1] ?? null;
  const dot = m => el('i', {class: 'dot', style: m.color, 'aria-hidden': 'true'});

  /* "This Mac or the API": the electricity of 100 right answers beside their price at a provider. The ratio is an account with two prices and
     not a difference of two models, so it has no interval and no winner. */
  const LIMIT = 'This Mac has only the cost of electricity here. The price of the computer is not included.';
  function versus(tests, models, c) {
    const groups = tests.map(t => ({t, sides: t.models.filter(m => m.right)})).filter(({t, sides}) => sides.length && t.models.some(m => m.energy != null || m.price));
    return groups.length ? el('section', {class: 'versus'}, el('h3', {class: 'next-part'}, 'This Mac or the API'), el('p', {}, 'The cost of 100 right answers. The wrong answers count too.'),
      ...groups.map(({t, sides}) => group(t, sides, models, c)), el('p', {class: 'limit'}, LIMIT)) : null;
  }
  function group(t, sides, models, c) {
    const hundred = (m, key) => { const one = each(m, t, key); return one == null ? null : 100 * one; }, rated = tariff.value(c) != null;
    const costs = sides.map(m => ({m, wh: hundred(m, 'energy'), mac: power(hundred(m, 'energy'), c), api: hundred(m, 'api')})), most = Math.max(...costs.flatMap(one => [one.mac ?? 0, one.api ?? 0]));
    const rod = (usd, kind) => usd == null || !rated ? null : el('i', {class: `rod${kind}`, style: `width:${most ? 100 * usd / most : 0}%`, 'aria-hidden': 'true'});
    const way = (name, value, small, bar) => el('div', {class: 'way'}, el('div', {}, el('span', {}, name), el('b', {}, value, small && el('small', {}, small))), bar);
    return el('div', {class: 'one-test'}, el('h4', {}, ...titled(t.name)), el('div', {class: 'sides'}, ...costs.map(({m, wh, mac, api}) => {
      const {name, quant, effort, color} = models.get(m.model);
      return el('div', {class: 'against', style: color}, el('h5', {}, dot({color}), name, el('small', {}, [quant, `effort ${effort}`].filter(Boolean).join(', '))), times(mac, api, m.price),
        way('This Mac, electricity', wh == null ? m.waits ? 'At the end of the test' : 'Not measured' : mac == null ? watts(wh) : dollars(mac), mac == null ? null : watts(wh), rod(mac, '')),
        way(seller(m.price), api == null ? m.price ? 'Not measured' : 'No price' : marked(api, m.price), null, rod(api, ' api')));
    })));
  }
  const seller = price => !price ? 'API' : price.mark === 'similar' ? 'API, price of a similar model' : price.mark ? 'API, price of the base model' : `API, ${/^median /.test(price.provider) ? '' : 'at '}${price.provider}`;
  function times(mac, api, price) {
    const no = mac == null || api == null ? 'No comparison yet' : !mac ? 'The electricity has no price' : !api ? 'The API is free' : null;
    if (no) return el('p', {class: 'times no'}, no);
    const more = api >= mac, n = more ? api / mac : mac / api, bound = price.at_most ? more ? 'At most' : 'At least' : '';
    const words = [bound, price.mark ? bound ? 'about' : 'About' : ''].filter(Boolean).join(' ');  // a price "at most" makes the ratio a bound
    return el('p', {class: 'times'}, `${words}${words ? ' ' : ''}${n < 9.95 ? n.toFixed(1) : fmt(n)}×`, el('small', {}, more ? 'API price ÷ electricity of this Mac' : 'electricity of this Mac ÷ API price'));
  }

  /* Where the money goes: a bar for each model, with the part of the right answers and the part of the wrong ones. */
  function split(t, names, pen, c) {
    const halves = kinds(t, c).map(kind => {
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
    return el('div', {class: 'bill', style: name.color}, el('div', {}, el('span', {}, dot(name), name.name), el('b', {class: 'all'}, kind.show(all, m), kind.also && el('small', {}, kind.also(all)))), bar,
      el('p', {class: 'lost'}, `${all ? Math.round(100 * parts[1] / all) : 0}% went to wrong answers`));
  }

  /* How many right answers an amount of money gives. The answers are in the order of the test, the same for every model: the shape of a
     line depends on this order, and its end does not. A cost with a hole in a question has no line. */
  function budget(t, names, pen, c) {
    const sides = t.models.map((m, i) => ({m, name: names[i]})).filter(({m}) => m.right && m.points?.length);
    const found = kinds(t, c).filter(kind => sides.length && sides.every(({m}) => m.points.every(point => kind.at(point) != null)));
    if (!found.length) return null;
    const about = el('p'), chart = el('div'), rounds = t.models.some(m => m.rounds?.length > 1);
    const buttons = found.length > 1 ? found.map(kind => { const button = el('button', {type: 'button'}, kind.name); button.onclick = () => { kept.kind = kind.key; pick(); }; return button; }) : [];
    const pick = () => {
      const kind = found.find(one => one.key === kept.kind) ?? found[0];
      buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(found[i] === kind)));  // the same buttons stay, so the keyboard keeps its place
      text(about, `${kind.name} of the answers, in the order of the test.${rounds ? ' This is round 1.' : ''}`);
      chart.replaceChildren(...spending(sides, {...kind, show: kind.scale ?? kind.show}, pen), ...(kind === PROVIDER ? notes(sides.map(side => side.m), sides.map(side => side.name)).map(words => el('p', {class: 'mark-of'}, words)) : []));
    };
    pick();
    return pen.figure('Right answers for a budget', null, false, about, buttons.length ? el('div', {class: 'kinds', role: 'group', 'aria-label': 'Cost of the chart'}, ...buttons) : null, chart);
  }
  function spending(sides, kind, pen) {
    const lines = sides.map(({m}) => { let spent = 0, right = 0; return m.points.map(point => [spent += kind.at(point), right += point[2] ? 1 : 0]); });
    const end = Math.max(...lines.map(line => line.at(-1)[0])), top = Math.max(...lines.map(line => line.length)), short = sides.map(({name}) => name.short);
    const W = 520, H = 230, left = 34, right = 34 + 7.2 * Math.max(...short.map(name => name.length)), base = H - 28, X = usd => left + (W - left - right) * (end ? usd / end : 0), Y = n => base - (base - 10) * n / top;
    const rightAt = (line, usd) => line.findLast(([spent]) => spent <= usd + 1e-9)?.[1] ?? 0;
    const chart = pen.canvas(W, H, `Right answers against the ${kind.name === 'Electricity' ? 'electricity' : 'money'} spent. ${short.map((name, i) => `${name}: ${lines[i].at(-1)[1]} for ${kind.show(lines[i].at(-1)[0])}`).join(', ')}.`);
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
    return [el('div', {class: 'budget'},
      el('div', {class: 'reads-at'}, el('div', {}, el('small', {}, 'With a budget of'), sum), ...sides.map(({name}, i) => el('div', {}, el('small', {}, dot(name), `right with ${name.short}`), got[i]))), chart, slide)];
  }
  return {dollars, watts, tariff, power, marked, source, reference, REFERENCE, each, kindOf, versus, split, budget};
})();
