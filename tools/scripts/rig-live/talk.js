/* The live text: the question that the model reads, its thinking and its answer, while they come (reader.Talk has the data).
   The service sends the new text each second, so the page lets it in slowly, and it is about 2 s behind the model.
   The colors are ranges of the CSS Custom Highlight API: they change no node. An older browser shows the text with no colors.
   A text goes in as text and never as HTML, as in format.js. */
'use strict';
const talk = (() => {
  const ENTER_S = 1.1;     // the time that the new text of one update takes to come in
  const READ_S = .8;       // the shortest time to read a question on the screen
  const WINDOW = 6000;     // characters of the thinking in the page while it moves. "Pause to read" shows all of them
  const HEAT = [.35, .9, 1.8];  // s: new text is orange, and it is gray after the last time
  const PARTS = ['thinking', 'answer'];
  const STATE = {read: 'Reading the question', think: 'Thinking', write: 'Writing the answer', done: 'Finished', failed: 'The answer did not come'};
  let one = null, held = null, drawn = null;  // the question of now, the copy that a person reads, and the one on the screen

  const all = live => ({read: 1, thinking: live.thinking.length, answer: live.answer.length});
  function begin(live, key, code) {
    const late = live.thinking.length + live.answer.length > 2000;  // the page came in the middle: this text is not new
    const seen = late ? all(live) : {read: 0, thinking: 0, answer: 0};
    return {live, key, code, seen, speed: {thinking: 0, answer: 0}, size: {thinking: seen.thinking, answer: seen.answer}, heat: [], asked: null, base: null};
  }
  function state({live, seen}) {
    if (live.ended === false) return 'failed';
    if (live.ended && PARTS.every(part => seen[part] >= live[part].length)) return 'done';
    return seen.answer >= 1 ? 'write' : seen.thinking >= 1 ? 'think' : 'read';
  }

  async function ask(o) {  // the text of the question
    const [campaign, step] = o.key;
    try {
      const response = await fetch(`/api/question?campaign=${encodeURIComponent(campaign)}&step=${encodeURIComponent(step)}&question=${o.live.question}`);
      if (response.ok) o.asked = (await response.json()).text;
    } catch { /* below */ }
    o.asked ??= '';
    o.code ||= /^### Question:|^(def |import |from [\w.]+ import )/m.test(o.asked);  // no record says yet which test it is
    if (held?.source === o) Object.assign(held, {asked: o.asked, code: o.code});
  }

  /* The time passes for the text: how much of it is on the screen. */
  function move(o, seconds) {
    const {live, seen, speed, size} = o;
    if (still()) return Object.assign(seen, all(live));
    const [done, total] = live.read ?? [0, 1], goal = live.thinking || live.answer || live.ended != null ? 1 : total ? Math.min(1, done / total) : 0;
    if (o.asked != null || live.thinking.length > 1000) seen.read = Math.min(goal, seen.read + seconds / READ_S);
    if (seen.read < 1) return;
    for (const part of PARTS) {
      const length = live[part].length;
      if (length !== size[part]) { size[part] = length; speed[part] = (length - seen[part]) / ENTER_S; }
      seen[part] = Math.min(length, seen[part] + speed[part] * seconds);
      if (seen[part] < length) return;  // the answer waits for the end of the thinking
    }
  }
  const cut = (value, n) => { n = Math.floor(n); return /[\ud800-\udbff]/.test(value[n - 1] ?? '') ? n - 1 : n; };  // not in the middle of an emoji

  /* The colors. */
  const range = (from, start, to, end) => { const r = document.createRange(); r.setStart(from, start); r.setEnd(to, end); return r; };
  const painted = new Set();
  function paint(name, one) {
    if (!one && !painted.has(name)) return;
    if (one) painted.add(name); else painted.delete(name);
    CSS.highlights.set(name, new Highlight(...one ? [one] : []));
  }
  function paintQuestion(o) {
    if (!window.CSS?.highlights) return;
    const walk = document.createTreeWalker($('talk-question'), NodeFilter.SHOW_TEXT), nodes = [];
    while (walk.nextNode()) nodes.push(walk.currentNode);
    let left = nodes.reduce((sum, node) => sum + node.length, 0) * o.seen.read;
    const last = nodes.find(node => { if (left <= node.length) return true; left -= node.length; return false; }), box = $('talk-question');
    if (!last || o.seen.read === 1) { paint('read', null); box.scrollTop = 0; return; }
    const to = Math.floor(left);
    paint('read', range(nodes[0], 0, last, to));
    const at = range(last, to, last, last.length).getBoundingClientRect().top - box.getBoundingClientRect().top;
    if (at > box.clientHeight * .7) box.scrollTop += at - box.clientHeight * .7;  // a long question moves with the reading
  }
  function paintThinking(o, node, base, shown, now) {
    if (o.heat.at(-1)?.[1] !== shown) o.heat.push([now, shown]);
    while (o.heat.length > 1 && now - o.heat[1][0] > HEAT[2]) o.heat.shift();
    let to = shown;
    HEAT.forEach((age, i) => {  // the characters that came in this time
      const from = still() || held === o ? to : Math.min(to, Math.max(base, (o.heat.findLast(([t]) => now - t >= age) ?? o.heat[0])[1]));
      paint(`heat-${i + 1}`, to > from ? range(node, from - base, node, to - base) : null);
      to = from;
    });
  }

  function drawText(o, now) {
    const {live, seen} = o, box = $('talk-thinking'), shown = cut(live.thinking, seen.thinking);
    if (o.base == null || (o !== held && shown - o.base > 2 * WINDOW)) {  // the start goes at the end of a line, so no line moves
      const from = o === held ? 0 : Math.max(0, shown - WINDOW), line = live.thinking.indexOf('\n', from) + 1;
      o.base = !from ? 0 : line && line < shown - WINDOW / 2 ? line : from;
      box.replaceChildren(document.createTextNode(live.thinking.slice(o.base, shown)));
    } else if (o.shown !== shown) box.childNodes[0].appendData(live.thinking.slice(o.shown, shown));
    if (o.shown !== shown && o !== held) {
      box.classList.toggle('full', box.scrollHeight > box.clientHeight);  // the first line is dim only when text went out above it
      box.scrollTop = box.scrollHeight;
    }
    o.shown = shown;
    if (window.CSS?.highlights) paintThinking(o, box.childNodes[0], o.base, shown, now);
    const answer = cut(live.answer, seen.answer), reply = $('talk-answer');
    if (o.answer === answer || (o.answer != null && answer < live.answer.length && now - o.answered < .25)) return;
    Object.assign(o, {answer, answered: now});
    reply.replaceChildren(...format.blocks(live.answer.slice(0, answer), o.code));
    if (o !== held) reply.scrollTop = reply.scrollHeight;
  }

  function show(o, now) {
    const {live, seen} = o, at = state(o), other = drawn !== o;
    if (other) {
      drawn = o;
      o.base = o.shown = o.answer = o.words = o.reading = null;
      text($('talk-name'), `Question ${live.question}`);
      $('talk-question').replaceChildren();
    }
    $('talk').setAttribute('class', `${at}${held ? ' held' : ''}`);
    text($('talk-state'), STATE[at]);
    const [thought, wrote] = PARTS.map((part, i) => live.chars[i] - live[part].length + Math.floor(seen[part]));
    text($('talk-count'), [thought && `${fmt(thought)} characters of thinking`, wrote && `${fmt(wrote)} of the answer`].filter(Boolean).join(', '));
    const left = o === held ? live.chars[0] - live.thinking.length : 0;
    $('talk-left').hidden = !left;
    text($('talk-left'), `The page opened later than this question: the first ${fmt(left)} characters of the thinking are not here.`);
    $('talk-thinking').hidden = !thought; $('talk-reply').hidden = !wrote;
    if (o.words !== o.asked) {
      o.words = o.asked; o.reading = null;
      $('talk-question').replaceChildren(...(o.asked ? questionNodes(o.asked, o.code) : [el('p', {class: 'facts'}, 'The text of the question did not load.')]));
    }
    if (o.reading !== seen.read) { o.reading = seen.read; paintQuestion(o); }
    drawText(o, now);
  }

  function hold(on) {  // the copy does not grow while a person reads it
    held = on && one ? {...one, source: one, live: {...one.live}, seen: all(one.live)} : null;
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
      Object.assign(one, {live, base: null, answer: null, size: {}});
    } else if (one?.live !== live) ask(one = begin(live, key, code));
    if (one) move(one, seconds);
    const o = held ?? one;
    $('talk').hidden = !o;
    if (o) show(o, now);
  }
  return {
    draw,
    toggle() { hold(!held); },
    reset() { one = null; hold(false); },
    get now() { return one && {question: one.live.question, at: state(one)}; },
  };
})();
