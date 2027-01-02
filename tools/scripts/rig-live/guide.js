/* The place on the page that a note of the agent points at. `rig note --at` names it, and reader.py gives it as note.at:
   {kind: 'question' | 'chart' | 'phase' | 'part', id, and for a question or a chart: step, started, and t for a chart}.
   A target is always a name: the page makes its nodes again, so a node that is kept can be gone. The name is never a part of a selector or of HTML.
   It uses the functions and the state of index.html when it looks, so index.html can come after it. */
'use strict';
const guide = (() => {
  const CHARTS = ['reading', 'writing', 'memory'];  // in the order of `charts`
  const PARTS = ['mac', 'track', 'result', 'test', 'measured'];
  const RING = 34, LEFT = 9, RIGHT = 11;  // px: the circle on a chart, and what stays free at the two sides of the screen
  const phoneQuery = matchMedia('(max-width:759px)');

  /* A box in the window, and where the tip of the cursor goes. The line around the box stays on the screen. */
  function boxOf({left, right, top, bottom}, wide, high, tip) {
    const x = Math.max(LEFT, left - wide[0]), to = Math.min(innerWidth - RIGHT, right + wide[1]), box = {x, y: top - high, w: to - x, h: bottom - top + 2 * high};
    return {box, tip: tip(box)};
  }
  /* The place of some words, without the free space of their row. */
  function wordsOf(nodes) {
    const all = nodes.map(node => { const range = document.createRange(); range.selectNodeContents(node); return range.getBoundingClientRect(); });
    const edge = (side, far) => far(...all.map(r => r[side]));
    return boxOf({left: edge('left', Math.min), right: edge('right', Math.max), top: edge('top', Math.min), bottom: edge('bottom', Math.max)}, [13, 15], 3, b => [b.x + b.w - 12, b.y + b.h + 3]);
  }
  const scroll = (node, inline = 'nearest') => node?.scrollIntoView({block: 'center', inline, behavior: still() ? 'auto' : 'smooth'});

  /* Each one gives null when the data has no such target. If the page has it and does not show it, `hidden` is true. reveal() shows it. */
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
      return seen() ? {hidden: false, ...wordsOf([num, name, ...(phoneQuery.matches ? [cost] : [])]), reveal} : {hidden: true, reveal};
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
      if (!node || route.view === 'scroll' && (middle < 0 || middle > box.clientWidth)) return {hidden: true, reveal};
      return {hidden: false, ...boxOf(node.getBoundingClientRect(), [4, 4], 4, b => [b.x + b.w - 30, b.y + b.h - 4 - Math.min(14, b.h / 4)]), reveal};
    },
    part({id}) {
      const title = PARTS.includes(id) && !$(id).hidden ? $(id).querySelector('h2') : null;
      return title && {hidden: false, ...wordsOf([title]), reveal: () => scroll(title)};
    },
  };
  /* The target in this picture of the page, in px of the window: null, {hidden: true, reveal} or {hidden: false, box: {x, y, w, h}, tip: [x, y], reveal}. */
  function find(at) {
    const step = store.data?.step;
    if (!at || !store.data?.campaign) return null;
    if (at.step != null && !(step?.id === at.step && Math.abs(step.started - at.started) < 1)) return null;  // a test that runs again keeps its id
    return KINDS[at.kind](at);
  }
  return {find};
})();
