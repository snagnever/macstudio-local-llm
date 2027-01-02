/* The place on the page that a note of the agent points at, and the cursor that goes there. `rig note --at` names it, and reader.py gives it as note.at:
   {kind: 'question' | 'chart' | 'phase' | 'part', id, and for a question or a chart: step, started, and t for a chart}.
   A target is always a name: the page makes its nodes again, so a node that is kept can be gone. The name is never a part of a selector or of HTML.
   agent.js says what to point at and makes the balloon. This file has the mark, the cursor and the place of the balloon.
   It uses the functions and the state of index.html when it looks, so index.html can come after it. */
'use strict';
const guide = (() => {
  const CHARTS = ['reading', 'writing', 'memory'];  // in the order of `charts`
  const inside = (id, path) => () => $(id).querySelector(path), title = id => inside(id, 'h2');
  const sensor = id => () => $('pause').hidden ? $('mac').querySelector(`.of-${id} .big`) : $('pause').querySelector(`.is-now .of-${id}`);
  /* The node of each `part:`. note_targets.py has the same names, with what each one is. */
  const ELEMENTS = {
    goal: () => $('ask'),
    about: () => $('about'),
    rivals: () => $('rival-open'),
    now: () => $('say'),
    pause: inside('pause', '.is-now .head-of'),
    timer: inside('pause', '.clock-of'),
    last: inside('pause', '.is-done b'),
    next: inside('pause', '.is-next b'),
    temperature: sensor('temp'),
    power: sensor('power'),
    gpu: inside('mac', '.of-use .big'),  // the charts of the pause do not have it
    mac: title('mac'),
    plan: inside('plan', '.is-now b'),
    text: () => $('talk-name'),
    thinking: () => $('talk-thinking'),
    answer: () => $('talk-reply'),
    requests: () => $('lanes'),
    check: () => $('verdict-body'),
    answers: title('line'),
    scenario: () => $('scene-name'),
    steps: title('steps'),
    track: title('track'),
    test: title('test'),
    score: () => $('score'),
    measured: title('measured'),
    recordings: title('recordings'),
    tech: title('tech'),
  };
  const WHOLE = ['thinking', 'answer', 'requests', 'check'];  // a part with its own frame: the mark goes around it and not around its words
  function nodeOf(id) {
    const node = Object.hasOwn(ELEMENTS, id) ? ELEMENTS[id]() : null;
    return node?.getClientRects().length ? node : null;  // a node that the page does not show has no place
  }
  const RING = 34, LEFT = 9, RIGHT = 11;  // px: the circle on a chart, and what stays free at the two sides of the screen
  const FREE = 14, CHIP = 30;  // px: the free space at the sides of the screen, and the height that the arrow needs
  const phoneQuery = matchMedia('(max-width:759px)');

  /* A box in the window, and where the tip of the cursor goes. The line around the box stays on the screen. */
  function boxOf({left, right, top, bottom}, wide, high, tip) {
    const x = Math.max(LEFT, left - wide[0]), to = Math.min(innerWidth - RIGHT, right + wide[1]), box = {x, y: top - high, w: to - x, h: bottom - top + 2 * high};
    return {box, tip: tip(box)};
  }
  /* The place of some words, without the free space of their row. A node with no words has an empty place at 0, 0. */
  function wordsOf(nodes, high = 3) {
    const all = nodes.map(node => { const range = document.createRange(); range.selectNodeContents(node); return range.getBoundingClientRect(); }).filter(r => r.width || r.height);
    if (!all.length) all.push(nodes[0].getBoundingClientRect());
    const edge = (side, far) => far(...all.map(r => r[side]));
    return boxOf({left: edge('left', Math.min), right: edge('right', Math.max), top: edge('top', Math.min), bottom: edge('bottom', Math.max)}, [13, 15], high, b => [b.x + b.w - 12, b.y + b.h + 3]);
  }
  const nearTitle = id => () => wordsOf([$(id).querySelector('h2')]).tip;
  /* The place goes to the middle of the free part of the screen: on a phone the balloon is at the foot. */
  function scroll(node, inline = 'nearest') {
    if (!node) return;
    const foot = footOf();
    node.style.scrollMarginBottom = foot ? `${foot + 30 + FREE}px` : '';
    node.scrollIntoView({block: 'center', inline, behavior: still() ? 'auto' : 'smooth'});
  }

  /* Each one gives null when the data has no such target. If the page has it and does not show it, `hidden` is true, and near() is the place where
     the cursor waits. reveal() shows it. */
  const KINDS = {
    question({id}) {
      const {campaign, step} = store.data, row = rows.nodes.get(id);
      if ($('test').hidden || !row || rows.key?.join() !== [campaign.id, step.id, step.started].join()) return null;
      const among = name => [...$(name).children].indexOf(row.node);
      const waits = () => among('waiting') >= 0, listed = () => { const at = among('questions'); return at >= 0 && (at < 10 || !$('questions').classList.contains('few')); };
      const seen = () => listed() || waits() && !$('rest').hidden && !!$('rest').open;
      const reveal = () => {  // it opens only what hides the question
        if (!seen() && rows.wrong) { rows.wrong = false; draw(true); }
        if (!seen() && waits()) $('rest').open = true;
        if (!seen()) { rows.every = `${campaign.id}/${step.id}`; draw(true); }
        scroll(row.node);
      };
      const {parts: [num, , name, , cost]} = row;
      return seen() ? {hidden: false, ...wordsOf([num, name, ...(phoneQuery.matches ? [cost] : [])]), reveal} : {hidden: true, near: nearTitle('test'), reveal};
    },
    chart({id, t}) {
      const c = charts[CHARTS.indexOf(id)];
      if (!c?.X || $('charts').hidden || !c.svg.clientWidth) return null;
      const value = valueAt(c.points.filter(p => p[0] <= clock.t), t, Math.max(15, c.x(4) - c.x(0)));
      if (!value) return null;
      const {left, top} = c.svg.getBoundingClientRect(), x = left + c.X(value[0]), y = top + c.Y(value[1]);
      return {hidden: false, box: {x: x - RING / 2, y: y - RING / 2, w: RING, h: RING}, tip: [x + 9, y + 9], reveal: () => scroll(c.svg)};
    },
    phase({id}) {
      const {campaign} = store.data, box = $('route');
      if ($('track').hidden || !phasesOf(campaign).some(p => p.id === id)) return null;
      const reveal = () => {
        for (const fold of ['past', 'rest']) if (!route.nodes.has(id)) {  // one of the two has it, and the other one stays closed
          const before = route[fold];
          route[fold] = campaign.id; draw(true);
          if (!route.nodes.has(id)) { route[fold] = before; draw(true); }
        }
        scroll(route.nodes.get(id), 'center');
      };
      const node = route.nodes.get(id), middle = node && node.offsetLeft + node.offsetWidth / 2 - box.scrollLeft;
      if (!node || route.view === 'scroll' && (middle < 0 || middle > box.clientWidth)) return {hidden: true, near: nearTitle('track'), reveal};
      return {hidden: false, ...boxOf(node.getBoundingClientRect(), [4, 4], 4, b => [b.x + b.w - 30, b.y + b.h - 4 - Math.min(14, b.h / 4)]), reveal};
    },
    part({id}) {
      const node = nodeOf(id);
      if (!node) return null;
      const place = WHOLE.includes(id) ? boxOf(node.getBoundingClientRect(), [6, 6], 6, b => [b.x + b.w - 30, b.y + b.h - 8]) : wordsOf([node], id === 'timer' ? -.14 * node.getBoundingClientRect().height : 3);  // the line of the large number is higher than the number
      return {hidden: false, ...place, reveal: () => scroll(node)};
    },
  };
  /* The target in this picture of the page, in px of the window: null, {hidden: true, near, reveal} or {hidden: false, box: {x, y, w, h}, tip: [x, y], reveal}. */
  function find(at) {
    const step = store.data?.step;
    if (!at || !store.data?.campaign) return null;
    if (at.step != null && !(step?.id === at.step && Math.abs(step.started - at.started) < 1)) return null;  // a test that runs again keeps its id
    return KINDS[at.kind](at);
  }

  const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
  /* Where the cursor stands for a target at [x, y]: on it, or at the edge of the screen on its side. foot: the height of the balloon of a phone. */
  function spot([x, y], {w, h, foot}) {
    const floor = h - FREE - (foot ? foot + 30 : 0);
    if (y >= FREE + 6 && y <= floor - CHIP) return {side: 'here', at: [x, y]};
    return y < FREE + 6 ? {side: 'up', at: [clamp(x, 30, w - 60), FREE]} : {side: 'down', at: [clamp(x, 30, w - 60), floor]};
  }
  /* The place of a balloon of bw x bh beside the cursor, and its corner near the cursor. On a phone it is at the foot of the screen. */
  function beside([x, y], side, {w: bw, h: bh}, {w, h, phone}) {
    if (phone) return {x: (w - bw) / 2, y: Math.max(FREE, h - bh - FREE), corner: ''};
    const right = x + 24 + bw < w - 12, below = side === 'up' || side === 'here' && y + 30 + bh < h - 12;
    return {x: clamp(right ? x + 20 : x - bw - 6, 12, Math.max(12, w - bw - 12)), y: Math.max(FREE, below ? y + (side === 'up' ? 34 : 26) : y - bh - (side === 'down' ? 34 : 20)),
      corner: `${below ? 't' : 'b'}${right ? 'l' : 'r'}`};
  }

  const now = () => performance.now(), ease = x => x < .5 ? 4 * x ** 3 : 1 - (2 - 2 * x) ** 3 / 2;
  /* A point that follows its place. With a new reason for the place (why), it goes there on a curve. With the same reason, such as in a scroll, it
     is there at once. */
  function glider(bend) {
    let why = null, last = null, from = [0, 0], start = 0, time = 0, way = 1;
    return {
      put(at) { last = at; why = null; },
      get at() { return last; },
      go(want, reason) {
        if (reason !== why) {
          from = last && !still() ? [last[0] - want[0], last[1] - want[1]] : [0, 0]; why = reason; start = now();
          const far = Math.hypot(...from);
          time = far < 1 ? 0 : Math.min(1050, 380 + far * .9);
          way = (want[0] + from[0] / 2 < innerWidth / 2) === from[1] > 0 ? -1 : 1;  // the curve goes to the middle of the screen
        }
        const part = time ? Math.min(1, (now() - start) / time) : 1, left = 1 - ease(part), aside = part < 1 ? way * bend * Math.sin(Math.PI * ease(part)) : 0;
        last = [want[0] + from[0] * left - from[1] * aside, want[1] + from[1] * left + from[0] * aside];
        return {at: last, done: part === 1};
      },
    };
  }
  /* A line by hand around a box of this size, in px. A small box gets a loop. */
  function hand(w, h) {
    if (w < 60) return 'M' + Array.from({length: 48}, (_, i) => { const a = i * .152 - 1.9, far = 1.06 + .2 * i / 47; return `${(w / 2 + Math.cos(a) * w / 2 * far * 1.05).toFixed(1)} ${(h / 2 + Math.sin(a) * h / 2 * far * .97).toFixed(1)}`; }).join('L');
    const k = Math.min(w, h) * .42, o = 5;
    return `M${w * .3} ${-o}C${w * .6} ${-o - 4} ${w - k} ${-o - 2} ${w - k * .5} ${-o + 3}Q${w + o + 3} ${h * .1} ${w + o} ${h * .55}Q${w + o} ${h + o} ${w - k} ${h + o}C${w * .6} ${h + o + 4} ${w * .3} ${h + o + 1} ${k} ${h + o + 1}Q${-o - 2} ${h + o} ${-o - 1} ${h * .5}Q${-o} ${-o + 1} ${k} ${-o - 3}C${w * .2} ${-o - 6} ${w * .3} ${-o - 5} ${w * .42} ${-o - 7}`;
  }
  function drawing(size, d, more = {}) {
    const [svg, path] = ['svg', 'path'].map(tag => document.createElementNS('http://www.w3.org/2000/svg', tag));
    if (size) svg.setAttribute('viewBox', `0 0 ${size} ${size}`);
    svg.setAttribute('aria-hidden', 'true');
    for (const [name, value] of Object.entries({d, ...more})) path.setAttribute(name, value);
    svg.append(path);
    return {svg, path};
  }

  /* The layer is in #dock with the face, so the balloon has its styles, and agent.js knows when a person uses it. */
  let layer = null, one = null;  // one: the target of now, {at, key, arrives, lost}, or the way home, {home, done}
  const tip = glider(.16), corner = glider(0);
  const move = (node, [x, y]) => { node.style.transform = `translate(${x}px,${y}px)`; };
  function build() {
    const line = drawing(null, '', {pathLength: 1}), box = el('div', {class: 'guide', role: 'region', 'aria-label': 'What the AI agent points at'});
    layer = {box, path: line.path, size: '', mark: el('div', {class: 'guide-mark'}, line.svg), tell: el('div', {class: 'guide-tell'}), label: el('span', {class: 'guide-label'})};
    layer.cursor = el('div', {class: 'guide-cursor', 'aria-hidden': 'true'}, el('i', {class: 'guide-tap'}), drawing(27, 'M2 2l8.2 21.5 3.6-9 9-3.6z').svg, layer.label);
    box.append(layer.mark, layer.tell, layer.cursor);
    $('dock').append(box);
  }
  const footOf = () => phoneQuery.matches && layer?.box.classList.contains('says') ? layer.tell.offsetHeight : 0;
  const quiet = () => { layer.tell.replaceChildren(); layer.box.classList.remove('marks', 'says'); corner.put(null); };
  function drop() { layer?.box.remove(); layer = one = null; tip.put(null); }
  /* The agent can use the cursor again in go(). If not, the layer goes away. */
  function ends(go) { one = null; go(); if (!one) drop(); }

  /* The cursor goes from the face, or from the place where it is, to the target. arrives() makes the balloon. lost() runs when the target goes
     away. False: the page has no such target, and nothing changes. */
  function point(at, {from, label, arrives, lost}) {
    if (!find(at)) return false;
    if (!layer) { build(); tip.put(from); }
    quiet(); layer.label.replaceChildren(label);
    one = {at, key: JSON.stringify(at), arrives, lost};
    follow();
    return true;
  }
  function leave(home, done) {
    if (!layer) return done();
    quiet(); layer.box.classList.remove('far', 'up'); layer.box.dataset.side = 'here';
    one = {home, done};
    follow();
  }
  /* One picture. The page calls it after it has drawn itself. */
  function follow() {
    if (!one) return;
    const {classList, dataset} = layer.box;
    if (one.home) {
      const {at, done} = tip.go(one.home, 'home');
      move(layer.cursor, at);
      return done ? ends(one.done) : undefined;
    }
    const found = find(one.at);
    if (!found) return ends(one.lost);
    const said = classList.contains('says'), foot = footOf();
    const {side, at} = spot(found.hidden ? found.near() : found.tip, {w: innerWidth, h: innerHeight, foot}), clear = !found.hidden && side === 'here';
    const {at: stands, done} = tip.go(at, [one.key, side, found.hidden, foot > 0].join());
    dataset.side = side; move(layer.cursor, stands);
    classList.toggle('far', !clear); classList.toggle('up', side === 'up');
    if (done && !said) { classList.add('says'); layer.tell.replaceChildren(one.arrives()); }
    if (clear) {
      const {x, y, w, h} = found.box, size = `${Math.round(w)} ${Math.round(h)}`;
      move(layer.mark, [x, y]);
      if (size !== layer.size) { layer.size = size; layer.path.setAttribute('d', hand(w, h)); }
    }
    classList.toggle('marks', clear && done);
    if (!classList.contains('says')) return;
    const place = beside(at, side, {w: layer.tell.offsetWidth, h: layer.tell.offsetHeight}, {w: innerWidth, h: innerHeight, phone: phoneQuery.matches});
    dataset.corner = place.corner;
    move(layer.tell, corner.go([place.x, place.y], [one.key, side, place.corner].join()).at);
  }
  const reveal = () => { if (one?.at) find(one.at)?.reveal(); };
  return {find, node: nodeOf, spot, beside, point, leave, drop, draw: follow, reveal, get on() { return !!layer; }};
})();
