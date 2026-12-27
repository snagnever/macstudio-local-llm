/* The texts of a quality test as nodes: markdown, formulas, Python colors and the options of a question.
   The texts come from a test and from a model, so nothing here makes HTML: el() of index.html puts each text in as text.
   temml.min.js makes the formulas. The page asks for it at the first formula, and until then a formula is its LaTeX text. */
'use strict';
const format = (() => {
  const LIMIT = 4000;  // the characters of one formula

  /* Formulas. */
  let waiting = [], loading = false;
  function withLibrary(use) {
    if (window.temml) return use();
    waiting.push(use);
    if (loading) return;
    loading = true;
    const script = el('script', {src: '/temml.min.js'});
    script.onload = () => { for (const one of waiting.splice(0)) one(); };
    script.onerror = () => { loading = false; waiting = []; };  // the texts stay, and the next formula asks again
    document.head.append(script);
  }
  function formula(tex, source, block = false) {
    const node = el('span', {class: `formula${block ? ' block' : ''}`}, source);
    if (tex.length <= LIMIT) withLibrary(() => {
      const made = el('span');
      try { window.temml.render(tex, made, {displayMode: block, throwOnError: true, trust: false, maxSize: [5, 80], maxExpand: 200}); } catch { return; }
      node.replaceChildren(...(made.childNodes ?? made.children));
    });
    return node;
  }

  /* LaTeX with no sign around it, as many questions have it: each word with a command is a formula. A word that opens a bracket
     goes on until the bracket closes. */
  const count = (word, sign) => word.split(sign).length - 1;
  const depth = word => [count(word, '{') - count(word, '}'), count(word, '\\left') - count(word, '\\leftarrow') - count(word, '\\right') + count(word, '\\rightarrow')];
  function bare(text) {
    if (!/\\[a-zA-Z]{2}/.test(text)) return small(text);
    const words = text.match(/\s+|\S+/g), out = [];
    let plain = '';
    for (let i = 0; i < words.length; i++) {
      if (!/\\[a-zA-Z]{2}/.test(words[i])) { plain += words[i]; continue; }
      let whole = '', open = [0, 0], end = i;
      for (; end < words.length && end < i + 60 && !words[end].includes('\n'); end++) {
        whole += words[end];
        open = depth(words[end]).map((n, k) => n + open[k]);
        if (!open[0] && !open[1]) break;
      }
      if (open[0] || open[1] || end >= words.length) { plain += words[i]; continue; }
      const tail = whole.match(/[.,;:!?]*$/)[0];
      out.push(...small(plain), formula(whole.slice(0, whole.length - tail.length), whole.slice(0, whole.length - tail.length)));
      plain = tail;
      i = end;
    }
    return [...out, ...small(plain)];
  }
  /* 10^5, X^{0} and C_i. Names of code such as my_var stay. */
  function small(text) {
    const out = [];
    let from = 0;
    for (const m of text.matchAll(/(?<![\w\\])([A-Za-z])_(\w|\{[^{}\s]{1,40}\})(?!\w)|(?<=[\w)])\^(-?\d+|\{[^{}\s]{1,40}\})/g)) {
      out.push(text.slice(from, m.index) + (m[1] ?? ''), el(m[1] ? 'sub' : 'sup', {}, (m[2] ?? m[3]).replace(/[{}]/g, '')));
      from = m.index + m[0].length;
    }
    return [...out, text.slice(from)].filter(part => part !== '');
  }

  const MARKS = new RegExp([
    /\$\$([^$]+)\$\$/, /\$([^$\n]+)\$(?!\d)/, /\\\[([\s\S]{1,4000}?)\\\]/, /\\\(([\s\S]{1,4000}?)\\\)/, /`([^`\n]+)`/,
    /(?<![\w*])\*\*(?=\S)([^\n]{1,1000}?)(?<=\S)\*\*(?![\w*])/, /(?<![\w*\\(])\*(?=[^\s*])([^*\n]{1,300}?)(?<=[^\s*,])\*(?![\w*])/, /\\begin\{([a-zA-Z]{1,20}\*?)\}/].map(r => r.source).join('|'), 'g');
  function inline(text) {
    const out = [];
    let from = 0, m;
    const marks = new RegExp(MARKS);
    while ((m = marks.exec(text))) {
      const [all, block, line, square, round, code, bold, slanted, matrix] = m;
      let node, end = m.index + all.length;
      if (line != null && line !== line.trim() && !/[\\^_]/.test(line)) { marks.lastIndex = m.index + 1; continue; }  // two prices
      if (matrix) {
        const close = `\\end{${matrix}}`, at = text.slice(end, end + LIMIT).indexOf(close);
        if (at < 0) continue;
        end += at + close.length;
        node = formula(text.slice(m.index, end), text.slice(m.index, end), true);
      } else if (code != null) node = el('code', {}, code);
      else if (bold != null) node = el('strong', {}, ...inline(bold));
      else if (slanted != null) node = el('em', {}, ...inline(slanted));
      else node = formula((block ?? line ?? square ?? round).trim(), all, (block ?? square) != null);
      out.push(...bare(text.slice(from, m.index)), node);
      from = marks.lastIndex = end;
    }
    return [...out, ...bare(text.slice(from))];
  }

  /* The name of a question in the list. It can end in the middle of a formula, and then the formula goes. */
  function name(text) {
    const cut = text.endsWith('…'), last = text.lastIndexOf('$'), word = text.lastIndexOf(' ') + 1;
    if (cut && count(text, '$') % 2) return inline(/[\\^_]/.test(text.slice(last)) ? `${text.slice(0, last)}…` : text);
    return inline(cut && /\\/.test(text.slice(word)) ? `${text.slice(0, word)}…` : text);
  }

  /* Python. */
  const PYTHON = new RegExp(/(#[^\n]*)/.source + '|' + /("""[\s\S]*?(?:"""|$)|'''[\s\S]*?(?:'''|$)|"(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?)/.source
    + '|' + /\b(False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)\b/.source
    + '|' + /\b(\d[\w.]*)/.source, 'g');
  function highlight(text) {
    const out = [];
    let from = 0;
    for (const m of text.matchAll(PYTHON)) {
      if (m.index > from) out.push(text.slice(from, m.index));
      out.push(el('span', {class: m[1] ? 'comment' : m[2] ? 'string' : m[3] ? 'key-word' : 'number'}, m[0]));
      from = m.index + m[0].length;
    }
    return from < text.length ? [...out, text.slice(from)] : out;
  }
  const program = (text, language = '') => el('pre', {class: 'code'}, ...(/^(python|python3|py|)$/i.test(language) ? highlight(text) : [text]));

  /* Markdown, line by line. A line break stays a line break: the questions use it. */
  const FENCE = /^(\s*)(`{3,}|~{3,})\s*([\w+-]*)/, HEAD = /^#{1,6}\s+(\S.*)/, ITEM = /^(\s*)([-*+]|\d{1,3}[.)])\s+(\S.*)/, RULE = /^\s*([-*_])\1{2,}\s*$/;
  const EDGE = /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/;
  const PROBLEM = /^\s*(Input|Output|Constraints:?|(Sample (?:Input|Output))(?: \d+)?|Example \d+:)\s*$/;  // the heads of AtCoder and LeetCode
  const CODE = /^(def \w+\(|class \w+|import \w+|from [\w.]+ import )/;
  function blocks(text, code = false) {
    if (code) text = text.replace(/^([ \t]*-)[ \t]*\n(?=[^\n]*\S)(?![ \t]*-)/gm, '$1 ');  // AtCoder: the mark of a list is alone on its line
    const lines = text.split('\n'), out = [];
    const table = i => lines[i].trimStart().startsWith('|') && lines[i + 1]?.includes('-') && EDGE.test(lines[i + 1]);
    const starts = i => FENCE.test(lines[i]) || HEAD.test(lines[i]) || ITEM.test(lines[i]) || RULE.test(lines[i]) || table(i) || (code && PROBLEM.test(lines[i]));
    const cells = line => line.trim().replace(/^\||\|$/g, '').split('|').map(cell => cell.trim());
    const first = code && !lines.some(line => FENCE.test(line)) ? lines.findIndex(line => CODE.test(line)) : -1;
    const stop = first < 0 ? lines.length : first;
    for (let i = 0; i < stop;) {
      const line = lines[i];
      let m;
      if (!line.trim()) i++;
      else if ((m = line.match(FENCE))) {
        const [, indent, fence, language] = m, body = [];
        for (i++; i < stop && !(lines[i].trim().startsWith(fence) && /^[`~]+$/.test(lines[i].trim())); i++) body.push(lines[i].startsWith(indent) ? lines[i].slice(indent.length) : lines[i]);
        i++;
        out.push(program(body.join('\n'), language));
      } else if ((m = line.match(HEAD))) { out.push(el('h4', {}, ...inline(m[1]))); i++; }
      else if (code && (m = line.match(PROBLEM))) {
        out.push(el('h4', {}, line.trim())); i++;
        if (!m[2]) continue;
        while (i < stop && !lines[i].trim()) i++;
        const sample = [];
        while (i < stop && lines[i].trim() && !PROBLEM.test(lines[i]) && !HEAD.test(lines[i])) sample.push(lines[i++]);
        if (sample.length) out.push(el('pre', {class: 'code'}, sample.join('\n')));
      } else if (RULE.test(line)) { out.push(el('hr')); i++; }
      else if (table(i)) {
        const rows = [el('tr', {}, ...cells(line).map(cell => el('th', {}, ...inline(cell))))];
        for (i += 2; i < stop && lines[i].trimStart().startsWith('|'); i++) rows.push(el('tr', {}, ...cells(lines[i]).map(cell => el('td', {}, ...inline(cell)))));
        out.push(el('div', {class: 'scroll'}, el('table', {}, ...rows)));
      } else if ((m = line.match(ITEM))) {
        const ordered = /\d/.test(m[2]), items = [];
        while (i < stop && (m = lines[i].match(ITEM)) && /\d/.test(m[2]) === ordered && !RULE.test(lines[i])) {
          const parts = [m[3]];
          for (i++; i < stop && /^\s{2,}\S/.test(lines[i]) && !starts(i); i++) parts.push(lines[i].trim());
          let next = i;
          while (next < stop && !lines[next].trim()) next++;
          if (next < stop && ITEM.test(lines[next])) i = next;  // an empty line between two items
          items.push(el('li', {class: m[1].length > 1 ? 'deep' : null, value: ordered ? String(parseInt(m[2], 10)) : null}, ...inline(parts.join('\n'))));
        }
        out.push(el(ordered ? 'ol' : 'ul', {}, ...items));
      } else {
        const body = [];
        let open = 0;  // a formula of several lines can have a line that looks like a list
        do {
          open += count(lines[i], '$$') + count(lines[i], '\\[') + count(lines[i], '\\]') + count(lines[i], '\\begin{') + count(lines[i], '\\end{');
          body.push(lines[i++]);
        } while (i < stop && lines[i].trim() && (open % 2 || !starts(i)));
        out.push(el('p', {}, ...inline(body.join('\n').trimEnd())));
      }
    }
    return first < 0 ? out : [...out, program(lines.slice(first).join('\n').trimEnd())];
  }

  /* The options of a question: the last lines A, B, C and so on. Null when the text has none. */
  function options(text) {
    const lines = text.trimEnd().replace(/\n[ \t]*Answer with just the letter\.?$/, '').split('\n');
    const found = lines.map(line => line.match(/^\s*\(?([A-J])[.)]\s+(.*)/)), start = found.findLastIndex(m => m?.[1] === 'A');
    if (start < 0) return null;
    const list = [];
    for (let i = start; i < lines.length; i++) {
      if (found[i]?.[1] === 'ABCDEFGHIJ'[list.length]) list.push([found[i][1], found[i][2]]);
      else list.at(-1)[1] += `\n${lines[i]}`;
    }
    return list.length < 2 ? null : {stem: lines.slice(0, start).join('\n').trim(), options: list.map(([letter, words]) => [letter, words.trim()])};
  }
  return {inline, name, blocks, highlight, options};
})();
