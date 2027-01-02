/* The agent that runs the campaign and its notes: the pill at the bottom of the screen (#dock) and the list of all the notes (#agent-notes).
   The data is `notes` of reader.py, [{t, agent, text, phase}] with the oldest first. `rig note` writes them. The page knows the agent only by
   its notes: it never says that the agent does something now.
   It uses the small functions of index.html when it draws, so index.html can come after it. All the text goes in as text. innerHTML gets only the
   drawings of this file. */
'use strict';
const agent = (() => {
  /* The logos are trademarks of their companies. The page shows them only to say which agent writes. A new agent needs a line here, in NAMES and
     in AGENTS of rig.py. Every other name gets the robot. */
  const LOGOS = {
    claude: '<svg viewBox="0 0 256 257" aria-hidden="true"><path fill="#D97757" fill-rule="evenodd" d="m50.228 170.321 50.357-28.257.843-2.463-.843-1.361h-2.462l-8.426-.518-28.775-.778-24.952-1.037-24.175-1.296-6.092-1.297L0 125.796l.583-3.759 5.12-3.434 7.324.648 16.202 1.101 24.304 1.685 17.629 1.037 26.118 2.722h4.148l.583-1.685-1.426-1.037-1.101-1.037-25.147-17.045-27.22-18.017-14.258-10.37-7.713-5.25-3.888-4.925-1.685-10.758 7-7.713 9.397.649 2.398.648 9.527 7.323 20.35 15.75L94.817 91.9l3.889 3.24 1.555-1.102.195-.777-1.75-2.917-14.453-26.118-15.425-26.572-6.87-11.018-1.814-6.61c-.648-2.723-1.102-4.991-1.102-7.778l7.972-10.823L71.42 0 82.05 1.426l4.472 3.888 6.61 15.101 10.694 23.786 16.591 32.34 4.861 9.592 2.592 8.879.973 2.722h1.685v-1.556l1.36-18.211 2.528-22.36 2.463-28.776.843-8.1 4.018-9.722 7.971-5.25 6.222 2.981 5.12 7.324-.713 4.73-3.046 19.768-5.962 30.98-3.889 20.739h2.268l2.593-2.593 10.499-13.934 17.628-22.036 7.778-8.749 9.073-9.657 5.833-4.601h11.018l8.1 12.055-3.628 12.443-11.342 14.388-9.398 12.184-13.48 18.147-8.426 14.518.778 1.166 2.01-.194 30.46-6.481 16.462-2.982 19.637-3.37 8.88 4.148.971 4.213-3.5 8.62-20.998 5.184-24.628 4.926-36.682 8.685-.454.324.519.648 16.526 1.555 7.065.389h17.304l32.21 2.398 8.426 5.574 5.055 6.805-.843 5.184-12.962 6.611-17.498-4.148-40.83-9.721-14-3.5h-1.944v1.167l11.666 11.406 21.387 19.314 26.767 24.887 1.36 6.157-3.434 4.86-3.63-.518-23.526-17.693-9.073-7.972-20.545-17.304h-1.36v1.814l4.73 6.935 25.017 37.59 1.296 11.536-1.814 3.76-6.481 2.268-7.13-1.297-14.647-20.544-15.1-23.138-12.185-20.739-1.49.843-7.194 77.448-3.37 3.953-7.778 2.981-6.48-4.925-3.436-7.972 3.435-15.749 4.148-20.544 3.37-16.333 3.046-20.285 1.815-6.74-.13-.454-1.49.194-15.295 20.999-23.267 31.433-18.406 19.702-4.407 1.75-7.648-3.954.713-7.064 4.277-6.286 25.47-32.405 15.36-20.092 9.917-11.6-.065-1.686h-.583L44.07 198.125l-12.055 1.555-5.185-4.86.648-7.972 2.463-2.593 20.35-13.999-.064.065Z"/></svg>',
    codex: '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="#111" fill-rule="evenodd" d="M8.086.457a6.105 6.105 0 013.046-.415c1.333.153 2.521.72 3.564 1.7a.117.117 0 00.107.029c1.408-.346 2.762-.224 4.061.366l.063.03.154.076c1.357.703 2.33 1.77 2.918 3.198.278.679.418 1.388.421 2.126a5.655 5.655 0 01-.18 1.631.167.167 0 00.04.155 5.982 5.982 0 011.578 2.891c.385 1.901-.01 3.615-1.183 5.14l-.182.22a6.063 6.063 0 01-2.934 1.851.162.162 0 00-.108.102c-.255.736-.511 1.364-.987 1.992-1.199 1.582-2.962 2.462-4.948 2.451-1.583-.008-2.986-.587-4.21-1.736a.145.145 0 00-.14-.032c-.518.167-1.04.191-1.604.185a5.924 5.924 0 01-2.595-.622 6.058 6.058 0 01-2.146-1.781c-.203-.269-.404-.522-.551-.821a7.74 7.74 0 01-.495-1.283 6.11 6.11 0 01-.017-3.064.166.166 0 00.008-.074.115.115 0 00-.037-.064 5.958 5.958 0 01-1.38-2.202 5.196 5.196 0 01-.333-1.589 6.915 6.915 0 01.188-2.132c.45-1.484 1.309-2.648 2.577-3.493.282-.188.55-.334.802-.438.286-.12.573-.22.861-.304a.129.129 0 00.087-.087A6.016 6.016 0 015.635 2.31C6.315 1.464 7.132.846 8.086.457zm-.804 7.85a.848.848 0 00-1.473.842l1.694 2.965-1.688 2.848a.849.849 0 001.46.864l1.94-3.272a.849.849 0 00.007-.854l-1.94-3.393zm5.446 6.24a.849.849 0 000 1.695h4.848a.849.849 0 000-1.696h-4.848z"/></svg>',
    qwen: '<svg viewBox="0 0 141.38 140" aria-hidden="true"><path fill="#6D44E8" fill-rule="evenodd" d="m140.93 85-16.35-28.33-1.93-3.34 8.66-15a3.323 3.323 0 0 0 0-3.34l-9.62-16.67c-.3-.51-.72-.93-1.22-1.22s-1.07-.45-1.67-.45H82.23l-8.66-15a3.33 3.33 0 0 0-2.89-1.67H51.43c-.59 0-1.17.16-1.66.45-.5.29-.92.71-1.22 1.22L32.19 29.98l-1.92 3.33H12.96c-.59 0-1.17.16-1.66.45-.5.29-.93.71-1.22 1.22L.45 51.66a3.323 3.323 0 0 0 0 3.34l18.28 31.67-8.66 15a3.32 3.32 0 0 0 0 3.34l9.62 16.67c.3.51.72.93 1.22 1.22s1.07.45 1.67.45h36.56l8.66 15a3.35 3.35 0 0 0 2.89 1.67h19.25a3.34 3.34 0 0 0 2.89-1.67l18.28-31.67h17.32c.6 0 1.17-.16 1.67-.45s.92-.71 1.22-1.22l9.62-16.67a3.323 3.323 0 0 0 0-3.34ZM51.44 3.33 61.07 20l-9.63 16.66h76.98l-9.62 16.66H45.67l-11.54-20zM57.21 120H22.58l9.63-16.67h19.25l-38.5-66.67h19.25l9.62 16.67L68.78 100l-11.55 20Zm61.59-33.34-9.62-16.67-38.49 66.67-9.63-16.67 9.63-16.66 26.94-46.67h23.1l17.32 30z"/></svg>',
    opencode: '<svg viewBox="0 0 240 300" aria-hidden="true"><path d="M180 240H60V120H180V240Z" fill="#CFCECD"/><path d="M180 60H60V240H180V60ZM240 300H0V0H240V300Z" fill="#211E1E"/></svg>'
  };
  const NAMES = {claude: 'Claude', codex: 'Codex', qwen: 'Qwen', opencode: 'OpenCode'};
  const ROBOT = '<svg viewBox="0 0 40 40" aria-hidden="true"><path d="M20 12V8.5"/><circle cx="20" cy="7.5" r="1.8"/><rect x="9.5" y="12.5" width="21" height="17" rx="5.5"/><path d="M16 18.5v3M24 18.5v3M17 25.5h6M6.5 19.5v4M33.5 19.5v4"/></svg>';
  const ARROW = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 10l4-4 4 4"/></svg>', CROSS = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8"/></svg>';
  const CALL_MS = 1100, WORD_MS = 62, FIRST_MS = 420;  // the pill calls, and then the words come in
  const OPEN_MS = 20000, LOOK_MS = 250;  // a note closes after this time. index.html has it too (agent-drain)
  const REST_MS = 8000, AWAY_MS = 1200, LEAVES_MS = 220, LEAST = .3;  // the pill closes to its logo. LEAST: the smallest size that a note grows from
  const LIVE_S = 60, RECENT_S = 600;  // the sign "Live", and the age of a note that still comes in or that opens the text of the pill

  let view = null, node = null, ages = [], list = null, button = null;  // what the dock shows, and its nodes that change
  let seen = null, drawn = null, rows = null;  // seen: the campaign and the time of its last note
  let timers = [], shrink = 0, over = false, width = 0;
  const later = (ms, go) => timers.push(setTimeout(go, ms));
  const stop = () => { timers.forEach(clearTimeout); timers = []; };
  const make = (tag, name, ...children) => el(tag, name ? {class: name} : {}, ...children);
  const drawing = (tag, name, code) => { const one = make(tag, name); one.innerHTML = code; return one; };
  const notes = () => store.data?.notes ?? [], last = () => notes().at(-1);
  const known = (table, id) => id != null && Object.hasOwn(table, id) ? table[id] : null;
  const nameOf = id => known(NAMES, id) ?? id ?? 'AI agent';
  const logoOf = id => { const logo = known(LOGOS, id); return drawing('span', `agent-logo${logo ? '' : ' robot'}`, logo ?? ROBOT); };
  const whoRuns = id => id == null ? 'An AI agent runs this campaign' : `${nameOf(id)}, an AI agent, runs this campaign`;
  const writers = () => [...new Set(notes().map(n => n.agent).reverse())];  // the last writer is first
  const titleOf = () => `Notes from ${writers().map(id => id == null ? 'the AI Agent' : nameOf(id)).join(' and ')}`;
  const ageOf = t => { const s = clock.now() - t; return s < 3 ? 'now' : s < 60 ? `${Math.floor(s)} s ago` : s < 5400 ? `${Math.floor(s / 60)} min ago` : s < 172800 ? `${Math.floor(s / 3600)} h ago` : `${Math.floor(s / 86400)} days ago`; };
  const recent = () => clock.now() - last().t < RECENT_S;
  const ageNode = () => { const one = make('span', 'agent-age', ageOf(last().t)); ages.push(one); return one; };
  const phaseOf = (note, phases) => { const phase = phases.find(p => p.id === note.phase); return phase ? `Phase ${phase.number}: ${phase.name}` : null; };
  const inUse = () => over || ($('dock').contains(document.activeElement) && document.activeElement.matches(':focus-visible'));

  /* All the notes, the newest first, below the day of each one. */
  function listOf() {
    const phases = phasesOf(store.data.campaign), many = writers().length > 1, out = [];
    let day = null;
    for (const note of [...notes()].reverse()) {
      if (date(note.t) !== day) {
        day = date(note.t);
        out.push(make('h3', '', day === date(clock.now()) ? `Today, ${day}` : day), make('ol'));
      }
      const phase = phaseOf(note, phases), below = [...(many ? [logoOf(note.agent), `${nameOf(note.agent)}${phase ? '. ' : ''}`] : []), phase].filter(Boolean);
      out.at(-1).append(make('li', '', make('time', '', hour(note.t)), make('div', '', make('p', '', note.text), below.length ? make('small', '', ...below) : null)));
    }
    return out;
  }
  function drawList() {
    const {campaign} = store.data, all = notes(), many = writers().length > 1;
    $('agent-notes').hidden = !all.length;
    if (!all.length) return;
    const key = JSON.stringify([campaign.id, campaign.closed, all, phasesOf(campaign).map(p => [p.id, p.number, p.name]), date(clock.now())]);
    if (key === rows) return;
    rows = key;
    text($('agent-notes-title'), titleOf());
    text($('agent-notes-brief'), `${fmt(all.length)} note${all.length === 1 ? '' : 's'}`);
    text($('agent-notes-role'), `${many ? 'AI agents' : 'An AI agent'} ${campaign.closed ? 'ran the tests, followed them and wrote' : many ? 'start the tests, follow them and write' : 'starts the tests, follows them and writes'} these notes. A person approved the plan.`);
    $('agent-notes-list').replaceChildren(...listOf());
    if (view === 'history') { list.replaceChildren(...listOf()); }
  }

  /* The larger one grows from the place of the smaller one, or goes back to it, so the eye follows it. Only transform and opacity change. */
  function show(name, next, most = null) {
    const dock = $('dock'), old = node, held = dock.contains(document.activeElement);
    small(false);
    dock.hidden = false;  // a hidden element has no size to measure
    next.classList.add('agent-view');
    next.style.width = most ? `${Math.min(most, innerWidth - 40)}px` : 'max-content';
    dock.append(next);
    const grows = old ? next.offsetWidth / old.offsetWidth : 1;
    if (grows > 1) next.style.setProperty('--from', Math.max(LEAST, 1 / grows));
    else old?.style.setProperty('--to', Math.max(LEAST, grows));
    dock.dataset.view = view = name; node = next; width = innerWidth;
    if (held) button?.focus({preventScroll: true});  // the button with the focus goes away
    if (old) { old.inert = true; old.classList.add('goes'); setTimeout(() => old.remove(), LEAVES_MS); }
    tick();
  }
  /* With no activity, the pill closes to its logo. The pointer, the keyboard or a new note opens it. */
  function small(on) { clearTimeout(shrink); $('dock').classList.toggle('small', on); }
  function restIn(ms) { clearTimeout(shrink); shrink = setTimeout(() => { if (view === 'pill' && !inUse()) small(true); }, ms); }
  function pill(calls = false) {
    stop(); ages = [];
    const {agent: id} = last();
    button = el('button', {class: 'agent-pill', type: 'button', 'aria-label': `${whoRuns(id)}. Open its last note`}, make('i', 'agent-body'), make('span', 'agent-disc', logoOf(id)), make('b', '', calls ? 'New note' : nameOf(id)), calls ? null : ageNode());
    button.onclick = () => note();
    show('pill', button);
    $('dock').classList.toggle('calls', calls);
    if (!calls) recent() ? restIn(REST_MS) : small(!inUse());
  }
  function shut() {
    const one = drawing('button', 'agent-shut', CROSS);
    one.setAttribute('type', 'button'); one.setAttribute('aria-label', 'Close');
    one.onclick = () => pill();
    return one;
  }
  function note(comes = false) {
    stop(); ages = [];
    const one = last(), all = one.text.split(' ').map(word => make('span', 'agent-word', word)), phase = phaseOf(one, phasesOf(store.data.campaign));
    const box = make('div', 'agent-card agent-note', logoOf(one.agent),
      make('div', 'agent-text', make('header', '', make('b', 'agent-who', whoRuns(one.agent)), make('span', 'agent-live', 'Live'), ageNode()),
        make('p', 'agent-words', ...all.flatMap(word => [word, ' '])),
        make('footer', '', make('span', 'agent-phase', phase ?? ''), button = el('button', {class: 'agent-history', type: 'button'}, `History: ${fmt(notes().length)} note${notes().length === 1 ? '' : 's'}`, drawing('i', '', ARROW)))),
      shut(), make('i', 'agent-drain'));
    button.onclick = history;
    $('dock').classList.remove('calls');
    show('note', box, 620);
    let left = OPEN_MS;
    const wait = () => { if (!inUse()) left -= LOOK_MS; left > 0 ? later(LOOK_MS, wait) : pill(); };  // a note that a person reads stays
    const told = () => { box.classList.remove('talks'); box.classList.add('told'); later(LOOK_MS, wait); };
    if (!comes || still()) { for (const word of all) word.classList.add('in'); return told(); }
    box.classList.add('talks');
    all.forEach((word, i) => later(FIRST_MS + i * WORD_MS, () => word.classList.add('in')));
    later(FIRST_MS + all.length * WORD_MS + 300, told);
  }
  function history() {
    stop(); ages = [];
    const many = writers().length > 1;
    list = el('div', {class: 'agent-scroll agent-rows', tabindex: '0', role: 'group', 'aria-label': 'All the notes'}, ...listOf());
    button = shut();
    show('history', make('div', 'agent-card agent-all', make('header', '', logoOf(last().agent), make('div', '', make('b', 'agent-who', titleOf()),
      make('small', '', `${many ? 'These AI agents start and follow' : 'This AI agent starts and follows'} the tests. A person approved the plan.`)), button), list), 620);
  }
  function comes() {
    const {agent: id, text: words} = last();
    text($('heard'), `Note from ${id == null ? 'the AI agent' : `${nameOf(id)}, an AI agent`}: ${words}`);
    if (view === 'history') return;  // the list has it, and the person reads
    if (still()) return note();
    pill(true);
    later(CALL_MS, () => note(true));
  }

  function tick() {
    const age = clock.now() - last().t;
    for (const one of ages) text(one, ageOf(last().t));
    $('dock').classList.toggle('fresh', age < LIVE_S);
  }
  function hide() { stop(); clearTimeout(shrink); node?.remove(); $('dock').hidden = true; $('dock').classList.remove('calls'); view = node = null; }
  function draw(force) {
    const {campaign} = store.data, second = Math.floor(clock.now());
    if (!force && drawn?.revision === store.revision && drawn.second === second) return;
    drawn = {revision: store.revision, second};
    drawList();
    const one = last(), first = seen?.campaign !== campaign?.id, before = first ? -Infinity : seen.t, key = JSON.stringify(one), same = !first && seen.key === key;
    seen = {campaign: campaign?.id, t: one?.t ?? 0, key};
    if (!same) text($('heard'), '');  // `rig notes --delete` can take the last note away
    if (!one || clock.replay || !(campaign.live || campaign.closed === false)) return hide();  // the agent runs no campaign here
    $('dock').classList.toggle('calm', still());
    if (!first && one.t > before && recent()) return comes();
    if (!view || !same) return pill();
    if (width !== innerWidth) return view === 'history' ? history() : view === 'note' ? note() : $('dock').classList.contains('calls') ? null : pill();
    tick();
  }
  /* Another campaign or a recording comes: nothing of this one stays. */
  function reset() { hide(); seen = drawn = rows = null; $('agent-notes').hidden = true; text($('heard'), ''); }
  function close() { if (view === 'note' || view === 'history') pill(); }

  const held = on => { over = on; $('dock').classList.toggle('held', on); };
  function listen() {
    $('dock').onpointerenter = e => { if (e.pointerType !== 'mouse') return; held(true); if (view === 'pill') small(false); };
    $('dock').onpointerleave = () => { held(false); if (view === 'pill' && !$('dock').classList.contains('calls')) restIn(AWAY_MS); };
    $('dock').addEventListener('focusin', () => { if (view === 'pill' && inUse()) small(false); });
    $('dock').addEventListener('focusout', () => { if (view === 'pill') restIn(AWAY_MS); });
  }
  return {draw, reset, close, listen};
})();
