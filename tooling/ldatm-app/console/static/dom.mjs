// A view's tree, made into the page's elements (spec ldatm-console, AC-CN5.1; FF-32.7 of ADR 0032; the plan's §3).
// This is the only file that touches the page. It has no way to set HTML: a string of a tree is a text node, a tag
// and an attribute are taken only from the fixed lists below, and an address only when it is one the page may show.
// What is outside the lists is dropped and counted, and a test fails on a count above zero.
//
// The document is handed in, so a test hands in a stand-in.
import { PERCENT } from "./limits.mjs";

const TAGS = new Set([
  "div", "span", "p", "ol", "ul", "li", "a", "button", "h2", "h3", "strong", "em", "small", "time", "details", "summary", "img", "figure", "figcaption",
  "dl", "dt", "dd", "pre", "code", "label", "input", "textarea", "select", "option", "fieldset", "legend", "svg", "use",
]);
// Drawn in the namespace of the page's own icons, read from the page: this file names no namespace.
const DRAWN = new Set(["svg", "use"]);
const ICONS = "icons";
const PLAIN = new Set(["class", "role", "type", "value", "tabindex"]);
const FLAGS = new Set(["hidden", "disabled"]);
const ARIA = /^aria-[a-z]+$/;
// AC-CN1.37: a link to a form is this Mac's own address with a port and one slash. A link inside the page is a name.
const LOOPBACK = ["http://127.0.0.1:", "http://localhost:"];
const PORT_AND_SLASH = /^[0-9]{1,5}\/$/;
const IN_PAGE = /^#[A-Za-z][A-Za-z0-9_-]*$/;
// AC-CN1.39: a link to a form opens in a new tab, and the form's page gets no hold on this one.
const NEW_TAB = { target: "_blank", rel: "noopener noreferrer" };
// A picture is one of the console's own: a run's saved screen, or its live view.
const OWN_PICTURE = /^\/api\/runs\/([^/?#]+)\/(?:screen\/([^/?#]+)|live)$/;
const DOTS = new Set([".", ".."]);
// AC-CN1.30: a style is a marker's box, four percentages.
const BOX = ["left", "top", "width", "height"];
// What a control does when a person presses it, and the row it is about. The page reads them back; they are never run.
const INTENT = "data-do";
const ABOUT = "data-key";
const INTENT_WORD = /^[a-z]+$/;
// A box a person writes in: a key pressed there is theirs (AC-CN5.22). An input of one of these types is a button or a tick.
const WRITTEN_IN = new Set(["input", "textarea", "select"]);
const NOT_WRITTEN_IN = new Set(["button", "submit", "reset", "checkbox", "radio", "range", "color", "file", "image"]);

const DROPPED = [];
// What this file made, by element: the node's key, and the attributes and styles it set.
const MADE = new WeakMap();

/** What was dropped since the page loaded: "tag", "tag attribute" or "tag style name", one for each. */
export const dropped = () => [...DROPPED];

function loopback(value) {
  return LOOPBACK.some((origin) => value.startsWith(origin) && PORT_AND_SLASH.test(value.slice(origin.length)));
}

function ownPicture(value) {
  const found = OWN_PICTURE.exec(value);
  return found !== null && !DOTS.has(found[1]) && !DOTS.has(found[2]);
}

/** The attributes of a node that the page may set, as text; and its box, if it has one. */
function allowed(tree) {
  const attributes = new Map();
  const box = new Map();
  for (const [name, value] of Object.entries(tree.attrs ?? {})) {
    if (value === null || value === undefined || value === false) continue;
    if (name === "style" && typeof value === "object") {
      for (const [side, amount] of Object.entries(value)) {
        if (BOX.includes(side) && typeof amount === "number" && amount >= 0 && amount <= PERCENT) box.set(side, `${amount}%`);
        else DROPPED.push(`${tree.tag} style ${side}`);
      }
    } else if (FLAGS.has(name) && value === true) attributes.set(name, "");
    else if (PLAIN.has(name) || ARIA.test(name)) attributes.set(name, String(value));
    else if (name === "href" && typeof value === "string" && (IN_PAGE.test(value) || (tree.tag === "a" && loopback(value)))) attributes.set(name, value);
    else if (Object.hasOwn(NEW_TAB, name) && tree.tag === "a" && value === NEW_TAB[name]) attributes.set(name, value);
    else if (name === "src" && tree.tag === "img" && typeof value === "string" && ownPicture(value)) attributes.set(name, value);
    else if (name === "alt" && tree.tag === "img" && typeof value === "string") attributes.set(name, value);
    else if (name === "placeholder" && tree.tag === "input" && typeof value === "string") attributes.set(name, value);
    else if (name === INTENT && typeof value === "string" && INTENT_WORD.test(value)) attributes.set(name, value);
    else if (name === ABOUT && typeof value === "string") attributes.set(name, value);
    else DROPPED.push(`${tree.tag} ${name}`);
  }
  return { attributes, box };
}

const isText = (tree) => typeof tree === "string";
const keyOf = (tree, at) => (isText(tree) || tree.key === null || tree.key === undefined ? `#${at}` : `=${tree.key}`);

/** Whether an element this file made can be changed into this tree where it stands. */
function fits(node, tree) {
  const made = MADE.get(node);
  if (made === undefined) return false;
  return isText(tree) ? made.tag === null : made.tag === tree.tag;
}

function make(doc, tree, key) {
  if (isText(tree)) {
    const node = doc.createTextNode(tree);
    MADE.set(node, { key, tag: null, attributes: new Set(), box: new Set() });
    return node;
  }
  const node = DRAWN.has(tree.tag) ? doc.createElementNS(doc.getElementById(ICONS).namespaceURI, tree.tag) : doc.createElement(tree.tag);
  MADE.set(node, { key, tag: tree.tag, attributes: new Set(), box: new Set() });
  change(doc, node, tree);
  return node;
}

/** Make an element this file made say what the tree says: its attributes, its box, then its children. */
function change(doc, node, tree) {
  if (isText(tree)) {
    if (node.data !== tree) node.data = tree;
    return;
  }
  const made = MADE.get(node);
  const { attributes, box } = allowed(tree);
  for (const name of made.attributes) {
    if (!attributes.has(name)) node.removeAttribute(name);
  }
  for (const [name, value] of attributes) {
    if (node.getAttribute(name) !== value) node.setAttribute(name, value);
  }
  for (const side of made.box) {
    if (!box.has(side)) node.style.removeProperty(side);
  }
  for (const [side, amount] of box) node.style.setProperty(side, amount);
  made.attributes = new Set(attributes.keys());
  made.box = new Set(box.keys());
  children(doc, node, tree.children ?? []);
}

/**
 * AC-CN1.35: a picture this file drew, at or under a node that leaves the page, lets go of its address first. A
 * browser ends a picture's request when its address is taken away, so a live picture's stream is closed.
 */
function letGo(node) {
  if (MADE.get(node)?.tag === "img" && MADE.get(node).attributes.has("src")) {
    node.removeAttribute("src");
    MADE.get(node).attributes.delete("src");
  }
  for (const child of node.childNodes) letGo(child);
}

function children(doc, host, trees) {
  const wanted = trees.filter((tree) => {
    if (isText(tree) || TAGS.has(tree.tag)) return true;
    DROPPED.push(String(tree.tag));
    return false;
  });
  const held = new Map();
  for (const node of host.childNodes) {
    const made = MADE.get(node);
    if (made !== undefined && !held.has(made.key)) held.set(made.key, node);
  }
  const next = wanted.map((tree, at) => {
    const key = keyOf(tree, at);
    const node = held.get(key);
    if (node !== undefined && fits(node, tree)) {
      held.delete(key);
      change(doc, node, tree);
      return node;
    }
    return make(doc, tree, key);
  });
  const keep = new Set(next);
  for (const node of [...host.childNodes]) {
    if (!keep.has(node)) {
      letGo(node);
      host.removeChild(node);
    }
  }
  next.forEach((node, at) => {
    if (host.childNodes[at] !== node) host.insertBefore(node, host.childNodes[at] ?? null);
  });
}

/**
 * Draw these trees as the children of one place of the page, and nothing else there. An element that is still
 * wanted, by its key, is kept and changed where it stands, so the focus, a fold a person opened and the place a
 * person scrolled to are not lost (AC-CN1.25). `trees` is one tree, a list of them, or nothing.
 */
export function patch(doc, host, trees) {
  children(doc, host, [trees].flat(Infinity).filter((tree) => tree !== null && tree !== undefined && tree !== false));
}

/** Show or hide a place of the page. */
export function shown(host, on) {
  if (on) host.removeAttribute("hidden");
  else host.setAttribute("hidden", "");
}

// What the page's wiring reads from the page, and the two things it does to it beside drawing: it moves the focus
// and it scrolls a place. They are here so that this stays the one file that touches the page.

const made = (node, name) => MADE.get(node)?.attributes.has(name) === true;

/**
 * What a person meant by a click or a key on a node: the nearest element, the node or above it, that this file
 * drew with an intent. Gives the element, its intent and the key it is about, or null.
 */
export function intent(node) {
  for (let at = node; at; at = at.parentNode) {
    if (made(at, INTENT)) return { node: at, do: at.getAttribute(INTENT), key: at.getAttribute(ABOUT) };
  }
  return null;
}

/** The first control under a node, or the node itself, with this intent; or null. */
export function control(node, does) {
  if (made(node, INTENT) && node.getAttribute(INTENT) === does) return intent(node);
  for (const child of node.childNodes) {
    const found = MADE.has(child) && child.nodeType === 1 ? control(child, does) : null;
    if (found !== null) return found;
  }
  return null;
}

/** The control before or after this one in its group, with the same intent; or null at the group's end. */
export function beside(node, step) {
  const group = [...node.parentNode.childNodes].filter((one) => made(one, INTENT) && one.getAttribute(INTENT) === node.getAttribute(INTENT));
  const next = group[group.indexOf(node) + step];
  return next === undefined ? null : intent(next);
}

/** Every control under a node with this intent, in order. */
export function controls(node, does) {
  const found = [];
  for (const child of node.childNodes) {
    if (!MADE.has(child) || child.nodeType !== 1) continue;
    if (made(child, INTENT) && child.getAttribute(INTENT) === does) found.push(child);
    else found.push(...controls(child, does));
  }
  return found;
}

/** The first box to write in that this file drew under a node, or null. */
export function field(node) {
  for (const child of node.childNodes) {
    if (!MADE.has(child) || child.nodeType !== 1) continue;
    if (MADE.get(child).tag === "input") return child;
    const found = field(child);
    if (found !== null) return found;
  }
  return null;
}

/** What a person wrote in a box this file drew; "" for any other node. */
export function typed(node) {
  return MADE.get(node)?.tag === "input" ? String(node.value ?? "") : "";
}

/** A place's rows: the children this file drew that take the focus. A line that is no row is not one. */
export function rows(host) {
  return [...host.childNodes].filter((node) => made(node, "tabindex"));
}

/** The row of a place that a node is, or is inside; or null. */
export function rowOf(host, node) {
  for (let at = node; at && at !== host; at = at.parentNode) {
    if (at.parentNode === host) return made(at, "tabindex") ? at : null;
  }
  return null;
}

/** Whether a node is a place, or is inside it. */
export const inside = (host, node) => host.contains(node);

/** Whether a node is still on the page. */
export const onPage = (doc, node) => doc.body.contains(node);

/** Whether a node is a box a person writes in. */
export function writtenIn(node) {
  const tag = String(node?.tagName ?? "").toLowerCase();
  if (WRITTEN_IN.has(tag)) return tag !== "input" || !NOT_WRITTEN_IN.has(String(node.getAttribute("type") ?? "").toLowerCase());
  const editable = node?.getAttribute?.("contenteditable");
  return editable !== null && editable !== undefined && editable !== "false";
}

/** The address of a picture this file drew, or null for any other node. */
export function pictureOf(node) {
  return MADE.get(node)?.tag === "img" && made(node, "src") ? node.getAttribute("src") : null;
}

/** How far a place is scrolled, and how much there is of it. */
export const place = (host) => ({ scrollHeight: host.scrollHeight, scrollTop: host.scrollTop, clientHeight: host.clientHeight });

/** Scroll a place to its end, or to its start. */
export function scrollTo(host, end) {
  host.scrollTop = end ? host.scrollHeight : 0;
}

/** The tab's title (AC-CN1.49). */
export function title(doc, text) {
  if (doc.title !== text) doc.title = text;
}

/** Move the focus to a node. */
export function focus(node) {
  node.focus();
}
