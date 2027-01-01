/* The movement of what is new on the page: it comes from below, fast at first, and stops slowly.
   The curve and the time are the ones of the digits of OpenCode (packages/ui/src/components/animated-number.css).
   Nothing moves when still() says so: the page shows the last state at once. index.html has the styles of the digits and the words. */
'use strict';
const motion = (() => {
  const TIME = .56;     // s, also in --roll of index.html
  const EVERY = .5;     // s between two values of a number: each roll has time to slow down
  const WAVE = .02;     // s between two squares that the model read at the same time
  const LONGEST = 30;   // turns of a digit in one roll. More turns look the same
  const FILM = [0, .45, 0, .7, 1];  // the frames that go through a square: 0 is gray, and the others say how blue
  const COMET = 16;     // columns of dots in the thick front of an answer. The last half of them gets thin
  let until = 0;        // the page draws again until this time

  const now = () => performance.now() / 1000;
  const keep = time => { until = Math.max(until, time + .05); };  // and one picture more, for the last state
  function ease(x) {  // cubic-bezier(.22, 1, .36, 1)
    if (x <= 0 || x >= 1) return x <= 0 ? 0 : 1;
    let low = 0, high = 1, t = x;
    for (let i = 0; i < 20; i++) {
      if (3 * .22 * t * (1 - t) ** 2 + 3 * .36 * t * t * (1 - t) + t ** 3 < x) low = t; else high = t;
      t = (low + high) / 2;
    }
    return 1 - (1 - t) ** 3;
  }
  /* The part of a movement that is done, from 0 to 1. */
  function part(start) {
    if (still() || now() >= start + TIME) return 1;
    keep(start + TIME);
    return ease((now() - start) / TIME);
  }
  /* The way that is left. Movements add up: a new one does not stop the one before it. A move is [start, way]. */
  function rest(moves) {
    while (moves.length && part(moves[0][0]) === 1) moves.shift();
    return moves.reduce((sum, [start, way]) => sum + way * (1 - part(start)), 0);
  }

  /* The squares: the time when each one starts to roll. The ones that are full in the first picture do not roll. */
  function squares(lane, key, full) {
    const first = lane.key !== key;
    if (first) Object.assign(lane, {key, starts: []});
    let wave = 0;
    return full.map((is, i) => {
      if (!is) { lane.starts[i] = null; return 0; }
      lane.starts[i] ??= first ? -Infinity : now() + Math.min(.4, WAVE * wave++);
      return part(lane.starts[i]);
    });
  }

  /* The parts of the frames that a square shows during its movement: [top, height, blue]. */
  function film(done, height, space = 2) {
    const place = done * (FILM.length - 1), parts = [];
    FILM.forEach((blue, i) => {
      const top = (i - place) * (height + space), from = Math.max(0, top), to = Math.min(height, top + height);
      if (to > from) parts.push([from, to - from, blue]);
    });
    return parts;
  }

  /* The front of an answer, like a comet. grown(tokens): the size of the dot that ends at this token, from 0 to 1.
     near(columns): 1 in the thick part and 0 behind it. The thick part gets thin when the model stops.
     It keeps the times of the tokens and not of the dots, because a dot can become more tokens at any time. */
  function front(lane, key, written, writes) {
    let one = lane.front;
    const first = one?.key !== key;
    if (first || written < one.seen.at(-1)[1]) one = lane.front = {key, seen: [[-Infinity, written]], stop: first ? -Infinity : one.stop};
    if (written > one.seen.at(-1)[1]) one.seen.push([now(), written]);
    while (one.seen.length > 1 && one.seen[1][0] < now() - TIME) one.seen.shift();
    if (writes) one.stop = null; else one.stop ??= now();
    const {seen} = one, glow = still() ? 0 : writes ? 1 : 1 - part(one.stop);
    return {
      grown(tokens) {
        const i = seen.findIndex(([, n]) => n >= tokens);
        if (i <= 0) return 1;
        const [[t0, n0], [t1, n1]] = [seen[i - 1], seen[i]];
        return part(t0 === -Infinity ? t1 : t0 + (t1 - t0) * (tokens - n0) / (n1 - n0));
      },
      near(columns) {
        const x = Math.min(1, Math.max(0, 2 * columns / COMET - 1));
        return glow * (1 - x * x * (3 - 2 * x));
      },
    };
  }

  /* A box of text that goes to a new place. A way that is longer than the box is a jump. */
  const boxes = new Map();
  function follow(box, place) {
    const one = boxes.get(box), way = one ? place - one.place : 0;
    if (one && Math.abs(way) < 1) return;  // the browser rounds the place
    const moves = one && way > 0 && way <= box.clientHeight && !still() ? [...one.moves, [now(), way]] : [];
    boxes.set(box, {place, moves});
    box.scrollTop = place - rest(moves);
  }
  function slide(box) {
    const one = boxes.get(box);
    if (one?.moves.length) box.scrollTop = one.place - rest(one.moves);
  }

  /* A text with numbers. Its digits roll like a counter, and the text of the node always has the value.
     A number keeps its movement by the words after it, so "9 tokens" can become "10 tokens, 2 times the median". */
  const texts = new Map();
  const turns = n => n < LONGEST ? n : LONGEST - 10 + n % 10;
  function number(node, value) {
    let one = texts.get(node);
    if (still()) {
      if (one) { texts.delete(node); node.textContent = value; } else text(node, value);
      return;
    }
    if (!one) texts.set(node, one = {value: null, shape: null, at: -Infinity, numbers: []});
    if (one.value !== value) {
      const found = [...value.matchAll(/(\d[\d,]*)([^\d]*)/g)].map(([, digits, words]) => ({digits, words, n: +digits.replaceAll(',', ''), key: words.replace(/,.*/, '').trim()}));
      const shape = value.replace(/\d[\d,]*/g, '#'), waits = shape === one.shape && now() < one.at + EVERY && found.every(({n}, i) => n >= one.numbers[i].n);
      if (waits) keep(one.at + EVERY);
      else {
        for (const number of found) {
          const old = one.numbers.find(({key}) => key === number.key);
          number.moves = !old || number.n < old.n ? [] : number.n > old.n ? [...old.moves, [now(), old.n, number.n]] : old.moves;
          number.nodes = [...number.digits].map(c => c === ',' ? c : el('span', {class: 'digit'}, c));
        }
        Object.assign(one, {value, shape, at: now(), numbers: found});
        node.replaceChildren(...[value.match(/^[^\d]*/)[0], ...found.flatMap(({nodes, words}) => [...nodes, words])].filter(Boolean));
      }
    }
    for (const number of one.numbers) if (number.moves.length) roll(number);
  }
  function roll({n, moves, nodes}) {
    const digits = nodes.filter(node => node !== ',').reverse();
    digits.forEach((node, i) => {
      const size = 10 ** i, whole = Math.floor(n / size);
      digit(node, whole, whole - rest(moves.map(([start, from, to]) => [start, turns(Math.floor(to / size) - Math.floor(from / size))])), i > 0);
    });
    while (moves.length && part(moves[0][0]) === 1) moves.shift();
  }
  /* One digit on its way. whole: its last value, with the digits before it. place: where it is now. high: a zero here is before the number, so it does not show. */
  function digit(node, whole, place, high) {
    const low = Math.floor(place + 1e-6), up = Math.max(0, place - low);
    if (low === whole && up < 1e-3) return node.setAttribute('class', 'digit');
    node.setAttribute('data-a', high && low < 1 && whole < 10 ? '' : String(low % 10));
    node.setAttribute('data-b', String((low + 1) % 10));
    node.setAttribute('style', `--up:${up.toFixed(3)}`);
    node.setAttribute('class', 'digit roll');
  }

  /* A word that changes: the old one goes out above, and the new one comes from below. */
  function word(node, value) {
    const old = node.textContent;
    if (old === value) return;
    if (!old || still()) { node.textContent = value; return; }
    const turn = el('span', {class: 'turn', 'data-old': old}, el('span', {}, value));
    turn.addEventListener('animationend', () => { if (node.firstChild === turn) node.textContent = value; });  // a part of the page that shows again does not repeat it
    node.replaceChildren(turn);
  }
  return {squares, film, front, follow, slide, number, word, ease, digit, LONGEST, leave: box => boxes.delete(box), get moving() { return now() < until; }};
})();
