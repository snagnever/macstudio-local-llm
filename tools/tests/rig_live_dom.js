// The false screen of the tests of the live page: nodes that keep their children, and nothing else of a browser.
'use strict';
const pen = {arc: () => {}};
const brush = new Proxy({}, {get: (_, name) => name === 'arc' ? () => pen.arc() : () => {}, set: () => true});
class Node {
  constructor(tag = '') { this.tag = tag; this.dataset = {}; this.style = {}; this.children = []; this.hidden = false; this.clientWidth = 800; this.names = new Set();
    this.classList = {add: n => this.names.add(n), remove: n => this.names.delete(n), contains: n => this.names.has(n),
      toggle: (n, on) => on ? this.names.add(n) : this.names.delete(n)}; }
  get textContent() { return this.children.map(c => typeof c === 'string' ? c : c.textContent).join(''); }
  set textContent(value) { this.children = value === '' ? [] : [String(value)]; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  setAttribute(name, value) { this[name] = value; }
  addEventListener() {}
  getContext() { return brush; }
}
const escaped = value => String(value).replace(/&/g, '&amp;').replace(/</g, '&lt;');
/* The node as HTML, with its class, value and title. */
const html = node => typeof node === 'string' ? escaped(node)
  : `<${node.tag}${['class', 'value', 'title'].map(name => node[name] == null ? '' : ` ${name}="${node[name]}"`).join('')}>${node.children.map(html).join('')}</${node.tag}>`;
module.exports = {Node, html, pen};
