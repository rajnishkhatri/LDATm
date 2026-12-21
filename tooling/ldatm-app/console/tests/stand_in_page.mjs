// A stand-in for the browser's document, written by hand for the page's tests. No package and no browser.
// It has what the page's code may use and no more. An element also takes markup through `innerHTML`, read by a
// small reader of tags, so a test can see what a page that sets HTML would have made of a run's text.
//
// It lays nothing out. What a test needs of a layout is made up, and plainly: every element is `rowHeight` high and
// stands under the one before it; a place is as high as what it holds unless a test gives it a `viewHeight`, and
// then it scrolls. An event is sent by `send`, down to its target and up again, as a browser sends one.

const VOID = new Set(["img", "br", "hr", "input", "use", "meta", "link"]);
const TAG = /<(\/?)([a-zA-Z][a-zA-Z0-9-]*)((?:\s+[^<>]*?)?)\s*(\/?)>/g;
const ATTRIBUTE = /([^\s=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?/g;

class Node {
  constructor(document) {
    this.ownerDocument = document;
    this.parentNode = null;
    this.childNodes = [];
  }
  appendChild(node) {
    return this.insertBefore(node, null);
  }
  insertBefore(node, before) {
    node.parentNode?.removeChild(node);
    const at = before === null || before === undefined ? this.childNodes.length : this.childNodes.indexOf(before);
    if (at < 0) throw new Error("insertBefore: the node to put it before is not a child");
    this.childNodes.splice(at, 0, node);
    node.parentNode = this;
    this.ownerDocument.moves += 1;
    return node;
  }
  removeChild(node) {
    const at = this.childNodes.indexOf(node);
    if (at < 0) throw new Error("removeChild: not a child");
    this.childNodes.splice(at, 1);
    node.parentNode = null;
    if (this.ownerDocument.activeElement === node) this.ownerDocument.activeElement = this.ownerDocument.body; // a browser does the same
    return node;
  }
  contains(node) {
    for (let at = node; at; at = at.parentNode) {
      if (at === this) return true;
    }
    return false;
  }
}

/** The events that go to their target and no further up. */
const STAY = new Set(["scroll", "error", "load", "focus", "blur"]);

class Text extends Node {
  constructor(document, data) {
    super(document);
    this.nodeType = 3;
    this.data = String(data);
  }
  get textContent() {
    return this.data;
  }
}

class Element extends Node {
  constructor(document, tag, namespace = null) {
    super(document);
    this.nodeType = 1;
    this.tagName = tag;
    this.namespaceURI = namespace;
    this.attributes = new Map();
    const styles = new Map();
    this.style = { setProperty: (name, value) => styles.set(name, String(value)), removeProperty: (name) => styles.delete(name), set: styles };
    this.listeners = [];
    this.viewHeight = null;
    this.scrolledTo = 0;
    document.made += 1;
  }
  addEventListener(kind, run, capture = false) {
    this.listeners.push({ kind, run, capture: capture === true });
  }
  /**
   * What a test does to an element: an event of this kind, with these fields. A listener that takes events on their
   * way down hears it first, from the document's side; then the target's own; then, for an event that goes up, each
   * element above it and the document. Gives the event back, so a test can see whether its default was prevented.
   */
  send(kind, fields = {}) {
    const event = { type: kind, target: this, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; }, ...fields };
    const above = [];
    for (let at = this.parentNode; at; at = at.parentNode) above.push(at);
    const hear = (node, capture) => node.listeners.filter((one) => one.kind === kind && one.capture === capture).forEach((one) => one.run(event));
    [...above].reverse().forEach((node) => hear(node, true));
    hear(this, true);
    hear(this, false);
    if (!STAY.has(kind)) {
      above.forEach((node) => hear(node, false));
      this.ownerDocument.listeners.filter((one) => one.kind === kind).forEach((one) => one.run(event));
    }
    return event;
  }
  focus() {
    this.ownerDocument.activeElement = this;
  }
  /** The made-up layout: one row's height for each element a place holds. */
  get scrollHeight() {
    return this.childNodes.filter((node) => node.nodeType === 1).length * this.ownerDocument.rowHeight;
  }
  get clientHeight() {
    return this.viewHeight ?? this.scrollHeight;
  }
  get offsetHeight() {
    return this.ownerDocument.rowHeight;
  }
  get offsetTop() {
    return this.parentNode.childNodes.filter((node) => node.nodeType === 1).indexOf(this) * this.ownerDocument.rowHeight;
  }
  get scrollTop() {
    return Math.max(0, Math.min(this.scrolledTo, this.scrollHeight - this.clientHeight));
  }
  /** A browser keeps the place inside what there is to scroll, and tells the page that it scrolled. */
  set scrollTop(value) {
    const before = this.scrollTop;
    this.scrolledTo = Math.max(0, Math.min(Number(value), this.scrollHeight - this.clientHeight));
    if (this.scrollTop !== before) this.send("scroll");
  }
  setAttribute(name, value) {
    this.attributes.set(name, String(value));
  }
  getAttribute(name) {
    return this.attributes.has(name) ? this.attributes.get(name) : null;
  }
  hasAttribute(name) {
    return this.attributes.has(name);
  }
  removeAttribute(name) {
    this.attributes.delete(name);
  }
  get textContent() {
    return this.childNodes.map((node) => node.textContent).join("");
  }
  set textContent(value) {
    this.childNodes.splice(0).forEach((node) => { node.parentNode = null; });
    if (String(value) !== "") this.appendChild(new Text(this.ownerDocument, value));
  }
  /** What a browser would make of markup, near enough to show a script tag becoming an element. */
  set innerHTML(markup) {
    this.textContent = "";
    let [at, open] = [0, this];
    for (const found of String(markup).matchAll(TAG)) {
      if (found.index > at) open.appendChild(new Text(this.ownerDocument, markup.slice(at, found.index)));
      at = found.index + found[0].length;
      const [, closing, name, attributes, selfClosing] = found;
      if (closing) {
        open = open !== this && open.parentNode ? open.parentNode : this;
        continue;
      }
      const child = new Element(this.ownerDocument, name.toLowerCase());
      for (const [, key, a, b, c] of attributes.matchAll(ATTRIBUTE)) child.setAttribute(key, a ?? b ?? c ?? "");
      open.appendChild(child);
      if (!selfClosing && !VOID.has(child.tagName)) open = child;
    }
    if (at < markup.length) open.appendChild(new Text(this.ownerDocument, markup.slice(at)));
  }
}

/** A document with the page's own places in it: each id of `ids` is an empty element. `icons` is the icons' drawing. */
export function page(ids = []) {
  const document = { made: 0, moves: 0, byId: new Map(), rowHeight: 40, listeners: [], activeElement: null };
  document.addEventListener = (kind, run) => document.listeners.push({ kind, run });
  document.createElement = (tag) => new Element(document, tag);
  document.createElementNS = (namespace, tag) => new Element(document, tag, namespace);
  document.createTextNode = (data) => new Text(document, data);
  document.getElementById = (id) => document.byId.get(id) ?? null;
  document.body = new Element(document, "body");
  document.activeElement = document.body;
  for (const id of ["icons", ...ids]) {
    const place = new Element(document, id === "icons" ? "svg" : "div", id === "icons" ? "the-drawing-namespace" : null);
    place.setAttribute("id", id);
    document.byId.set(id, place);
    document.body.appendChild(place);
  }
  return document;
}

/** Every element under a node, in order. */
export function elements(node) {
  const found = [];
  for (const child of node.childNodes) {
    if (child.nodeType === 1) found.push(child, ...elements(child));
  }
  return found;
}

/** A node as markup, with its text escaped as a browser writes it: a way to read a tree in a test's failure. */
export function written(node) {
  if (node.nodeType === 3) return node.data.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
  const attributes = [...node.attributes].map(([name, value]) => ` ${name}="${value.replaceAll("&", "&amp;").replaceAll('"', "&quot;")}"`).join("");
  const styles = node.style.set.size > 0 ? ` style="${[...node.style.set].map(([name, value]) => `${name}:${value}`).join(";")}"` : "";
  return `<${node.tagName}${attributes}${styles}>${node.childNodes.map(written).join("")}</${node.tagName}>`;
}
