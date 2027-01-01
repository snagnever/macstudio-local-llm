/* The speed tests in the result of a campaign that has no words of its own yet. The service gives one value for each start of the engine, the
   means and the ratios (reader.speeds), and this file draws them. It uses the small functions of index.html when it draws. All the text goes in
   as text, never as HTML.
   The page does not know the rule of the campaign: it says what the numbers say, and not which side goes on. */
'use strict';
const speed = (() => {
  const MATTERS = 0.03;  // a smaller difference does not change what a person feels
  const kept = {id: null, drawer: null};  // what a new drawing keeps: if the numbers of each start are open
  const MEASURES = {
    turn_tps: {name: () => 'Writing speed in an agent turn', what: () => 'tokens each second', up: true, unit: 'tokens/s', digits: () => 1},
    turn_s: {name: () => 'Time of an agent turn', what: () => 'the first token and 512 tokens of answer', unit: 's', digits: most => most < 10 ? 2 : 1},
    read_s: {name: () => 'Time to read a new prompt', what: m => m.prompt && `${fmt(m.prompt)} tokens`, unit: 's', digits: most => most < 10 ? 2 : 1},
    text_tps: {name: m => `Writing speed in ${m.texts} types of text`, what: () => 'code, prose and others', up: true, unit: 'tokens/s', digits: () => 1},
  };
  const STATES = {runs: 'Running now', waits: 'Not started', failed: 'Failed'};
  const size = context => `${Math.round(context / 1024)}K`;
  const percent = part => `${(100 * part).toFixed(part < 0.01 ? 1 : 0)}%`;
  const whole = v => Math.round(+v.toFixed(1));  // from the number with one decimal, so 125.5 and 126 agree
  const change = ratio => `${percent(Math.abs(ratio - 1))} ${ratio < 1 ? 'less' : 'more'}`;  // as a person reads it: 15% less time
  const sizeOf = ratio => Math.max(ratio, 1 / ratio) - 1;
  const starts = n => `${n} ${n === 1 ? 'start' : 'starts'}`;
  const has = c => !!c?.speeds?.length && !c.result;

  /* The names come from the titles of the queue. Without them: the model, when each side has another one, or a number. The code of an arm is never a name. */
  function namesOf(c, phase) {
    const models = phase.sides.map(s => s.model), apart = models.every(Boolean) && new Set(models).size === models.length;
    return phase.sides.map((s, i) => s.name ?? (apart ? sideOf(c, {model: s.model}).name : `Setup ${i + 1}`));
  }
  const first = name => /^[a-z]+\b/.test(name) ? upper(name) : name;  // at the start of a line or a sentence. "oMLX" stays as it is
  const numbered = (c, phase) => namesOf(c, phase).some((name, i) => !phase.sides[i].name && name === `Setup ${i + 1}`);

  /* What the page says of one side against the first one. It gives a faster side only when the difference is likely real and it is 3% or more. When
     the whole interval is below 3%, the difference does not matter, also when it is real. */
  function verdict(m, at, open) {
    const r = m.ratios[at];
    if (!r) return null;
    const apart = percent(Math.abs(r.ratio - 1)), real = r.reads === 'likely real', same = r.low != null && Math.max(sizeOf(r.low), sizeOf(r.high)) < MATTERS;
    if (same || real && sizeOf(r.ratio) < MATTERS) return {tag: 'No difference that matters', brief: 'no real difference', why: `The two means are only ${apart} apart.`};
    if (real) return {tag: `${percent(sizeOf(r.ratio))} faster`, brief: 'clear difference', real, first: r.ratio < 1 === !!MEASURES[m.key].up};
    const [a, b] = [m.sides[0].starts.length, m.sides[at].starts.length], alone = r.low == null;
    const few = m.texts ? `${m.texts} types of text are too few` : alone ? 'one side has only one start' : `${a === b ? `${a} starts each` : `${a} and ${starts(b)}`} are too few`;
    return {tag: open ? 'Not clear yet' : 'Not clear: can be chance', brief: open ? 'not clear yet' : 'not clear', why: `The two means are ${apart} apart, but ${few}: ${alone ? 'nothing tells the role of chance' : 'chance can still explain it'}.`};
  }

  const faster = (v, names, at) => `${first(names[v.first ? 0 : at])} is ${v.tag} than ${names[v.first ? at : 0]}`;

  /* The speeds in the band of the phases: {main, note, words}, or null when there is nothing to compare. They come from the means and the verdicts of
     the result, so the two places agree. `partial`: the phase has steps left. The note has one line in a phase of 210 px,
     so the context is only in the words. It never says which side is faster: the place has no names. */
  function inPhase(c, id, partial) {
    const phase = c?.speeds?.find(p => p.phase === id);
    if (!phase || phase.sides.length < 2 || phase.sides.length > 4) return null;
    // All the sides have a value. The agent turn comes before the types of text, and the largest context before the others.
    const [m] = phase.measures.filter(m => ['turn_tps', 'text_tps'].includes(m.key) && m.ratios.slice(1).every(Boolean)).sort((a, b) => (b.key === 'turn_tps') - (a.key === 'turn_tps') || b.context - a.context);
    if (!m) return null;
    const names = namesOf(c, phase), two = names.length === 2, says = names.slice(1).map((_, i) => verdict(m, i + 1, !c.closed && phase === c.speeds.at(-1))), briefs = new Set(says.map(v => v.brief));
    const far = partial ? ' so far' : '', values = m.sides.map(s => whole(s.mean));
    return {main: `${values.join(two ? ' → ' : ', ')} tokens/s`, note: `${m.texts ? `${m.texts} text types` : 'Agent turn'}${far}, ${briefs.size === 1 ? says[0].brief : 'not all clear'}`,
      words: [`${nameOfMeasure(m, phase)}${far}: ${names.map((name, i) => `${name} ${values[i]} tokens/s`).join(', ')}`, ...says.map((v, i) => v.real ? faster(v, names, i + 1) : two ? v.tag : `${first(names[i + 1])} against ${names[0]}: ${v.tag}`)].join('. ')};
  }

  function line(pen, name, at, state, m, most) {
    const style = sideColor(at), side = m?.sides[at];
    if (!side?.starts.length) return el('div', {class: 'pair time', style}, el('span', {}, first(name)), el('span', {class: `rail none${state === 'runs' ? ' runs' : ''}`, 'aria-hidden': 'true'}), el('span', {class: `n${state === 'runs' ? ' now' : ''}`}, STATES[state] ?? 'Not measured'));
    const {unit, digits} = MEASURES[m.key], show = v => v.toFixed(digits(most)), all = side.starts, n = all.length;
    // Each start has its own height, so two equal starts do not hide each other.
    const dots = n > 1 ? all.map((v, i) => el('u', {style: `left:${(100 * v / most).toFixed(1)}%;top:${27 + 46 * i / (n - 1)}%`})) : [];
    return pen.tip(el('div', {class: 'pair time', style}, el('span', {}, first(name)), el('span', {class: 'rail', 'aria-hidden': 'true'}, el('i', {style: `width:${(100 * side.mean / most).toFixed(1)}%`}), ...dots), el('span', {class: 'n'}, el('b', {}, show(side.mean)), ` ${unit}`)),
      () => `${first(name)}${n > 1 ? `. ${all.map((v, i) => `Start ${i + 1}: ${show(v)}`).join('. ')}. Mean: ` : ': '}${show(side.mean)} ${unit}${m.texts ? `, the mean of ${m.texts} types of text` : ''}`);
  }
  const nameOfMeasure = (m, phase) => `${MEASURES[m.key].name(m)}${m.context && phase.measures.some(o => o.key === m.key && o.context !== m.context) ? `, ${size(m.context)}` : ''}`;
  const mostOf = m => 1.04 * Math.max(...m.sides.flatMap(s => s.starts));
  function measureBox(pen, m, phase, names, open) {
    const {what, up} = MEASURES[m.key], most = mostOf(m), two = names.length === 2, says = names.map((_, at) => at ? verdict(m, at, open) : null), [, only] = says;
    const sentence = (v, at) => v.why ?? `${faster(v, names, at)}.`;
    const label = two && only ? el('span', {class: `reads tag${only.real ? ' real' : ''}`}, only.tag) : el('span', {class: 'reads'}, m.sides.filter(s => s.starts.length).length === 1 ? 'One side measured' : '');
    return el('div', {class: 'test'}, el('header', {}, el('b', {}, nameOfMeasure(m, phase)), el('span', {class: 'is'}, [what(m), `${up ? 'more' : 'less'} is better`].filter(Boolean).join(', ')), label),
      ...names.map((name, at) => line(pen, name, at, m.sides[at].state, m, most)),
      ...says.flatMap((v, at) => !v ? [] : [el('p', {class: 'why'}, two || v.real ? sentence(v, at) : `${first(names[at])} against ${names[0]}: ${v.tag}. ${sentence(v, at)}`)]));
  }
  const nextBox = (pen, next, names) => el('div', {class: 'test'}, el('header', {}, el('b', {}, upper(next.name))), ...names.map((name, at) => line(pen, name, at, next.states[at])));

  function how(c, phase, open) {
    const counts = phase.measures.filter(m => !m.texts).flatMap(m => m.sides.map(s => s.starts.length)).filter(Boolean), all = counts.length ? counts : phase.measures.flatMap(m => m.sides.map(s => s.starts.length)).filter(Boolean);
    const low = Math.min(...all), high = Math.max(...all), measured = phase.sides.filter((_, at) => phase.measures.some(m => m.sides[at].starts.length)).length;
    const each = `${low === high ? '' : `${low} to `}${starts(high)} of ${measured === 1 && phase.sides.length > 1 ? 'one' : 'each'} side`;
    return [`${open ? 'Partial: ' : ''}${each}.`, high > 1 ? 'A bar is the mean, and each dot is one start of the engine.' : 'A bar is one start of the engine.',
      numbered(c, phase) && 'The campaign did not name its setups: they have a number, in the order of the queue.'].filter(Boolean).join(' ');
  }
  function numbers(phase, names) {
    const shown = phase.measures.filter(m => m.ratios.some(Boolean));
    if (!shown.length) return null;
    const most = Math.max(...shown.flatMap(m => m.sides.map(s => s.starts.length))), head = words => el('th', {scope: 'col'}, words), cell = words => el('td', {}, words ?? '');
    const row = (m, at) => {
      const {starts: all, mean} = m.sides[at], show = v => v == null ? '' : v.toFixed(MEASURES[m.key].digits(mostOf(m))), r = m.ratios[at];
      return el('tr', {}, el('th', {scope: 'row'}, el('i', {class: 'dot', style: sideColor(at)}), first(names[at])), ...Array.from({length: most}, (_, i) => cell(show(all[i]))), cell(show(mean)),
        cell(r && change(r.ratio)), cell(r && (r.low == null ? 'Not enough data' : `${change(r.low)} to ${change(r.high)}`)));
    };
    const drawer = el('details', {class: 'numbers drawer'}, el('summary', {}, el('h4', {}, 'The numbers of each start'), el('span', {class: 'brief'}), icon('down')),
      el('div', {class: 'wide-table'}, el('table', {class: 'plain'}, el('thead', {}, el('tr', {}, head('Measure'), ...Array.from({length: most}, (_, i) => head(`Start ${i + 1}`)), head('Mean'), head(names.length === 2 ? 'With the change' : `Against ${names[0]}`), head('95% interval'))),
        el('tbody', {}, ...shown.flatMap(m => [el('tr', {class: 'over'}, el('td', {colspan: String(most + 4)}, `${nameOfMeasure(m, phase)}, ${MEASURES[m.key].unit}`)), ...names.flatMap((_, at) => m.sides[at].starts.length ? [row(m, at)] : [])])))));
    drawer.open = !!kept.drawer?.open;
    return kept.drawer = drawer;
  }

  /* The phases before the last one, the newest first. One line for each: the two writing speeds. */
  function past(c, phases) {
    if (!phases.length) return [];
    const columns = [['turn_tps', 'Writing speed in an agent turn'], ['text_tps', 'Writing speed in different types of text']].filter(([key]) => phases.some(p => p.measures.some(m => m.key === key)));
    const cell = (phase, names, [key, title]) => {
      const all = phase.measures.filter(m => m.key === key), several = all.length > 1;
      const entries = all.flatMap(m => names.flatMap((name, at) => {
        const v = at ? verdict(m, at, false) : null, where = [several && m.context && size(m.context), names.length > 2 && first(name)].filter(Boolean).join(', ');
        if (!v) return [];
        return [el('div', {}, where ? el('small', {class: 'where'}, where) : null, el('b', {}, `${whole(m.sides[0].mean)} → ${whole(m.sides[at].mean)} tokens/s`), el('small', {class: v.real ? 'real' : null}, v.real ? faster(v, names, at) : v.tag))];
      }));
      return el('td', {'data-of': title}, ...(entries.length ? entries : [el('small', {}, 'Not compared')]));
    };
    const title = words => el('th', {scope: 'col'}, words);
    return [el('h3', {class: 'next-part'}, 'Earlier phases'), el('table', {class: 'past-of'}, el('colgroup', {}, el('col', {class: 'what'}), ...columns.map(() => el('col', {}))), el('thead', {}, el('tr', {}, title('The phase'), ...columns.map(([, name]) => title(name)))),
      el('tbody', {}, ...phases.toReversed().map(p => { const names = namesOf(c, p); return el('tr', {}, el('th', {scope: 'row'}, el('b', {}, titleOf(c, p)), el('small', {}, names.map(first).join(names.length === 2 ? ' → ' : ', '))), ...columns.map(column => cell(p, names, column))); })))];
  }
  const titleOf = (c, phase) => plain(c.phases.find(p => p.id === phase.phase)?.title) || 'Speed';

  /* `after`: other results are above, so a line comes before the title. `pen` has the functions of result.js. */
  function nodes(c, after, pen) {
    if (!has(c)) return [];
    if (kept.id !== c.id) Object.assign(kept, {id: c.id, drawer: null});
    const phase = c.speeds.at(-1), names = namesOf(c, phase), open = !c.closed;
    return [el('h3', {class: after ? 'next-part' : 'turn'}, titleOf(c, phase)), el('p', {class: 'how'}, how(c, phase, open)),
      el('div', {class: 'compare speed'}, ...phase.measures.map(m => measureBox(pen, m, phase, names, open)), ...phase.more.map(next => nextBox(pen, next, names))), numbers(phase, names), ...past(c, c.speeds.slice(0, -1))].filter(Boolean);
  }
  return {has, nodes, inPhase};
})();
