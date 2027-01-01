// The false screen of the tests of the live page: nodes that keep their children, and nothing else of a browser.
'use strict';
const pen = {arc: () => {}, stroke: () => {}, fill: () => {}, fillRect: () => {}, style: {}};
/* A node has one place, so it leaves the old one. `gone` is a node with no place: getElementById does not find it. */
const put = (nodes, parent = null) => { for (const n of nodes) if (n instanceof Node) { if (n.parent) n.parent.children = n.parent.children.filter(one => one !== n); n.parent = parent; n.gone = false; } return nodes; };
const brush = new Proxy({}, {get: (_, name) => pen[name] ? (...values) => pen[name](...values) : () => {}, set: (_, name, value) => { pen.style[name] = value; return true; }});
class Node {
  constructor(tag = '') { this.tag = tag; this.dataset = {}; this.style = {setProperty: (name, value) => { this.style[name] = value; }, removeProperty: name => { delete this.style[name]; }}; this.children = []; this.hidden = false; this.clientWidth = 800; this.names = new Set();
    this.classList = {add: (...all) => all.forEach(n => this.names.add(n)), remove: (...all) => all.forEach(n => this.names.delete(n)), contains: n => this.names.has(n),
      toggle: (n, on) => on ? this.names.add(n) : this.names.delete(n)}; }
  get textContent() { return this.children.map(c => typeof c === 'string' ? c : c.textContent).join(''); }
  set textContent(value) { this.children = value === '' ? [] : [String(value)]; }
  get childNodes() { return this.children; }
  append(...nodes) { put(nodes, this); this.children.push(...nodes); }
  prepend(...nodes) { put(nodes, this); this.children.unshift(...nodes); }
  before(...nodes) { (this.earlier ??= []).push(...put(nodes)); }  // the nodes that came before this one
  replaceChildren(...nodes) { for (const n of this.children) if (n instanceof Node) Object.assign(n, {gone: true, parent: null}); put(nodes, this); this.children = nodes; }
  setAttribute(name, value) { this[name] = value; }
  after(...nodes) { (this.later ??= []).push(...put(nodes)); }  // the nodes that came after this one
  addEventListener() {}
  matches() { return false; }
  remove() { if (this.parent) this.parent.children = this.parent.children.filter(one => one !== this); this.parent = null; this.gone = true; }
  contains(node) { return node === this || this.children.some(one => one instanceof Node && one.contains(node)); }
  focus() {}
  getBoundingClientRect() { return {top: this.top ?? 0, left: this.left ?? 0, right: this.right ?? 0, bottom: this.bottom ?? 0, width: 0, height: 0}; }
  scrollIntoView() { this.seen = (this.seen ?? 0) + 1; }
  getContext() { return brush; }
}
class Text {
  constructor(data) { this.data = data; }
  get textContent() { return this.data; }
  get length() { return this.data.length; }
  appendData(more) { this.data += more; }
}
const escaped = value => String(value).replace(/&/g, '&amp;').replace(/</g, '&lt;');
/* The node as HTML, with its class, value and title. */
const html = node => typeof node === 'string' || node instanceof Text ? escaped(node.data ?? node)
  : `<${node.tag}${['class', 'value', 'title'].map(name => node[name] == null ? '' : ` ${name}="${node[name]}"`).join('')}>${node.children.map(html).join('')}</${node.tag}>`;
module.exports = {Node, Text, html, pen};
