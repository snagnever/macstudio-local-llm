// Run format.js of the live page with a false screen. usage: node rig_live_format.js FORMAT TEMML < CALLS
// CALLS is [[function, text, code]]. It prints the HTML of each result. TEMML is "false", "late", "lost" or the path of the real file.
'use strict';
const fs = require('fs');
const {Node, html} = require('./rig_live_dom.js');
const [file, library] = process.argv.slice(2);
const scripts = [];
const document = {createElement: tag => new Node(tag), createTextNode: value => value, head: {append: node => scripts.push(node)}};
const balanced = tex => tex.split('{').length === tex.split('}').length && tex.split('\\left').length === tex.split('\\right').length;
const temml = {render(tex, node, options) {
  if (!options.throwOnError || options.trust) throw new Error('unsafe options');
  if (!balanced(tex) || tex.includes('\\unknown')) throw new Error('no formula');
  node.append(Object.assign(new Node('math'), {children: [tex], class: options.displayMode ? 'block' : null}));
}};
const el = (tag, attributes = {}, ...children) => {
  const node = new Node(tag);
  for (const [name, value] of Object.entries(attributes)) if (value != null) node.setAttribute(name, value);
  node.append(...children.filter(child => child != null));
  return node;
};
const scope = {document, el, temml: library === 'false' ? temml : undefined};
const format = new Function('window', 'document', 'el', `${fs.readFileSync(file, 'utf8')}\nreturn format;`)(scope, document, el);
const calls = JSON.parse(fs.readFileSync(0, 'utf8')), results = calls.map(([name, text, code]) => format[name](text, code));
const before = results.map(r => Array.isArray(r) ? r.map(html).join('') : r);
if (library === 'late') { scope.temml = temml; scripts[0].onload(); }
if (library === 'lost') { scripts[0].onerror(); format.inline('$z$'); }
console.log(JSON.stringify({before, after: results.map(r => Array.isArray(r) ? r.map(html).join('') : r), scripts: scripts.map(s => s.src)}));
