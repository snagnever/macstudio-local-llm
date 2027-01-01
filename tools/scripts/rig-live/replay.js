/* The live text of a recording. The service gives it in parts (texts() of reader.py), and at() gives the `live` of one time, in the format of
   the live text and with `seen`: how much of the text was there at that time. So talk.js shows it as it shows the text of now.
   The page keeps the part of now and the next one, so a step of 20 MB does not come at once. */
'use strict';
const replayed = (() => {
  const KEEP = 3;          // parts: the one of now, the next one and the one before
  const AGAIN_MS = 5000;   // from a failure to the next try
  const ROW_S = .3;        // live_text.py writes a row each .25 s, so its text came in this time before the row
  let key = null, parts = [], asks = null, failed = -Infinity, one = null;  // one: the answer on the screen

  const between = (from, to, x) => Math.min(1, Math.max(0, (x - from) / (to - from || 1)));
  function until(times, x) {  // how many of them came until x
    let low = 0, high = times.length;
    while (low < high) { const i = (low + high) >> 1; if (times[i] <= x) low = i + 1; else high = i; }
    return low;
  }

  function prepared({rows, read, text: asked, question, started, until: end, ended}, step) {
    const texts = ['', ''], times = [], sizes = [[0, 0]], tokens = [];
    for (const [at, part, value] of rows) { texts[part] += value; times.push(at); sizes.push(texts.map(t => t.length)); }
    const [thinking, answer] = texts, whole = thinking.length + answer.length, first = rows.find(([, part]) => part === 1);
    const record = step.records.find(r => r.kind === 'question' && r.question === question && r.t >= end - 1), output = record?.output ?? null;
    const add = (size, n) => { const last = tokens.at(-1) ?? [0, 0]; if (size > last[0] && n >= last[1]) tokens.push([size, n]); };
    for (const [t, , n] of step.requests.find(r => r.start >= started - 1 && r.start <= end)?.points ?? []) {  // the samples of the engine
      const [a, b] = sizes[until(times, t - started)];
      if (n && a + b < whole && n <= (output ?? Infinity)) add(a + b, n);
    }
    if (output) add(whole, output);
    const live = {question, started, until: end, read: null, thinking, answer, chars: [thinking.length, answer.length], answer_at: first ? started + first[0] : null,
      ended: null, tokens, asked: asked ?? '', seen: {read: 0, thinking: 0, answer: 0}};
    return {live, ended, times, sizes, reads: [[0, 0], ...read.map(([at, done, total]) => [at, total ? done / total : 0])], prompt: read.at(-1)?.slice(2)};
  }

  function move({live, ended, times, sizes, reads, prompt}, t) {  // the answer as it was at this time
    const s = t - live.started, over = t >= live.until, i = over ? times.length : until(times, s);
    const part = i < times.length ? between(Math.max(times[i - 1] ?? 0, times[i] - ROW_S), times[i], s) : 0;
    const [thinking, answer] = [0, 1].map(k => sizes[i][k] + part * ((sizes[i + 1] ?? sizes[i])[k] - sizes[i][k]));
    const r = until(reads.map(([at]) => at), s), [from, to] = [reads[Math.max(0, r - 1)], reads[r]];
    const read = over || thinking + answer > 0 ? 1 : to ? from[1] + (to[1] - from[1]) * between(from[0], to[0], s) : from[1];
    Object.assign(live, {ended: over ? ended : null, seen: {read, thinking, answer}, read: prompt ? [read * prompt[0], ...prompt] : null});
  }

  async function ask(campaign, step, t) {
    if (asks || performance.now() < failed + AGAIN_MS) return;
    const stop = asks = new AbortController();
    let part = null;
    try {
      const response = await fetch(`/api/texts?campaign=${encodeURIComponent(campaign.id)}&step=${encodeURIComponent(step.id)}&t=${t}`, {signal: stop.signal});
      if (response.ok) part = await response.json();
    } catch { /* below */ }
    if (asks !== stop) return;  // the page shows another recording
    asks = null;
    if (!part) { failed = performance.now(); return; }
    failed = -Infinity;
    parts = [...parts, {from: part.from ?? -Infinity, next: part.next ?? Infinity, tries: part.tries.map(row => prepared(row, step))}].slice(-KEEP);
    drawn = {};  // also when the recording does not play
  }

  function reset() { asks?.abort(); asks = one = key = null; parts = []; failed = -Infinity; }
  return {
    reset,
    /* The live text at this time, or null. Until a part comes, the answer before it stays, so the page does not jump. */
    at(campaign, step, t) {
      const now = `${campaign?.id}/${step?.id}/${step?.started}`;
      if (key !== now) { reset(); key = now; }
      if (!step?.texts) return null;
      const find = x => parts.find(p => x >= p.from && x < p.next), part = find(t);
      if (!part) { ask(campaign, step, t); if (failed > -Infinity && !asks) one = null; return one?.live ?? null; }
      if (part.next < Infinity && !find(part.next)) ask(campaign, step, part.next);
      one = part.tries.findLast(found => found.live.started <= t) ?? null;
      if (one) move(one, t);
      return one?.live ?? null;
    },
  };
})();
