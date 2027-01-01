/* What comes on the screen: another screen, a part that a person opens, the bars and the numbers of a result.
   motion.js moves what the model does, and this file moves what a person opens or reaches with the scroll.
   Only transform and opacity change, so nothing has a new layout. Nothing moves when still() says so. index.html has the styles. */
'use strict';
const enter = (() => {
  const EASE = 'cubic-bezier(.33,1,.68,1)', BAR_EASE = 'cubic-bezier(.65,0,.35,1)';  // also --ease in index.html. A bar starts slowly too, so the eye can follow it
  const LEAVE_MS = 110, COME_MS = 380, VIEW_MS = 320;
  const GROW_MS = 850, NEXT_MS = 45, MOST = 8;  // a bar, the time between two bars that come together, and the most of these times
  const LIVE_MS = 560;  // a live value, as in motion.js

  /* Another screen. The old one goes at once, and the new one comes with its data. New data of the same screen moves nothing. */
  const SCREEN = ['which', 'title', 'about', 'rivals', 'state', 'top', 'data', 'list'];
  let leaving = [], waits = true;  // waits: the screen has no data yet
  const from = way => [{opacity: 0, transform: `translateY(${way}px)`}, {opacity: 1, transform: 'none'}];
  function leaves() {
    waits = true; forget(); shows();
    if (!still()) leaving = SCREEN.map(id => $(id).animate({opacity: [1, 0]}, {duration: LEAVE_MS, fill: 'forwards'}));
  }
  function shows() { for (const one of leaving) one.cancel(); leaving = []; }  // the data or the words of the page are here
  function comes() {
    if (!waits) return;
    waits = false;
    findBars();  // a screen that comes back can have the same nodes
    if (!still()) for (const id of SCREEN) $(id).animate(from(8), {duration: COME_MS, easing: EASE});
  }
  function view() { if (!still()) $('route').animate(from(6), {duration: VIEW_MS, easing: EASE}); }

  /* A part that opens in the page. Only the click of a person starts it, because new data can make the same nodes again.
     It is an attribute and not a class, because the page writes the class of a question again. */
  function opens(node) {
    if (still()) return;
    node.dataset.comes = '';
    node.addEventListener('animationend', () => delete node.dataset.comes, {once: true});
  }
  function clicked({target}) {
    const summary = target.closest('summary'), opener = target.closest('#model-open,#rival-open,#fold');
    if (summary && !summary.parentNode.open) opens(summary.parentNode);  // it opens after this event
    const part = opener && $(opener.getAttribute('aria-controls'));
    if (part && !part.hidden) opens(part);
  }

  /* The bars of the phases and of the result. Each one grows one time on a screen, when a person sees it. New data makes the nodes again, so
     the start stays with the place of the bar and not with its node: a bar that grew is there at once, and one that grows goes on. */
  const BARS = ['.rail', '.sizes>span', '.axis>div', '.way', '.bill .parts', '.phase .bar-of'];
  let starts = new Map(), known = new WeakMap(), sight = null;
  const barsOf = box => [...box.children].filter(one => one.matches('i'));
  function findBars() {
    if (still() || !store.data) return;
    for (const id of ['route', 'result']) {
      const count = {}, shown = id === 'route' ? route.view : $(id).querySelector('.pick [aria-pressed=true]')?.textContent ?? '';
      for (const box of $(id).querySelectorAll(BARS.join())) {
        const kind = BARS.findIndex(one => box.matches(one)), key = [id, shown, kind, count[kind] = (count[kind] ?? 0) + 1].join();
        if (known.has(box)) continue;
        known.set(box, key);
        if (starts.has(key)) grow(box, starts.get(key)); else { box.dataset.waits = ''; sight?.observe(box); }
      }
    }
  }
  function seen(entries) {
    let place = 0;
    for (const {target, isIntersecting} of entries) {
      const key = known.get(target);
      if (!isIntersecting || !key) continue;
      sight.unobserve(target);
      if (!starts.has(key)) starts.set(key, performance.now() + NEXT_MS * Math.min(MOST, place++));
      grow(target, starts.get(key));
    }
  }
  function grow(box, start) {
    const since = performance.now() - start;
    delete box.dataset.waits;
    if (still() || since >= GROW_MS) return;
    const play = (node, frames) => { node.animate(frames, {duration: GROW_MS, easing: BAR_EASE, fill: 'backwards'}).currentTime = since; };
    const bars = barsOf(box), places = bars.map(bar => bar.offsetLeft - bars[0].offsetLeft);
    bars.forEach((bar, i) => {
      bar.style.transformOrigin = bar.matches('.axis .before') ? '100% 0' : `${-places[i]}px 0`;  // the parts of a bar grow as one
      play(bar, {transform: ['scaleX(0)', 'scaleX(1)']});
    });
    for (const dot of box.children) if (dot.matches('u')) play(dot, {opacity: [0, 0, 1]});
    for (const node of numbersOf(box)) roll(node, null, start, GROW_MS);
  }
  function numbersOf(box) {  // the numbers that say the same as the bar
    const all = (root, names) => [...root?.querySelectorAll(names) ?? []];
    switch (BARS.findIndex(one => box.matches(one))) {
      case 0: return all(box.parentNode, '.n');
      case 1: return [box.nextElementSibling].filter(Boolean);
      case 2: return all(box.closest('tr'), '.before>b,.after>b');
      case 3: return [...all(box, 'b'), ...(box.previousElementSibling?.matches('.times') ? [box.previousElementSibling] : [])];
      case 4: return all(box.parentNode, '.all');
      default: return all(box.closest('.phase'), '.score>span');
    }
  }
  function forget() { starts = new Map(); known = new WeakMap(); sight?.disconnect(); }

  /* The numbers roll like the tokens of an answer (motion.js). The text of a node always has the real value, and its own text comes back at the end. */
  const NUMBER = /\d[\d,]*(?:\.\d+)?/g, rolls = new Map();
  const valueOf = digits => +digits.replaceAll(',', ''), valuesIn = words => [...words.matchAll(NUMBER)].map(([digits]) => valueOf(digits));
  function roll(node, before, start, duration) {  // before: the old numbers of the node. null: from zero
    if (rolls.has(node)) end(node);
    const numbers = [], hosts = [];
    let at = 0;
    const open = host => {
      if (host.classList.contains('unseen')) return;
      const old = [...host.childNodes], made = old.flatMap(child => child.nodeType === 3 ? digitsOf(child) : (open(child), [child]));
      if (made.length === old.length) return;
      host.replaceChildren(...made);
      hosts.push({host, old, made});
    };
    const digitsOf = own => {
      const words = own.data, parts = [];
      let done = 0;
      for (const {0: digits, index} of words.matchAll(NUMBER)) {
        const was = before ? before[at] : 0, value = valueOf(digits), decimals = digits.split('.')[1]?.length ?? 0, size = 10 ** decimals;
        at++;
        if (was === value || /\bof $/.test(words.slice(0, index))) continue;  // "88 of 100": the whole does not move
        const nodes = [...digits].map(c => /\d/.test(c) ? el('span', {class: 'digit'}, c) : document.createTextNode(c));
        parts.push(document.createTextNode(words.slice(done, index)), ...nodes);
        done = index + digits.length;
        numbers.push({digits: nodes.filter(one => one.nodeType !== 3).reverse(), from: Math.round(was * size), to: Math.round(value * size), decimals});
      }
      return parts.length ? [...parts, document.createTextNode(words.slice(done))] : [own];
    };
    open(node);
    if (!numbers.length) return;
    rolls.set(node, {numbers, hosts, start, duration});
    turn(node, performance.now());
  }
  function end(node) {
    for (const {host, old, made} of rolls.get(node).hosts) if (made.length === host.childNodes.length && made.every((one, i) => one === host.childNodes[i])) host.replaceChildren(...old);  // the page did not write it again
    rolls.delete(node);
  }
  function turn(node, now) {
    const {numbers, start, duration} = rolls.get(node), left = 1 - motion.ease((now - start) / duration);
    if (!left || still()) return end(node);
    for (const {digits, from, to, decimals} of numbers) digits.forEach((digit, i) => {
      const size = 10 ** i, whole = Math.floor(to / size), way = whole - Math.floor(from / size);
      motion.digit(digit, whole, whole - Math.sign(way) * Math.min(motion.LONGEST, Math.abs(way)) * left, i > decimals);
    });
  }
  function draw() { for (const node of [...rolls.keys()]) if (node.isConnected) turn(node, performance.now()); else rolls.delete(node); }

  /* A live value that is new: a speed, the memory or a sensor. It rolls from the old one. A value that changes again at once does not roll, for example
     in a fast recording, and a value of the pointer does not roll. */
  const values = new WeakMap();
  function value(node, pointed = false) {
    const old = values.get(node), words = node.textContent, at = performance.now();
    if (old?.words === words) return;
    values.set(node, {words, at, pointed});
    const before = old ? valuesIn(old.words) : null;
    if (still() || pointed || old && (old.pointed || at - old.at <= LIVE_MS || before.length !== valuesIn(words).length)) return;
    roll(node, before, at, LIVE_MS);
  }

  function listen() {
    sight = new IntersectionObserver(seen, {rootMargin: '0px 0px -6% 0px'});
    for (const id of ['route', 'result']) new MutationObserver(findBars).observe($(id), {childList: true, subtree: true});  // before the browser draws the new nodes
    document.addEventListener('click', clicked);
  }
  return {leaves, shows, comes, view, value, draw, listen};
})();
