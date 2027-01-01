/* The live text: the question that the model reads, its thinking and its answer, while they come (reader.Talk has the data).
   The service sends the new text each second, so the page lets it in slowly, and it is about 2 s behind the model.
   The colors are ranges of the CSS Custom Highlight API: they change no node. An older browser shows the text with no colors.
   A text goes in as text and never as HTML, as in format.js. */
'use strict';
const talk = (() => {
  const ENTER_S = 1.1;     // the time that the new text of one update takes to come in
  const READ_S = .8;       // the shortest time to read a question on the screen
  const ASK_MS = 5000;     // the longest wait for the text of the question. After it, the live text goes on, and the text can still come
  const WINDOW = 6000;     // characters of the thinking in the page while it moves. A pause shows all of them
  const HEAT = [.03, .07, .12, .18, .25, .33, .42, .52, .63, .75];  // s: a new word comes out of the background in the color of its stage, and has its color after the last time
  const PARTS = ['thinking', 'answer'], BOXES = ['talk-question', 'talk-thinking', 'talk-answer'];
  const STATE = {read: 'Reading the question', think: 'Thinking', write: 'Writing the answer', done: 'Finished', failed: 'The answer did not come'};
  let one = null, held = null, drawn = null;  // the question of now, the copy that a person reads, and the one on the screen
  let open = false, whole = false, stages = null, width = 0;  // open: the question is beside the text; whole: all of the question

  const isCode = asked => /^### Question:|^(def |import |from [\w.]+ import )/m.test(asked ?? '');
  const all = live => ({read: 1, thinking: live.thinking.length, answer: live.answer.length});
  function begin(live, key, code) {
    const late = live.thinking.length + live.answer.length > 2000;  // the page came in the middle: this text is not new
    const seen = late ? all(live) : {read: 0, thinking: 0, answer: 0}, asked = live.asked ?? null;  // the text of a recording comes with its question
    return {live, key, code: code || isCode(asked), seen, speed: {thinking: 0, answer: 0}, goal: {thinking: 0, answer: 0}, size: {thinking: seen.thinking, answer: seen.answer}, heat: {}, asked, base: null};
  }
  /* The characters of the thinking and of the answer until the last one on the screen, with the ones that the page did not get. */
  const charsOf = ({live, seen}) => PARTS.map((part, i) => live.chars[i] - live[part].length + Math.floor(seen[part]));
  function state({live, seen}) {
    if (live.ended === false) return 'failed';
    if (live.ended && PARTS.every(part => seen[part] >= live[part].length)) return 'done';
    return seen.answer >= 1 ? 'write' : seen.thinking >= 1 ? 'think' : 'read';
  }

  async function ask(o) {  // the text of the question
    const [campaign, step] = o.key;
    const has = asked => {
      o.asked = asked;
      o.code ||= isCode(asked);  // no record says yet which test it is
      if (held?.source === o) Object.assign(held, {asked, code: o.code});
    };
    const late = setTimeout(() => has(''), ASK_MS);
    let asked = null;
    try {
      const response = await fetch(`/api/question?campaign=${encodeURIComponent(campaign)}&step=${encodeURIComponent(step)}&question=${o.live.question}`);
      if (response.ok) asked = (await response.json()).text;
    } catch { /* below */ }
    clearTimeout(late);
    has(asked ?? '');
  }

  /* The time passes for the text: how much of it is on the screen. */
  function move(o, seconds) {
    const {live, seen, speed, goal: pace, size} = o;
    if (live.seen) return Object.assign(seen, live.seen);  // a recording: its time says how much (replay.js)
    if (still()) return Object.assign(seen, all(live));
    const [done, total] = live.read ?? [0, 1], goal = live.thinking || live.answer || live.ended != null ? 1 : total ? Math.min(1, done / total) : 0;
    if (o.asked != null || live.thinking.length > 1000) seen.read = Math.min(goal, seen.read + seconds / READ_S);
    if (seen.read < 1) return;
    for (const part of PARTS) {
      const length = live[part].length;
      if (length !== size[part]) { size[part] = length; pace[part] = (length - seen[part]) / ENTER_S; }
      speed[part] += (pace[part] - speed[part]) * Math.min(1, 5 * seconds);  // no jump when an update comes
      seen[part] = Math.min(length, seen[part] + speed[part] * seconds);
      if (seen[part] < length) return;  // the answer waits for the end of the thinking
    }
  }
  function cut(value, n, before) {  // a whole word comes in, and a long one (or a text with no spaces) in parts. No part goes out again
    n = Math.floor(n);
    if (n < value.length) for (let i = n; i > n - 24 && i >= 0; i--) if (!i || /\s/.test(value[i - 1])) { n = i; break; }
    if (/[\ud800-\udbff]/.test(value[n - 1] ?? '')) n--;  // not in the middle of an emoji
    return Math.max(before ?? 0, n);
  }

  /* The colors. */
  const range = (from, start, to, end) => { const r = document.createRange(); r.setStart(from, start); r.setEnd(to, end); return r; };
  const painted = new Set();
  function paint(name, ...ranges) {
    if (!ranges.length && !painted.has(name)) return;
    if (ranges.length) painted.add(name); else painted.delete(name);
    CSS.highlights.set(name, new Highlight(...ranges));
  }
  function textNodes(box) {
    const walk = document.createTreeWalker(box, NodeFilter.SHOW_TEXT), nodes = [];
    while (walk.nextNode()) nodes.push(walk.currentNode);
    return nodes;
  }
  function paintQuestion(o) {
    if (!window.CSS?.highlights) return;
    const nodes = textNodes($('talk-question'));
    let left = nodes.reduce((sum, node) => sum + node.length, 0) * o.seen.read;
    const last = nodes.find(node => { if (left <= node.length) return true; left -= node.length; return false; }), box = $('talk-question');
    if (!last || o.seen.read === 1) { paint('read'); motion.leave(box); box.scrollTop = 0; return; }
    const to = Math.floor(left);
    paint('read', range(nodes[0], 0, last, to));
    const at = range(last, to, last, last.length).getBoundingClientRect().top - box.getBoundingClientRect().top;
    motion.follow(box, Math.max(0, box.scrollTop + at - box.clientHeight * .7));  // a long question moves with the reading
  }
  let dyed = false;
  function dye() {  // one color for each age: first it gets less transparent, and then the color of its stage goes away
    if (dyed) return;
    dyed = true;
    const soft = x => { x = Math.min(1, Math.max(0, x)); return x * x * (3 - 2 * x); };
    document.head.append(el('style', {}, HEAT.map((end, i) => {
      const age = (end + (HEAT[i - 1] ?? 0)) / 2, there = 100 * (1 - (1 - Math.min(1, age / .2)) ** 2), hot = 100 * (1 - soft((age - .12) / .6));
      return `::highlight(heat-${i + 1}){color:color-mix(in srgb,color-mix(in srgb,var(--new,var(--write)) ${hot.toFixed()}%,var(--cool,var(--ink-2))) ${there.toFixed()}%,transparent)}`;
    }).join('\n')));
  }
  const place = (nodes, back) => {  // the point that has `back` characters after it
    for (let i = nodes.length - 1; i >= 0; i--) { if (back <= nodes[i].length) return [nodes[i], nodes[i].length - back]; back -= nodes[i].length; }
    return [nodes[0], 0];
  };
  /* The new characters at the end of these nodes, by their age. The trail says how many characters there were at each time. */
  function heat(o, part, nodes, shown, now, ranges) {
    const trail = o.heat[part] ??= [[now, shown > 400 ? shown : 0]];
    if (trail.at(-1)[1] !== shown) trail.push([now, shown]);
    while (trail.length > 1 && now - trail[1][0] > HEAT.at(-1)) trail.shift();
    if (still() || held === o || !nodes.length || (clock.replay && clock.speed > 1)) return;  // in a fast recording, all the text on the screen is new
    let to = shown;
    HEAT.forEach((age, i) => {
      const from = Math.min(to, (trail.findLast(([t]) => now - t >= age) ?? trail[0])[1]);
      if (to > from) ranges[i].push(range(...place(nodes, shown - from), ...place(nodes, shown - to)));
      to = from;
    });
  }
  function paintNew(o, now) {
    dye();
    const ranges = HEAT.map(() => []);
    heat(o, 'thinking', [...$('talk-thinking').childNodes], o.shown, now, ranges);
    heat(o, 'answer', o.nodes, o.nodes.reduce((sum, node) => sum + node.length, 0), now, ranges);
    ranges.forEach((all, i) => paint(`heat-${i + 1}`, ...all));
  }

  function drawText(o, now) {
    const {live, seen} = o, box = $('talk-thinking'), shown = cut(live.thinking, seen.thinking, o.shown);
    if (o.base == null || (o !== held && shown - o.base > 2 * WINDOW)) {  // the start goes at the end of a line, so no line moves
      const from = o === held ? 0 : Math.max(0, shown - WINDOW), line = live.thinking.indexOf('\n', from) + 1;
      o.base = !from ? 0 : line && line < shown - WINDOW / 2 ? line : from;
      box.replaceChildren(document.createTextNode(live.thinking.slice(o.base, shown)));
    } else if (o.shown !== shown) box.childNodes[0].appendData(live.thinking.slice(o.shown, shown));
    if (o.shown !== shown && o !== held) {
      box.classList.toggle('full', box.scrollHeight > box.clientHeight);  // the first line is dim only when text went out above it
      motion.follow(box, box.scrollHeight - box.clientHeight);
    }
    o.shown = shown;
    const answer = cut(live.answer, seen.answer, o.answer), reply = $('talk-answer'), wait = answer > 6000 ? .25 : .1;  // s: the whole answer is made again
    if (o.answer !== answer && (o.answer == null || answer === live.answer.length || now - o.answered >= wait)) {
      Object.assign(o, {answer, answered: now});
      reply.replaceChildren(...format.blocks(live.answer.slice(0, answer), o.code));
      if (window.CSS?.highlights) o.nodes = textNodes(reply);
      if (o !== held) motion.follow(reply, reply.scrollHeight - reply.clientHeight);
    }
    if (window.CSS?.highlights) paintNew(o, now);
  }

  /* The three stages: it reads the question, thinks and answers. Each one has the mark of its tokens in the drawing, so the stages are
     the legend too. The numbers are tokens; an engine with no progress gives only characters. */
  function drawStages(o, at) {
    const {live, seen} = o, [, total] = live.read ?? [0, 0];
    stages ??= ['read', 'think', 'answer'].map(() => {
      const [mark, word, count] = [el('span', {class: 'sign', 'aria-hidden': 'true'}), el('b'), el('span')], node = el('span', {}, mark, word, count);
      $('talk-hold').before(node);
      return {node, mark, word, count};
    });
    if (o !== held || !o.tokens) o.tokens = tokensOf(live);
    const size = i => o.tokens ? o.tokens.parts[i] >= 1 ? `${o.tokens.exact ? '' : '≈'}${fmt(Math.floor(o.tokens.parts[i]))} tokens` : ''
      : !store.data.step.engine && seen[PARTS[i]] >= 1 ? `${fmt(charsOf(o)[i])} characters` : '';
    const over = ['done', 'failed'].includes(at), looks = [
      at === 'read' ? ['on', 'read', 'Read', total ? `${fmt(total * seen.read)} of ${fmt(total)} tokens` : ''] : ['', 'read', 'Read', total ? `${fmt(total)} tokens` : ''],
      [at === 'read' ? 'later' : at === 'think' ? 'on' : '', 'think', 'Thinking', at === 'read' ? '' : size(0)],
      at === 'failed' ? ['bad', 'wrong', STATE.failed, ''] : [at === 'write' ? 'on' : at === 'done' ? '' : 'later', 'write', 'Answer', at === 'write' || at === 'done' ? size(1) : '']];
    stages.forEach((stage, i) => {
      const [kind, mark, word, count] = looks[i];
      if (stage.look !== mark + kind) { stage.look = mark + kind; stage.node.setAttribute('class', kind); stage.mark.replaceChildren(sign(mark)); }
      motion.word(stage.word, word); motion.number(stage.count, count);
    });
    stages[1].node.hidden = (at === 'write' || over) && !live.thinking;  // this model answered with no thinking
  }
  function fit() {  // the question is dim at its end, and has a button, only when a part of it is out of its box
    $('talk-asked').classList.toggle('all', whole);  // before the measure
    const box = $('talk-question'), more = !whole && box.scrollHeight > box.clientHeight + 2;
    box.classList.toggle('cut', more);
    $('talk-all').hidden = !more && !whole;
    text($('talk-all'), whole ? 'Show less of the question' : 'Show all of the question');
  }

  function show(o, now) {
    const {live, seen} = o, at = state(o), other = drawn !== o;
    if (other) {
      drawn = o;
      o.base = o.shown = o.answer = o.words = o.reading = null;
      o.heat = {};  // the text that is here now is not new
      text($('talk-name'), nameOfQuestion(live.question)); text($('talk-start'), '');
      $('talk-question').replaceChildren();
      BOXES.forEach(id => motion.leave($(id)));  // the first place of a text is a jump
    }
    $('talk').setAttribute('class', `${at}${held ? ' held' : ''}${open ? ' open' : ''}`);
    text($('talk-state'), STATE[at]);
    drawStages(o, at);
    const [thought, wrote] = PARTS.map(part => Math.floor(seen[part]));
    const left = o === held ? live.chars[0] - live.thinking.length : 0;
    $('talk-left').hidden = !left;
    text($('talk-left'), `The page opened later than this question: the first ${fmt(left)} characters of the thinking are not here.`);
    $('talk-thinking').hidden = !thought; $('talk-reply').hidden = !wrote;
    if (o.words !== o.asked) {
      o.words = o.asked; o.reading = null;
      $('talk-question').replaceChildren(...(o.asked ? questionNodes(o.asked, o.code) : [el('p', {class: 'facts'}, 'The text of the question did not load.')]));
    }
    text($('talk-start'), o.asked ? $('talk-question').textContent.slice(0, 300) : '');  // each time: its formulas come later than its words
    if (o.reading !== seen.read || width !== innerWidth) { o.reading = seen.read; width = innerWidth; paintQuestion(o); fit(); }
    drawText(o, now);
    if (o !== held) BOXES.forEach(id => motion.slide($(id)));
    if (other && o === held) for (const id of ['talk-thinking', 'talk-answer']) $(id).scrollTop = $(id).scrollHeight;  // the person was at the end
  }

  function hold(on) {  // the copy does not grow while a person reads it
    if (held && held.source !== one) whole = false;  // the next question starts short
    held = on && one ? {...one, source: one, live: {...one.live}, seen: one.live.seen ? {...one.seen} : all(one.live)} : null;
    drawn = null;
    text($('talk-hold'), held ? 'Follow again' : 'Pause to read');
    $('talk-hold').setAttribute('aria-pressed', !!held);
  }

  /* One look at the data, for each picture. `live` is null when no model answers a question now. */
  function draw(live, key, code, seconds, now) {
    if (!live) one = null;
    else if (one && one.live !== live && one.live.question === live.question && one.live.started === live.started) {  // a new connection
      PARTS.forEach((part, i) => {  // the snapshot has only the end of a long text, and the page can have the start
        const more = live.chars[i] - one.live.chars[i];
        if (more >= 0 && more <= live[part].length) live[part] = one.live[part] + live[part].slice(live[part].length - more);
        one.seen[part] = Math.min(one.seen[part], live[part].length);
      });
      Object.assign(one, {live, base: null, shown: null, answer: null, size: {}});
    } else if (one?.live !== live) {
      one = begin(live, key, code);
      if (one.asked == null) ask(one);
      if (!held) whole = false;
    }
    if (one) {
      const {thinking, answer} = one.seen;
      move(one, seconds);
      if (one.seen.thinking < thinking || one.seen.answer < answer) drawn = null;  // a person went back in a recording
    }
    const o = held ?? one;
    $('talk').hidden = !o;
    if (o) show(o, now);
  }
  return {
    draw,
    toggle() { hold(!held); },
    expand() {
      const boxes = PARTS.map(part => $(`talk-${part}`)), places = boxes.map(box => box.scrollTop / box.scrollHeight);
      open = !open;
      $('talk-open').setAttribute('aria-expanded', String(open)); text($('talk-more'), open ? 'Collapse' : 'Expand');
      $('talk').classList.toggle('open', open);
      if (held) boxes.forEach((box, i) => { box.scrollTop = places[i] * box.scrollHeight; }); else drawn = null;  // a person who reads stays at the same text
      fit();
    },
    whole() { whole = !whole; fit(); },
    reset() { one = null; hold(false); },
    get held() { return !!held; },
    get seen() { return (held ?? one)?.live.question ?? null; },  // the question on the screen
    get now() { return one && {question: one.live.question, at: state(one), read: one.seen.read, chars: charsOf(one)}; },  // read: the part of the question that it read, from 0 to 1
  };
})();
